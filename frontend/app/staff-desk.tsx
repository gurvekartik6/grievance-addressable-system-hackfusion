'use client';
import {DepartmentCommunityActivities} from './civic-access';
import { useEffect, useState, useRef } from 'react';
import { tr } from '../lib/i18n';
import { ApiError } from '../lib/api';
import {
  WorkspaceFrame,
  useWorkspaceController,
  type WorkspaceProps,
  type Lifecycle,
} from './workspace-shared';
import StaffQueue, { emptyFilter, type Filter, type CaseRow } from './staff-queue';
import Team, { type Officer } from './team';
import CaseActions, { type Detail } from './case-actions';
import SupportRequests from './support-requests';
import { SiteEvidence, JurisdictionTransfers, CommunityVerificationDesk } from './civic-access';
import OfflineStaffCache from './offline-staff-cache';
import { usePwa } from './pwa-provider';
import { encryptOfflineValue } from '../lib/offline-crypto';
import { enqueueOfflineOperation } from '../lib/offline-queue';

export default function StaffDesk({ department, ...props }: WorkspaceProps & { department: boolean }) {
  const { lang, token, logout } = props;
  const { online } = usePwa();
  const controller = useWorkspaceController(props, 'queue');
  const { api, run, show, change, InitialLoaded, initialLoaded } = controller;
  const [cases, setCases] = useState<CaseRow[]>([]),
    [filter, setFilter] = useState(emptyFilter);
  const detailPanel=useRef<HTMLDivElement>(null);
  const [selected, select] = useState<Detail | null>(null);\n  const [officerNote, setOfficerNote] = useState('');\n  const [officerNoteBusy, setOfficerNoteBusy] = useState(false);
  const [coordinationDraft,setCoordinationDraft] = useState<{caseId:string;version:number;departmentId:string;justification:string;requiredAction:string}|null>(null);
  const [cachedDetails, setCachedDetails] = useState<Record<string, Detail>>({});
  useEffect(()=>{
    if(!selected)return;
    detailPanel.current?.focus({preventScroll:true});
    detailPanel.current?.scrollIntoView({block:'start'});
  },[selected]);
  const [compatible, setCompatible] = useState(false);
  const [focus, setFocus] = useState('');
  const [completed, setCompleted] = useState<number|null>(null);
  const [offlineSession, setOfflineSession] = useState<{accountBinding:string;passphrase:string}|null>(null);
  const mode = department ? 'department' : 'officer';
  const t = (s: string) => tr(lang, s);
  async function load(f: Filter) {
    const params = new URLSearchParams({ mode, offset: String(f.offset), limit: '50' });
    if (f.query) params.set('search', f.query);
    if (f.state) params.set('state', f.state);
    const [rows,completion] = await Promise.all([
      api<CaseRow[]>('/workspace/grievances?' + params),
      department?null:api<{count:number}>('/workspace/completed-work').catch(()=>null)
    ]);
    setCases(rows);
    setCompleted(typeof completion?.count==='number'?completion.count:null);
    setFilter(f);
    InitialLoaded(true);
  }
  const refresh = () => void run(() => load(filter), true);
  useEffect(() => {
    void run(async () => {
      const context = await api<{ workflow_version: number }>('/workspace/role-context');
      if (context.workflow_version !== 43) {
        controller.Failed(true);
        controller.M('Staff setup requires the updated API.');
        return;
      }
      setCompatible(true);
      await load(emptyFilter);
    }, true);
  }, [token]);
  async function detail(id: string) {
    const base = '/workspace/grievances/' + id;
    const [data, life] = await Promise.all([
      api<Detail>(base + '/department-detail'),
      department ? api<Lifecycle>('/officer/grievances/' + id + '/lifecycle') : undefined,
    ]);
    const people = department &&
      ['triage', 'reopened', 'human_review', 'assignment_pending', 'assigned', 'in_progress'].includes(
        data.status,
      )
        ? await api<Officer[]>(base + '/assignee-options')
        : [];
    if (life && life.version !== data.version) throw new ApiError(409, 'Version conflict');
    const result = { ...data, id, life, people };
    select(result);
    setCachedDetails(old => ({ ...old, [id]: result }));
    setFocus(id);

  }
  function open(id: string) {
    if (!online) {
      const cached = cachedDetails[id];
      if (!cached) { controller.M('This case has not been opened and encrypted on this device. Reconnect to load its authorized details.'); return; }
      select(cached); setFocus(id); change('queue'); return;
    }
    void run(async () => {
      await detail(id);
      change('queue');
    }, true);
  }
  function back() {
    select(null);
    change('queue');
    requestAnimationFrame(()=>{
      const origin=document.getElementById('open-'+focus);
      origin?.focus({preventScroll:true});
      origin?.scrollIntoView({block:'center'});
    });
  }
  async function act(path: string, body: object, method = 'POST', done = false) {
    if (!selected) return;
    if (!online) {
      await run(async () => {
        if (!offlineSession) throw new Error('Unlock the encrypted offline staff worklist before queuing actions.');
        let commandType: string;
        let payload: Record<string, unknown> = { ...(body as Record<string, unknown>) };
        if (method === 'POST' && path.endsWith('/assign-officer')) {
          commandType = 'DEPARTMENT_ASSIGN_OFFICER';
        } else if (method === 'POST' && path.endsWith('/work-orders')) {
          commandType = 'OFFICER_CREATE_WORK_ORDER';
        } else if (method === 'POST' && path.endsWith('/resolution/propose')) {
          commandType = 'OFFICER_PROPOSE_RESOLUTION';
        } else if (method === 'POST' && path.endsWith('/resolution/approve')) {
          commandType = 'OFFICER_APPROVE_RESOLUTION';
        } else if (method === 'PATCH' && /\/work-orders\/[0-9a-f-]{36}$/i.test(path)) {
          commandType = 'OFFICER_UPDATE_WORK_ORDER';
          const orderId = path.split('/').pop();
          payload = { ...payload, order_id: orderId };
        } else {
          throw new Error('This workflow action is not enabled for offline submission. Reconnect to perform it safely.');
        }
        const operationId = crypto.randomUUID();
        const encryptedPayload = await encryptOfflineValue(payload, offlineSession.passphrase);
        await enqueueOfflineOperation({
          operationId, accountBinding: offlineSession.accountBinding,
          actorRole: department ? 'department' : 'officer',
          entityType: 'grievance', entityId: selected.id, commandType,
          payloadVersion: 1, encryptedPayload, encryptionKeyId: 'pbkdf2-aes-gcm-v1',
          baseVersion: typeof payload.version === 'number' ? payload.version : null,
          dependsOn: [], createdAtClient: new Date().toISOString(), attemptCount: 0,
          nextAttemptAt: Date.now(), syncState: 'queued', lastErrorCode: null, serverReceipt: null,
        });
        controller.M('Action securely queued on this device. It is not yet an official workflow change. Reconnect and synchronize to submit it.');
      }, true);
      return;
    }
    await run(async () => {
      await api('/officer/grievances/' + selected.id + path, method, body);
      const id = selected.id;
      select(null);
      try {
        await load(filter);
        if (!done) await detail(id);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) throw error;
        controller.M('An action was saved, but a later request failed. Refresh before retrying.');
        return false;
      }
    });
  }
  const menus = !compatible
    ? ['queue', 'notifications', 'guide']
    : department
      ? [
          'queue',
          'team',
          'coordination',
          'jurisdiction',
          'communityActivities',
          'siteEvidence',
          'notifications',
          'guide',
        ]
      : ['queue', 'siteEvidence', 'notifications', 'guide'];
  return (
    <WorkspaceFrame
      controller={{
        ...controller,
        change: (m) => {
          select(null);
          change(m);
          if (m === 'queue') refresh();
        },
      }}
      props={props}
      route={department ? 2 : 1}
      menus={menus}
    >
      <OfflineStaffCache token={token} lang={lang} role={department ? 'department' : 'officer'} value={{ cases, details: cachedDetails }} restore={(snapshot) => { setCases(snapshot.cases); setCachedDetails(snapshot.details || {}); InitialLoaded(true); setCompatible(true); select(null); }} onUnlock={setOfflineSession} onSynced={refresh} />
      {!compatible && !controller.busy && (
        <button onClick={() => window.location.reload()}>{t('Refresh')}</button>
      )}
      {compatible &&
        show('queue') &&
        (!initialLoaded && !controller.busy ? (
          <button onClick={refresh}>{t('Refresh cases')}</button>
        ) : initialLoaded && (
          <div className="case-browser" data-reading={!!selected}>
            <div className="case-index" hidden={!!selected}>
              {!department&&<div className="m45-kpis"><article><small>{t('Completed work')}</small><strong>{completed??'—'}</strong></article></div>}
              {!online && <p role="status">{t('Offline snapshot: read-only. Reconnect to refresh authorization and submit workflow actions.')}</p>}
              <StaffQueue lang={lang} department={department} cases={cases} open={(id) => { if (!online) { setFocus(id); void run(async () => { const cached = cases.find(row => row.id === id); if (cached) { controller.M('Offline case details are not cached. Reconnect to open the full protected record.'); } }, true); return; } open(id); }}
                filter={filter} search={(f) => void run(() => load(f), true)} />
            </div>
            {selected && <div className="m45-case-detail case-reader" role="region" aria-label={selected.reference} tabIndex={-1} ref={detailPanel}><CaseActions
              key={selected.id + selected.version} {...props} item={selected} department={department}
              onCoordinationRecommendation={(draft)=>{setCoordinationDraft(draft);select(null);change('coordination');}}
              back={back} refresh={() => open(selected.id)} act={act}
              />{!department && <form className="policy-officer-note" onSubmit={async event => { event.preventDefault(); if (!selected || officerNoteBusy || officerNote.trim().length < 10) return; setOfficerNoteBusy(true); try { await api('/policy-releases/grievances/' + encodeURIComponent(selected.id) + '/officer-note', 'POST', { note: officerNote.trim(), expected_grievance_version: selected.version }); setOfficerNote(''); await detail(selected.id); controller.M('Officer note recorded as verified policy evidence.'); } catch (error) { controller.M(error instanceof Error ? error.message : 'Could not save officer note.'); } finally { setOfficerNoteBusy(false); } }}><h3>{t('Policy evidence officer note')}</h3><p>{t('Use this only when the active category policy requires an officer note. The note is stored as verified evidence and audit history.')}</p><label>{t('Officer note')}<textarea value={officerNote} onChange={event => setOfficerNote(event.target.value)} minLength={10} maxLength={4000} rows={4} required /></label><button type="submit" disabled={officerNoteBusy || officerNote.trim().length < 10 || !online}>{officerNoteBusy ? t('Saving') : t('Record officer note')}</button></form>}</div>
          </div>
        ))}
      {department && show('team') && <Team {...props} />}
      {department && show('coordination') && (
        <SupportRequests {...props} cases={cases} onChange={refresh} initialDraft={coordinationDraft} onDraftConsumed={()=>setCoordinationDraft(null)} />
      )}
      {department && show('communityActivities') && <><DepartmentCommunityActivities {...props} /><CommunityVerificationDesk {...props} /></>}
      {department && show('jurisdiction') && (
        <JurisdictionTransfers {...props} cases={cases} onRefresh={refresh} />
      )}
      {show('siteEvidence') && <SiteEvidence {...props} cases={cases} onRefresh={refresh} />}
    </WorkspaceFrame>
  );
}

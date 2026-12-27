'use client';
import { useState } from 'react';
import { tr } from '../lib/i18n';
import { request } from '../lib/api';
import VoiceInput from './voice-input';
import IncidentView from './incident-view';
import { PhotoPairInput, RecordedObservation, type PhotoInput } from './evidence-comparison';
import type { WorkspaceProps, Lifecycle } from './workspace-shared';
import { Deadline } from './staff-queue';
import type { Officer } from './team';

type Order = {
  id: string;
  title: string;
  department_id: string;
  current_cycle: boolean;
  status: string;
  version: number;
};
export type Detail = {
  id: string;
  reference: string;
  status: string;
  category: string;
  priority?: string;
  locality: string;
  description: string;
  due_at: string | null;
  version: number;
  primary_department_id: string;
  protected: boolean;
  assignee_email?: string;
  assignee_name?: string;
  support_blocked: boolean;
  order_summaries: Order[];
  people: Officer[];
  life?: Lifecycle;
  assignment?: { designated: boolean; acknowledged: boolean; assigned_to_me: boolean };
};
type Analysis = {coordination_needed:boolean;recommended_department_id:string|null;recommended_department:string|null;reason:string;required_action:string;primary_department:string;case_version:number};
type Props = WorkspaceProps & {
  onCoordinationRecommendation?: (value:{caseId:string;version:number;departmentId:string;justification:string;requiredAction:string})=>void;
  item: Detail;
  department: boolean;
  back: () => void;
  refresh: () => void;
  act: (path: string, body: object, method?: string, done?: boolean) => Promise<void>;
};
export default function CaseActions({
  item: g,
  lang,
  token,
  logout,
  act,
  department,
  back,
  refresh,
  onCoordinationRecommendation,
}: Props) {
  const t = (s: string) => tr(lang, s);
  const [officer, setOfficer] = useState(''),
    [reason, setReason] = useState(''),
    [question, setQuestion] = useState('');
  const [summary, setSummary] = useState(''),
    [observations, observe] = useState<Record<string, string>>({});
  const [before, setBefore] = useState(''),
    [after, setAfter] = useState('');
  const [photos, update] = useState<PhotoInput>({}),
    [photoBusy, setPhotoBusy] = useState(false);
  const [more, setMore] = useState(false);\n  const [analysis,setAnalysis] = useState<Analysis|null>(null);\n  const [analysisBusy,setAnalysisBusy] = useState(false);\n  const [analysisError,setAnalysisError] = useState('');
  const [officerQuery,setOfficerQuery]=useState('');
  const { version, status, assignment, life } = g;
  const active = ['assigned', 'in_progress'].includes(status);
  const orders = (g.order_summaries || []).filter((o) => o.current_cycle);
  const primary = orders.filter((o) => o.department_id === g.primary_department_id);
  const ready =
    primary.length > 0 &&
    orders.every(
      (o) =>
        o.status === 'completed' ||
        (o.department_id === g.primary_department_id && o.status === 'in_progress'),
    );
  const eligible = g.people.filter((p) => p.available && p.email !== g.assignee_email);
  const matchesOfficer = (p: Officer) => [p.name, p.email].some(v => (v || '').toLowerCase().includes(officerQuery.trim().toLowerCase()));
  const matchingEligible = eligible.filter(matchesOfficer);
  const validOfficer = eligible.some(p => p.id === officer);
  const reassign = !!assignment?.designated;
  const waiting = !!life?.dispute || status === 'disputed';
  return (
    <section className="desk">
      <div className="desk-title">
        <button className="secondary" type="button" onClick={back}>
          ← {t('Queue')}
        </button>
        <button className="secondary" type="button" onClick={refresh}>
          {t('Refresh')}
        </button>
      </div>
      <article className="desk-card case-brief">
        <div className="desk-title">
          <h3>{t(g.category)}</h3>
          <span className="desk-tag">{t(status.replaceAll('_', ' '))}</span>
        </div>
        <small className="case-reference">{g.reference}</small>
        <dl className="case-facts">
          {g.priority&&<div><dt>{t('Priority')}</dt><dd>{t(g.priority)}</dd></div>}
          <div><dt>{t('Locality')}</dt><dd>{g.locality || '—'}</dd></div>
          {g.due_at&&<div><dt>{t('Due date')}</dt><dd><Deadline date={g.due_at} lang={lang} showLabel={false}/></dd></div>}
        </dl>
        <p className="desk-report">{g.description}</p>
        {life?.clarifications?.map((row, i) => (
          <blockquote className="case-reply" key={i}><p>{row.question}</p><strong>{row.response}</strong></blockquote>
        ))}
        {reassign && department && (
          <p>
            {t('Assigned officer')} ·{' '}
            <strong>{g.assignee_name || g.assignee_email || t('Verification pending')}</strong> ·{' '}
            {t(assignment?.acknowledged ? 'Accepted' : 'Pending')}
          </p>
        )}
      </article>
      {department && <div className="desk-card">
        <h3>{t('Problem analysis')}</h3>
        <p>{t('Check whether another department needs to perform a separate task.')}</p>
        <button type="button" disabled={analysisBusy} onClick={async()=>{setAnalysisBusy(true);setAnalysisError('');setAnalysis(null);try{const result=await request<Analysis>(token,'/workspace/grievances/'+encodeURIComponent(g.id)+'/coordination-analysis','POST',{version:g.version});setAnalysis(result);}catch{setAnalysisError(t('Analysis is temporarily unavailable. Refresh the case and try again.'));}finally{setAnalysisBusy(false);}}}>{analysisBusy?t('Analyzing...'):t('Analyze Problem')}</button>
        {analysisError&&<p role="alert">{analysisError}</p>}
        {analysis&&<div className="case-reply" role="status">{analysis.coordination_needed?<><strong>{t('Additional department recommended')}: {t(analysis.recommended_department||'')}</strong><p>{analysis.reason}</p><p><b>{t('Suggested supporting task')}:</b> {analysis.required_action}</p><button type="button" disabled={!analysis.recommended_department_id||!onCoordinationRecommendation||!['assigned','in_progress'].includes(g.status)} onClick={()=>onCoordinationRecommendation?.({caseId:g.id,version:g.version,departmentId:analysis.recommended_department_id!,justification:analysis.reason,requiredAction:analysis.required_action})}>{t('Continue to Coordination')}</button>{!['assigned','in_progress'].includes(g.status)&&<small>{t('Assign the grievance first to continue with coordination.')}</small>}</>:<><strong>{t('No additional department required')}</strong><p>{analysis.reason}</p></>}</div>}
      </div>}
      {department ? (
        <div className="desk-card">
          {waiting && <p>{t('Independent dispute review required before new assignment')}</p>}
          {['submitted', 'enrichment_pending', 'enrichment_delayed'].includes(status) && (
            <>
              <p>{t('Review the complaint while analysis is pending.')}</p>
              <button onClick={() => act('/prepare-review', { expected_grievance_version: version })}>
                {t('Prepare for manual review')}
              </button>
            </>
          )}
          {!waiting &&
            (['triage', 'reopened', 'human_review', 'assignment_pending'].includes(status) ||
              active) && (
              <form
                className="department-assignment-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (validOfficer && reason.trim())
                    void act(
                      '/assign-officer',
                      { version, assignee_user_id: officer, reason: reason.trim() },
                      'POST',
                      true,
                    );
                }}
              >
                <h3>{t(reassign ? 'Reassign officer' : 'Assign complaint')}</h3>
                {!eligible.length && (
                  <p role="status">
                    {t('No eligible officer. Check availability and clearance in Officers.')}
                    {' '}{g.protected ? t('Restricted-case clearance is required.') : t('Check that officers have completed sign-in and are available.')}
                    {' '}<span>{g.people.length} {t('Officers')}</span>
                    {' '}{t('Contact the District Administrator to arrange an eligible officer.')}
                  </p>
                )}
                <div className="officer-picks">{matchingEligible.sort((a,b)=>a.active_workload/Math.max(1,a.capacity)-b.active_workload/Math.max(1,b.capacity)).slice(0,officerQuery.trim()?matchingEligible.length:3).map(p=><button type="button" className="secondary" key={p.id} aria-pressed={officer===p.id} onClick={()=>setOfficer(p.id)}><strong>{p.name||p.email}</strong><span>{t('Available')} · {p.active_workload}/{p.capacity}</span><meter aria-label={t('Active assignments')} min={0} max={Math.max(1,p.capacity)} value={p.active_workload}/></button>)}</div>
                {officerQuery.trim() && eligible.length > 0 && !matchingEligible.length && <p role="status">{t('No records.')}</p>}
                <div className="assignment-fields">
                  <label>{t('Search officers')}<input type="search" value={officerQuery} onChange={e=>setOfficerQuery(e.target.value)}/></label>
                  <label>
                    {t('Assigned officer')}
                    <select required value={officer} disabled={!g.people.length} onChange={(e) => setOfficer(e.target.value)}>
                      <option value="">{t('Choose officer')}</option>
                      {g.people.filter(p=>p.id===officer||[p.name,p.email].some(v=>(v||"").toLowerCase().includes(officerQuery.trim().toLowerCase()))).map((p) => (
                        <option
                          key={p.id}
                          disabled={!p.available || p.email === g.assignee_email}
                          value={p.id}
                        >
                          {p.name || p.email} {p.name&&p.email?' · '+p.email:''} ·{' '}
                          {t(!p.active ? 'Inactive' : !p.available ? 'Unavailable' : 'Active')} ·{' '}
                          {p.active_workload}/{p.capacity}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t('Assignment reason')}
                    <input
                      maxLength={1000}
                      required
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                    />
                  </label>
                </div>
                <button disabled={!validOfficer || !reason.trim()}>
                  {t(reassign ? 'Reassign officer' : 'Approve and assign')}
                </button>
              </form>
            )}
          {status === 'triage' && (
            <details>
              <summary>{t('Request clarification')}</summary>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void act('/clarification', { version, text: question }, 'POST', true);
                }}
              >
                <label>
                  {t('Question')}
                  <textarea
                    required
                    maxLength={4000}
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                  />
                </label>
                <button disabled={!question.trim()}>{t('Request clarification')}</button>
              </form>
            </details>
          )}
          {status === 'awaiting_clarification' && <p>{t('Awaiting clarification')}</p>}
          {status === 'resolution_proposed' && (
            <>
              <h3>{t('Resolution summary')}</h3>
              <p>{life?.resolution}</p>
              {life?.observations?.map((item, i) => (
                <RecordedObservation key={i} item={item} token={token} lang={lang} gid={g.id} />
              ))}
              <button
                disabled={!life?.resolution}
                onClick={() => act('/resolution/approve', { version }, 'POST', true)}
              >
                {t('Approve resolution')}
              </button>
            </>
          )}
        </div>
      ) : (
        <div className="desk-card">
          {active&&assignment?.assigned_to_me&&<ol className="field-flow">{['Accept complaint','Prepare work','Start work','Evidence','Submit resolution'].map((label,i)=>{
            const stage=!assignment.acknowledged?0:!primary.length?1:!ready?2:!orders.every(o=>observations[o.id]?.trim())?3:4;
            return <li key={label} aria-current={stage===i?'step':undefined} data-finished={i<stage}>{t(label)}</li>
          })}</ol>}
          {status === 'resolution_proposed' && <p>{t('Awaiting department verification')}</p>}
          {active && assignment?.assigned_to_me && !assignment.acknowledged && (
            <button onClick={() => act('/accept', { version })}>{t('Accept complaint')}</button>
          )}
          {active && assignment?.assigned_to_me && assignment.acknowledged && (
            <>
              {!primary.length && (
                <button onClick={() => act('/prepare-work', { version })}>{t('Prepare work')}</button>
              )}
              {primary
                .filter((o) => o.status === 'created')
                .map((o) => (
                  <div key={o.id}>
                    {primary.length > 1 && <p>{o.title}</p>}
                    <button
                      onClick={() =>
                        act(
                          '/work-orders/' + o.id,
                          { version: o.version, status: 'in_progress' },
                          'PATCH',
                        )
                      }
                    >
                      {t('Start work')}
                    </button>
                  </div>
                ))}
              {(orders.length > 1 || g.support_blocked) &&
                primary
                  .filter((o) => o.status === 'in_progress')
                  .map((o) => (
                    <div key={o.id}>
                      <p>{o.title}</p>
                      <button
                        onClick={() =>
                          act(
                            '/work-orders/' + o.id,
                            { version: o.version, status: 'completed' },
                            'PATCH',
                          )
                        }
                      >
                        {t('Mark completed')}
                      </button>
                    </div>
                  ))}
              {g.support_blocked && <p>{t('Pending or unfinished departmental support')}</p>}
              {ready && !g.support_blocked && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void act(
                      '/submit-resolution',
                      {
                        version,
                        text: summary.trim(),
                        evidence_items: orders.map((o) => ({
                          order_id: o.id,
                          observation: observations[o.id]?.trim(),
                          ...(o.id === primary[0]?.id
                            ? {
                                ...photos,
                                before_observation: before.trim(),
                                after_observation: after.trim(),
                              }
                            : {}),
                        })),
                      },
                      'POST',
                      true,
                    );
                  }}
                >
                  <label>
                    {t('Resolution summary')}
                    <textarea
                      required
                      value={summary}
                      maxLength={4000}
                      onChange={(e) => setSummary(e.target.value)}
                    />
                  </label>
                  <VoiceInput token={token} lang={lang} disabled={photoBusy} onTranscript={v=>setSummary(old=>(old+' '+v).trim().slice(0,4000))}/>
                  {orders.map((o) => (
                    <label key={o.id}>
                      {t('Evidence')} {orders.length > 1 && o.title}
                      <textarea
                        maxLength={1000}
                        required
                        value={observations[o.id] || ''}
                        onChange={(e) => observe({ ...observations, [o.id]: e.target.value })}
                      />
                    </label>
                  ))}
                  <details>
                    <summary>{t('Before and after')}</summary>
                    <label>
                      {t('Before')}
                      <textarea
                        maxLength={1000}
                        value={before}
                        onChange={(e) => setBefore(e.target.value)}
                      />
                    </label>
                    <label>
                      {t('After')}
                      <textarea
                        maxLength={1000}
                        value={after}
                        onChange={(e) => setAfter(e.target.value)}
                      />
                    </label>
                  </details>
                  {!g.protected && (
                    <details>
                      <summary>{t('Site evidence')}</summary>
                      <PhotoPairInput
                        lang={lang}
                        value={photos}
                        onChange={update}
                        onBusy={setPhotoBusy}
                      />
                    </details>
                  )}
                  <button
                    disabled={
                      photoBusy ||
                      Boolean(before.trim()) !== Boolean(after.trim()) ||
                      !summary.trim() ||
                      orders.some((o) => !observations[o.id]?.trim()) ||
                      Boolean(photos.before_photo) !== Boolean(photos.after_photo)
                    }
                  >
                    {t('Submit resolution')}
                  </button>
                </form>
              )}
            </>
          )}
        </div>
      )}
      <details onToggle={(e) => setMore(e.currentTarget.open)}>
        <summary>{t('Incident relationship map')}</summary>
        {more && (
          <IncidentView
            token={token}
            id={g.id}
            mode={department ? 'department' : 'officer'}
            lang={lang}
            logout={logout}
          />
        )}
      </details>
    </section>
  );
}

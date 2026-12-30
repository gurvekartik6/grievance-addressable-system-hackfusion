'use client';
import { useState, useEffect } from 'react';
import { tr } from '../lib/i18n';
import { Feedback } from './feedback';
import DepartmentPolicy from './department-policy';
import { useWorkspaceController, type WorkspaceProps } from './workspace-shared';

type Dept = { id: string; name: string; code: string };
type DepartmentContact = { department_id: string; email: string; operational: boolean };
type Person = {
  id: string;
  department_id: string | null;
  name: string;
  email: string | null;
  portal: string;
  active: boolean;
  legacy: boolean;
  protected: boolean;
  identities?: { provider: string; subject: string }[];
};
type Approval = {
  id: string;
  department_id: string | null;
  portal: string;
  name: string;
  email: string;
  status: string;
  model?: number;
};
type Slot = {
  id: string;
  portal: string;
  department_id: string | null;
  email?: string;
  status: string;
  model?: number;
  expires_at?: string;
  created_at?: string;
};
type GeneratedInvitation = { id: string; invitation: string; portal: string; expires_at: string };

export default function StaffEmail(props: WorkspaceProps) {
  const { token, lang } = props,
    t = (s: string) => tr(lang, s);
  const c = useWorkspaceController(props, 'invitations');
  const [people, setPeople] = useState<Person[]>([]),
    [departments, setDepartments] = useState<Dept[]>([]),
    [pending, setPending] = useState<Approval[]>([]),
    [invites, setInvites] = useState<Slot[]>([]),
    [contacts, setContacts] = useState<DepartmentContact[]>([]);
  const [edit, setEdit] = useState(''),
    [inviteRole, setInviteRole] = useState<'officer' | 'department'>('officer'),
    [contactEdit, setContactEdit] = useState(''),
    [query, search] = useState('');
  const [tab,setTab]=useState<'departments'|'staff'|'invitations'>('departments');
  const [page,setPage]=useState(0);
  useEffect(()=>setPage(0),[tab,query]);
  const [generated, setGenerated] = useState<{
    departmentId: string;
    recipient: string;
    invitation: GeneratedInvitation;
  } | null>(null);
  async function load() {
    const context = await c.api<{ workflow_version?: number }>('/workspace/role-context');
    if (context.workflow_version !== 43) {
      c.Failed(true);
      c.M('Staff setup requires the updated API.');
      return;
    }
    const [depts, accounts, approvals, codes, directory] = await Promise.all([
      c.api<Dept[]>('/admin/staff-departments'),
      c.api<Person[]>('/admin/staff-accounts'),
      c.api<Approval[]>('/admin/staff-email-approvals'),
      c.api<Slot[]>('/admin/staff-invitations'),
      c.api<DepartmentContact[]>('/admin/department-contact-directory'),
    ]);
    setDepartments(depts.sort((a, b) => a.code.localeCompare(b.code)));
    setPeople(accounts);
    setPending(approvals.filter((a) => a.status === 'pending'));
    setInvites(codes.filter((a) => a.model === 43 || a.status === 'pending'));
    setGenerated((current) =>
      current && codes.some((row) => row.id === current.invitation.id && row.status === 'pending')
        ? current
        : null,
    );
    setContacts(directory);
    c.InitialLoaded(true);
  }
  useEffect(() => {
    void c.run(load, true);
  }, [token]);
  useEffect(() => {
    const deadlines = invites
      .filter((i) => i.status === 'pending' && i.expires_at)
      .map((i) => Date.parse(i.expires_at!));
    if (generated) deadlines.push(Date.parse(generated.invitation.expires_at));
    const next = Math.min(...deadlines.filter(Number.isFinite));
    if (!Number.isFinite(next)) return;
    const timer = window.setTimeout(
      () => {
        const now = Date.now();
        setInvites((rows) =>
          rows.map((i) =>
            i.status === 'pending' && i.expires_at && Date.parse(i.expires_at) <= now
              ? { ...i, status: 'expired' }
              : i,
          ),
        );
        setGenerated((g) => (g && Date.parse(g.invitation.expires_at) <= now ? null : g));
      },
      Math.min(2147483647, Math.max(0, next - Date.now()) + 10),
    );
    return () => window.clearTimeout(timer);
  }, [generated, invites]);
  const admin = (id: string) =>
    people.find((p) => p.active && p.portal === 'department' && p.department_id === id);
  const match = (text: string) => text.toLowerCase().includes(query.toLowerCase().trim());
  const departmentRows=departments.filter(d=>generated?.departmentId===d.id||match([d.name,d.code,contacts.find(c=>c.department_id===d.id)?.email||'',...people.filter(p=>p.department_id===d.id).map(p=>p.email||''),...pending.filter(i=>i.department_id===d.id).map(i=>i.email||''),...invites.filter(i=>i.department_id===d.id).map(i=>i.email||'')].join(' ')));
  const staffRows=people.filter(p=>match(p.name+' '+(p.email||'')+' '+(departments.find(d=>d.id===p.department_id)?.name||''))).sort((a,b)=>Number(b.legacy)-Number(a.legacy));
  const inviteRows=invites.filter(i=>match([i.email||'',departments.find(d=>d.id===i.department_id)?.name||'',departments.find(d=>d.id===i.department_id)?.code||''].join(' ')));
  const count=tab==='departments'?departmentRows.length:tab==='staff'?staffRows.length:inviteRows.length;
  const pageSize=10;
  const currentPage=Math.min(page,Math.max(0,Math.ceil(count/pageSize)-1));
  async function copyInvitation(code: string) {
    c.Failed(false);
    try {
      await navigator.clipboard.writeText(code);
      c.M('Code copied. Share privately.');
    } catch {
      c.M('Copy the code from the field.');
    }
  }
  function revoke(path: string, confirmation: string, invitationId?: string) {
    if (!window.confirm(t(confirmation))) return;
    void c.run(async () => {
      await c.api(path, 'POST');
      if (invitationId) {
        setGenerated((current) => (current?.invitation.id === invitationId ? null : current));
      }
      await load();
    });
  }
  return (
    <section className="desk">
      <div className="desk-title">
        <h3>
          {t('Department administrators')} · {departments.filter((d) => admin(d.id)).length}/
          {departments.length}
        </h3>
        <button disabled={c.busy} onClick={() => c.run(load, true)}>
          {t('Refresh')}
        </button>
      </div>
      <Feedback lang={lang} busy={c.busy} message={c.message} error={c.failed} />
      {c.initialLoaded && (
        <fieldset disabled={c.busy}>
          <div className="m45-tabs">{(["departments","staff","invitations"] as const).map((key,i)=><button key={key} type="button" aria-pressed={key===tab} onClick={()=>{if(generated&&!window.confirm(t("Hide the previous invitation code?")))return;setGenerated(null);setTab(key);setPage(0)}}>{t(["Departments","Staff accounts","Invitations"][i])}</button>)}</div>
          <label>{t("Search")}<input type="search" value={query} onChange={e=>search(e.target.value)}/></label>
          {tab==="departments"&&<>
          <p>
            {t(
              'Set one contact email for each department, then add staff accounts separately. You can invite multiple officers; each invitation is bound to that staff member email and department.',
            )}
          </p>
          <details>
            <summary>{t('Add department')}</summary>
            <form
              className="desk-filter"
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget,
                  fields = new FormData(form);
                void c.run(async () => {
                  const created = await c.api<Dept>('/admin/staff-departments', 'POST', {
                    name: fields.get('name'),
                    code: fields.get('code'),
                  });
                  form.reset();
                  search(created.code);
                  await load();
                });
              }}
            >
              <label>
                {t('Department name')}
                <input required name="name" minLength={2} maxLength={180} />
              </label>
              <label>
                {t('Department code')}
                <input
                  name="code"
                  required
                  minLength={2}
                  maxLength={40}
                  pattern={'[A-Za-z0-9_\\-]+'}
                />
              </label>
              <button>{t('Add department')}</button>
            </form>
          </details>
          {departmentRows.slice(currentPage*pageSize,(currentPage+1)*pageSize).map((d) => {
            const assigned = admin(d.id);
            const legacyApproval = pending.find(
              (p) => p.model === 43 && p.department_id === d.id && p.portal === 'department',
            );
            const adminInvite = invites.find(
              (p) =>
                p.department_id === d.id && p.portal === 'department' && p.status === 'pending',
            );
            const departmentContact = contacts.find((contact) => contact.department_id === d.id);
            const staffInvites = invites.filter(
              (invite) => invite.department_id === d.id && invite.status === 'pending',
            );
            const departmentEmail = departmentContact?.operational ? departmentContact.email : '';
            return (
              <article className="desk-card" key={d.id}>
                <div className="desk-title">
                  <div>
                    <strong>
                      {d.code} · {t(d.name)}
                    </strong>
                    <p>
                      {t('Department email')}: {departmentEmail || t('Not set')}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setContactEdit(contactEdit === d.id ? '' : d.id)}
                  >
                    {t(
                      contactEdit === d.id
                        ? 'Cancel'
                        : departmentEmail
                          ? 'Update department email'
                          : 'Add department email',
                    )}
                  </button>
                </div>
                {contactEdit === d.id && (
                  <form
                    className="desk-filter"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const data = new FormData(e.currentTarget);
                      void c.run(async () => {
                        await c.api('/admin/staff-departments/' + d.id + '/contact-email', 'PUT', {
                          email: data.get('email'),
                        });
                        setContactEdit('');
                        await load();
                      });
                    }}
                  >
                    <label>
                      {t('Department contact email')}
                      <input
                        type="email"
                        name="email"
                        required
                        maxLength={254}
                        defaultValue={departmentEmail}
                      />
                    </label>
                    <button>{t('Save department email')}</button>
                  </form>
                )}
                <DepartmentPolicy token={token} lang={lang} department={d} />
                <div className="desk-title">
                  <div>
                    <strong>{t('Staff access')}</strong>
                    <p>
                      {t('Pending staff invitations')}: {staffInvites.length}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      if (generated && !window.confirm(t('Hide the previous invitation code?')))
                        return;
                      setGenerated(null);
                      setInviteRole('officer');
                      setEdit(edit === d.id && inviteRole === 'officer' ? '' : d.id);
                    }}
                  >
                    {t(edit === d.id && inviteRole === 'officer' ? 'Cancel' : 'Invite officer')}
                  </button>
                  <button
                    type="button"
                    disabled={Boolean(assigned || adminInvite || legacyApproval)}
                    onClick={() => {
                      if (generated && !window.confirm(t('Hide the previous invitation code?'))) return;
                      setGenerated(null);
                      setInviteRole('department');
                      setEdit(edit === d.id && inviteRole === 'department' ? '' : d.id);
                    }}
                  >
                    {t(edit === d.id && inviteRole === 'department' ? 'Cancel' : 'Invite department administrator')}
                  </button>
                </div>
                {assigned && (
                  <p>
                    {t('Department administrator')}: {assigned.email}
                  </p>
                )}
                {adminInvite && !assigned && (
                  <p>
                    {t('Department administrator invitation pending')}: {adminInvite.email}
                  </p>
                )}
                {legacyApproval && !assigned && !adminInvite && (
                  <p>
                    {t('Reissue the invitation for the new staff role')}: {legacyApproval.email}
                  </p>
                )}
                {adminInvite && (
                  <button
                    className="secondary"
                    type="button"
                    onClick={() =>
                      revoke(
                        '/admin/staff-invitations/' + adminInvite.id + '/revoke',
                        'Revoke invitation?',
                        adminInvite.id,
                      )
                    }
                  >
                    {t('Revoke')}
                  </button>
                )}
                {legacyApproval && !assigned && !adminInvite && (
                  <button
                    className="secondary"
                    type="button"
                    onClick={() =>
                      revoke(
                        '/admin/staff-email-approvals/' + legacyApproval.id + '/revoke',
                        'Revoke staff email approval?',
                      )
                    }
                  >
                    {t('Revoke')}
                  </button>
                )}
                {edit === d.id && (
                  <form
                    className="desk-filter"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const data = new FormData(e.currentTarget);
                      void c.run(async () => {
                        const invitation = await c.api<GeneratedInvitation>(
                          '/admin/staff-invitations',
                          'POST',
                          {
                            portal: inviteRole,
                            department_id: d.id,
                            email: data.get('email'),
                            expires_hours: Number(data.get('expires_hours')),
                          },
                        );
                        setGenerated({
                          departmentId: d.id,
                          recipient: String(data.get('email')).trim(),
                          invitation,
                        });
                        setEdit('');
                        await load();
                      });
                    }}
                  >
                    <label>
                      {t('Staff email')}
                      <input type="email" name="email" required maxLength={254} />
                    </label>
                    <label>
                      {t('Staff role')}
                      <input readOnly value={t(inviteRole === 'department' ? 'Department administrator' : 'Officer')} />
                    </label>
                    <label>
                      {t('Expires in hours')}
                      <input
                        type="number"
                        name="expires_hours"
                        min={1}
                        max={72}
                        defaultValue={24}
                        required
                      />
                    </label>
                    <button disabled={inviteRole === 'department' && Boolean(assigned || adminInvite || legacyApproval)}>{t('Generate invitation')}</button>
                  </form>
                )}
                {generated?.departmentId === d.id && (
                  <div className="desk-filter">
                    <p role="status">{t('Invitation code issued; it is shown only once.')}</p>
                    <strong>
                      {generated.recipient} ·{' '}
                      {t(
                        generated.invitation.portal === 'department'
                          ? 'Department administrator'
                          : 'Officer',
                      )}
                    </strong>
                    <label>
                      {t('Generated invitation code')}
                      <input readOnly autoComplete="off" value={generated.invitation.invitation} />
                    </label>
                    <p>
                      {t('Expires')}:{' '}
                      {new Date(generated.invitation.expires_at).toLocaleString(lang)}
                    </p>
                    <button
                      type="button"
                      onClick={() => void copyInvitation(generated.invitation.invitation)}
                    >
                      {t('Copy invitation')}
                    </button>
                    <button type="button" onClick={() => setGenerated(null)}>
                      {t('Hide code')}
                    </button>
                  </div>
                )}
              </article>
            );
          })}
          </>}
          {tab==='staff'&&<>
          <h3>{t('Staff accounts')}</h3>
          {staffRows.slice(currentPage*pageSize,(currentPage+1)*pageSize)
            .map((p) => (
              <details
                key={[p.id, p.portal, p.active, p.department_id, p.protected].join('-')}
                className="desk-card"
              >
                <summary>
                  {p.name} · {p.email || t('Verification pending')} ·{' '}
                  {t(!p.active ? 'Inactive' : p.legacy ? 'Review required' : 'Active')}
                </summary>
                {p.portal === 'admin' ? (
                  <p>{t('Administrator')}</p>
                ) : p.legacy ? (
                  <div>
                    {(p.identities || []).map((identity) => (
                      <p key={identity.provider + identity.subject}>
                        {t('Identity provider')} · {identity.provider} · {identity.subject}
                      </p>
                    ))}
                    {p.active && <button type="button" onClick={() => {
                      if (!window.confirm(t('Deactivate this legacy account and return unfinished assignments?'))) return;
                      void c.run(async () => {
                        await c.api('/admin/staff-accounts/' + p.id + '/retire-legacy', 'POST');
                        await load();
                      });
                    }}>{t('Deactivate legacy account')}</button>}
                  </div>
                ) : !p.email ? (
                  <p>{t('Verified sign-in email required')}</p>
                ) : (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const f = new FormData(e.currentTarget),
                        portal = f.get('portal');
                      if (!window.confirm(t('Update staff permissions?'))) return;
                      void c.run(async () => {
                        await c.api('/admin/staff-accounts/' + p.id + '/update', 'POST', {
                          department_id: f.get('dept'),
                          portal,
                          protected: portal === 'officer' && f.has('protected'),
                          active: f.has('active'),
                        });
                        await load();
                      });
                    }}
                  >
                    <label>
                      {t('Role')}
                      <select required name="portal" defaultValue={p.legacy ? '' : p.portal}>
                        <option value="">—</option>
                        <option value="department">{t('Department administrator')}</option>
                        <option value="officer">{t('Officer')}</option>
                      </select>
                    </label>
                    <label>
                      {t('Department')}
                      <select required name="dept" defaultValue={p.department_id || ''}>
                        <option value="">{t('Choose department')}</option>
                        {departments.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.code} · {t(d.name)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <input type="checkbox" name="protected" defaultChecked={p.protected} />
                      {t('Allow protected assignments')}
                    </label>
                    <label>
                      <input type="checkbox" name="active" defaultChecked={p.active} />
                      {t('Active')}
                    </label>
                    <button>{t('Save scope')}</button>
                  </form>
                )}
                {!p.active && p.portal !== 'admin' && (
                  <button type="button" className="secondary" onClick={() => {
                    if (!window.confirm(t('Remove this inactive account from the list? Its records and Auth0 identity will be kept.'))) return;
                    void c.run(async () => {
                      await c.api('/admin/staff-accounts/' + p.id + '/remove-from-list', 'POST');
                      await load();
                    });
                  }}>{t('Remove from list')}</button>
                )}
              </details>
            ))}
          </>}
          {tab==='invitations'&&<>
          <h3>{t('Approved staff emails')}</h3>
          {pending
            .filter(
              (p) =>
                (p.portal !== 'department' ||
                  p.model !== 43 ||
                  !departments.some((d) => d.id === p.department_id)) &&
                match(p.email || ''),
            )
            .map((p) => (
              <article key={p.id} className="desk-row">
                <div>
                  <strong>{p.email}</strong>
                  <p>
                    {p.model === 43
                      ? t(p.portal === 'officer' ? 'Officer' : 'Department administrator')
                      : t('Reissue the invitation for the new staff role')}
                  </p>
                </div>
                <span>{departments.find((d) => d.id === p.department_id)?.code}</span>
                <button
                  className="secondary"
                  onClick={() => {
                    if (window.confirm(t('Revoke staff email approval?')))
                      void c.run(async () => {
                        await c.api('/admin/staff-email-approvals/' + p.id + '/revoke', 'POST');
                        await load();
                      });
                  }}
                >
                  {t('Revoke')}
                </button>
              </article>
            ))}
          <h3>{t('Invitation history')}</h3>
          {inviteRows.slice(currentPage*pageSize,(currentPage+1)*pageSize)
            .map((invite) => (
              <article key={invite.id} className="desk-row">
                <div>
                  <strong>{invite.email || t('Staff email not recorded')}</strong>
                  {invite.status === 'pending' && (!invite.email || invite.model !== 43) && (
                    <p>{t('Reissue the invitation for the new staff role')}</p>
                  )}
                  <p>
                    {departments.find((d) => d.id === invite.department_id)?.code ||
                      t('Department scope')}{' '}
                    · {t(invite.portal === 'department' ? 'Department administrator' : 'Officer')} ·{' '}
                    {t(invite.status)}
                    {invite.expires_at &&
                      ' · ' +
                        t('Expires') +
                        ': ' +
                        new Date(invite.expires_at).toLocaleString(lang)}
                  </p>
                </div>
                {invite.status === 'pending' && (
                  <button
                    className="secondary"
                    type="button"
                    onClick={() =>
                      revoke(
                        '/admin/staff-invitations/' + invite.id + '/revoke',
                        'Revoke invitation?',
                        invite.id,
                      )
                    }
                  >
                    {t('Revoke')}
                  </button>
                )}
                {(invite.status === 'revoked' || invite.status === 'expired') && (
                  <button type="button" className="secondary" onClick={() => {
                    if (!window.confirm(t('Remove this invitation from history? The audit record will be kept.'))) return;
                    void c.run(async () => {
                      await c.api('/admin/staff-invitations/' + invite.id + '/remove-from-history', 'POST');
                      await load();
                    });
                  }}>{t('Remove from history')}</button>
                )}
              </article>
            ))}
          </>}
          <div className="m45-pagination"><button type="button" disabled={currentPage===0} onClick={()=>setPage(currentPage-1)}>{t("Previous page")}</button><span>{t("Page")} {currentPage+1} / {Math.max(1,Math.ceil(count/pageSize))}</span><button type="button" disabled={(currentPage+1)*pageSize>=count} onClick={()=>setPage(currentPage+1)}>{t("Next page")}</button></div>
        </fieldset>
      )}
    </section>
  );
}


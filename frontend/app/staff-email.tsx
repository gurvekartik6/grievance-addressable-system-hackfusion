'use client';
import { useState, useEffect } from 'react';
import { tr } from '../lib/i18n';
import { Feedback } from './feedback';
import { useWorkspaceController, type WorkspaceProps } from './workspace-shared';

type Dept = { id: string; name: string; code: string };
type Person = {
  id: string;
  department_id: string | null;
  name: string;
  email: string | null;
  portal: string;
  active: boolean;
  legacy: boolean;
  protected: boolean;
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
    [invites, setInvites] = useState<Slot[]>([]);
  const [edit, setEdit] = useState(''),
    [query, search] = useState('');
  const [generated, setGenerated] = useState<{ departmentId: string; invitation: GeneratedInvitation } | null>(null);
  async function load() {
    const context = await c.api<{ workflow_version?: number }>('/workspace/role-context');
    if (context.workflow_version !== 43) {
      c.Failed(true);
      c.M('Staff setup requires the updated API.');
      return;
    }
    const [depts, accounts, approvals, codes] = await Promise.all([
      c.api<Dept[]>('/admin/staff-departments'),
      c.api<Person[]>('/admin/staff-accounts'),
      c.api<Approval[]>('/admin/staff-email-approvals'),
      c.api<Slot[]>('/admin/staff-invitations'),
    ]);
    setDepartments(depts.sort((a, b) => a.code.localeCompare(b.code)));
    setPeople(accounts);
    setPending(approvals.filter((a) => a.status === 'pending'));
    setInvites(codes.filter((a) => a.model === 43));
    c.InitialLoaded(true);
  }
  useEffect(() => {
    void c.run(load, true);
  }, [token]);
  const admin = (id: string) =>
    people.find((p) => p.active && p.portal === 'department' && p.department_id === id);
  const match = (text: string) => text.toLowerCase().includes(query.toLowerCase().trim());
  async function copyInvitation(code: string) {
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
        setGenerated((current) =>
          current?.invitation.id === invitationId ? null : current,
        );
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
          <p>
            {t(
              'Each department invitation is bound to its verified email and department. Staff sign in first, then redeem the single-use code once.',
            )}
          </p>
          <label>
            {t('Search')}
            <input type="search" value={query} onChange={(e) => search(e.target.value)} />
          </label>
          {departments.map((d) => {
            const assigned = admin(d.id),
              legacyApproval = pending.find(
                (p) => p.model === 43 && p.department_id === d.id && p.portal === 'department',
              );
            const code = invites.find(
              (p) => p.department_id === d.id && p.portal === 'department' && p.status === 'pending',
            );
            const addr = assigned?.email || code?.email || legacyApproval?.email;
            if (!match([d.name, d.code, addr].join(' '))) return null;
            return (
              <article className="desk-card" key={d.id}>
                <div className="desk-title">
                  <div>
                    <strong>
                      {d.code} · {t(d.name)}
                    </strong>
                    <p>{addr || t(code ? 'Staff invitation code' : 'Unassigned')}</p>
                  </div>
                  {assigned ? (
                    <span className="desk-tag">{t('Active')}</span>
                  ) : code ? (
                    <span className="desk-tag">{t('Verification pending')}</span>
                  ) : legacyApproval ? (
                    <span className="desk-tag">{t('Reissue the invitation for the new staff role')}</span>
                  ) : (
                    <button type="button" onClick={() => setEdit(edit === d.id ? '' : d.id)}>
                      {t(edit === d.id ? 'Cancel' : 'Add staff email')}
                    </button>
                  )}
                  {code && !assigned && (
                    <button
                      className="secondary"
                      type="button"
                      onClick={() =>
                        revoke(
                          '/admin/staff-invitations/' + code.id + '/revoke',
                          'Revoke invitation?',
                          code.id,
                        )
                      }
                    >
                      {t('Revoke')}
                    </button>
                  )}
                  {legacyApproval && !assigned && !code && (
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
                </div>
                {edit === d.id && !assigned && !legacyApproval && !code && (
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
                            portal: 'department',
                            department_id: d.id,
                            email: data.get('email'),
                            expires_hours: Number(data.get('expires_hours')),
                          },
                        );
                        setGenerated({ departmentId: d.id, invitation });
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
                    <button>{t('Generate invitation')}</button>
                  </form>
                )}
                {code && <p>{t('Invitation code issued; it is shown only once.')}</p>}
                {generated?.departmentId === d.id && (
                  <div className="desk-filter">
                    <label>
                      {t('Generated invitation code')}
                      <input readOnly autoComplete="off" value={generated.invitation.invitation} />
                    </label>
                    <p>
                      {t('Expires')}: {new Date(generated.invitation.expires_at).toLocaleString(lang)}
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
          <h3>{t('Staff accounts')}</h3>
          {people
            .filter((p) => match(p.name + ' ' + (p.email || '')))
            .sort((a, b) => Number(b.legacy) - Number(a.legacy))
            .map((p) => (
              <details
                key={[p.id, p.portal, p.active, p.department_id, p.protected].join('-')}
                className="desk-card"
              >
                <summary>
                  {p.name} · {p.email || t('Verification pending')} ·{' '}
                  {t(p.legacy ? 'Review required' : p.active ? 'Active' : 'Inactive')}
                </summary>
                {p.portal === 'admin' ? (
                  <p>{t('Administrator')}</p>
                ) : !p.email ? (
                  <p>
                    {t(
                      'Sign in with your administrator-approved verified email. Contact your administrator if access is missing.',
                    )}
                  </p>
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
              </details>
            ))}
          <h3>{t('Approved staff emails')}</h3>
          {pending
            .filter((p) => p.portal !== 'department' && match(p.email))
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
          {invites
            .filter((invite) => match([
              invite.email || '',
              departments.find((d) => d.id === invite.department_id)?.name || '',
              departments.find((d) => d.id === invite.department_id)?.code || '',
            ].join(' ')))
            .map((invite) => (
              <article key={invite.id} className="desk-row">
                <div>
                  <strong>{invite.email || t('Staff email not recorded')}</strong>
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
              </article>
            ))}
          <details>
            <summary>{t('Add department')}</summary>
            <form
              className="desk-filter"
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget,
                  fields = new FormData(form);
                void c.run(async () => {
                  await c.api('/admin/staff-departments', 'POST', {
                    name: fields.get('name'),
                    code: fields.get('code'),
                  });
                  form.reset();
                  await load();
                });
              }}
            >
              <label>
                {t('Department name')}
                <input required name="name" maxLength={180} />
              </label>
              <label>
                {t('Department code')}
                <input name="code" required maxLength={40} pattern="[A-Za-z0-9_-]+" />
              </label>
              <button>{t('Add department')}</button>
            </form>
          </details>
        </fieldset>
      )}
    </section>
  );
}

'use client';
import { useState, useEffect } from 'react';
import { tr } from '../lib/i18n';
import { useWorkspaceController, type WorkspaceProps } from './workspace-shared';
import { Feedback } from './feedback';
export type Officer = {
  id: string;
  email: string;
  name: string;
  active: boolean;
  available: boolean;
  active_workload: number;
  capacity: number;
};
type TeamData = {
  department_name: string;
  department_id: string;
  officers: Officer[];
  pending: { id: string; email: string; name: string; protected: boolean }[];
};
export default function Team(props: WorkspaceProps) {
  const [team, setTeam] = useState<TeamData>(),
    [query, search] = useState(''),
    [email, setEmail] = useState(''),
    [name, setName] = useState('');
  const { lang } = props,
    t = (s: string) => tr(lang, s);
  const c = useWorkspaceController(props, 'team');
  async function load() {
    setTeam(await c.api<TeamData>('/department/officers'));
  }
  useEffect(() => {
    void c.run(load, true);
  }, [props.token]);
  const match = (p: { name: string; email: string }) =>
    (p.name + ' ' + p.email).toLowerCase().includes(query.trim().toLowerCase());
  const officers = team?.officers.filter(match) ?? [];
  const pending = team?.pending.filter(match) ?? [];
  return (
    <section className="desk">
      <div className="desk-title">
        <h3>{team?.department_name}</h3>
        <button disabled={c.busy} onClick={() => c.run(load, true)}>
          {t('Refresh')}
        </button>
      </div>
      <Feedback lang={lang} busy={c.busy} message={c.message} error={c.failed} />
      {team && (
        <fieldset disabled={c.busy}>
          <form
            className="desk-filter"
            onSubmit={c.submit(async () => {
              await c.api('/admin/staff-email-approvals', 'POST', {
                email,
                name,
                portal: 'officer',
                department_id: team.department_id,
              });
              setName('');
              setEmail('');
              await load();
            })}
          >
            <label>
              {t('Display name')}
              <input required value={name} maxLength={160} onChange={(e) => setName(e.target.value)} />
            </label>
            <label>
              {t('Email')}
              <input
                type="email"
                required
                maxLength={254}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>
            <button>{t('Add officer')}</button>
          </form>
          <p>
            {t(
              'Approve a verified email once. Staff then sign in with that email; no invitation code is needed.',
            )}
          </p>
          <label>
            {t('Search')}
            <input type="search" value={query} onChange={(e) => search(e.target.value)} />
          </label>
          {officers.map((p) => (
            <article key={p.id} className="desk-row">
              <div>
                <strong>{p.name}</strong>
                <p>{p.email}</p>
              </div>
              <div>
                <span className="desk-tag">{t(p.active ? 'Active' : 'Inactive')}</span>
                <small>
                  {t('Active assignments')} · {p.active_workload}/{p.capacity}
                  <meter aria-label={t('Active assignments')} min={0} max={Math.max(p.capacity,1)} value={p.active_workload}/>
                </small>
              </div>
              <button
                className="secondary"
                onClick={() => {
                  if (
                    p.active &&
                    p.active_workload &&
                    !window.confirm(t('Return unfinished assignments to the department inbox?'))
                  )
                    return;
                  void c.run(async () => {
                    await c.api('/department/officers/' + p.id + '/status', 'POST', {
                      active: !p.active,
                    });
                    await load();
                  });
                }}
              >
                {t(p.active ? 'Deactivate' : 'Activate')}
              </button>
            </article>
          ))}
          {pending.map((p) => (
            <article key={p.id} className="desk-row">
              <div>
                <strong>{p.name}</strong>
                <p>{p.email}</p>
              </div>
              <span>{t('Verification pending')}</span>
              {!p.protected && (
                <button
                  className="secondary"
                  onClick={() =>
                    c.run(async () => {
                      await c.api('/admin/staff-email-approvals/' + p.id + '/revoke', 'POST');
                      await load();
                    })
                  }
                >
                  {t('Revoke')}
                </button>
              )}
            </article>
          ))}
          {!pending.length && !officers.length && <p>{t('No records.')}</p>}
        </fieldset>
      )}
    </section>
  );
}

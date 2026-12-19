'use client';
import { Feedback } from './feedback';
import { useState, useRef } from 'react';
import { request, ApiError, errorMessage } from '../lib/api';
import { tr } from '../lib/i18n';
type Invitation = {
  id: string;
  portal: string;
  department_id: string | null;
  status: string;
  expires_at: string;
};
type Department = { id: string; name: string; code?: string };
export default function StaffManagement({
  token,
  lang,
  logout,
}: {
  token: string;
  lang: string;
  logout: () => void;
}) {
  const [invites, I] = useState<Invitation[] | null>(null),
    [departments, D] = useState<Department[]>([]),
    [busy, B] = useState(false),
    [message, M] = useState('');
  const t = (k: string) => tr(lang, k);
  const roleLabel = (portal: string) =>
    t(
      (
        {
          officer: 'Officer',
          department: 'Department administrator',
          field: 'Officer',
          supervisor: 'Department administrator',
          admin: 'Administrator',
        } as Record<string, string>
      )[portal] || portal,
    );
  const pending = useRef(false);
  async function run(fn: () => Promise<void>) {
    if (pending.current) return;
    pending.current = true;
    B(true);
    M('');
    try {
      await fn();
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) logout();
      M(errorMessage(e));
    } finally {
      pending.current = false;
      B(false);
    }
  }
  async function load() {
    const [a, c] = await Promise.all([
      request<Invitation[]>(token, '/admin/staff-invitations'),
      request<Department[]>(token, '/admin/staff-departments'),
    ]);
    I(a);
    D(c);
  }
  const departmentLabel = (d: Department) => t(d.name) + (d.code ? ' — ' + d.code : '');
  const name = (id: string | null) => {
    const d = departments.find((d) => d.id === id);
    return d ? departmentLabel(d) : t('Department scope');
  };
  return (
    <section>
      <h3>{t('Staff administration')}</h3>
      <button disabled={busy} onClick={() => void run(load)}>
        {t('Load staff and invitation history')}
      </button>
      <Feedback busy={busy} message={message} lang={lang} error />
      {invites && (
        <>
          <h4>{t('Invitation history')}</h4>
          {invites.length === 0 && <p>{t('No records.')}</p>}
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>{t('Role')}</th>
                  <th>{t('Department scope')}</th>
                  <th>{t('Status')}</th>
                  <th>{t('Expires')}</th>
                  <th>{t('Action')}</th>
                </tr>
              </thead>
              <tbody>
                {invites.map((i) => (
                  <tr key={i.id}>
                    <td>{roleLabel(i.portal)}</td>
                    <td>{name(i.department_id)}</td>
                    <td>{t(i.status)}</td>
                    <td>{new Date(i.expires_at).toLocaleString(lang)}</td>
                    <td>
                      <button
                        disabled={busy || i.status !== 'pending'}
                        onClick={() => {
                          if (window.confirm(t('Revoke invitation?')))
                            void run(async () => {
                              await request(
                                token,
                                '/admin/staff-invitations/' + i.id + '/revoke',
                                'POST',
                              );
                              await load();
                            });
                        }}
                      >
                        {t('Revoke')}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

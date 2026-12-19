'use client';
import { useState, useEffect } from 'react';
import { tr } from '../lib/i18n';
import {
  useWorkspaceController,
  type WorkspaceProps,
  type Lifecycle,
  type StaffCase,
} from './workspace-shared';
import { Feedback } from './feedback';

export default function Disputes(props: WorkspaceProps) {
  const c = useWorkspaceController(props, 'disputes');
  const [rows, setRows] = useState<StaffCase[]>([]),
    [item, setItem] = useState<Lifecycle & { id: string }>(),
    [reason, setReason] = useState('');
  const t = (s: string) => tr(props.lang, s);
  async function load() {
    setItem(undefined);
    setReason('');
    setRows(await c.api<StaffCase[]>('/workspace/grievances?mode=disputes'));
  }
  useEffect(() => {
    void c.run(load, true);
  }, [props.token]);
  return (
    <section className="desk">
      <Feedback busy={c.busy} message={c.message} error={c.failed} lang={props.lang} />
      <fieldset disabled={c.busy}>
        <button onClick={() => c.run(load, true)}>{t('Refresh cases')}</button>
        {!rows.length && !c.busy && <p>{t('No records.')}</p>}
        {rows.map((row) => (
          <article key={row.id} className="desk-card">
            <div className="desk-title">
              <strong>
                {row.department_name} · {row.reference}
              </strong>
              <button
                onClick={() =>
                  c.run(async () => {
                    setReason('');
                    setItem({
                      ...(await c.api<Lifecycle>('/officer/grievances/' + row.id + '/lifecycle')),
                      id: row.id,
                    });
                  }, true)
                }
              >
                {t('Open case')}
              </button>
            </div>
            {item?.id === row.id && (
              <form
                onSubmit={c.submit(async () => {
                  await c.api('/officer/grievances/' + row.id + '/resolution/dispute-review', 'POST', {
                    version: item.version,
                    text: reason,
                    outcome: 'reopen',
                  });
                  await load();
                })}
              >
                <p>{item.resolution}</p>
                <p>{item.dispute}</p>
                <label>
                  {t('Response or decision reason')}
                  <textarea
                    required
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    maxLength={4000}
                  />
                </label>
                <button disabled={!reason.trim()}>{t('Return for fresh work')}</button>
              </form>
            )}
          </article>
        ))}
      </fieldset>
    </section>
  );
}

'use client';
import { useState } from 'react';
import { tr } from '../lib/i18n';
import type { StaffCase, Lang } from './workspace-shared';
export type CaseRow = StaffCase & {
  category: string;
  locality: string;
  due_at: string | null;
  dispute: boolean;
  designated: boolean;
};
export type Filter = { query: string; state: string; offset: number };
export const emptyFilter: Filter = { query: '', state: '', offset: 0 };
export function Deadline({ date, lang }: { date: string | null; lang: Lang }) {
  if (!date) return null;
  const due = new Date(date);
  return (
    <time className={due.getTime() < Date.now() ? 'late' : ''} dateTime={date}>
      {tr(lang, 'Due date')} ·{' '}
      {due.toLocaleDateString(lang + '-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
    </time>
  );
}
export default function StaffQueue({
  cases,
  lang,
  department,
  filter,
  search,
  open,
}: {
  cases: CaseRow[];
  lang: Lang;
  department: boolean;
  filter: Filter;
  search: (f: Filter) => void;
  open: (id: string) => void;
}) {
  const t = (k: string) => tr(lang, k);
  const [input, setInput] = useState(filter.query);
  const states = [
    ...(department
      ? [
          'unassigned',
          'triage',
          'assignment_pending',
          'human_review',
          'submitted',
          'enrichment_pending',
          'enrichment_delayed',
          'awaiting_clarification',
          'reopened',
          'disputed',
        ]
      : []),
    'assigned',
    'in_progress',
    'awaiting_dependency',
    'resolution_proposed',
  ];
  const term = input.trim().toLowerCase();
  const visible =
    term && input !== filter.query
      ? cases.filter((row) =>
          [row.reference, row.department_name, row.locality, row.category].some((v) =>
            v?.toLowerCase().includes(term),
          ),
        )
      : cases;
  return (
    <section className="desk">
      <div className="desk-title">
        <h3>{t(department ? 'Department inbox' : 'My assigned work')}</h3>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            setInput('');
            search(emptyFilter);
          }}
        >
          {t('Refresh cases')}
        </button>
      </div>
      <form
        className="desk-filter"
        onSubmit={(e) => {
          e.preventDefault();
          search({ ...filter, query: input.trim(), offset: 0 });
        }}
      >
        <label>
          {t('Search cases')}
          <input
            type="search"
            maxLength={100}
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
        </label>
        <label>
          {t('Filter status')}
          <select
            value={filter.state}
            onChange={(e) => search({ query: input, state: e.target.value, offset: 0 })}
          >
            <option value="">{t('All statuses')}</option>
            {states.map((s) => (
              <option value={s} key={s}>
                {t(s.replaceAll('_', ' '))}
              </option>
            ))}
          </select>
        </label>
        <button>{t('Search')}</button>
      </form>
      {!visible.length && (
        <p role="status">
          {t(
            term || filter.state
              ? 'No matching cases.'
              : 'No cases available. Refresh when a grievance reaches your queue.',
          )}
        </p>
      )}
      {visible.map((row) => (
        <article className="desk-row" key={row.id}>
          <div>
            <strong>{t(row.category || row.department_name)}</strong>
            <p>
              {row.locality} · {t(row.department_name)}
            </p>
            <small>{row.reference}</small>
          </div>
          <div>
            <span className="desk-tag">
              {t(
                row.dispute
                  ? 'Dispute'
                  : !row.designated && ['assigned', 'in_progress'].includes(row.status)
                    ? 'Unassigned'
                    : row.status.replaceAll('_', ' '),
              )}
            </span>
            <Deadline lang={lang} date={row.due_at} />
          </div>
          <button type="button" onClick={() => open(row.id)}>
            {t('Open case')}
          </button>
        </article>
      ))}
      {(filter.offset > 0 || cases.length === 50) && (
        <div className="actions">
          <button
            type="button"
            disabled={!filter.offset}
            onClick={() => search({ ...filter, offset: filter.offset - 50 })}
          >
            {t('Previous page')}
          </button>
          <span>
            {t('Page')} {1 + filter.offset / 50}
          </span>
          <button
            type="button"
            disabled={cases.length < 50}
            onClick={() => search({ ...filter, offset: filter.offset + 50 })}
          >
            {t('Next page')}
          </button>
        </div>
      )}
    </section>
  );
}

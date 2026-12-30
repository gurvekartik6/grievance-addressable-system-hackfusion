'use client';
import { useState } from 'react';
import { tr } from '../lib/i18n';
import type { StaffCase, Lang } from './workspace-shared';
export type CaseRow = StaffCase & {
  category: string;
  priority?: string;
  locality: string;
  due_at: string | null;
  dispute: boolean;
  designated: boolean;
};
export type Filter = { query: string; state: string; offset: number };
export const emptyFilter: Filter = { query: '', state: '', offset: 0 };
export function Deadline({ date, lang, showLabel=true }: { date: string | null; lang: Lang; showLabel?:boolean }) {
  if (!date) return null;
  const due = new Date(date);
  return (
    <time className={due.getTime() < Date.now() ? 'late' : ''} dateTime={date}>
      {showLabel&&tr(lang,'Due date')+' · '}
      {due.toLocaleDateString(lang + '-IN', { day: 'numeric', month: 'short', year: 'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata' })}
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
    'due_today','overdue',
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
  const term = filter.query.trim().toLowerCase();
  const visible = cases;
  return (
    <section className="desk inbox">
      <div className="desk-title">
        <h3>{t(department ? 'Department inbox' : 'My assigned work')}</h3>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            setInput(filter.query);
            search(filter);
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
            placeholder={t('Search cases')}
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
        <button><svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>{t('Search')}</button>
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
      {visible.length>0&&<div className="inbox-rows">
      {visible.map((row) => (
        <article className="desk-row" key={row.id} data-attention={row.dispute||['critical','urgent','high'].includes(row.priority||'')||!!(row.due_at&&Date.parse(row.due_at)<Date.now())}>
          <div>
            <strong>{t(row.category || row.department_name)}</strong>
            <p>{[row.locality,t(row.department_name)].filter(Boolean).join(' · ')}</p>
            <small id={'reference-'+row.id}>{row.reference}</small>
          </div>
          <div className="inbox-priority">
            {row.priority&&<p>{t("Priority")} · {t(row.priority)}</p>}
            {row.due_at&&Date.parse(row.due_at)<Date.now()&&<strong className="late">{t('Overdue')}</strong>}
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
          <button id={"open-"+row.id} type="button" aria-describedby={"reference-"+row.id} onClick={() => open(row.id)}>
            {t('Open case')}
          </button>
        </article>
      ))}
      </div>}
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

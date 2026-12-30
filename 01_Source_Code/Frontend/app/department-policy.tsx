'use client';

import { useCallback, useEffect, useState } from 'react';
import { request } from '../lib/api';
import { tr } from '../lib/i18n';

type Department = { id: string; name: string; code: string };
type Category = {
  code: string; name: string; description: string; sla_days: number; warning_hours: number;
  priority: string; required_documents: string[]; sensitive: boolean; identity_hiding: boolean;
  auto_resolution_allowed: boolean; require_human_review: boolean; escalation_days: number;
};
type Policy = { status: string; version: string | null; categories: Category[] };
type Props = { token: string; lang: string; department: Department };

const blank = (): Category => ({
  code: '', name: '', description: '', sla_days: 7, warning_hours: 24, priority: 'normal',
  required_documents: [], sensitive: false, identity_hiding: false,
  auto_resolution_allowed: false, require_human_review: true, escalation_days: 0,
});

export default function DepartmentPolicy({ token, lang, department }: Props) {
  const [active, setActive] = useState<Policy | null>(null);
  const [draft, setDraft] = useState<Policy | null>(null);
  const [catalog, setCatalog] = useState<Category[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const base = '/admin/staff-departments/' + encodeURIComponent(department.id) + '/policy';
  const refresh = useCallback(async () => {
    try {
      const data = await request<{ active: Policy; draft: Policy; available_categories: Category[] }>(token, base);
      setActive(data.active);
      setDraft(data.draft.status === 'not_configured' ? null : data.draft);
      setCatalog(data.available_categories || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load department policy.');
    }
  }, [token, base]);
  useEffect(() => { void refresh(); }, [refresh]);

  function update(index: number, patch: Partial<Category>) {
    setDraft((current) => current ? { ...current, categories: current.categories.map((item, i) => i === index ? { ...item, ...patch } : item) } : current);
  }
  async function save() {
    if (!draft?.categories.length) { setError('Add at least one grievance category.'); return; }
    const codes = draft.categories.map(item => item.code.trim().toUpperCase());
    if (codes.some(code => !/^[A-Z0-9_-]{2,80}$/.test(code)) || new Set(codes).size !== codes.length) {
      setError('Category codes must be valid and unique.'); return;
    }
    if (draft.categories.some(item => item.required_documents.length > 3 || item.required_documents.some(value => !value.trim()))) {
      setError('Each category can require up to three non-empty evidence types.'); return;
    }
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await request<Policy>(token, base, 'PUT', { categories: draft.categories });
      setDraft(result); setNotice('Policy saved as a draft.');
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save policy.'); }
    finally { setBusy(false); }
  }
  async function validate() {
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await request<{ valid: boolean; version: string; category_count: number }>(token, base + '/validate', 'POST', {});
      setNotice(result.version + ' validated successfully (' + result.category_count + ' categories).');
    } catch (e) { setError(e instanceof Error ? e.message : 'Policy validation failed.'); }
    finally { setBusy(false); }
  }
  async function activate() {
    if (!window.confirm('Activate the saved policy for ' + department.name + '? Open grievances in this department will have their SLA and priority re-evaluated.')) return;
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await request<{ version: string; category_count: number; open_grievances_re_evaluated: number }>(token, base + '/activate', 'POST', {});
      setNotice(result.version + ' activated. ' + result.category_count + ' categories configured; ' + result.open_grievances_re_evaluated + ' open grievances re-evaluated. Existing imported safety metadata is preserved.');
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : 'Policy activation failed.'); }
    finally { setBusy(false); }
  }

  return <details className="desk-card">
    <summary>{tr(lang, 'Department policy')} · {active?.version || tr(lang, 'Not configured')} {active?.status === 'active' ? '· Active' : ''}</summary>
    <p>{tr(lang, 'Configure grievance categories, required evidence types, priorities, safety rules, SLA warnings and escalation deadlines for this department.')}</p>
    <p>{tr(lang, 'Existing categories are preloaded. Keep every existing category in the draft; new categories can be added here. Every real grievance still follows the mandatory human-review lifecycle. Automatic resolution is not enabled for live cases.')}</p>
    {active?.categories.length ? <p>{tr(lang, 'Active categories')}: {active.categories.map(item => item.code).join(', ')}</p> : null}
    {!draft && <button type="button" disabled={busy} onClick={() => setDraft({ status: 'draft', version: null, categories: catalog.length ? catalog.map(item => ({ ...item, required_documents: [...item.required_documents] })) : [blank()] })}>{tr(lang, 'Create policy draft')}</button>}
    {draft && <>
      <p>{tr(lang, 'Draft')} {draft.version || tr(lang, 'New')} · {draft.categories.length} {tr(lang, 'categories')}</p>
      {draft.categories.map((item, index) => <fieldset key={index} disabled={busy}>
        <legend>{tr(lang, 'Grievance category')} {index + 1}</legend>
        <div className="desk-filter">
          <label>{tr(lang, 'Category code')}<input required maxLength={80} value={item.code} onChange={e => update(index, { code: e.target.value.toUpperCase() })} /></label>
          <label>{tr(lang, 'Category name')}<input required maxLength={180} value={item.name} onChange={e => update(index, { name: e.target.value })} /></label>
          <label>{tr(lang, 'Description')}<textarea maxLength={2000} value={item.description} onChange={e => update(index, { description: e.target.value })} /></label>
          <label>{tr(lang, 'SLA (days)')}<input type="number" min={1} max={365} value={item.sla_days} onChange={e => update(index, { sla_days: Number(e.target.value) })} /></label>
          <label>{tr(lang, 'Warning before deadline (hours)')}<input type="number" min={1} max={720} value={item.warning_hours} onChange={e => update(index, { warning_hours: Number(e.target.value) })} /></label>
          <label>{tr(lang, 'Priority')}<select value={item.priority} onChange={e => update(index, { priority: e.target.value })}><option value="low">Low</option><option value="normal">Normal</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
          <label>{tr(lang, 'Required evidence types (up to 3; comma separated)')}<input value={item.required_documents.join(', ')} onChange={e => update(index, { required_documents: e.target.value.split(',').map(v => v.trim()).filter(Boolean) })} /></label>
          <label><input type="checkbox" checked={item.sensitive} onChange={e => update(index, { sensitive: e.target.checked, ...(e.target.checked ? { auto_resolution_allowed: false, require_human_review: true } : {}) })} /> {tr(lang, 'Sensitive category')}</label>
          <label><input type="checkbox" checked={item.identity_hiding} onChange={e => update(index, { identity_hiding: e.target.checked, ...(e.target.checked ? { auto_resolution_allowed: false, require_human_review: true } : {}) })} /> {tr(lang, 'Hide citizen identity')}</label>
          <label><input type="checkbox" checked={item.require_human_review} onChange={e => update(index, { require_human_review: e.target.checked, ...(e.target.checked ? { auto_resolution_allowed: false } : {}) })} /> {tr(lang, 'Require human review')}</label>
          <label><input type="checkbox" checked={item.auto_resolution_allowed} disabled={item.sensitive || item.identity_hiding || item.require_human_review} onChange={e => update(index, { auto_resolution_allowed: e.target.checked })} /> {tr(lang, 'Allow isolated demo automation only')}</label>
          <label>{tr(lang, 'Escalation after (days; 0 disables)')}<input type="number" min={0} max={365} value={item.escalation_days} onChange={e => update(index, { escalation_days: Number(e.target.value) })} /></label>
        </div>
        <button type="button" className="secondary" onClick={() => setDraft(current => current ? { ...current, categories: current.categories.filter((_, i) => i !== index) } : current)}>{tr(lang, 'Remove category')}</button>
      </fieldset>)}
      <div className="desk-title">
        <button type="button" disabled={busy} onClick={() => setDraft(current => current ? { ...current, categories: [...current.categories, blank()] } : current)}>{tr(lang, 'Add category')}</button>
        <button type="button" disabled={busy} onClick={() => void save()}>{tr(lang, 'Save draft')}</button>
        <button type="button" disabled={busy || !draft.version} onClick={() => void validate()}>{tr(lang, 'Validate')}</button>
        <button type="button" disabled={busy || !draft.version} onClick={() => void activate()}>{tr(lang, 'Activate policy')}</button>
      </div>
    </>}
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
  </details>;
}

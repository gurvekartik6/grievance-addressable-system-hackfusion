import {tr} from '../lib/i18n';

export type Updates = {
  deadline: {state: 'on_track'|'warning'|'overdue'|'completed'|'unknown'; due_at: string|null};
  alert_at: string|null;
  dependency_alert: boolean;
  approved_at: string|null;
  reviewed_observations:number|null;
  confirmed: boolean;
  disputes: {submitted_at:string; reviewed_at:string|null}[];
};

export default function CitizenUpdates({data,lang}:{data:Updates;lang:string}) {
  const time = (value:string) => <time dateTime={value}>{new Date(value).toLocaleString(lang)}</time>;
  return <section className="decision-note">
    {data.deadline.due_at && <p><strong>{tr(lang,'SLA deadline')}</strong> · {time(data.deadline.due_at)}</p>}
    {data.deadline.state==='overdue' && <p>{tr(lang,'The deadline has passed. The case is still open.')}</p>}
    {data.deadline.state==='warning' && <p>{tr(lang,'SLA risk')}</p>}
    {data.alert_at && <p>{tr(lang,data.dependency_alert?'Dependency escalation recorded':'Deadline alert recorded')} · {time(data.alert_at)}</p>}
    {data.approved_at && <p>{tr(lang,'Department verification')} · {time(data.approved_at)}</p>}
    {data.reviewed_observations!=null&&data.reviewed_observations>0&&<p>{tr(lang,'Reviewed observations')} · {data.reviewed_observations}</p>}
    {data.confirmed && <p>{tr(lang,'Citizen confirmation')}</p>}
    {data.disputes.length>0 && <><h3>{tr(lang,'Dispute history')}</h3>
      <ol>{data.disputes.map((item,i)=><li key={i}>{time(item.submitted_at)} · {item.reviewed_at
        ? <>{tr(lang,'Reviewed')} · {time(item.reviewed_at)}</>
        : tr(lang,'Awaiting independent review')}</li>)}</ol></>}
  </section>;
}

export class ApiError extends Error { constructor(public status:number){super(({401:'Your session expired. Sign in again.',403:'Your account does not have permission for this action.',404:'This record is unavailable.',409:'State changed. Reload the record before retrying.',422:'Check the required fields and try again.',429:'Too many requests. Try again shortly.'} as Record<number,string>)[status]||(status>=500?'Service temporarily unavailable. Try again later.':`Request failed (${status}).`))} }
export async function request<T>(token:string,path:string,method='GET',body?:unknown,key?:string,timeoutMs=15000):Promise<T>{
 if(!path.startsWith('/')||path.startsWith('//')||path.includes('\\'))throw new Error('Invalid API path');
 const base=process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1';
 const configured=new URL(base);
 if(configured.username||configured.password||configured.hash||configured.search)throw new Error('Invalid API base');
 const url=new URL(base.replace(/\/$/,'')+path);
 if(url.protocol!=='https:' && !(process.env.NODE_ENV!=='production' && url.protocol==='http:' && ['localhost','127.0.0.1'].includes(url.hostname))) throw new Error('HTTPS required');
 const headers:Record<string,string>={Authorization:`Bearer ${token}`,'Content-Type':'application/json'}; if(key)headers['Idempotency-Key']=key;
 const response=await fetch(url,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(Math.min(75000,Math.max(1000,timeoutMs)))});
 if(!response.ok)throw new ApiError(response.status); return response.json() as Promise<T>;
}
export type Draft={draft_id:string;version:number;status:string;draft_fields:Fields;missing_fields:string[]};
export type Fields={description:string;locality_reference:string;category_candidate:string};
export type Category={id:string;name:string;code:string};
export type Case={grievance_id:string;tracking_reference:string;status:string;description:string;submitted_at:string;due_at:string;version:number};
export type Review={review_id:string;grievance_id:string;reference?:string;version:number;evidence:Record<string,unknown>};
export type Finding={human_status?:string;area:string;category:string;count:number;evidence_hash:string;hypothesis?:string;alternatives?:string[];week?:string;baseline_median?:number};
export type Report={root_cause_candidates?:Finding[];anomaly_candidates?:Finding[];forecast_status?:string;budget_status?:string;hotspots:{area:string;category:string;count:number;start:string;end:string;recurrence_candidate:boolean}[];graph:{source:string;target:string;count:number}[];historical_unresolved_workload:Record<string,number>;recommendations:{action:string;area:string;category:string;approval:string;evidence_hash?:string;human_status?:string}[];limitations:string[]};

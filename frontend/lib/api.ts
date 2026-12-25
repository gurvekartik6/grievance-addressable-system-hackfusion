const STATUS:Record<number,string>={400:'Invalid request.',401:'Your session expired. Sign in again.',403:'Your account does not have permission for this action.',404:'This record is unavailable.',405:'This action is not supported.',408:'Request timed out. Refresh the record before retrying.',413:'Request exceeds the upload limit.',415:'Unsupported request content type.',409:'State changed. Reload the record before retrying.',422:'Check the required fields and try again.',429:'Too many requests. Try again shortly.'};
const RULES=new Set(['Department administrator already active or pending','Verified sign-in email required','Reissue the invitation for the new staff role','Staff email changed. Contact your administrator.','Resolution evidence exceeds the upload limit.','Continue securely in the portal','Consent unavailable or expired','Three distinct confirmed citizens are required for publication','Subscription limit reached','Citizen photo limit reached','Transfer requires an ordinary unassigned triage case','Channel not available for this account','A matching verified sign-in email is required','Verification already pending. Wait for expiry or withdraw consent to restart.','Verify channel first','External intake unavailable','Review current draft version first','Choose an exact category','Incident relationship changed','Incident cases are no longer compatible','Incident group requires independent review',"Before and after observations must be paired","Before and after photos must be paired","Before and after photos must differ","Invalid photo evidence","One photo pair per proposal","Photos unavailable for protected cases","Dispute reason required","Review outcome and reason required","Text required","Independent dispute review required before new assignment","Reopened grievance requires a fresh work cycle","Current human approval required","Assignment reason required","Assignee unavailable","Dependency cycle","Pending support request required","Support request state changed","Support route already exists","Event cannot be retried","Policy unavailable or ambiguous","Routing unavailable","Category unavailable","Open work order required","Staff email already assigned","Staff email already approved","Valid operational email required","Invalid department scope","Active department required","At least one administrator must remain active","Use a separate account without a citizen profile","Version conflict","Invalid dependencies or order limit","Draft state or version conflict","Draft expired","Idempotency conflict","Required grievance fields missing","Complete citizen profile first","Category routing unavailable","Department unavailable","SLA configuration unavailable","Resolution state or version conflict","Independent reviewer required","Independent dispute reviewer required","Mandatory dependency incomplete","Invalid order transition","Evidence must reference completed work on this grievance","Officer designation and acknowledgement required","Resolution evidence required","Evidence required for every participating department","Active staff department required","Work order belongs to a previous cycle","Work order title and instructions required","Pending or unfinished departmental support","Assignee unavailable or workload capacity reached","Assigned officer required","Already acknowledged","No overdue prerequisite","Dependency escalation already recorded","Confirmed routing required","Assignment not ready","Review assigned to another reviewer","Policy or routing changed; review blocked","Reassign active work or pending reviews before changing staff access","Invitation department unavailable","No open dependencies","Assignment unavailable or invalid reassignment","Work order dependencies incomplete","Case state or version conflict","Review state or version conflict","Invalid case reference","Invalid, expired, already used, or wrong-role invitation. Ask your administrator for a new code."]);
RULES.add('Department administrators require a single-use email-bound invitation');
RULES.add('Sign in with the verified email used for this invitation.');
RULES.add('Department name already exists');
RULES.add('Department code already exists');
RULES.add('Department already exists');
RULES.add('Choose exactly one department');
RULES.add('Confirm the new staff role');
RULES.add('Approval no longer pending');
RULES.add('Invitation no longer pending');
RULES.add('Use the Department administrator portal for this code.');
RULES.add('Use the Officer portal for this code.');
export class ApiError extends Error {
 readonly status:number;readonly requestId?:string;readonly retryAfter?:number;
 constructor(status:number, detail?:string,requestId?:string,retryAfter?:number){
  super(status===401&&detail==='Incorrect email or password.'?detail:detail&&RULES.has(detail)&&[400,403,409,413,422].includes(status)?detail:STATUS[status]||(status>=500?'Service temporarily unavailable. Try again later.':'Request failed.'));
  this.name='ApiError';this.status=status;this.requestId=requestId;this.retryAfter=retryAfter;
 }
}
export class ClientInputError extends Error {
 constructor(message:string){super(message);this.name='ClientInputError'}
}
export function errorMessage(error:unknown):string{
 if(error instanceof ApiError)return error.message+(error.requestId?' | '+error.requestId:'');
 if(error instanceof ClientInputError&&error.message==='Enter your name before saving the complaint.')return error.message;
 if(error instanceof Error&&['Request timed out. Refresh the record before retrying.','Network unavailable. Check your connection and try again.','Invalid service response. Try again later.'].includes(error.message))return error.message;
 return 'Request failed.';
}
const reads=new Map<string,Promise<unknown>>();
export async function request<T>(token:string,path:string,method='GET',body?:unknown,key?:string,timeoutMs=20000,signal?:AbortSignal):Promise<T>{
 // Share only identical in-flight reads. Writes invalidate both sides of the mutation.
 const read=method==='GET'&&body===undefined&&!key&&!signal&&typeof window!=='undefined';
 const normalizedTimeout=Math.trunc(Math.min(75000,Math.max(1000,Number.isFinite(timeoutMs)?timeoutMs:20000)));
 const id=read?JSON.stringify([token,path,normalizedTimeout]):'';
 const existing=reads.get(id);
 if(existing)return structuredClone(await existing) as T;
 const mutation=method!=='GET'&&path!=='/citizen/intake-assistance';
 if(mutation)reads.clear();
 const start=performance.now();
 const flight=send<T>(token,path,method,body,key,normalizedTimeout,signal);
 if(read)reads.set(id,flight);
 try{
  const result=await flight;
  // Keep the shared response isolated from every caller, including the first.
  return read?structuredClone(result):result;
 }
 finally{
  if(mutation||reads.get(id)===flight) {
   if(mutation)reads.clear();else reads.delete(id);
  }
  // Record duration without copying tokens, identifiers, URLs or bodies.
  if(typeof window!=='undefined'&&performance.measure){
   try{
    const name='jansahayak.api.'+(method==='GET'?'read':'write');
    if(performance.getEntriesByName(name).length>=100)performance.clearMeasures(name);
    performance.measure(name,{start});
   }catch{}
  }
 }
}
async function send<T>(token:string,path:string,method:string,body:unknown,key:string|undefined,timeoutMs:number,signal?:AbortSignal):Promise<T>{
 if(!path.startsWith('/')||path.startsWith('//')||path.includes('\\')||/[\u0000-\u0020]/.test(path))throw new Error('Invalid API path');
 const base=process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1';
 const configured=new URL(base);
 if(configured.username||configured.password||configured.hash||configured.search)throw new Error('Invalid API base');
 const prefix=configured.pathname.replace(/\/$/,'');
 const url=new URL(base.replace(/\/$/,'')+path);
 if(url.origin!==configured.origin||!url.pathname.startsWith(prefix+'/'))throw new Error('Invalid API path');
 if(url.protocol!=='https:' && !(process.env.NODE_ENV!=='production' && url.protocol==='http:' && ['localhost','127.0.0.1'].includes(url.hostname))) throw new Error('HTTPS required');
 const headers:Record<string,string>={Authorization:`Bearer ${token}`};
 if(body!==undefined)headers['Content-Type']='application/json';
 if(key)headers['Idempotency-Key']=key;
 const deadline=AbortSignal.timeout(timeoutMs);
 let response:Response;
 try{response=await fetch(url,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',redirect:'error',credentials:'omit',signal:signal?AbortSignal.any([signal,deadline]):deadline})}catch(e){throw new Error(e instanceof Error&&['AbortError','TimeoutError'].includes(e.name)?'Request timed out. Refresh the record before retrying.':'Network unavailable. Check your connection and try again.')}
 if(!response.ok){
  const raw=response.headers.get('X-Request-ID')||'';
  const id=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(raw)?raw:undefined;
  const seconds=Number(response.headers.get('Retry-After'));
  let detail: string|undefined;
  try{const payload=await response.json();if(typeof payload?.message==='string')detail=payload.message;else if(typeof payload?.detail==='string')detail=payload.detail}catch{}
  throw new ApiError(response.status,detail,id,Number.isFinite(seconds)&&seconds>0?seconds:undefined);
 }
 if(response.status===204)return undefined as T;
 try{return await response.json() as T}catch(e){throw new Error(e instanceof Error&&['AbortError','TimeoutError'].includes(e.name)?'Request timed out. Refresh the record before retrying.':'Invalid service response. Try again later.')}
}
export type Draft={draft_id:string;version:number;status:string;draft_fields:Fields;missing_fields:string[];created_at?:string;receipt?:{tracking_reference:string;status:string;submitted_at:string;grievance_id?:string}};
export type Fields={description:string;locality_reference:string;category_candidate:string;latitude?:number|null;longitude?:number|null};
export type Category={id:string;name:string;code:string};
export type Case={department_name?:string;category_name?:string;priority?:string;officer_designation?:string|null;grievance_id:string;tracking_reference:string;status:string;description:string;submitted_at:string;due_at:string;version:number};
export type Review={review_id:string;grievance_id:string;reference?:string;version:number;evidence:Record<string,unknown>};
export type Finding={source_references?:string[];distinct_weeks?:number;human_status?:string;area:string;category:string;count:number;evidence_hash:string;hypothesis?:string;alternatives?:string[];week?:string;baseline_median?:number};
export type Report={root_cause_candidates?:Finding[];anomaly_candidates?:Finding[];forecast_status?:string;budget_status?:string;hotspots:{area:string;category:string;count:number;start:string;end:string;recurrence_candidate:boolean;recurring_categories?:string[];departments?:string[];late?:number|null}[];graph:{source:string;target:string;count:number}[];historical_unresolved_workload:Record<string,number>;recommendations:{action:string;area:string;category:string;approval:string;evidence_hash?:string;human_status?:string}[];limitations:string[]};

function normalizeVoiceLanguage(language:string):string|undefined{
 const parts=language.trim().replace(/_/g,'-').toLowerCase().split('-');
 if(parts.length>2||(parts.length===2&&parts[1]!=='in'))return undefined;
 const code=parts[0];
 return ['en','hi','mr','gu','te'].includes(code)?code:undefined;
}
export async function transcribeVoice(token:string,language:string,audio:Blob):Promise<{transcript:string;language:string}>{
 const lang=normalizeVoiceLanguage(language);if(!lang)throw new Error('Unsupported voice language');
 const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';
 const configured=new URL(base);
 if(configured.username||configured.password||configured.hash||configured.search)throw new Error('Invalid API base');
 const prefix=configured.pathname.replace(/\/$/,'');
 const url=new URL(base.replace(/\/$/,'')+'/voice/transcribe?language='+lang);
 if(url.origin!==configured.origin||!url.pathname.startsWith(prefix+'/'))throw new Error('Invalid API path');
 if(url.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)))throw new Error('HTTPS required');
 const response=await fetch(url,{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':audio.type||'audio/webm'},body:audio,cache:'no-store',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(22000)});
 if(!response.ok)throw new Error('Sarvam speech recognition failed (HTTP '+response.status+').');
 const data=await response.json();
 if(typeof data.transcript!=='string'||!data.transcript.trim()||data.transcript.length>10000)throw new Error('Invalid transcription response');
 return data;
}

export async function fetchVoicePrompt(token:string,language:string,step:number):Promise<Blob>{
 const lang=normalizeVoiceLanguage(language);if(!lang||!Number.isInteger(step)||step<0||step>4)throw new Error('Unsupported voice prompt');
 const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';
 const configured=new URL(base),prefix=configured.pathname.replace(/\/$/,'');
 const url=new URL(base.replace(/\/$/,'')+'/voice/prompt?language='+lang+'&step='+step);
 if(configured.username||configured.password||configured.hash||configured.search||url.origin!==configured.origin||!url.pathname.startsWith(prefix+'/'))throw new Error('Invalid API URL');
 if(url.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)))throw new Error('HTTPS required');
 const response=await fetch(url,{headers:{Authorization:'Bearer '+token},cache:'no-store',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(15000)});
 if(!response.ok)throw new Error('Sarvam voice generation failed (HTTP '+response.status+').');
 const blob=await response.blob();if(blob.type!=='audio/wav'||blob.size<1000||blob.size>2_000_000)throw new Error('Invalid voice audio');
 return blob;
}

export async function synthesizeVoice(token:string,language:string,text:string):Promise<Blob>{
 const lang=normalizeVoiceLanguage(language),value=text.trim();
 if(!lang||!value||value.length>1200)throw new Error('Unsupported Sarvam voice request');
 const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';
 const configured=new URL(base),prefix=configured.pathname.replace(/\/$/,'');
 const url=new URL(base.replace(/\/$/,'')+'/voice/synthesize?language='+lang);
 if(configured.username||configured.password||configured.hash||configured.search||url.origin!==configured.origin||!url.pathname.startsWith(prefix+'/'))throw new Error('Invalid API URL');
 if(url.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)))throw new Error('HTTPS required');
 const response=await fetch(url,{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({text:value}),cache:'no-store',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(15000)});
 if(!response.ok)throw new Error('Sarvam voice generation failed (HTTP '+response.status+').');
 const blob=await response.blob();if(blob.type!=='audio/wav'||blob.size<1000||blob.size>2_000_000)throw new Error('Invalid Sarvam voice audio');
 return blob;
}

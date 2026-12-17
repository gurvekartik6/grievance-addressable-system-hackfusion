// Never store bearer tokens in localStorage or sessionStorage.
async function exchange(method:string,token?:string,keepalive=false){
 return fetch('/api/session',{method,headers:{'X-JanSahayak-Session':'1',...(token?{'Content-Type':'application/json'}:{})},body:token?JSON.stringify({token}):undefined,cache:'no-store',credentials:'same-origin',redirect:'error',signal:AbortSignal.timeout(10000),keepalive});
}
let writes:Promise<unknown>=Promise.resolve();
function serializeWrite(action:()=>Promise<void>){const next=writes.catch(()=>{}).then(action);writes=next;return next}
export function saveSession(token:string){return serializeWrite(async()=>{const r=await exchange('POST',token);if(!r.ok)throw new Error('Session persistence unavailable')})}
export async function restoreSession():Promise<string|null>{
 for(let attempt=0;attempt<2;attempt++){
  let r:Response;try{r=await exchange('GET')}catch(e){if(attempt===0)continue;throw e}
  if(r.status>=500&&attempt===0)continue;
  if(!r.ok)throw new Error('Session unavailable');
  const data=await r.json();return typeof data.token==='string'?data.token:null;
 }
 throw new Error('Session unavailable');
}
export function clearSession(){return serializeWrite(async()=>{for(let attempt=0;attempt<2;attempt++){try{const r=await exchange('DELETE',undefined,true);if(r.ok)return}catch{} }throw new Error('Session unavailable')})}

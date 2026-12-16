// Never store bearer tokens in localStorage or sessionStorage.
async function exchange(method:string,token?:string,keepalive=false){
 return fetch('/api/session',{method,headers:{'X-JanSahayak-Session':'1',...(token?{'Content-Type':'application/json'}:{})},body:token?JSON.stringify({token}):undefined,cache:'no-store',credentials:'same-origin',redirect:'error',keepalive});
}
export async function saveSession(token:string){const r=await exchange('POST',token);if(!r.ok)throw new Error('Session persistence unavailable')}
export async function restoreSession():Promise<string|null>{const r=await exchange('GET');if(!r.ok)throw new Error('Session unavailable');const data=await r.json();return typeof data.token==='string'?data.token:null}
export async function clearSession(){await exchange('DELETE',undefined,true)}

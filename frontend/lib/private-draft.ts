// Device-only encrypted snapshot. Neither the passphrase nor the bearer token is persisted.
const encode = new TextEncoder();
function base64(bytes:Uint8Array){
 let s='';for(const b of bytes)s+=String.fromCharCode(b);return btoa(s)
}
const bytes=(s:string)=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function keyFor(secret:string,salt:Uint8Array<ArrayBuffer>){
 if(secret.length<12)throw new Error('Passphrase too short');
 const base=await crypto.subtle.importKey('raw',encode.encode(secret),'PBKDF2',false,['deriveKey']);
 return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
export async function draftSlot(token:string){
 const {iss,sub}=JSON.parse(new TextDecoder().decode(bytes(token.split('.')[1].replace(/-/g,'+').replace(/_/g,'/'))));
 if(!iss||!sub)throw new Error('Identity unavailable');
 const id=await crypto.subtle.digest('SHA-256',encode.encode(JSON.stringify([iss,sub])));
 return 'jansahayak.private.v1.'+base64(new Uint8Array(id))
}
export async function sealDraft(slot:string,secret:string,value:unknown){
 const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12));
 const key=await keyFor(secret,salt);
 const body=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:encode.encode(slot)},key,encode.encode(JSON.stringify(value)));
 return JSON.stringify([base64(salt),base64(iv),base64(new Uint8Array(body))])
}
export async function openDraft(slot:string,secret:string,record:string){
 const [salt,iv,body]=JSON.parse(record);
 const key=await keyFor(secret,bytes(salt));
 const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes(iv),additionalData:encode.encode(slot)},key,bytes(body));
 return JSON.parse(new TextDecoder().decode(plain))
}

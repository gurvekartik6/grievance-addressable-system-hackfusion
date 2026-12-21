// Only ciphertext and opaque draft associations are persisted.
export async function vault(key, action='get', value) {
 const db=await new Promise((resolve,reject)=>{
  const req=indexedDB.open('jansahayak-private',1);
  req.onupgradeneeded=()=>req.result.createObjectStore('records');
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error);
 });
 try {
  return await new Promise((resolve,reject)=>{
   const tx=db.transaction('records',action==='get'?'readonly':'readwrite');
   const store=tx.objectStore('records');
   const req=action==='clear'?store.clear():action==='get'?store.get(key):
    action==='add'?store.add(value,key):store.put(value,key);
   tx.oncomplete=()=>resolve(req.result);
   tx.onabort=()=>reject(tx.error);
  });
 } finally { db.close() }
}
export async function record(name){
 return await vault(name)??JSON.parse(localStorage.getItem('js-'+name)||'null');
}
export async function seal(name,pass,body){
 const data=body===undefined?await record(name):null;
 if(!data&&body===undefined)throw Error('No saved copy');
 const enc=new TextEncoder();
  const salt=data?new Uint8Array(data.s):crypto.getRandomValues(new Uint8Array(16));
  const iv=data?new Uint8Array(data.i):crypto.getRandomValues(new Uint8Array(12));
  const secret=await crypto.subtle.importKey('raw',enc.encode(pass),'PBKDF2',false,['deriveKey']);
  const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},secret,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
  const algorithm={name:'AES-GCM',iv,additionalData:enc.encode(name)};

 if(data){
  const raw=await crypto.subtle.decrypt(algorithm,key,new Uint8Array(data.c));
  const result=JSON.parse(new TextDecoder().decode(raw));
  if(name==='draft'&&!result.id)result.id=Array.from(iv).join('-');
  return result;
 }
 const c=await crypto.subtle.encrypt(algorithm,key,enc.encode(JSON.stringify(body)));
 await vault(name,'put',{s:salt,i:iv,c});
 localStorage.removeItem('js-'+name);
}

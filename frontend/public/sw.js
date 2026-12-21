/* Public-only cache. Never cache Next.js pages, API responses, tokens or complaint content. */
'use strict';
const PREFIX='jansahayak-public-pwa-';
const CACHE=PREFIX+'v4';
const GUIDE='/pwa/guide.html';
const ASSETS=new Map([[GUIDE,'text/html'],['/pwa/offline.css','text/css'],['/pwa/vault.js','javascript'],['/pwa/offline.js','javascript'],['/pwa/icon-192.png','image/png'],['/pwa/icon-512.png','image/png'],['/manifest.webmanifest','json']]);
const PUBLIC_NAV=new Set(['/','/about','/features','/faq','/how-it-works','/contact','/privacy','/track','/citizen']);
self.addEventListener('install',event=>event.waitUntil((async()=>{
 const cache=await caches.open(CACHE);
 try{
  for(const [path,type] of ASSETS){
   const response=await fetch(new Request(new URL(path,self.location.origin),{credentials:'omit',cache:'reload',redirect:'error'}));
   if(!response.ok||response.redirected||!(response.headers.get('content-type')||'').includes(type))throw new Error('Public asset unavailable');
   await cache.put(path,response);
  }
 }catch(error){await caches.delete(CACHE);throw error}
 // Activate only after old clients close; no forced mid-session takeover.
})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
 for(const key of await caches.keys())if(key.startsWith(PREFIX)&&key!==CACHE)await caches.delete(key);
 await self.clients.claim();
})()));
self.addEventListener('fetch',event=>{
 const req=event.request,url=new URL(req.url);
 if(req.method!=='GET'||url.origin!==self.location.origin||req.headers.has('Authorization')||req.headers.has('RSC')||req.headers.has('Next-Router-State-Tree'))return;
 if(ASSETS.has(url.pathname)&&(!url.search||(url.pathname===GUIDE&&/^\?lang=(en|hi|mr|gu|te)$/.test(url.search)))){
  event.respondWith((async()=>{const cache=await caches.open(CACHE);return await cache.match(url.pathname)||fetch(req)})());return;
 }
 // Only allowlisted, public or citizen top-level navigations get an offline fallback.
 // OAuth callbacks, private responses, server components and all API traffic are network-only.
 if(req.mode==='navigate'&&PUBLIC_NAV.has(url.pathname)&&(!url.search||(url.pathname==='/citizen'&&url.search==='?view=register'))){
  event.respondWith(fetch(req).catch(async()=>await (await caches.open(CACHE)).match(GUIDE)||Response.error()));
 }
});


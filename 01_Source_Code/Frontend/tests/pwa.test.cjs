// Exercise the actual service worker in an isolated JS context; no network or user data.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../public');
const origin='https://example.test';
function worker(){
 const handlers={},stores=new Map(),requests=[];
 const types={'.html':'text/html','.css':'text/css','.js':'application/javascript','.png':'image/png','.webmanifest':'application/manifest+json'};
 const context={URL,Request,Response,Map,Set,
  self:{location:{origin},clients:{claim:async()=>{}},addEventListener:(type,fn)=>handlers[type]=fn},
  caches:{open:async name=>{if(!stores.has(name))stores.set(name,new Map());const store=stores.get(name);return{put:async(key,response)=>store.set(String(key),response),match:async key=>store.get(String(key))}},keys:async()=>Array.from(stores.keys()),delete:async name=>stores.delete(name)},
  fetch:async req=>{requests.push(req);const pathname=new URL(req.url).pathname;const ext=path.extname(pathname);if(!types[ext])throw new Error('offline');return new Response('public fixture',{headers:{'content-type':types[ext]}})}
 };
 vm.runInNewContext(fs.readFileSync(path.join(root,'sw.js'),'utf8'),context);
 return {handlers,stores,requests};
}
test('PWA manifest and icon dimensions',()=>{
 const manifest=JSON.parse(fs.readFileSync(path.join(root,'manifest.webmanifest'),'utf8'));
 assert.equal(manifest.display,'standalone');assert.equal(manifest.start_url,'/');
 for(const icon of manifest.icons){
  const bytes=fs.readFileSync(path.join(root,icon.src));
  const [w,h]=icon.sizes.split('x').map(Number);
  assert.equal(bytes.readUInt32BE(16),w);assert.equal(bytes.readUInt32BE(20),h);
 }
});
test('service worker only precaches explicit credential-free public assets',async()=>{
 const {handlers,stores,requests}=worker();
 let installed;handlers.install({waitUntil:p=>installed=p});await installed;
 const expected=['/manifest.webmanifest','/pwa/guide.html','/pwa/icon-192.png','/pwa/icon-512.png','/pwa/offline.css','/pwa/offline.js','/pwa/vault.js'];
 assert.deepEqual(requests.map(req=>req.url).sort(),expected.map(asset=>origin+asset));
 assert.ok(requests.every(req=>req.credentials==='omit'&&req.method==='GET'));
 const cached=[...stores.values()][0];assert.deepEqual([...cached.keys()].sort(),expected);
 assert.ok([...cached.keys()].every(k=>k.startsWith('/pwa/')||k==='/manifest.webmanifest'));
 for(const [url,method,headers,mode] of [
  ['/api/session','GET',{},'cors'],['/api/v1/citizen/drafts','GET',{},'cors'],
  ['/citizen?code=private','GET',{},'navigate'],['/citizen','GET',{},'cors'],['/?code=secret&state=x','GET',{},'navigate'],
  ['/faq','GET',{Authorization:'Bearer private'},'navigate'],['/faq','GET',{RSC:'1'},'cors'],
  ['/faq','POST',{},'cors'],['https://other.test/pwa/guide.html','GET',{},'navigate']
 ]){
  let intercepted=false;
  handlers.fetch({request:{url:new URL(url,origin).href,method,mode,headers:new Headers(headers)},respondWith:()=>intercepted=true});
  assert.equal(intercepted,false,url);
 }
 for(const route of ['/faq','/citizen','/citizen?view=register']){
 let response;handlers.fetch({request:{url:origin+route,method:'GET',mode:'navigate',headers:new Headers()},respondWith:p=>response=p});
 assert.ok(response);assert.equal(await response,cached.get('/pwa/guide.html'));
 assert.deepEqual([...cached.keys()].sort(),expected);
 }
});

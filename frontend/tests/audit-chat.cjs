const {chromium}=require('playwright'),fs=require('fs'),assert=require('node:assert/strict');
assert.equal(process.env.RUN_ISOLATED_ACCEPTANCE,"1","Use a disposable synthetic database only");
const creds=fs.readFileSync(process.env.DEMO_CSV,'utf8').trim().split(/\r?\n/).slice(1).map(s=>s.split(','));
const root='http://127.0.0.1:3000',api='http://127.0.0.1:8000/api/v1';
(async()=>{
const b=await chromium.launch({headless:true});
try {
for(const [role,id] of [['citizen','citizen']]){
 const ctx=await b.newContext({serviceWorkers:'block'}),p=await ctx.newPage(),errors=[];
 p.setDefaultTimeout(6500);
 p.on('pageerror',e=>errors.push(e.message.slice(0,120)));
 p.on('console',e=>{if(e.type()==='error')errors.push(e.text().slice(0,120))});
 p.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url().split('?')[0].replace(/[0-9a-f-]{20,}/g,'ID')])});
 const [email,password]=creds.find(x=>x[0]===id+'@jansahayak.example');
 const login=await ctx.request.post(api+'/demo/login',{data:{email,password}});
 assert.equal(login.status(),200);
 const {access_token:token}=await login.json();
 const saved=await ctx.request.post(root+'/api/session',{headers:{'X-JanSahayak-Session':'1',Origin:root,'Sec-Fetch-Site':'same-origin'},data:{token}});
 assert.equal(saved.status(),200);
 await p.route('https://api.example.test/api/v1/**',async route=>{const result=await route.fetch({url:route.request().url().replace('https://api.example.test','http://127.0.0.1:8000')});await route.fulfill({response:result})});
 await p.goto(root+'/'+role,{waitUntil:'networkidle'});
 const voice=p.locator('.voice-control button').first();
 await voice.waitFor();
 console.log('Voice control enabled',await voice.isEnabled());
 if(await voice.isEnabled()){
  p.once('dialog',d=>d.dismiss());await voice.click();
  assert.equal(await voice.getAttribute('aria-pressed'),'false');
 }else assert.match(await p.locator('.voice-control').first().innerText(),/unavailable/);
 let sent=0;
 p.on('request',r=>{if(r.url().endsWith('/confirm'))sent++});
 for(let k=0;k<4;k++){
  const input=p.locator('#conversation-answer');
  if(await input.isVisible()){
   let label=await p.locator('label[for="conversation-answer"]').allTextContents();
   await input.fill(k===0?'Water pipeline is leaking near the main market in Mudkhed for three days.':/name/i.test(label.join(' '))?'Example Tester':'Mudkhed');
   await p.getByRole('button',{name:'Send answer'}).click();
  }else if(await p.locator('.conversation-choices').isVisible()){
   const option=p.locator('.conversation-choices button').first();
   if(await option.count())await option.click();else await p.locator('.conversation-choices select').selectOption({index:1});
  }else break;
  await p.waitForLoadState('networkidle');await p.waitForTimeout(400);
 }
 assert.equal(sent,0);
 await p.getByText('Review your complaint',{exact:true}).first().waitFor();
 await p.getByRole('button',{name:'Yes, submit my complaint'}).click();
 await p.locator('.conversation-reference').waitFor();
 assert.equal(sent,1);assert.ok((await p.locator('.conversation-reference').innerText()).length>8);
 console.log('Confirmed once with receipt',errors);assert.deepEqual(errors,[]);
 await ctx.close();
}
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

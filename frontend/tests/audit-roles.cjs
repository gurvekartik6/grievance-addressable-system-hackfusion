const {chromium}=require('playwright'),fs=require('fs'),assert=require('node:assert/strict');
const creds=fs.readFileSync(process.env.DEMO_CSV,'utf8').trim().split(/\r?\n/).slice(1).map(s=>s.split(','));
const root='http://127.0.0.1:3000',api='http://127.0.0.1:8000/api/v1';
(async()=>{
const b=await chromium.launch({headless:true});
try {
const results=[];
for(const [role,id] of [['workspaces','reviewer01'],['admin','admin'],['citizen','citizen'],['department','waterdept'],['officer','officer01waterdept']]){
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
 const nav=p.locator('.service-navigation');
 await nav.waitFor();
 if(role==='workspaces'){
  await p.getByRole('heading',{name:'Independent review',exact:true}).waitFor();
  const headers={Authorization:'Bearer '+token};
  assert.equal((await ctx.request.get(api+'/admin/operations',{headers})).status(),403);
  assert.equal((await ctx.request.get(api+'/workspace/grievances?mode=disputes',{headers})).status(),200);
  assert.equal((await ctx.request.get(api+'/workspace/grievances?mode=department',{headers})).status(),403);
 }
 await p.addScriptTag({path:require.resolve('axe-core/axe.min.js')});
 await p.setViewportSize({width:1366,height:768});const menuButtons=nav.locator('.m45-primary button,.m45-desktop button');const names=await menuButtons.allTextContents();
 for(let i=0;i<names.length;i++){
  await p.setViewportSize({width:1366,height:768});const button=menuButtons.nth(i);
  if(!await button.isVisible())await nav.locator('.workspace-advanced summary').click();
  await button.click();
  await p.waitForLoadState('networkidle');
  await p.waitForTimeout(200);
  const task=names[i];
  if(task.includes('Analytics')){
   await p.locator('select[name=category] option').nth(1).waitFor({state:'attached'});
   await p.locator('select[name=category]').selectOption('C003');
   await p.getByRole('button',{name:'Apply filters'}).click();
   await p.getByRole('heading',{name:'Geographic hotspot overview'}).waitFor();
   await p.locator('button',{hasText:'Reset filters'}).click();
   await p.locator('.hotspot-area-list button').first().click();
   await p.locator('button',{hasText:'Load aggregate report'}).click();
   await p.getByText('Hotspot groups',{exact:true}).waitFor();
  }
  if(task.includes('Simulation')){
    await p.locator('[name=outage]').check();
    await p.locator('[name=staff_change]').fill('2');
    await p.locator('button',{hasText:'Run scenario'}).click();
    await p.getByText('Projected backlog after 7 days').waitFor();
    assert.match(await p.locator('body').innerText(),/176/);
  }
  if(task.includes('AI monitoring'))await p.getByText('Resolution follow-up',{exact:true}).waitFor();
  const overflow=[],issues=[];
  for(const [width,height] of [[320,568],[375,667],[430,932],[768,1024],[1024,1366],[1280,720],[1366,768],[1440,900],[1920,1080]]){
   await p.setViewportSize({width,height});await p.evaluate(()=>new Promise(r=>requestAnimationFrame(r)));
   const diff=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
   if(diff>1)overflow.push([width,diff]);
   if(width===320||width===1280){
    const a=await p.evaluate(async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v=>[v.id,v.nodes.length,v.nodes.slice(0,2).map(n=>n.target.join(' ')),v.nodes[0].failureSummary.slice(0,180)]));
    issues.push(...a);
   }
  }
  results.push({role,task,overflow,issues,errors:errors.splice(0)});
  console.log(task,overflow,issues.map(x=>x[0]),results.at(-1).errors);
  fs.writeFileSync(process.argv[2],JSON.stringify(results,null,2));
 }
 await ctx.close();
}
if(results.some(r=>r.errors.length||r.overflow.length||r.issues.length))process.exitCode=1;
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

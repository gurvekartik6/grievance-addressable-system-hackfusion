const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async () => {
 const browser = await chromium.launch({headless:true});
 try {
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:3000/');
  await page.getByRole('heading',{name:'Public grievance services'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  await page.goto('http://127.0.0.1:3000/officer');
  await page.getByRole('heading',{name:'Officer workspace'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Refresh queue'}).count(),0);
  await page.goto('http://127.0.0.1:3000/?code=invalid&state=invalid');
  await page.waitForFunction(()=>location.search==='');
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  const state='s'.repeat(43), verifier='v'.repeat(43);
  const token='e30.'+Buffer.from(JSON.stringify({exp:Math.floor(Date.now()/1000)+120})).toString('base64url')+'.synthetic';
  await page.route('https://identity.example.test/oauth/token',route=>route.fulfill({json:{access_token:token,token_type:'Bearer'}}));
  let lifecycleStatus='resolved', lifecycleVersion=5;
  const syntheticCase=()=>({grievance_id:'synthetic-case',tracking_reference:'TEST-1',status:lifecycleStatus,description:'Synthetic issue',submitted_at:'2026-01-01T00:00:00Z',version:lifecycleVersion});
  await page.route('https://api.example.test/api/v1/**',async route=>{
   const path=new URL(route.request().url()).pathname;
   assert.equal(route.request().headers().authorization,'Bearer '+token);
   if(path.endsWith('/workspace/access')) return route.fulfill({json:{citizen:true,officer:false,department:false,admin:false}});
   if(path.endsWith('/categories')) return route.fulfill({json:[{id:'synthetic-category',code:'TEST',name:'Synthetic category'}]});
   if(path.endsWith('/citizen/grievances')) return route.fulfill({json:[syntheticCase()]});
   if(path.endsWith('/synthetic-case/lifecycle')) return route.fulfill({json:{status:lifecycleStatus,version:lifecycleVersion,resolution:'Synthetic resolution'}});
   if(path.endsWith('/synthetic-case/resolution/dispute')){
    assert.deepEqual(route.request().postDataJSON(),{version:5,text:'Issue remains'});
    lifecycleStatus='disputed'; lifecycleVersion=6;
    return route.fulfill({json:{status:lifecycleStatus,version:lifecycleVersion}});
   }
   return route.fulfill({status:401,json:{}});
  });
  await page.evaluate(({state,verifier})=>sessionStorage.setItem('jansahayak.pkce',JSON.stringify({state,verifier,redirect:location.origin+'/',created:Date.now()})),{state,verifier});
  await page.goto('http://127.0.0.1:3000/?code=synthetic&state='+state);
  await page.getByRole('link',{name:'My workspace'}).waitFor();
  assert.equal(await page.getByRole('link',{name:'Officer workspace'}).count(),0);
  await page.getByRole('link',{name:'My workspace'}).click();
  await page.getByRole('link',{name:'Citizen portal'}).click();
  await page.getByRole('button',{name:'Register',exact:true}).click();
  await page.getByRole('button',{name:'Load categories'}).waitFor();
  await page.getByRole('option',{name:'TEST · Synthetic category'}).waitFor({state:'attached'});
  await page.getByRole('button',{name:'Tracking',exact:true}).click();
  await page.getByRole('button',{name:'My grievances',exact:true}).waitFor();
  await page.getByRole('button',{name:'View resolution / clarification'}).click();
  await page.getByText('Resolution: Synthetic resolution',{exact:true}).waitFor();
  await page.getByLabel('Response or decision reason').fill('Issue remains');
  page.once('dialog',dialog=>dialog.accept());
  await page.getByRole('button',{name:'Dispute resolution'}).click();
  await page.getByText('disputed · Version 6',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Accept and close'}).count(),0);
  await page.getByRole('button',{name:'Notifications',exact:true}).click();
  await page.getByRole('button',{name:'Refresh notifications'}).click();
  await page.getByRole('button',{name:'Sign in with identity provider'}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  console.log('Browser anonymous, callback, citizen role isolation and 401 session clearing checks passed');
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});

// Local, operator-assisted production check. No stored credentials, traces, screenshots or mutations.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const origin='https://grievance-addressable-system-hackfu.vercel.app';
const roles=['citizen','officer','department','admin'];
(async()=>{
 const browser=await chromium.launch({headless:false});
 try{
  for(const role of roles){
   const context=await browser.newContext();
   try{
    const page=await context.newPage();
    await page.goto(origin+'/'+role);
    console.log('Sign in with an authorized '+role+' test account in the browser. The check will continue after sign-in.');
    await page.locator('.service-navigation').waitFor({timeout:240000});
    assert.equal(new URL(page.url()).origin,origin);
    assert.equal(new URL(page.url()).pathname,'/'+role);
    const language=page.locator('.civic-header-tools select').first();
    await language.selectOption('en');
    await page.reload();
    await page.locator('.service-navigation').waitFor({timeout:60000});
    const nav=page.getByRole('navigation',{name:'Workspace menu'});
    await nav.getByRole('button',{name:'User guide',exact:true}).click();
    await page.locator('.user-guide').waitFor();
    for(const width of [320,390,768,1280]){
     await page.setViewportSize({width,height:844});
     assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Layout overflow for '+role+' at '+width);
    }
    await nav.getByRole('button',{name:'Notifications',exact:true}).click();
    await page.getByRole('button',{name:'Refresh notifications',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('.dashboard-content fieldset')?.getAttribute('aria-busy')!=='true');
    assert.equal(await page.locator('.service-navigation').count(),1);
    assert.equal(await page.locator('.experience-feedback[data-error="true"]').count(),0);
    console.log(role+': authenticated access, reload, guide, notifications and responsive layout passed');
   }finally{await context.close()}
  }
 }finally{await browser.close()}
})().catch(()=>{console.error('Authenticated production check did not complete. Verify the account role and service availability. No private response data was logged.');process.exitCode=1});

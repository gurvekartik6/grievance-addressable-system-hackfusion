const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const context=await browser.newContext({serviceWorkers:'allow',viewport:{width:390,height:844}});
  const page=await context.newPage();
  await page.goto('http://127.0.0.1:3000/');
  await page.waitForFunction(()=>Boolean(navigator.serviceWorker?.controller),{},{timeout:20000});
  const cached=await page.evaluate(async()=>{
   const keys=(await caches.keys()).filter(k=>k.startsWith('jansahayak-public-pwa-'));
   return (await Promise.all(keys.map(async k=>(await (await caches.open(k)).keys()).map(r=>new URL(r.url).pathname)))).flat();
  });
  assert.deepEqual(cached.sort(),['/manifest.webmanifest','/pwa/guide.html','/pwa/icon-192.png','/pwa/icon-512.png','/pwa/offline.css','/pwa/offline.js','/pwa/vault.js']);
  assert.ok(cached.every(p=>p.startsWith('/pwa/')||p==='/manifest.webmanifest'));
  await page.locator('.m45-public-menu summary').click();
  await page.getByRole('button',{name:'Low data mode',exact:true}).click();
  await page.waitForFunction(()=>document.documentElement.dataset.lowData==='true');
  await context.setOffline(true);
  await page.goto('http://127.0.0.1:3000/faq');
  await page.getByRole('heading',{name:'Offline public guide',exact:true}).waitFor();
  await page.locator('#lang').selectOption('mr');
  await page.getByRole('heading',{name:'ऑफलाइन सार्वजनिक मार्गदर्शिका',exact:true}).waitFor();
  await page.goto('http://127.0.0.1:3000/pwa/guide.html?lang=te');
  await page.getByRole('heading',{name:'ఆఫ్‌లైన్ ప్రజా మార్గదర్శిని',exact:true}).waitFor();
  await page.setViewportSize({width:320,height:740});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await context.setOffline(false);
  await context.close();
  console.log('PWA public cache, offline navigation, locale and low-data checks passed');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

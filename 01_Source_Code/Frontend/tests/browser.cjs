const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async () => {
 const browser = await chromium.launch({headless:true});
 async function navTo(page,name){
   const mobileMenu=page.locator('.workspace-mobile-menu-trigger:visible').first();
   const mobile=await mobileMenu.count()>0;
   if(mobile&&await mobileMenu.getAttribute('aria-expanded')!=='true')await mobileMenu.click();
   let nav=mobile
     ?page.locator('.workspace-sidebar.is-mobile-open .workspace-nav')
     :page.locator('.workspace-top-navigation .workspace-nav:visible').first();
   if(!mobile&&await nav.count()===0)nav=page.locator('.workspace-nav:visible').first();
   const item=nav.locator('.workspace-nav-item').filter({hasText:name}).first();
   await item.scrollIntoViewIfNeeded();
   await item.click();
 }
 async function assertControlDensity(page,selector,label){
  await page.setViewportSize({width:1280,height:844});
  const desktop=page.locator('.public-header .actions button').first();await desktop.waitFor({state:'visible'});
  const desktopHeight=await desktop.evaluate(el=>el.getBoundingClientRect().height);
  assert.ok(desktopHeight>=32&&desktopHeight<=48,label+': desktop button height '+desktopHeight);
  await page.setViewportSize({width:390,height:844});
  const menu=page.locator('.m45-public-menu');
  if(!(await menu.evaluate(el=>el.open)))await menu.locator('summary').click();
  const mobile=page.locator(selector).first();await mobile.waitFor({state:'visible'});
  const mobileHeight=await mobile.evaluate(el=>el.getBoundingClientRect().height);
  assert.ok(mobileHeight>=44&&mobileHeight<=64,label+': mobile button height '+mobileHeight);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),label+': mobile overflow');
 }
 async function assertResponsive(page,label,widths=[320,375,390,430,600,768,1000,1024,1280,1366,1440,1920]){
  for(const width of widths){
   await page.setViewportSize({width,height:({320:568,375:667,430:932,768:1024,1024:1366,1280:720,1366:768,1440:900,1920:1080})[width]||844});
   const wordmarks=page.locator('.civic-brand .brand,.site-brand>span:last-child,.m45-account-menu summary');
   for(const mark of await wordmarks.all()){
    if(await mark.isVisible()) assert.ok(await mark.evaluate(el=>el.matches('summary')?el.offsetHeight<65:el.offsetHeight<100),label+' wordmark wrapped at '+width);
   }
   const info=await page.evaluate(()=>{window.scrollTo({left:0,top:window.scrollY,behavior:'instant'});const root=document.querySelector('.civic-workspace'),layout=document.querySelector('.service-workspace.workspace-layout'),main=layout?.querySelector(':scope > .workspace-main'),heading=main?.querySelector('.service-task-heading');const metrics=el=>{if(!el)return null;const r=el.getBoundingClientRect(),s=getComputedStyle(el);return {tag:el.tagName,cls:typeof el.className==='string'?el.className:'',left:r.left,right:r.right,width:r.width,marginLeft:s.marginLeft,marginRight:s.marginRight,display:s.display,gridColumn:s.gridColumn,gap:s.gap,widthStyle:s.width,maxWidth:s.maxWidth,boxSizing:s.boxSizing}};return {viewport:innerWidth,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,bodyScroll:document.body.scrollWidth,scrollX,body:metrics(document.body),root:metrics(root),layout:metrics(layout),main:metrics(main),heading:metrics(heading),offenders:[...document.querySelectorAll('body *')].map(el=>{const r=el.getBoundingClientRect();return {tag:el.tagName,cls:typeof el.className==='string'?el.className:'',text:(el.textContent||'').trim().slice(0,70),left:Math.round(r.left),right:Math.round(r.right),docRight:Math.round(r.right+scrollX),width:Math.round(r.width),scroll:el.scrollWidth,client:el.clientWidth}}).filter(x=>x.docRight>innerWidth+1||x.left< -1||x.scroll>x.client+2).sort((a,b)=>b.docRight-a.docRight).slice(0,25)}});
   if(info.scroll>info.viewport+1)console.log(label+' responsive metrics '+JSON.stringify(info));
   assert.ok(info.scroll<=info.viewport+1,`${label}: horizontal overflow at ${width}px (${info.scroll})`);
  }
 }
 try {
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:3000/');
  await page.getByRole('heading',{name:'Public grievance services'}).waitFor();
  const notice = await page.locator('.civic-top').boundingBox();
  const masthead = await page.locator('.public-header').boundingBox();
  assert.ok(notice && masthead && notice.y + notice.height <= masthead.y + 1, 'Notice must appear before the masthead without overlap');
  assert.equal(await page.locator('.public-header').evaluate(el=>getComputedStyle(el).position),'sticky');
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  await page.getByRole('link',{name:'Report a problem'}).waitFor();
  await page.getByRole('link',{name:'Track my complaint'}).waitFor();
  await assertControlDensity(page,'.public-header .experience-preferences button','Public preferences');
  await page.getByRole('button',{name:'Dark theme',exact:true}).click();
  await page.waitForFunction(()=>document.documentElement.dataset.serviceTheme==='dark');
  await page.reload();
  await page.waitForFunction(()=>document.documentElement.dataset.serviceTheme==='dark');
  await page.locator('.m45-public-menu summary').click();
  await page.getByRole('button',{name:'Light theme',exact:true}).click();
  await page.getByRole('button',{name:'Large text',exact:true}).click();
  await page.waitForFunction(()=>document.documentElement.dataset.serviceText==='large');
  await assertResponsive(page,'Large-text homepage',[320,768,1280]);
  await page.setViewportSize({width:390,height:844});
  if(!(await page.locator('.m45-public-menu').evaluate(el=>el.open)))await page.locator('.m45-public-menu summary').click();
  await page.getByRole('button',{name:'Large text',exact:true}).click();
  assert.equal(await page.locator('.m13-node').count(),0);
  assert.equal(await page.locator('.demo-strip').count(),0);
  await page.getByRole('combobox',{name:'Language'}).selectOption('gu');
  await page.getByRole('link',{name:'સમસ્યા જણાવો',exact:true}).waitFor();
  await page.getByRole('combobox',{name:'ભાષા'}).selectOption('te');
  await page.getByRole('link',{name:'సమస్యను నివేదించండి',exact:true}).waitFor();
  await page.getByRole('combobox',{name:'భాష'}).selectOption('mr');
  await page.getByRole('heading',{name:'सार्वजनिक तक्रार सेवा',exact:true}).waitFor();
  await page.getByRole('link',{name:'समस्या नोंदवा',exact:true}).waitFor();
  await page.getByRole('combobox',{name:'भाषा'}).selectOption('hi');
  await page.getByRole('link',{name:'समस्या बताएं',exact:true}).waitFor();
  await page.getByRole('combobox',{name:'भाषा'}).selectOption('mr');
  await page.goto('http://127.0.0.1:3000/faq');
  await page.getByRole('heading',{name:'वारंवार विचारले जाणारे प्रश्न',exact:true}).waitFor();
  await page.getByRole('combobox',{name:'भाषा'}).selectOption('en');
  await page.getByRole('heading',{name:'Frequently asked questions',exact:true}).waitFor();
  for(const [path,heading] of [['features','Platform features'],['how-it-works','How it works'],['about','About JanSahayak AI'],['faq','Frequently asked questions'],['contact','Contact and support'],['track','Track your grievance'],['privacy','Privacy and safe use']]){
   await page.goto('http://127.0.0.1:3000/'+path);
   await page.getByRole('heading',{name:heading,exact:true}).waitFor();
   assert.equal(await page.locator('a[href*="pgportal.gov.in"]').count(),0);
   assert.doesNotMatch(await page.locator('body').innerText(), /HackFusion|hackathon|prototype/i);
   if(path==='contact'){await page.getByRole('heading',{name:'Grievance assistance',exact:true}).waitFor();assert.equal(await page.locator('a[href="/citizen?view=register"]').count(),1);}
  }
  await page.goto('http://127.0.0.1:3000/how-it-works#portal-guides');
  const guide=page.locator('.user-guide');
  await guide.getByRole('heading',{name:'User guide',exact:true}).waitFor();
  for(const name of ['Citizen','Officer','Department administrator','Administrator']){
   await guide.getByRole('button',{name,exact:true}).click();
   assert.equal(await guide.locator('.guide-timeline button').count(),5);
   await guide.getByRole('button',{name:'Next step'}).click();
   await guide.locator('.guide-timeline button[aria-current=step]').waitFor();
   await guide.getByRole('button',{name:'Previous step'}).click();
   assert.equal(await guide.getByRole('button',{name:'Previous step'}).isDisabled(),true);
  }
  await page.getByRole('combobox',{name:'Language'}).selectOption('mr');
  await guide.getByRole('heading',{name:'वापर मार्गदर्शिका',exact:true}).waitFor();
  await page.getByRole('combobox',{name:'भाषा'}).selectOption('en');
  await guide.getByRole('heading',{name:'User guide',exact:true}).waitFor();
  await assertResponsive(page,'Public user guide');
  await page.goto('http://127.0.0.1:3000/');
  await page.getByRole('heading',{name:'Public grievance services'}).waitFor();
  await assertResponsive(page,'Homepage');
  await page.setViewportSize({width:320,height:844});
  await page.locator('.m45-public-menu summary').click();
  await page.getByRole('navigation',{name:'Main navigation'}).getByRole('link',{name:'FAQ',exact:true}).waitFor();
  for(const path of ['features','how-it-works','about','faq','contact','track','privacy']){
   await page.goto('http://127.0.0.1:3000/'+path);
   await page.locator('main h1').waitFor();
   await assertResponsive(page,'Public '+path,[320,390,768]);
  }
  await page.route('https://api.example.test/api/v1/community/public-incidents*',route=>route.fulfill({json:{incidents:[{id:'public-qa',category:'Road obstruction',department:'Public Works',area:'QA Ward',status:'active',support_count:3,verification_status:'pending'}],has_more:false}}));
  await page.goto('http://127.0.0.1:3000/community');
  await page.getByRole('heading',{name:'JanSahayak Community',exact:true}).waitFor();
  await page.getByRole('heading',{name:'Road obstruction',exact:true}).waitFor();
  assert.equal(await page.locator('.community-post').count(),1,'Public grievances render as a continuous post feed');
  assert.equal(await page.locator('.community-feed-filters [role="tab"]').count(),0,'Confusing feed filter tabs are removed');
  assert.equal(await page.locator('.community-feed-filters select').count(),2,'Locality and issue sorting/status filters remain available');
  await page.getByText('Pending verification',{exact:true}).waitFor();
  await page.goto('http://127.0.0.1:3000/officer');
  await page.getByText('Sign in to access your authorized services.',{exact:true}).waitFor();
  assert.equal(await page.getByRole('heading',{name:'Officer workspace'}).count(),0,'Unauthenticated visitors must not see the officer workspace');
  assert.equal(await page.getByRole('button',{name:'Refresh queue'}).count(),0,'Unauthenticated visitors must not access the officer queue');
  await page.goto('http://127.0.0.1:3000/?code=invalid&state=invalid');
  await page.waitForFunction(()=>location.search==='');
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);
  const state='s'.repeat(43), verifier='v'.repeat(43);
  const token='e30.'+Buffer.from(JSON.stringify({iss:'https://identity.example.test/',sub:'synthetic-person',exp:Math.floor(Date.now()/1000)+120})).toString('base64url')+'.synthetic';
  await page.route('https://identity.example.test/oauth/token',route=>route.fulfill({json:{access_token:token,token_type:'Bearer'}}));
  let lifecycleStatus='resolved', lifecycleVersion=5, draftAttempts=0, notificationLoads=0,chatWrites=0,chatConfirms=0;
  let chatDraft=null;
  let releaseIntake;
  const intakeGate=new Promise(resolve=>{releaseIntake=resolve});
  const syntheticCase=()=>({grievance_id:'synthetic-case',tracking_reference:'TEST-1',status:lifecycleStatus,description:'Synthetic issue',submitted_at:'2026-01-01T00:00:00Z',version:lifecycleVersion});
  const otherCitizenCase=()=>({grievance_id:'synthetic-other-owned',tracking_reference:'CASE-2',status:'submitted',description:'Another issue from this same test citizen',submitted_at:'2026-01-02T00:00:00Z',version:1});
  await page.route('https://api.example.test/api/v1/**',async route=>{
   const path=new URL(route.request().url()).pathname;
   if(path.endsWith('/community/public-incidents'))return route.fulfill({json:{incidents:[{id:'public-qa',category:'Road obstruction',department:'Public Works',area:'QA Ward',status:'active',support_count:3}],has_more:false}});
   if(path.endsWith('/community/activities'))return route.fulfill({json:{activities:[{id:'activity-qa',title:'QA Ward cleanup',description:'Department-published community activity.',activity_type:'cleanliness_drive',department_name:'Public Works Department',locality:'QA Ward',starts_at:'2027-01-10T09:00:00Z',ends_at:'2027-01-10T12:00:00Z',status:'published',volunteers:8}],has_more:false}});
   assert.equal(route.request().headers().authorization,'Bearer '+token,path);
   if(path.endsWith('/workspace/access')) return route.fulfill({json:{citizen:true,officer:false,department:false,admin:false}});
   if(path.endsWith('/me'))return route.fulfill({json:{profile:null}});
   if(path.endsWith('/citizen/intake-assistance')){const body=route.request().postDataJSON();if(body.description==='Sample issue')return route.fulfill({json:{candidates:[],structured_draft:{locality:'',locality_source:'missing',urgency:'routine_review'}}});assert.equal(body.description,'Synthetic road concern');await intakeGate;return route.fulfill({json:{mode:'local_category_assistance',next_prompt:body.locality_reference?'Choose or confirm the suggested category.':'Where did the issue occur?',candidates:[{id:'synthetic-category',name:'Synthetic category',department:'Synthetic department',sla_days:5,protected:false}]}})}
   if(path.endsWith('/agent-progress'))return route.fulfill({json:{reference:'TEST-1',status:lifecycleStatus,version:lifecycleVersion,protected:false,sla:'within_sla',workflow_execution:{status:'completed',steps:[{key:'classification',status:'completed',attempts:1,started_at:null,completed_at:null}]}}});
   if(path.endsWith('/citizen/profile'))return route.fulfill({json:route.request().postDataJSON()});
   if(path.endsWith('/categories')) return route.fulfill({json:[{id:'synthetic-category',code:'TEST',name:'Synthetic category'}]});
   if(path.endsWith('/chat-draft')&&route.request().method()==='PATCH'){chatWrites++;const body=route.request().postDataJSON();assert.equal(body.expected_draft_version,chatDraft.version);chatDraft={...chatDraft,version:chatDraft.version+1,status:'awaiting_citizen_confirmation',draft_fields:body.draft_fields,missing_fields:[]};return route.fulfill({json:chatDraft})}
   if(path.endsWith('/chat-draft/confirm')){chatConfirms++;assert.equal(route.request().postDataJSON().citizen_confirmed,true);assert.ok(route.request().headers()['idempotency-key']);return route.fulfill({json:{grievance_id:'pwa-grievance',tracking_reference:'PWA-TEST-1',status:'submitted'}})}
   if(path.endsWith('/citizen/drafts')&&route.request().method()==='GET')return route.fulfill({json:[]});
   if(path.endsWith('/citizen/drafts')&&route.request().method()==='POST'){if(route.request().postDataJSON().draft_fields.description==='Sample issue'){chatWrites++;assert.ok(route.request().headers()['idempotency-key']);chatDraft={draft_id:'chat-draft',version:1,status:'needs_clarification',draft_fields:route.request().postDataJSON().draft_fields,missing_fields:['locality_reference','category_candidate']};return route.fulfill({json:chatDraft})}draftAttempts++;if(draftAttempts===1)return route.fulfill({status:409,headers:{'X-Request-ID':'12345678-1234-1234-1234-123456789abc'},json:{detail:'Case state or version conflict'}});return route.fulfill({json:{draft_id:'demo-draft',version:1,status:'awaiting_confirmation',draft_fields:route.request().postDataJSON().draft_fields,missing_fields:[]}});}
   if(path.endsWith('/demo-draft/confirm')){assert.equal(route.request().postDataJSON().citizen_confirmed,true);assert.ok(route.request().headers()['idempotency-key']);return route.fulfill({json:{tracking_reference:'TEST-NEW',status:'submitted'}})}
   if(path.endsWith('/citizen/grievances')){const prefix=new URL(route.request().url()).searchParams.get('prefix');return route.fulfill({json:prefix?[syntheticCase()].filter(item=>item.tracking_reference.startsWith(prefix)):[syntheticCase(),otherCitizenCase()]})}
   if(path.endsWith('/TEST-1/timeline'))return route.fulfill({json:[{status:'submitted',at:'2026-01-01T00:00:00Z'},{status:'resolved',at:'2026-01-02T00:00:00Z'}]});
   if(path.endsWith('/workspace/channel-consent'))return route.fulfill({json:{live_enabled:false,channels:[]}});
   if(path.endsWith('/citizen/external-intake'))return route.fulfill({json:[]});
   if(path.endsWith('/workspace/notifications')&&notificationLoads++===0)return route.fulfill({json:[{id:'demo-notice-1',event:'grievance.submitted',status:'delivered',channel:'whatsapp',at:'2026-01-01T00:00:00Z',reference:'TEST-1',message:'Synthetic receipt',attempts:1},{id:'demo-notice-2',event:'grievance.submitted',status:'pending',channel:'in_app',at:'2026-01-01T00:00:00Z',reference:'TEST-1'}]});
   if(path.endsWith('/synthetic-case/lifecycle')) return route.fulfill({json:{status:lifecycleStatus,version:lifecycleVersion,resolution:'Synthetic resolution'}});
   if(path.endsWith('/synthetic-case/resolution/dispute')){
    assert.deepEqual(route.request().postDataJSON(),{version:5,text:'Issue remains'});
    lifecycleStatus='reopened'; lifecycleVersion=6;
    return route.fulfill({json:{status:lifecycleStatus,version:lifecycleVersion}});
   }
   return route.fulfill({status:401,json:{}});
  });
  await page.evaluate(({state,verifier})=>sessionStorage.setItem('jansahayak.pkce',JSON.stringify({state,verifier,redirect:location.origin+'/',created:Date.now()})),{state,verifier});
  await page.goto('http://127.0.0.1:3000/?code=synthetic&state='+state);
  await page.waitForURL('**/citizen');
  await page.getByRole('heading',{name:'Citizen portal',exact:true}).waitFor({state:'visible'});
  await page.locator('.m45-account-menu summary').click();
  await page.getByRole('button',{name:'Sign out',exact:true}).waitFor({state:'visible'});
  await page.locator('.m45-account-menu summary').click();
  await page.getByRole('heading',{name:'Start complaint',exact:true}).first().waitFor({state:'visible'});
  await page.getByText('What problem are you facing?',{exact:true}).waitFor();
  const savedCookie=(await page.context().cookies()).find(c=>c.name==='jansahayak_session');
  assert.ok(savedCookie?.httpOnly,'Session must be HttpOnly');
  assert.ok(!(await page.evaluate(()=>document.cookie)).includes('jansahayak_session'));
  const device=page.locator('.private-copy');
  await page.getByLabel('Your answer').fill('Private offline answer');
  await device.locator('summary').click();
  await device.locator('input[type="password"]').fill('synthetic test phrase');
  await device.getByRole('button',{name:'Save and enable automatic saving'}).click();
  await device.getByText('Encrypted copy saved. Automatic saving enabled.',{exact:true}).waitFor();
  assert.equal(await page.evaluate(()=>Object.values(localStorage).some(v=>v.includes('Private offline answer')||v.includes('synthetic test phrase'))),false);
  await page.reload();
  await page.locator('.m45-account-menu summary').click();
  await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
  await page.locator('.m45-account-menu summary').click();
  await page.getByText('What problem are you facing?',{exact:true}).waitFor();
  await device.locator('summary').click();
  await device.locator('input[type="password"]').fill('synthetic test phrase');
  page.once('dialog',dialog=>dialog.accept());
  await device.getByRole('button',{name:'Resume draft',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('.conversation-compose textarea')?.value==='Private offline answer');
  page.once('dialog',dialog=>dialog.accept());
  await device.getByRole('button',{name:'Delete encrypted copy?'}).click();
  await page.reload();
  await page.getByLabel('Your answer').fill('Sample issue');
  await page.getByRole('button',{name:'Next',exact:true}).click();
  await page.getByText('Where did this happen? Enter your village, ward or locality.',{exact:true}).waitFor();
  await page.getByText('Conversation saved',{exact:true}).waitFor();
  await assertResponsive(page,'Citizen conversation');
  // A connection interruption in the active authenticated tab must not submit or upload answers.
  await page.context().setOffline(true);
  await page.locator('.pwa-draft-notice').getByText('You are offline',{exact:true}).waitFor();
  await page.getByLabel('Your answer').fill('Offline test locality');
  await page.getByRole('button',{name:'Next',exact:true}).click();
  await page.getByText('What name should we use for this complaint?',{exact:true}).waitFor();
  await page.getByLabel('Your answer').fill('Sample citizen');
  await page.getByRole('button',{name:'Next',exact:true}).click();
  await page.getByLabel('Choose a category yourself').selectOption('synthetic-category');
  await page.getByRole('heading',{name:'Review your complaint',exact:true}).waitFor();
  assert.equal(chatWrites,1);assert.equal(chatConfirms,0);
  assert.equal(await page.getByRole('button',{name:'Yes, submit my complaint'}).isDisabled(),true);
  await navTo(page,'User guide');
  await navTo(page,'Report');
  await page.getByRole('heading',{name:'Review your complaint',exact:true}).waitFor();
  assert.ok((await page.locator('.intake-review').innerText()).includes('Offline test locality'));
  assert.equal(await page.evaluate(()=>[...Object.values(localStorage),...Object.values(sessionStorage)].some(v=>String(v).includes('Offline test locality'))),false);
  await page.context().setOffline(false);
  const saveOnline=page.getByRole('button',{name:'Save and review online',exact:true});
  await saveOnline.waitFor();
  assert.equal(chatWrites,1);assert.equal(chatConfirms,0);
  await saveOnline.click();
  await page.getByText('Online draft saved. Review your answers before submitting.',{exact:true}).waitFor();
  assert.equal(chatWrites,2);assert.equal(chatConfirms,0);
  await page.getByLabel('I confirm that the complaint details above are correct.').check();
  await page.getByRole('button',{name:'Yes, submit my complaint'}).click();
  await page.getByText('PWA-TEST-1',{exact:true}).waitFor();
  assert.equal(chatConfirms,1);
  await page.setViewportSize({width:320,height:844});
  await navTo(page,'User guide');
  await page.locator('.user-guide').waitFor();
  await assertResponsive(page,'Citizen guide',[320,390,768]);
  await page.setViewportSize({width:1280,height:800});
  assert.equal(await page.getByRole('link',{name:'Officer workspace'}).count(),0);
  assert.ok(await page.locator('.workspace-layout').evaluate(el=>el.getBoundingClientRect().top<270),'Workspace starts too far down the screen');

  await navTo(page,'User guide');
  await page.locator('.user-guide').getByRole('heading',{name:'User guide',exact:true}).waitFor();
  await navTo(page,'Register');
  await page.getByRole('option',{name:'TEST · Synthetic category'}).waitFor({state:'attached'});
  await page.getByLabel('Profile name',{exact:true}).fill('Demo Citizen');
  await page.getByLabel('Description',{exact:true}).fill('Synthetic road concern');
  await page.route('https://photon.komoot.io/reverse?**',route=>route.fulfill({json:{features:[{geometry:{coordinates:[74.7473133,19.0948033]},properties:{name:'QA Landmark',street:'Main Road',city:'Test City',state:'Maharashtra',postcode:'414001'}}]}}));
  await page.getByRole('button',{name:'Open map',exact:true}).first().click();
  const locationDialog=page.locator('dialog[open]').first();
  await locationDialog.locator('[role="group"]').click({position:{x:150,y:150}});
  await locationDialog.getByLabel('Address or landmark').waitFor();
  await page.waitForFunction(()=>{const d=document.querySelector('dialog[open]');const i=d?.querySelector('input[maxlength="100"]');return !!i&&i.value.includes('Main Road')&&i.value.includes('Test City')});
  await locationDialog.getByRole('button',{name:'Confirm location',exact:true}).click();
  assert.match(await page.getByLabel('Address or landmark').first().inputValue(),/Main Road.*Test City/);
  await page.getByLabel('Address or landmark').first().fill('Demo locality');
  await page.getByRole('button',{name:'Suggest category',exact:true}).click();
  const spinner=page.locator('.civic-assistance .civic-spinner');
  try{
   await spinner.waitFor({state:'visible'});
   assert.equal(await page.getByRole('button',{name:'Analyzing details…',exact:true}).isDisabled(),true);
  }finally{releaseIntake();}
  await spinner.waitFor({state:'hidden'});
  await page.getByRole('button',{name:/Synthetic category.*Synthetic department/}).click();
  assert.equal(await page.getByLabel('Description',{exact:true}).inputValue(),'Synthetic road concern');
  assert.equal(await page.getByLabel('Address or landmark',{exact:true}).inputValue(),'Demo locality');
  assert.equal(await page.getByLabel('Category',{exact:true}).inputValue(),'synthetic-category');
  await page.getByRole('button',{name:'Save draft',exact:true}).click();
  await page.getByRole('alert').filter({hasText:'Case state or version conflict'}).waitFor();
  assert.equal(draftAttempts,1,'Conflict must not trigger an automatic mutation retry');
  assert.equal(await page.getByLabel('Description',{exact:true}).inputValue(),'Synthetic road concern');
  assert.equal(await page.getByLabel('Address or landmark',{exact:true}).inputValue(),'Demo locality');
  assert.equal(await page.getByLabel('Category',{exact:true}).inputValue(),'synthetic-category');
  assert.equal(await page.getByLabel('Profile name',{exact:true}).inputValue(),'Demo Citizen');
  await page.getByRole('button',{name:'Save draft',exact:true}).click();
  await page.getByRole('heading',{name:'Review the saved draft',exact:true}).waitFor();
  assert.equal(draftAttempts,2,'Only the explicit retry should save the draft');
  await page.getByLabel('I confirm these details').check();
  await page.getByRole('button',{name:'Confirm registration'}).click();
  await page.getByRole('heading',{name:'Grievance registered'}).waitFor();
  await page.getByText('TEST-NEW',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Track your complaint'}).first().click();
  await page.getByRole('button',{name:'My grievances',exact:true}).waitFor();
  await page.locator('article.service-case').filter({hasText:'TEST-1'}).waitFor();
  await page.locator('article.service-case').filter({hasText:'CASE-2'}).waitFor();
  assert.equal(await page.locator('article.service-case').count(),2,'The unfiltered list contains only the authenticated citizen test fixtures');
  await page.getByTestId('citizen-tracking-reference').fill('T');
  await page.locator('article.service-case').filter({hasText:'TEST-1'}).waitFor();
  await page.waitForFunction(()=>document.querySelectorAll('article.service-case').length===1);
  assert.equal(await page.locator('article.service-case').filter({hasText:'CASE-2'}).count(),0,'Even a one-character prefix filters out non-matching references');
  await page.getByTestId('citizen-tracking-reference').fill('TE');
  await page.locator('article.service-case').filter({hasText:'TEST-1'}).waitFor();
  await page.waitForFunction(()=>document.querySelectorAll('article.service-case').length===1);
  assert.equal(await page.locator('article.service-case').filter({hasText:'CASE-2'}).count(),0,'A typed prefix hides non-matching grievances from the visible list');
  await page.locator('article.service-case').filter({hasText:'TEST-1'}).getByRole('button',{name:'Open grievance details'}).click();
  await page.locator('article.service-case').filter({hasText:'TEST-1'}).getByRole('button',{name:'Open grievance details'}).click();
  await page.locator('.service-selected').filter({hasText:'TEST-1'}).waitFor();
  await page.getByRole('heading',{name:'Case history',exact:true}).waitFor();
  await page.locator('.experience-history').getByText('Please review the solution',{exact:true}).waitFor();
  assert.equal(await page.locator('.m13-progress').count(),0);
  await page.getByRole('button',{name:'View agent progress'}).first().click();
  await page.locator('.m13-progress .m13-node[data-state=completed]').waitFor();
  await page.getByRole('button',{name:'Hide progress details'}).click();
  await page.getByRole('button',{name:'View agent progress'}).first().click();
  await page.locator('.m13-progress .m13-node[data-state=completed]').waitFor();
  await page.getByRole('button',{name:'View resolution / clarification'}).click();
  await page.getByText('Resolution: Synthetic resolution',{exact:true}).waitFor();
  await page.getByLabel('Response or decision reason').fill('Issue remains');
  page.once('dialog',dialog=>dialog.accept());
  await page.getByRole('button',{name:'Dispute resolution'}).click();
  await page.locator('.service-selected').filter({hasText:/^reopened$/i}).waitFor();assert.equal(lifecycleVersion,6);
  await page.locator('.service-toast').last().getByText('Action completed successfully.',{exact:true}).waitFor();
  await page.locator('.service-toast').last().getByRole('button',{name:'Dismiss notification'}).click();
  assert.equal(await page.getByRole('button',{name:'Accept and close'}).count(),0);
  await page.getByRole('button',{name:'Notifications',exact:true}).click();
  await page.getByRole('button',{name:'Refresh notifications'}).click();
  await page.getByText('Synthetic receipt',{exact:true}).waitFor();
  await page.getByRole('button',{name:'WhatsApp · 1',exact:true}).click();
  assert.equal(await page.getByRole('button',{name:'Mark as read'}).count(),0);
  await page.getByRole('button',{name:'In-app · 1',exact:true}).click();
  await page.getByRole('button',{name:'Mark as read'}).waitFor();
  // Both citizen notification panels must unmount on every navigation.
  for(const [width,view] of [[1280,'My complaints'],[375,'Report a problem'],[375,'User guide']]){
   await page.setViewportSize({width,height:844});
   assert.equal(await page.locator('.channel-consent-panel').count(),2);
   await navTo(page,view);
   await page.locator('.service-task-heading h2').getByText(view,{exact:true}).waitFor();
   assert.equal(await page.locator('.channel-consent-panel').count(),0,'Notification panels persisted on '+view);
   assert.equal(await page.locator('.communication-list').count(),0);
   await navTo(page,'Notifications');
   await page.getByText('Synthetic receipt',{exact:true}).waitFor();
  }
  await page.setViewportSize({width:1280,height:800});
  await page.getByRole('button',{name:'Refresh notifications'}).click();
  await page.getByRole('button',{name:'Sign in',exact:true}).waitFor();
  await page.getByRole('button',{name:'Sign out'}).waitFor({state:'hidden'});
  await page.waitForFunction(async()=>{const r=await fetch('/api/session',{headers:{'X-JanSahayak-Session':'1'}});return (await r.json()).token===null});
  await page.reload();
  await page.getByRole('button',{name:'Sign in',exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Sign out'}).count(),0);

  // Each staff portal uses a separate account and only unlocks after enrollment.
  for(const [portal,title,heading,menu] of [['officer','Officer','Officer workspace','My work'],['department','Department administrator','Department workspace','Department inbox'],['admin','Administrator','District workspace','Staff accounts']]){
   const context=await browser.newContext();
   try{
    const staffPage=await context.newPage();
    let enrolled=false,issuedStaffInvitations=[],departmentContactEmail=null,addedDepartments=[],attempts=0;
    await staffPage.route('https://identity.example.test/authorize**',route=>route.fulfill({body:'Synthetic identity provider'}));
    await staffPage.route('https://identity.example.test/oauth/token',route=>route.fulfill({json:{access_token:token,token_type:'Bearer'}}));
    await staffPage.route('https://api.example.test/api/v1/**',async route=>{
     const path=new URL(route.request().url()).pathname;
     if(path.endsWith('/workspace/access'))return route.fulfill({json:{citizen:!enrolled,officer:enrolled&&portal==='officer',department:enrolled&&portal==='department',admin:enrolled&&portal==='admin'}});
     if(path.endsWith('/workspace/enroll')){
      assert.equal(route.request().postDataJSON().portal,portal);
      assert.equal(route.request().postDataJSON().invitation,'synthetic-invitation-code-123');
      if(portal==='officer' && attempts++===0)return route.fulfill({status:403,json:{message:'Sign in with the verified email used for this invitation.'}});
      enrolled=true;return route.fulfill({json:{status:'enrolled',portal}});
     }
     if(path.endsWith('/incidents'))return route.fulfill({json:{selected_reference:'TEST-STAFF-001',protected:false,limit:50,members:[{reference:'TEST-STAFF-001',status:'assigned',submitted_at:'2026-01-01T00:00:00Z',due_at:null},{reference:'TEST-RELATED-002',status:'assigned',submitted_at:'2026-01-02T00:00:00Z',due_at:null}],relationships:[{source_reference:'TEST-RELATED-002',target_reference:'TEST-STAFF-001',confidence:0.9,confirmation_status:'suggested'}]}});
     if(path.endsWith('/workspace/channel-consent'))return route.fulfill({json:{live_enabled:false,channels:[]}});
     if(path.endsWith('/workspace/role-context'))return route.fulfill({json:{department_role:portal,workflow_version:43}});
     if(path.endsWith('/workspace/grievances'))return route.fulfill({json:new URL(route.request().url()).searchParams.get('search')==='not-a-case'?[]:[{id:'synthetic-case',reference:'TEST-STAFF-001',status:portal==='department'?'triage':'assigned',category:'Road',locality:'Market',designated:portal==='officer',version:2,department_id:'synthetic-dept',department_name:'Synthetic department'}]});
     if(path.endsWith('/action-plan'))return route.fulfill({json:{reference:'TEST-STAFF-001',version:2,status:'assignment_pending',sla:'within_sla',steps:['Confirm approved assignment'],total:0,completed:0,support_blocked:false,proposal:null}});
     if(path.endsWith('/admin/civic-intelligence/explore'))return route.fulfill({json:{
      hotspots:[{area:'Nanded',count:12,start:'2026-01-01',end:'2026-01-30',category:'Road',recurrence_candidate:false,recurring_categories:[],departments:[],late:null}],
      departments:[],categories:[],statuses:[],sample:12,dated_resolutions:5,median_days:4,late:0,feedback:{}
     }});
     if(path.endsWith('/admin/civic-intelligence/early-warning'))return route.fulfill({json:{
      start:'2026-01-01',end:'2026-02-05',warnings:[],confirmed:null,disputed:null,reopened:null,
      category_trends:[
       {id:'cat-water-1',category:'Irregular water supply',department:'Water Supply Department',count:17,recent_count:15},
       {id:'cat-water-2',category:'Pipeline leakage',department:'Water Supply Department',count:15,recent_count:15},
       {id:'cat-sanitation',category:'Missed waste collection',department:'Sanitation Department',count:8,recent_count:7}
      ]
     }});
     if(path.endsWith('/admin/service-health'))return route.fulfill({json:{gemini_configured:true,langfuse_configured:true,worker_status:'recent_activity',worker_last_success:null,worker_last_error:null,oldest_due_event:null}});
     if(path.endsWith('/department-detail'))return route.fulfill({json:{version:2,primary_department_id:'synthetic-dept',reference:'TEST-STAFF-001',category:'Road',description:'Repair the road',order_summaries:[],status:portal==='officer'?'assigned':'triage',assignment:portal==='officer'?{assigned_to_me:true,designated:true,acknowledged:false}:null}});
     if(path.endsWith('/assignee-options'))return route.fulfill({json:[{id:'off1',name:'Assigned officer',email:'assigned@staff.local.org',active:true,available:true,active_workload:0,capacity:20},{id:'off2',name:'Unavailable',email:'inactive@staff.local.org',active:false,available:false,active_workload:0,capacity:20}]});
     if(path.endsWith('/department/officers'))return route.fulfill({json:{department_id:'synthetic-dept',department_name:'Water',officers:[{id:'off1',name:'First',email:'assigned@staff.local.org',active:true,active_workload:1,capacity:20}],pending:[]}});
     if(path.endsWith('/lifecycle'))return route.fulfill({json:{status:'triage',version:2}});
     if(path.endsWith('/history'))return route.fulfill({json:{total:0,events:[]}});
     if(path.endsWith('/admin/civic-intelligence'))return route.fulfill({json:{hotspots:[],graph:[],limitations:[],historical_unresolved_workload:{},recommendations:[]}});
     if(path.endsWith('/admin/staff-departments')&&route.request().method()==='POST'){
       const body=route.request().postDataJSON();
       if(body.code==='D001')return route.fulfill({status:409,json:{message:'Department code already exists'}});
       assert.equal(body.code,'QA-01');const row={id:'added',...body};addedDepartments.push(row);return route.fulfill({status:201,json:row})
     }
     if(path.endsWith('/admin/staff-departments'))return route.fulfill({json:Array.from({length:20},(_,i)=>({id:i===0?'synthetic-department':'dept-'+i,name:'Synthetic department '+(i+1),code:'D'+String(i+1).padStart(3,'0')})).concat(addedDepartments)});
     if(path.endsWith('/admin/department-contact-directory'))return route.fulfill({json:departmentContactEmail?[{department_id:'synthetic-department',email:departmentContactEmail,operational:true}]:[]});
     if(path.endsWith('/admin/staff-departments/synthetic-department/contact-email')&&route.request().method()==='PUT'){departmentContactEmail=route.request().postDataJSON().email;assert.equal(departmentContactEmail,'water@department.gov.in');return route.fulfill({json:{department_id:'synthetic-department',email:departmentContactEmail,operational:true}})}
     if(path.endsWith('/admin/staff-invitations')&&route.request().method()==='GET')return route.fulfill({json:issuedStaffInvitations});
     if(path.endsWith('/admin/staff-invitations')&&route.request().method()==='POST'){const body=route.request().postDataJSON();assert.equal(body.department_id,'synthetic-department');assert.equal(body.portal,'officer');assert.match(body.email,/^staff\d*@staff\.local\.org$/);const invitation={id:'synthetic-invitation-'+issuedStaffInvitations.length,email:body.email,portal:'officer',department_id:'synthetic-department',status:'pending',model:43,expires_at:new Date(Date.now()+3600000).toISOString()};issuedStaffInvitations.push(invitation);return route.fulfill({status:201,json:{id:invitation.id,invitation:'synthetic-generated-invitation-'+issuedStaffInvitations.length,portal:'officer',expires_at:new Date(Date.now()+3600000).toISOString()}})}
     if(path.endsWith('/admin/service-performance')){
      const row={department:'Water Supply',total:25,pending:15,resolved:10,overdue:5};
      const suppressed={department:'Small Sample Department',total:null,pending:null,resolved:null,overdue:null};
      const zero={department:'Zero Complaint Department',total:0,pending:0,resolved:0,overdue:0};
      // API order is based on true totals before small-sample suppression.
      return route.fulfill({json:{as_of:'2026-01-30T00:00:00Z',totals:{...row,department:''},departments:[row,suppressed,zero],months:[{month:'2026-01',total:10,on_time:5}],cells:[{lat:19.15,lon:77.35,count:10}]}});
     }
     if(path.endsWith('/admin/operations'))return route.fulfill({json:{period_start:'2026-01-01T00:00:00Z',period_end:'2026-01-30T00:00:00Z',minimum_sample:5,grievance_statuses:{},sla_statuses:{},work_orders:{},workflow_health:{completed:1},outbox_health:{published:1},audit_activity:{},stage_durations:[],policies:[],limitations:[]}});
     return route.fulfill({json:[]});
    });
    await staffPage.goto('http://127.0.0.1:3000/');
    // Seed the same one-use PKCE callback state that the portal picker stores.
    // The identity provider is mocked below; this keeps staff-enrolment acceptance
    // independent from transient public-header hydration in the browser harness.
    const staffState='s'.repeat(43),staffVerifier='v'.repeat(43);
    await staffPage.evaluate(({state,verifier,portal})=>sessionStorage.setItem('jansahayak.pkce',JSON.stringify({state,verifier,redirect:location.origin+'/',portal,created:Date.now()})),{state:staffState,verifier:staffVerifier,portal});
    await staffPage.goto('http://127.0.0.1:3000/?code=synthetic&state='+staffState);
    await staffPage.waitForURL('**/'+portal);
    await staffPage.getByRole('heading',{name:'Staff access pending'}).waitFor();
    assert.equal(await staffPage.getByText('Legacy account recovery',{exact:true}).count(),0);
    await staffPage.getByRole('heading',{name:'Activate invited staff account'}).waitFor();
    await staffPage.getByLabel('Display name').fill('Synthetic '+title);
    await staffPage.getByLabel('Staff invitation code').fill('  synthetic-invitation-code-123  ');
    await staffPage.getByRole('button',{name:'Activate staff account'}).click();
    if(portal==='officer'){
      await staffPage.getByText('Sign in with the verified email used for this invitation.',{exact:true}).waitFor();
      await staffPage.getByRole('button',{name:'Activate staff account'}).click();
    }
    await staffPage.locator('.workspace-sidebar-heading strong').getByText(heading,{exact:true}).waitFor();
    await staffPage.locator('.workspace-nav .workspace-nav-item').first().waitFor();
    if(portal==='admin'){
      await navTo(staffPage,'Overview');
      const board=staffPage.locator('.district-board');
      await board.getByRole('button',{name:/Overdue complaints/}).click();
      const rankedDepartments=board.locator('.department-performance-row');
      await rankedDepartments.nth(0).getByText('Water Supply',{exact:true}).waitFor();
      await rankedDepartments.nth(1).getByText('Small Sample Department',{exact:true}).waitFor();
      await rankedDepartments.nth(2).getByText('Zero Complaint Department',{exact:true}).waitFor();
      await rankedDepartments.nth(0).locator('summary .department-total-count strong').getByText('25',{exact:true}).waitFor();
      await rankedDepartments.nth(1).locator('summary .department-total-count strong').getByText('—',{exact:true}).waitFor();
      await rankedDepartments.nth(2).locator('summary .department-total-count strong').getByText('0',{exact:true}).waitFor();
      await rankedDepartments.nth(0).locator('summary').click();
      await board.getByText('40%',{exact:true}).waitFor();
      await board.getByText('50%',{exact:true}).waitFor();
      // Overview must reuse the same historical hotspot feed and map as Admin analytics.
      await board.getByRole('heading',{name:'Geographic hotspot overview'}).waitFor();
      await board.locator('.hotspot-map svg').waitFor();
      await board.locator('.hotspot-map').getByRole('button',{name:'Nanded · 12'}).waitFor();
      await navTo(staffPage,'Analytics');
      const analytics=staffPage.locator('.district-insights');
      const categoryCards=analytics.locator('.category-trend-card');
      await analytics.getByRole('heading',{name:'All complaint categories'}).waitFor();
      await categoryCards.count().then(count=>assert.equal(count,3));
      await categoryCards.nth(0).getByText('Irregular water supply',{exact:true}).waitFor();
      await categoryCards.nth(0).getByText('17',{exact:true}).waitFor();
      await categoryCards.nth(0).getByText('15',{exact:true}).waitFor();
      await categoryCards.nth(1).getByText('Pipeline leakage',{exact:true}).waitFor();
      await categoryCards.nth(2).getByText('Missed waste collection',{exact:true}).waitFor();
      assert.equal(await analytics.locator('.category-trend-grid').count(),1);
      assert.equal(await analytics.locator('.category-trend-card progress').count(),3);
      const history=staffPage.locator('.district-insights').filter({hasText:'Historical trends'});
      const metricGroups=history.locator('.metric-grid');
      await metricGroups.nth(0).waitFor();
      assert.equal(await metricGroups.count(),2,'Historical analytics must show both KPI groups');
      assert.equal(await metricGroups.nth(0).locator(':scope > article').count(),4,'Historical summary must show four KPI cards');
      assert.equal(await metricGroups.nth(1).locator(':scope > article').count(),3,'Citizen feedback must show three KPI cards');
      const metricStyle=await metricGroups.nth(0).locator(':scope > article').first().evaluate(el=>({
       border:getComputedStyle(el).borderTopWidth,
       radius:getComputedStyle(el).borderRadius,
       background:getComputedStyle(el).backgroundColor,
       padding:getComputedStyle(el).padding,
       direction:getComputedStyle(el).flexDirection
      }));
      assert.notEqual(metricStyle.border,'0px','KPI cards must have visible borders');
      assert.notEqual(metricStyle.radius,'0px','KPI cards must have rounded corners');
      assert.notEqual(metricStyle.background,'rgba(0, 0, 0, 0)','KPI cards must have a visible surface');
      assert.notEqual(metricStyle.padding,'0px','KPI card content must have internal spacing');
      assert.equal(metricStyle.direction,'column','KPI number and label must align vertically');
      await assertResponsive(staffPage,'Admin analytics category and KPI cards');
      await staffPage.setViewportSize({width:1280,height:844});
      await navTo(staffPage,'Overview');
      const download=staffPage.waitForEvent('download');
      await board.getByRole('button',{name:'Export CSV'}).click();
      assert.equal((await download).suggestedFilename(),'district-2026-01-30.csv');
    }
    await navTo(staffPage,'Notifications');
    await staffPage.getByRole('button',{name:'Refresh notifications'}).waitFor();
    assert.equal(await staffPage.locator('.channel-consent-panel').count(),1);
    await navTo(staffPage,'User guide');
    await staffPage.locator('.service-task-heading h2').getByText('User guide',{exact:true}).waitFor();
    assert.equal(await staffPage.locator('.channel-consent-panel').count(),0);
    assert.equal(await staffPage.getByRole('button',{name:'Refresh notifications'}).count(),0);
    await staffPage.locator('.user-guide').getByRole('heading',{name:'User guide',exact:true}).waitFor();
    assert.equal(await staffPage.locator('.workspace-nav').getByText(/^(AI monitoring|System health|Simulation|Recovery|Community publication|Advanced tools|Intelligence)$/i).count(),0);
    await navTo(staffPage,menu);
    if(portal==='admin'){
      await staffPage.getByRole('heading',{name:'Department administrators · 0/20'}).waitFor();
      assert.equal(await staffPage.getByRole('button',{name:'Invite officer',exact:true}).count(),10);
      assert.equal(await staffPage.getByRole('button',{name:'Invite department administrator',exact:true}).count(),10);
      assert.equal(await staffPage.getByRole('button',{name:'Add department email',exact:true}).count(),10);
      await staffPage.locator('summary').filter({hasText:'Add department'}).click();
      await staffPage.getByLabel('Department name',{exact:true}).fill('New Services');
      await staffPage.getByLabel('Department code',{exact:true}).fill('D001');
      await staffPage.getByRole('button',{name:'Add department',exact:true}).click();
      await staffPage.getByText('Department code already exists',{exact:true}).waitFor();
      await staffPage.getByLabel('Department code',{exact:true}).fill('QA-01');
      await staffPage.getByRole('button',{name:'Add department',exact:true}).click();
      await staffPage.getByRole('searchbox',{name:'Search',exact:true}).fill('QA-01');await staffPage.getByText('QA-01 · New Services',{exact:true}).waitFor();
      await staffPage.getByRole('searchbox',{name:'Search',exact:true}).fill('');
      await staffPage.getByRole('button',{name:'Add department email',exact:true}).first().click();
      await staffPage.getByLabel('Department contact email',{exact:true}).fill('water@department.gov.in');
      await staffPage.getByRole('button',{name:'Save department email',exact:true}).click();
      await staffPage.getByText('Department email: water@department.gov.in',{exact:true}).waitFor();
      await staffPage.getByRole('button',{name:'Invite officer',exact:true}).first().click();
      await staffPage.getByLabel('Staff email',{exact:true}).fill('staff@staff.local.org');
      await staffPage.getByRole('button',{name:'Generate invitation',exact:true}).click();
      await staffPage.getByLabel('Generated invitation code').waitFor();
      assert.equal(await staffPage.getByLabel('Generated invitation code').inputValue(),'synthetic-generated-invitation-1');
      await staffPage.getByRole('button',{name:'Hide code'}).click();
      await staffPage.getByRole('button',{name:'Invite officer',exact:true}).first().click();
      await staffPage.getByLabel('Staff email',{exact:true}).fill('staff2@staff.local.org');
      await staffPage.getByRole('button',{name:'Generate invitation',exact:true}).click();
      await staffPage.getByLabel('Generated invitation code').waitFor();
      assert.equal(issuedStaffInvitations.length,2);
      await staffPage.getByText('staff2@staff.local.org · Officer',{exact:true}).waitFor();
      await staffPage.getByRole('button',{name:'Invite officer',exact:true}).first().click();
      assert.equal(await staffPage.getByLabel('Staff email',{exact:true}).count(),0);
      assert.equal(await staffPage.getByLabel('Generated invitation code').inputValue(),'synthetic-generated-invitation-2');
      assert.equal(await staffPage.getByText('Advanced staff administration',{exact:true}).count(),0);
      await staffPage.getByRole('button',{name:'Hide code'}).click();
      assert.equal(await staffPage.getByLabel('Generated invitation code').count(),0);
    }
    if(portal!=='admin'){await navTo(staffPage,menu);await staffPage.getByText('TEST-STAFF-001',{exact:true}).waitFor();await staffPage.getByLabel('Search cases').fill('not-a-case');await staffPage.getByRole('button',{name:'Search',exact:true}).click();await staffPage.getByText('No matching cases.',{exact:true}).waitFor();await staffPage.getByLabel('Search cases').fill('TEST-STAFF');await staffPage.getByRole('button',{name:'Search',exact:true}).click();await staffPage.getByRole('button',{name:'Open case',exact:true}).click();
     try{await staffPage.locator('.case-brief').waitFor({timeout:8000})}catch(error){console.log('STAFF_CASE_DETAIL_DIAGNOSTICS',await staffPage.locator('body').innerText());throw error;}
     assert.equal(await staffPage.locator('.case-index').isVisible(),false);
     await assertResponsive(staffPage,'Case reader '+portal,[320,390,768,1280,1440]);
     await staffPage.locator('.case-reader .desk-title button').first().click();
     await staffPage.getByLabel('Search cases').waitFor();
     assert.equal(await staffPage.getByLabel('Search cases').inputValue(),'TEST-STAFF');
     await staffPage.getByRole('button',{name:'Open case',exact:true}).click();
     await staffPage.getByText('Incident relationship map',{exact:true}).first().click();
     const incident=staffPage.getByTestId('incident-map-'+portal);await incident.waitFor();assert.equal(await incident.count(),1);await incident.locator(':scope > h3').waitFor();assert.equal(await incident.locator(':scope > h3').textContent(),'Incident relationship map');await incident.locator('.incident-members').getByText('TEST-RELATED-002',{exact:true}).waitFor();
     if(portal==='department'){
       const picker=staffPage.getByLabel('Assigned officer',{exact:false}).first();
       assert.equal(await picker.locator('option[value=off2]').isDisabled(),true);
       await picker.selectOption('off1');
       await staffPage.getByLabel('Assignment reason').fill('Reviewed the evidence');
       assert.equal(await staffPage.getByRole('button',{name:'Approve and assign'}).isEnabled(),true);
       await navTo(staffPage,'Officers');
       await staffPage.getByText('assigned@staff.local.org',{exact:true}).waitFor();
       await staffPage.getByRole('button',{name:'Deactivate'}).waitFor();

       assert.equal(await staffPage.locator('.workspace-nav').getByText('Intelligence',{exact:true}).count(),0);
     }else{
       await staffPage.getByRole('button',{name:'Accept complaint',exact:true}).waitFor();
       assert.equal(await staffPage.getByRole('button',{name:'Approve and assign'}).count(),0)
     }
    }
    assert.equal(await staffPage.getByRole('link',{name:'Citizen portal'}).count(),0);
    await assertControlDensity(staffPage,'.workspace-nav button','Workspace navigation '+portal);
    await assertResponsive(staffPage,'Staff portal '+portal);
    await staffPage.setViewportSize({width:390,height:844});
    await navTo(staffPage,'User guide');
    await staffPage.locator('.user-guide').waitFor();
    await assertResponsive(staffPage,'Staff guide '+portal,[320,390,768]);
    await staffPage.setViewportSize({width:390,height:844});
    await staffPage.getByRole('combobox',{name:'Language'}).selectOption('gu');
    await staffPage.locator('.m45-account-menu summary').click();
    await staffPage.getByRole('button',{name:'સાઇન આઉટ',exact:true}).waitFor({state:'visible'});
    await staffPage.getByRole('combobox',{name:'ભાષા'}).selectOption('te');
    await staffPage.getByRole('button',{name:'నిష్క్రమించండి',exact:true}).waitFor({state:'visible'});
    await staffPage.getByRole('combobox',{name:'భాష'}).selectOption('en');
   }finally{await context.close()}
  }
  console.log('Browser anonymous, callback, citizen role isolation and 401 session clearing checks passed');
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});

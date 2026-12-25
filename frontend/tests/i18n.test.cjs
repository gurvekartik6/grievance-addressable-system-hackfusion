const test=require('node:test');const assert=require('node:assert/strict');const {tr}=require('../lib/i18n.ts');
test('three languages and safe fallback',()=>{assert.equal(tr('en','Notifications'),'Notifications');assert.notEqual(tr('hi','Notifications'),'Notifications');assert.notEqual(tr('mr','Notifications'),'Notifications');assert.equal(tr('mr','unknown'),'अज्ञात');assert.equal(tr('mr','unmapped-test-key'),'unmapped-test-key')});

test('staff and Gemini translations',()=>{for(const key of ['Staff invitations','Invitation history','Generate invitation','Add staff email','Add department email','Update department email','Department contact email','Save department email','Staff role','Staff access','Pending staff invitations','Department administrator invitation pending','Staff email not recorded','Invitation code issued; it is shown only once.','Set one contact email for each department, then add staff accounts separately. You can invite multiple officers; each invitation is bound to that staff member email and department.','Each department invitation is bound to its verified email and department. Staff sign in first, then redeem the single-use code once.','Run Gemini assessment','Live operational intelligence','assignment pending'])for(const lang of ['hi','mr','gu','te'])assert.notEqual(tr(lang,key),key)});

test('public navigation and help are localized',()=>{for(const key of ['Features','Register a grievance','Frequently asked questions','Privacy and safe use','Choose your portal','Track your grievance'])for(const lang of ['hi','mr'])assert.notEqual(tr(lang,key),key)});

test('civic service labels and configured category names are localized',()=>{for(const key of ['Quick services','Suggest category','Your concerns. Our shared responsibility.','Potholes / damaged roads','Water Supply Department','Confidential medical-service access concern','Civic grievance management platform'])for(const lang of ['hi','mr'])assert.notEqual(tr(lang,key),key)});

test('regional citizen labels and rural-service quote are translated',()=>{for(const lang of ['gu','te'])for(const key of ['Register a grievance','Description','Locality','Confirm registration','Every concern deserves to be heard.','Potholes / damaged roads'])assert.notEqual(tr(lang,key),key)});

test('regional staff and public guidance translations',()=>{for(const lang of ['gu','te'])for(const key of ['Staff invitations','Generate invitation','Run Gemini assessment','Live operational intelligence','Review status','Work orders','Water Supply Department','Human review queue','How do I register a complaint?','Historical retrieval and execution details are suppressed for protected cases.'])assert.notEqual(tr(lang,key),key)});

test('provider failures have safe localized labels',()=>{for(const lang of ['hi','mr','gu','te'])for(const key of ['quota exceeded','model unavailable','authentication failed','invalid response'])assert.notEqual(tr(lang,key),key)});

test('project-specific support copy is localized',()=>{for(const lang of ['hi','mr','gu','te'])for(const key of ['What is JanSahayak AI?','Portal assistance','Grievance assistance','Evaluation deployment · Use sample information only.'])assert.notEqual(tr(lang,key),key)});

const {guideLabels,guideRoles,guideCopy}=require('../lib/guide.ts');
test('four complete role guides in five supported languages',()=>{assert.equal(guideRoles.length,4);for(const role of guideRoles){assert.equal(role.steps.length,5);for(const row of [role.title,...role.steps.flat(),...Object.values(guideLabels)]){assert.equal(row.length,5);for(const lang of ['en','hi','mr','gu','te']){assert.ok(guideCopy(lang,row).trim());if(lang!=='en')assert.notEqual(guideCopy(lang,row),row[0]);}}}for(const lang of ['hi','mr','gu','te'])assert.notEqual(tr(lang,'User guide'),'User guide');});

test('regional locale tags resolve to their base language',()=>{for(const [locale,language] of [['mr-IN','mr'],['mr_in','mr'],['hi-IN','hi'],['gu-IN','gu'],['te-IN','te']]){assert.equal(tr(locale,'Notifications'),tr(language,'Notifications'));assert.notEqual(tr(locale,'Notifications'),'Notifications')}});
test('translation keys are normalized without losing the original fallback',()=>{assert.equal(tr('mr',' notifications '),tr('mr','Notifications'));assert.equal(tr('gu-IN',' REGISTER '),tr('gu','Register'));assert.equal(tr('te-IN','unmapped-key'),'unmapped-key')});

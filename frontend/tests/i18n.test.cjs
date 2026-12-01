const test=require('node:test');const assert=require('node:assert/strict');const {tr}=require('../lib/i18n.ts');
test('three languages and safe fallback',()=>{assert.equal(tr('en','Notifications'),'Notifications');assert.notEqual(tr('hi','Notifications'),'Notifications');assert.notEqual(tr('mr','Notifications'),'Notifications');assert.equal(tr('mr','unknown'),'अज्ञात');assert.equal(tr('mr','unmapped-test-key'),'unmapped-test-key')});

test('staff and Gemini translations',()=>{for(const key of ['Staff invitations','Generate invitation','Run Gemini assessment','Live operational intelligence','assignment pending'])for(const lang of ['hi','mr'])assert.notEqual(tr(lang,key),key)});

test('public navigation and help are localized',()=>{for(const key of ['Features','Register a grievance','Frequently asked questions','Privacy and safe use','Choose your portal','Track your grievance'])for(const lang of ['hi','mr'])assert.notEqual(tr(lang,key),key)});

test('civic service labels and configured category names are localized',()=>{for(const key of ['Quick services','Suggest category','Your concerns. Our shared responsibility.','Potholes / damaged roads','Water Supply Department','Confidential medical-service access concern','Independent student-developed HackFusion project'])for(const lang of ['hi','mr'])assert.notEqual(tr(lang,key),key)});

test('regional citizen labels and rural-service quote are translated',()=>{for(const lang of ['gu','te'])for(const key of ['Register a grievance','Description','Locality','Confirm registration','Every concern deserves to be heard.','Potholes / damaged roads'])assert.notEqual(tr(lang,key),key)});

test('regional staff and public guidance translations',()=>{for(const lang of ['gu','te'])for(const key of ['Staff invitations','Generate invitation','Run Gemini assessment','Live operational intelligence','Review status','Work orders','Water Supply Department','Human review queue','How do I register a complaint?','Historical retrieval and execution details are suppressed for protected cases.'])assert.notEqual(tr(lang,key),key)});

test('provider failures have safe localized labels',()=>{for(const lang of ['hi','mr','gu','te'])for(const key of ['quota exceeded','model unavailable','authentication failed','invalid response'])assert.notEqual(tr(lang,key),key)});

test('project-specific support copy is localized',()=>{for(const lang of ['hi','mr','gu','te'])for(const key of ['What is JanSahayak AI?','Portal assistance','Grievance assistance','Civic grievance demonstration platform · Use fictional information only.'])assert.notEqual(tr(lang,key),key)});

const test=require('node:test');const assert=require('node:assert/strict');const {tr}=require('../lib/i18n.ts');
test('three languages and safe fallback',()=>{assert.equal(tr('en','Notifications'),'Notifications');assert.notEqual(tr('hi','Notifications'),'Notifications');assert.notEqual(tr('mr','Notifications'),'Notifications');assert.equal(tr('mr','unknown'),'unknown')});

test('staff and Gemini translations',()=>{for(const key of ['Staff invitations','Generate invitation','Run Gemini assessment','Live operational intelligence','assignment pending'])for(const lang of ['hi','mr'])assert.notEqual(tr(lang,key),key)});

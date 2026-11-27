const test=require('node:test');const assert=require('node:assert/strict');const {tr}=require('../lib/i18n.ts');
test('three languages and safe fallback',()=>{assert.equal(tr('en','Notifications'),'Notifications');assert.notEqual(tr('hi','Notifications'),'Notifications');assert.notEqual(tr('mr','Notifications'),'Notifications');assert.equal(tr('mr','unknown'),'unknown')});

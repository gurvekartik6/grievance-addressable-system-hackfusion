'use client';
import dynamic from 'next/dynamic';
import {useState} from 'react';
import {type Report} from '../lib/api';
import {tr} from '../lib/i18n';

import {WorkspaceFrame,useWorkspaceController,Panel,ResultDetails,type WorkspaceProps} from './workspace-shared';
import DistrictOverview from './district-overview';
import {AssistedHelpdesk} from './civic-access';
import Disputes from './role-summary';
const StaffEmail=dynamic(()=>import('./staff-email'),{loading:()=> <div className="civic-skeleton" aria-busy="true"><span/><span/></div>});
import {KnowledgeGraph} from './civic-visuals';
import {HistoryExplorer,EarlyWarning} from './district-insights';
import PolicyManagement from './policy-management';
type AdminGrievancePage = {
 items: {
  reference:string;
  title:string|null;
  category:string;
  department:string|null;
  status:string;
  priority:string;
  submitted_at:string|null;
  due_at:string|null;
  protected:boolean;
 }[];
 total:number;
 limit:number;
 offset:number;
};
function printPassport(value:unknown,lang:string){
 if(!value||typeof value!=='object')return;
 const data=value as Record<string,unknown>;
 const popup=window.open('','_blank');
 if(!popup){window.alert(tr(lang,'Allow pop-ups to print the decision passport.'));return}
 popup.opener=null;
 const doc=popup.document;
 doc.title='JanSahayak AI - Decision Passport';
 doc.documentElement.lang=lang;
 const style=doc.createElement('style');
 style.textContent='@page{size:A4;margin:18mm}*{box-sizing:bo¶»§q«^
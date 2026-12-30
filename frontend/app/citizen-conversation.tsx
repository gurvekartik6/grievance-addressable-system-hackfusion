'use client';
import {useState,useRef,useEffect,type FormEvent} from 'react';
import {request,ApiError,errorMessage,synthesizeVoice,type Category,type Draft,type Fields} from '../lib/api';
import {tr} from '../lib/i18n';
import PrivateDraft from './private-draft';
import {RegistrationEvidence,emptySite,hasSite,validSite} from './registration-evidence';
import VoiceInput from './voice-input';
import {Feedback} from './feedback';
import {usePwa} from './pwa-provider';

type Candidate={id:string;name:string;department:string;sla_days:number;protected:boolean};
type Advisory={locality?:string;locality_source?:string;department?:string|null;sla_days?:number|null;priority?:string|null;urgency?:string;protected?:boolean;affected_population?:{count:number;unit_as_reported:string}|null;duration_as_reported?:string|null};
type Assistance={candidates:Candidate[];structured_draft?:Advisory;ai_provider?:string;ai_model?:string;provider_status?:string};
type Receipt={tracking_reference:string;status:string;grievance_id:string};
type Stage='issue'|'place'|'name'|'category'|'review'|'done';
const empty:Fields={description:'',locality_reference:'',category_candidate:''};
const fieldKeys=['description','locality_reference','category_candidate'] as const;
const sameFields=(a:Fields,b:Fields)=>fieldKeys.every(k=>(a[k]||'')===(b[k]||''));
const payload=(fields:Fields)=>({description:fields.description||null,locality_reference:fields.locality_reference||null,category_candidate:fields.category_cand¶»§q«^
'use client';

import {useCallback,useEffect,useState,type ChangeEvent,type FormEvent} from 'react';
import {request} from '../lib/api';
import {tr} from '../lib/i18n';
import {Panel,type WorkspaceProps} from './workspace-shared';

type Release={version:string;status:string;effective_from:string|null;effective_until:string|null};
type ApiFailure={detail?:unknown;message?:string};

function readableError(value:unknown):string{
 if(value instanceof Error)return value.message;
 if(value&&typeof value==='object'){
  const item=value as ApiFailure;
  if(typeof item.detail==='string')return item.detail;
  if(Array.isArray(item.detail))return item.detail.map(x=>typeof x==='object'&&x&&'msg' in x?String((x as {msg:unknown}).msg):String(x)).join('; ');
  if(typeof item.message==='string')return item.message;
 }
 return 'The request could not be completed. Please retry.';
}

export default function PolicyManagement({token,lang}:WorkspaceProps){
 const [releases,setReleases]=useState<Release[]>([]);
 const [version,setVersion]=useState('V2');
 const [archive,setArchive]=useState<File|null>(null);
 const [loading,setLoading]=useState(true);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [notice,setNotice]=useState('');
 const [confirmVersion,setConfirmVersion]=useState('');
 const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';

 const refresh=useCallback(async()=>{
  setLoading(true);setError('');
  try{setReleases(await reques¶»§q«^
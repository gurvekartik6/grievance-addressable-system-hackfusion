'use client';
import {useEffect,useState} from 'react';
import Link from 'next/link';
import {tr} from '../lib/i18n';
export default function ErrorPage({reset}:{error:Error & {digest?:string};reset:()=>void}){const [lang,L]=useState('en');useEffect(()=>{L(localStorage.getItem('jansahayak.language')||'en')},[]);return <main className="civic-route-state" role="alert"><h1>{tr(lang,'Something went wrong.')}</h1><p>{tr(lang,'Service temporarily unavailable. Try again later.')}</p><button type="button" onClick={reset}>{tr(lang,'Try again')}</button> <Link href="/">{tr(lang,'Home')}</Link></main>}

'use client';
import Link from 'next/link';
import {useEffect,useState} from 'react';
import {tr} from '../lib/i18n';
export default function ErrorPage({reset}:{error:Error&{digest?:string};reset:()=>void}){
 const [lang,L]=useState('en');useEffect(()=>{try{L(localStorage.getItem('jansahayak.language')||'en')}catch{}},[]);
 return <main className="experience-error"><section><h1>{tr(lang,'Something went wrong')}</h1><p>{tr(lang,'Service temporarily unavailable. Try again later.')}</p><button onClick={reset}>{tr(lang,'Try again')}</button><Link href="/">{tr(lang,'Home')}</Link></section></main>
}

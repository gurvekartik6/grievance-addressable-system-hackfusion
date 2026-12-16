'use client';
import Link from 'next/link';
import {useEffect,useState} from 'react';
import {tr} from '../lib/i18n';
export default function NotFound(){const [lang,L]=useState('en');useEffect(()=>{try{L(localStorage.getItem('jansahayak.language')||'en')}catch{}},[]);return <main className="experience-error"><section><h1>{tr(lang,'Page not found')}</h1><p>{tr(lang,'The page you requested is unavailable.')}</p><Link href="/">{tr(lang,'Return home')}</Link><p><Link href="/faq">{tr(lang,'Help & FAQ')}</Link></p></section></main>}

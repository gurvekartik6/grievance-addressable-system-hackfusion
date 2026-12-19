import type {ReactNode} from 'react';
import {tr} from '../lib/i18n';
import CivicIllustration from './civic-illustration';
export default function AuthShell({lang,role,children}:{lang:string;role:string;children:ReactNode}){
 return <div className="experience-auth"><div className="auth-intro"><CivicIllustration/><small>{tr(lang,'Evaluation deployment · Use sample information only.')}</small></div><section className="auth-form"><span className="auth-role">{role}</span><h2>{tr(lang,'Sign in to JanSahayak')}</h2>{children}</section></div>
}

import type { ReactNode } from 'react';
import '../styles/style.css';
import '../styles/responsive.css';
import '../styles/service-design.css';
import '../styles/experience.css';
import '../styles/control-density.css';
import '../styles/workspace-final.css';
import '../styles/staff-desk.css';
import '../styles/insights.css';
import '../styles/m45.css';
import '../styles/refinement.css';
import '../styles/civic.css';
import '../styles/premium-system.css';
import '../styles/workspace-architecture.css';
import '../styles/signature-experience.css';
import '../styles/workspace-experience.css';
import '../styles/citizen-portal.css';
import '../styles/workspace-hardening.css';
import '../styles/workspace-quality.css';
import {SessionProvider} from './session';
import {ToastProvider} from './toast';
import {PwaProvider} from './pwa-provider';
export const metadata = { title: 'JanSahayak AI', description: 'Public grievance services', manifest:'/manifest.webmanifest', icons:{icon:'/pwa/icon-192.png',apple:'/pwa/icon-192.png'}, appleWebApp:{capable:true,title:'JanSahayak AI',statusBarStyle:'default' as const} };
export const viewport={themeColor:'#087e78'};
export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body><PwaProvider><ToastProvider><SessionProvider>{children}</SessionProvider></ToastProvider></PwaProvider></body></html>;
}

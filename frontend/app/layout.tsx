import type { ReactNode } from 'react';
import '../styles/design-foundation.css';
import '../styles/workspace-components.css';
import '../styles/civic-components.css';
import '../styles/workspace-pages.css';
import '../styles/visual-refresh.css';
import '../styles/workspace-shell-polish.css';
import '../styles/geographic-map.css';
import {SessionProvider} from './session';
import {ToastProvider} from './toast';
import {PwaProvider} from './pwa-provider';
export const metadata = { title: 'JanSahayak AI', description: 'Public grievance services', manifest:'/manifest.webmanifest', icons:{icon:'/pwa/icon-192.png',apple:'/pwa/icon-192.png'}, appleWebApp:{capable:true,title:'JanSahayak AI',statusBarStyle:'default' as const} };
export const viewport={themeColor:'#123d32'};
export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body><PwaProvider><ToastProvider><SessionProvider>{children}</SessionProvider></ToastProvider></PwaProvider></body></html>;
}

import type { ReactNode } from 'react';
import '../styles/style.css';
import '../styles/responsive.css';
import '../styles/service-design.css';
import '../styles/experience.css';
import '../styles/control-density.css';
import '../styles/workspace-final.css';
import {SessionProvider} from './session';
import {ToastProvider} from './toast';
export const metadata = { title: 'JanSahayak AI', description: 'Public grievance services' };
export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body><ToastProvider><SessionProvider>{children}</SessionProvider></ToastProvider></body></html>;
}

import type { ReactNode } from 'react';
import './style.css';
import './responsive.css';
import './service-design.css';
import './experience.css';
import './control-density.css';
import {SessionProvider} from './session';
import {ToastProvider} from './toast';
export const metadata = { title: 'JanSahayak AI', description: 'Public grievance services' };
export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body><ToastProvider><SessionProvider>{children}</SessionProvider></ToastProvider></body></html>;
}

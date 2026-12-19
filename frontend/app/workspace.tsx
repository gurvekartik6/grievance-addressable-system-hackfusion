'use client';
import { useState, useEffect, useRef } from 'react';
import { request, errorMessage } from '../lib/api';
import { tr } from '../lib/i18n';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { beginLogin, loginEnabled, providerLogout, type Portal } from '../lib/login';
import { useSession } from './session';
import { Feedback } from './feedback';
import { PwaNotice, usePwa } from './pwa-provider';
import DemoLogin from './demo-login';
import Preferences from './preferences';
import AuthShell from './auth-shell';
import dynamic from 'next/dynamic';
import { ServiceCard as Panel } from './service-ui';
import type { Lang, WorkspaceProps } from './workspace-shared';

// Load the selected authorized role rather than every workspace on sign-in.
function RoleLoading() {
  const [lang, setLang] = useState<Lang>('en');
  useEffect(() => {
    const value = document.documentElement.lang;
    if (['en', 'hi', 'mr', 'gu', 'te'].includes(value)) setLang(value as Lang);
  }, []);
  return <Feedback busy lang={lang} label="Loading page…" />;
}
const SpecialistWorkspace = dynamic(()=>import('./specialist-workspace'), {loading: RoleLoading});
const controllers = [
  dynamic<WorkspaceProps>(() => import('./citizen-workspace'), { loading: RoleLoading }),
  dynamic<WorkspaceProps>(() => import('./reviewer-workspace'), { loading: RoleLoading }),
  dynamic<WorkspaceProps>(() => import('./department-workspace'), { loading: RoleLoading }),
  dynamic<WorkspaceProps>(() => import('./admin-workspace'), { loading: RoleLoading }),
];
const words = {
  en: [
    'Citizen portal',
    'Officer workspace',
    'Department coordination',
    'District analytics',
    'Start complaint',
    'Description',
    'Locality',
    'Category',
    'Save draft',
    'Confirm registration',
    'My grievances',
    'Profile name',
    'Save profile',
    'Select category',
    'Review the saved draft',
    'I confirm these details',
    'Tracking reference',
    'Find grievance',
  ],
  hi: [
    'नागरिक पोर्टल',
    'अधिकारी कार्यक्षेत्र',
    'विभाग समन्वय',
    'जिला विश्लेषण',
    'शिकायत शुरू करें',
    'विवरण',
    'स्थान',
    'श्रेणी',
    'मसौदा सहेजें',
    'पंजीकरण की पुष्टि',
    'मेरी शिकायतें',
    'नाम',
    'प्रोफ़ाइल सहेजें',
    'श्रेणी चुनें',
    'मसौदे की समीक्षा करें',
    'मैं इन विवरणों की पुष्टि करता हूँ',
    'ट्रैकिंग संदर्भ',
    'शिकायत खोजें',
  ],
  mr: [
    'नागरिक पोर्टल',
    'अधिकारी कार्यक्षेत्र',
    'विभाग समन्वय',
    'जिल्हा विश्लेषण',
    'तक्रार सुरू करा',
    'वर्णन',
    'ठिकाण',
    'श्रेणी',
    'मसुदा जतन करा',
    'नोंदणीची पुष्टी',
    'माझ्या तक्रारी',
    'नाव',
    'प्रोफाइल जतन करा',
    'श्रेणी निवडा',
    'मसुदा तपासा',
    'मी या तपशीलांची पुष्टी करतो',
    'ट्रॅकिंग संदर्भ',
    'तक्रार शोधा',
  ],
};
export default function Home({ route }: { route?: number }) {
  const [lang, L] = useState<Lang>('en'),
    [token, T] = useState(''),
    [error, ERR] = useState(''),
    [invitation, Invitation] = useState(''),
    [staffName, StaffName] = useState(''),
    [enrolling, Enrolling] = useState(false),
    [signing, Signing] = useState(false);
  const authPending = useRef(false);
  const w = lang === 'gu' || lang === 'te' ? words.en.map((key) => tr(lang, key)) : words[lang];
  const {
    session,
    sessionEpoch,
    setSession: S,
    access,
    setAccess: A,
    loginError,
    checking,
    endSession,
  } = useSession();
  useEffect(() => {
    Invitation('');
    StaffName('');
    ERR('');
  }, [sessionEpoch, route]);
  const RoleWorkspace = controllers[route ?? 0];
  const { online } = usePwa();
  const paths = ['citizen', 'officer', 'department', 'admin'];
  const router = useRouter();
  const specialist = !!(access.reviewer||access.monitor||access.helpdesk);
  const specialView = specialist && (route===undefined || !access[paths[route]]);
  const specialistTitle = tr(lang,access.reviewer?'Independent review':access.monitor?'System health':'Assisted registration');
  useEffect(() => {
    if (session && !specialist && route === undefined) {
      const target = ['admin', 'department', 'officer', 'citizen'].find((p) => access[p]);
      if (target) router.replace('/' + target);
    }
  }, [session, access, route, router, specialist]);
  useEffect(() => {
    try {
      const saved = localStorage.getItem('jansahayak.language');
      if (saved === 'en' || saved === 'hi' || saved === 'mr' || saved === 'gu' || saved === 'te')
        L(saved);
    } catch {}
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  useEffect(() => {
    if (route === 0) {
      const v = new URLSearchParams(window.location.search).get('view');
      if (v === 'tracking' || v === 'register' || v === 'chat') {
        try {
          sessionStorage.setItem('jansahayak.citizen-view', v);
        } catch {}
      }
    }
  }, [route]);
  const logout = () => {
    Invitation('');
    StaffName('');
    T('');
    const clearing = endSession();
    try {
      localStorage.setItem('jansahayak.logout', crypto.randomUUID());
    } catch {}
    return clearing;
  };
  async function signIn(signup = false, renewal = false) {
    if (authPending.current) return;
    authPending.current = true;
    Signing(true);
    ERR('');
    try {
      await beginLogin((paths[route ?? 0] || 'citizen') as Portal, signup, renewal);
    } catch {
      ERR(signup ? 'Registration unavailable' : 'Login unavailable');
      Signing(false);
      authPending.current = false;
    }
  }

  return (
    <div className="civic-workspace" lang={lang}>
      <a className="skip" href="#workspace-content">
        {tr(lang, 'Skip to content')}
      </a>
      <header className="civic-workspace-header">
        <Link prefetch={false} href="/" className="civic-brand">
          <span className="civic-emblem" aria-hidden="true">
            <svg
              viewBox="0 0 40 40"
              width="30"
              height="30"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
            >
              <path d="M5 15 20 6l15 9H5Zm4 4h4v13H9zm9 0h4v13h-4zm9 0h4v13h-4zM5 35h30" />
            </svg>
          </span>
          <span className="brand">
            JanSahayak <b>AI</b>
            <small>{tr(lang, 'Public Grievance Redressal System')}</small>
          </span>
        </Link>
        <div className="civic-header-tools">

          <select
            aria-label={tr(lang, 'Language')}
            value={lang}
            onChange={(e) => {
              L(e.target.value as Lang);
              try {
                localStorage.setItem('jansahayak.language', e.target.value);
              } catch {}
            }}
          >
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
            <option value="mr">मराठी</option>
            <option value="gu">ગુજરાતી</option>
            <option value="te">తెలుగు</option>
          </select>
          <details className="m45-account-menu"><summary>{tr(lang, "Menu")}</summary><div className="m45-menu-panel"><Link href="/how-it-works#portal-guides">{tr(lang,"User guide")}</Link><Link href="/faq">{tr(lang,"Help & FAQ")}</Link><Preferences lang={lang} />
          {session && loginEnabled && process.env.NEXT_PUBLIC_ISOLATED_DEMO !== 'true' && (
            <button
              type="button"
              disabled={signing}
              onClick={() => {
                if (window.confirm(tr(lang, 'Renew session? Save unsaved work first.')))
                  void signIn(false, true);
              }}
            >
              {tr(lang, 'Renew session')}
            </button>
          )}
          {session && (
            <button
              type="button"
              onClick={() => {
                void logout().then(() => providerLogout());
              }}
            >
              {tr(lang, 'Sign out')}
            </button>
          )}
          </div></details>
        </div>
      </header>
      <PwaNotice lang={lang} />
      <main id="workspace-content" tabIndex={-1}>
        <div className="civic-pagebar">
          <div>
            <div className="civic-breadcrumb">
              <Link prefetch={false} href="/">
                {tr(lang, 'Home')}
              </Link>
              <span aria-hidden="true"> / </span>
              <span>{route === undefined ? tr(lang, 'My workspace') : w[route]}</span>
            </div>
            <h1>{specialView ? specialistTitle : route === undefined ? tr(lang, 'Public grievance services') : w[route]}</h1>
          </div>
          {session && (specialist || paths.filter((p) => access[p]).length > 1) && (
            <nav aria-label={tr(lang, 'Choose your portal')}>
              {specialist&&!specialView&&<Link href="/workspaces">{specialistTitle}</Link>}
              {paths.map(
                (p, i) =>
                  access[p] &&
                  i !== route && (
                    <Link prefetch={false} key={p} href={'/' + p}>
                      {w[i]}
                    </Link>
                  ),
              )}
            </nav>
          )}
        </div>
        {!session ? (
          <AuthShell lang={lang} role={route === undefined ? tr(lang, 'My workspace') : w[route]}>
            <p>{tr(lang, 'Sign in to access your authorized services.')}</p>
            <DemoLogin lang={lang} />
            {loginEnabled && (
              <button disabled={!online || checking || signing} onClick={() => void signIn()}>
                {tr(lang, 'Sign in')}
              </button>
            )}
            {loginEnabled && (
              <button disabled={!online || checking || signing} onClick={() => void signIn(true)}>
                {tr(lang, 'Create account')}
              </button>
            )}
            {process.env.NODE_ENV !== 'production' && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  const candidate = token.trim();
                  T('');
                  ERR('');
                  try {
                    const grants = await request<Record<string, boolean>>(
                      candidate,
                      '/workspace/access',
                    );
                    A(grants);
                    S(candidate);
                  } catch {
                    ERR(tr(lang, 'Access denied or service unavailable'));
                  }
                }}
              >
                <label>
                  {tr(lang, 'Access token')}
                  <input
                    type="password"
                    autoComplete="off"
                    required
                    value={token}
                    onChange={(e) => T(e.target.value)}
                  />
                </label>
                <button>{tr(lang, 'Connect')}</button>
              </form>
            )}
            <Feedback
              busy={checking || signing}
              label="Signing in securely…"
              lang={lang}
              message={error || loginError}
              error
            />
          </AuthShell>
        ) : (
          <>
            {specialView ? <SpecialistWorkspace key={sessionEpoch+':'+[access.reviewer,access.monitor,access.helpdesk].join('-')} access={access} token={session} lang={lang} w={w} logout={logout}/> : route === undefined ? (
              <p role="status">
                {tr(
                  lang,
                  Object.values(access).some(Boolean)
                    ? 'Opening your dashboard…'
                    : 'No dashboard permissions assigned. Contact your administrator.',
                )}
              </p>
            ) : access[paths[route]] ? (
              <RoleWorkspace
                key={sessionEpoch + ':' + route}
                token={session}
                lang={lang}
                w={w}
                logout={logout}
              />
            ) : !Object.values(access).some(Boolean) ? (
              <Panel title={tr(lang, 'Staff access pending')}>
                <p>{tr(lang, 'No dashboard permissions assigned. Contact your administrator.')}</p>
              </Panel>
            ) : route !== 0 ? (
              <Panel title={tr(lang, 'Staff access pending')}>
                <p>
                  {tr(
                    lang,
                    'Sign in with your administrator-approved verified email. Contact your administrator if access is missing.',
                  )}
                </p>
                <h3>{tr(lang, 'Activate invited staff account')}</h3>
                <p>
                  {tr(
                    lang,
                    'Use your separate staff account and enter the invitation code provided by your administrator. Registration does not grant staff permissions.',
                  )}
                </p>
                {route !== 3 && (
                  <nav>
                    <Link href={route === 1 ? '/department' : '/officer'}>
                      {tr(lang, route === 1 ? 'Department administrator' : 'Officer')}
                    </Link>
                  </nav>
                )}
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (authPending.current) return;
                    authPending.current = true;
                    Enrolling(true);
                    ERR('');
                    try {
                      await request(session, '/workspace/enroll', 'POST', {
                        portal: paths[route],
                        invitation: invitation.trim(),
                        display_name: staffName.trim(),
                      });
                      Invitation('');
                      StaffName('');
                      try {
                        A(await request<Record<string, boolean>>(session, '/workspace/access'));
                      } catch {
                        ERR(
                          'An action was saved, but a later request failed. Refresh before retrying.',
                        );
                      }
                    } catch (e) {
                      ERR(errorMessage(e));
                    } finally {
                      authPending.current = false;
                      Enrolling(false);
                    }
                  }}
                >
                  <label>
                    {tr(lang, 'Display name')}
                    <input
                      required
                      maxLength={160}
                      value={staffName}
                      onChange={(e) => StaffName(e.target.value)}
                    />
                  </label>
                  <label>
                    {tr(lang, 'Staff invitation code')}
                    <input
                      type="password"
                      autoComplete="off"
                      required
                      minLength={24}
                      maxLength={128}
                      value={invitation}
                      onChange={(e) => Invitation(e.target.value.trim())}
                    />
                  </label>
                  <button
                    disabled={enrolling || !staffName.trim() || invitation.trim().length < 24}
                  >
                    {tr(lang, 'Activate staff account')}
                  </button>
                </form>
                <Feedback
                  busy={enrolling}
                  label="Activating staff account…"
                  lang={lang}
                  message={error}
                  error
                />
              </Panel>
            ) : (
              <p role="alert">{tr(lang, 'Access denied or service unavailable')}</p>
            )}
          </>
        )}
      </main>
    </div>
  );
}

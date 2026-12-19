# Responsive design report

The final Next.js production build ran on loopback in headless Chromium. Each row below was checked at 320×568, 375×667, 430×932, 768×1024, 1024×1366, 1280×720, 1366×768, 1440×900 and 1920×1080 CSS pixels.

| Context | Screen | HTTP or session | Width checks | axe checks |
|---|---|---|---|---|
| Public | / | 200 | 9/9 | 2/2 |
| Public | /about | 200 | 9/9 | 2/2 |
| Public | /features | 200 | 9/9 | 2/2 |
| Public | /how-it-works | 200 | 9/9 | 2/2 |
| Public | /faq | 200 | 9/9 | 2/2 |
| Public | /privacy | 200 | 9/9 | 2/2 |
| Public | /contact | 200 | 9/9 | 2/2 |
| Public | /track | 200 | 9/9 | 2/2 |
| Public | /workspaces | 200 | 9/9 | 2/2 |
| Public | /citizen | 200 | 9/9 | 2/2 |
| Public | /admin | 200 | 9/9 | 2/2 |
| Public | /department | 200 | 9/9 | 2/2 |
| Public | /officer | 200 | 9/9 | 2/2 |
| Public | /pwa/guide.html | 200 | 9/9 | 2/2 |
| Public | /missing-page | 404 | 9/9 | 2/2 |
| admin | Operations | Signed in | 9/9 | 2/2 |
| admin | Staff accounts | Signed in | 9/9 | 2/2 |
| admin | Disputes | Signed in | 9/9 | 2/2 |
| admin | Assisted registration | Signed in | 9/9 | 2/2 |
| admin | Notifications | Signed in | 9/9 | 2/2 |
| admin | User guide | Signed in | 9/9 | 2/2 |
| admin | Overview | Signed in | 9/9 | 2/2 |
| admin | DevOps & System Health | Signed in | 9/9 | 2/2 |
| admin | Analytics | Signed in | 9/9 | 2/2 |
| admin | Simulation | Signed in | 9/9 | 2/2 |
| admin | Recovery | Signed in | 9/9 | 2/2 |
| citizen | Chat | Signed in | 9/9 | 2/2 |
| citizen | Tracking | Signed in | 9/9 | 2/2 |
| citizen | Register | Signed in | 9/9 | 2/2 |
| citizen | Community incidents | Signed in | 9/9 | 2/2 |
| citizen | Site evidence | Signed in | 9/9 | 2/2 |
| citizen | Notifications | Signed in | 9/9 | 2/2 |
| citizen | Profile | Signed in | 9/9 | 2/2 |
| citizen | User guide | Signed in | 9/9 | 2/2 |
| citizen | Overview | Signed in | 9/9 | 2/2 |
| citizen | Helpdesk consent | Signed in | 9/9 | 2/2 |
| department | Queue | Signed in | 9/9 | 2/2 |
| department | Officers | Signed in | 9/9 | 2/2 |
| department | Coordination | Signed in | 9/9 | 2/2 |
| department | Notifications | Signed in | 9/9 | 2/2 |
| department | User guide | Signed in | 9/9 | 2/2 |
| department | Intelligence | Signed in | 9/9 | 2/2 |
| department | Jurisdiction transfers | Signed in | 9/9 | 2/2 |
| department | Community publication | Signed in | 9/9 | 2/2 |
| department | Site evidence | Signed in | 9/9 | 2/2 |
| officer | Queue | Signed in | 9/9 | 2/2 |
| officer | Site evidence | Signed in | 9/9 | 2/2 |
| officer | Notifications | Signed in | 9/9 | 2/2 |
| officer | User guide | Signed in | 9/9 | 2/2 |

441 document width checks passed. The authenticated harness tolerates one pixel of rounding. The missing route generated the expected 404. No other console or page errors were observed in these samples. axe-core found no violations in 98 scans using WCAG 2.0 and 2.1 A/AA tags at widths 320 and 1280. This does not establish conformance. Individual dialogs, long translated records, non-empty queues, hardware keyboards, screen readers, Safari, Firefox and real phones need separate coverage.

Four isolated accounts used the real local FastAPI login and Next session endpoint. Playwright forwarded requests from the CI API origin to the loopback service. The admin run applied C003, reset filters, opened a geographic group and loaded the aggregate report. A simulated outage with two additional staff produced the expected seven-day queue of 176. The separate browser regression uses fixture responses for deterministic session failure tests. The PWA test checks offline behavior separately.

Reproduce with the production build configured for https://api.example.test/api/v1 and Playwright, Chromium and axe-core available to Node. Start Next on 127.0.0.1 port 3000 and the isolated API on 127.0.0.1 port 8000. Run the scripts from frontend with a private seed CSV outside the checkout. Never supply real account credentials.

```sh
node tests/audit-public.cjs /tmp/public-results.json
DEMO_CSV=/path/to/private-seed.csv node tests/audit-roles.cjs /tmp/roles-results.json
```

The populated department Intelligence view initially had six low-contrast numbers. All nine widths were checked again after the color change. For a synthetic chat submission, run RUN_ISOLATED_ACCEPTANCE=1 DEMO_CSV=/path/to/private-seed.csv node tests/audit-chat.cjs against the same disposable local services. It checks the voice consent path or unsupported fallback, then creates one test case and requires a tracking reference.

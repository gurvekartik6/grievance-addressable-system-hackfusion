const assert = require('node:assert/strict');
const { chromium } = require('playwright');

(async () => {
  const baseUrl = (process.env.COMMUNITY_E2E_BASE_URL || 'http://localhost:3000').replace(/\/$/, '');
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({
      permissions: ['geolocation'],
      geolocation: { latitude: 18.4, longitude: 73.2 },
    });
    const page = await context.newPage();
    const feedQueries = [];
    await page.route('**/*community/location/reverse-geocode*', route => route.fulfill({
      status: 200, contentType: 'application/json',
      body: JSON.stringify({ locality: 'Loha', display_name: 'Loha, Nanded, Maharashtra, India' }),
    }));
    await page.route('**/*community/public-incidents*', route => {
      feedQueries.push(new URL(route.request().url()).searchParams.get('locality'));
      return route.fulfill({ status: 200, contentType: 'application/json',
        body: JSON.stringify({ incidents: [], has_more: false }) });
    });
    await page.route('**/*community/activities*', route => route.fulfill({
      status: 200, contentType: 'application/json',
      body: JSON.stringify({ activities: [], has_more: false }),
    }));
    await page.goto(baseUrl + '/community', { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: 'Use my location' }).click();
    await page.getByText(/Loha, Nanded, Maharashtra, India/).waitFor({ timeout: 10000 });
    await page.waitForFunction(() => document.querySelector('.community-feed-filters input')?.value === 'Loha');
    assert.ok(feedQueries.includes('Loha'), 'Community feed should filter using the resolved locality');
    await context.close();
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });

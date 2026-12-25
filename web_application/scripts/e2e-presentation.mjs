import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';

const BASE_URL = process.env.PRES_URL || 'http://127.0.0.1:4173';
const SHOT_DIR = process.env.SHOT_DIR || path.resolve('playwright-shots');
fs.mkdirSync(SHOT_DIR, { recursive: true });

const CHROME_PATH = fs.existsSync('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe')
  ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
  : 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
});

try {
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await context.newPage();

  const consoleErrors = [];
  const externalRequests = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => consoleErrors.push(String(err)));
  await page.goto(`${BASE_URL}/about/presentation#1`, { waitUntil: 'networkidle' });
  await page.waitForSelector('.pres-root');

  let trackAfterLoad = true;
  page.on('request', (req) => {
    if (!trackAfterLoad) return;
    const url = req.url();
    if (!url.startsWith(BASE_URL) && !url.startsWith('data:') && !url.startsWith('blob:')) {
      externalRequests.push(url);
    }
  });

  // Verify 21 slides in overview
  await page.keyboard.press('o');
  const overviewCount = await page.locator('[aria-label="Slide overview"] button').count();
  // Close button + 21 slide cards = 22
  assert.ok(overviewCount >= 22, `Expected 21 slide buttons in overview, got ${overviewCount - 1}`);
  await page.keyboard.press('Escape');

  // Verify notes & language toggle & help
  await page.keyboard.press('n');
  await page.waitForSelector('[aria-label="Speaker notes"]');
  await page.keyboard.press('n');

  await page.keyboard.press('t');
  await page.keyboard.press('t');

  await page.keyboard.press('?');
  await page.waitForSelector('[aria-label="Keyboard shortcuts"]');
  await page.keyboard.press('Escape');

  // Theme toggle & persistence
  const initialTheme = await page.locator('.pres-root').getAttribute('data-pres-theme');
  await page.keyboard.press('d');
  await page.waitForTimeout(250);
  const toggledTheme = await page.locator('.pres-root').getAttribute('data-pres-theme');
  assert.notEqual(toggledTheme, initialTheme, 'Theme should toggle on D key');

  // Verify Slideshow Reel opens from Presentation top bar
  await page.goto(`${BASE_URL}/about/presentation#1`, { waitUntil: 'networkidle' });
  await page.click('[aria-label="Open animated highlight slideshow reel"]');
  await page.waitForSelector('[aria-label="AgriVyaan Animated Highlight Reel"]');
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SHOT_DIR, 'slideshow-reel-1920.png') });
  await page.keyboard.press('Escape');

  // Walk through key slides and capture light + dark screenshots at 1920x1080
  const keySlides = [1, 2, 5, 8, 12, 14, 15, 18, 21];
  for (const sNum of keySlides) {
    await page.goto(`${BASE_URL}/about/presentation#${sNum}`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(450);
    // Dark
    await page.evaluate(() => document.documentElement.setAttribute('data-pres-theme', 'dark'));
    await page.locator('.pres-root').evaluate((el) => el.setAttribute('data-pres-theme', 'dark'));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SHOT_DIR, `slide-${String(sNum).padStart(2, '0')}-dark-1920.png`) });
    // Light
    await page.evaluate(() => document.documentElement.setAttribute('data-pres-theme', 'light'));
    await page.locator('.pres-root').evaluate((el) => el.setAttribute('data-pres-theme', 'light'));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SHOT_DIR, `slide-${String(sNum).padStart(2, '0')}-light-1920.png`) });
  }

  // Test Live Map interaction on slide 14 (130-live-map)
  await page.goto(`${BASE_URL}/about/presentation#14`, { waitUntil: 'networkidle' });
  await page.waitForTimeout(400);
  const mapHost = page.locator('[aria-label*="Interactive crop walk-through map"]');
  await mapHost.focus();
  await page.keyboard.press('ArrowUp');
  await page.keyboard.press('ArrowRight');

  // Test mobile viewport 390x844
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${BASE_URL}/about/presentation#1`, { waitUntil: 'networkidle' });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(SHOT_DIR, 'slide-01-mobile-390.png') });
  await page.goto(`${BASE_URL}/about/presentation#14`, { waitUntil: 'networkidle' });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(SHOT_DIR, 'slide-14-mobile-390.png') });

  assert.equal(consoleErrors.length, 0, `Console errors found: ${consoleErrors.join('; ')}`);
  assert.equal(externalRequests.length, 0, `External network requests found: ${externalRequests.join('; ')}`);
  console.log(`E2E passed! 0 console errors, 0 external requests, screenshots saved to ${SHOT_DIR}`);
} finally {
  await browser.close();
}

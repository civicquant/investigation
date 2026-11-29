// W06 browser checks for every production dashboard: real clicks (trusted gestures) via Playwright + Chrome.
// node w06_screens/interact.js <abs path html> [<abs path html> ...]
const path = require('path');
const { chromium } = require(path.join(process.env.APPDATA, 'npm/node_modules/@playwright/cli/node_modules/playwright-core'));
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log('FAIL', m); } else console.log('ok  ', m); };
const url = (f) => 'file:///' + f.split(String.fromCharCode(92)).join('/');

async function mobile(browser, file, name) {
  for (const scheme of ['light', 'dark']) {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: scheme });
    const page = await ctx.newPage();
    const errs = []; page.on('pageerror', (e) => errs.push(e.message)); page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
    await page.goto(url(file));
    ok(!errs.length, `${name} mobile ${scheme}: no console errors`);
    ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${name} mobile ${scheme}: no page-level horizontal overflow`);
    if (scheme === 'dark') { await ctx.close(); continue; }
    const top = await page.locator('.d-ov-figs .d-m-xl').boundingBox();
    ok(top && top.y + top.height < 844, `${name} mobile: primary financial figure inside the first screen`);
    ok(await page.evaluate(() => new Set([...document.querySelectorAll('.d-nav li')].map((l) => l.offsetTop)).size <= 2), `${name} mobile: nav in two rows or fewer`);
    // entity names: no word split across lines (lines never exceed the number of words), no overflow
    const bad = await page.evaluate(() => [...document.querySelectorAll('.d-ent-n')].filter((e) => e.checkVisibility()).filter((e) => {
      const lh = parseFloat(getComputedStyle(e).lineHeight) || 18;
      return Math.round(e.getBoundingClientRect().height / lh) > e.textContent.trim().split(/\s+/).length || e.scrollWidth > e.clientWidth + 1;
    }).map((e) => e.textContent));
    ok(!bad.length, `${name} mobile: entity names wrap only between words ${bad.length ? JSON.stringify(bad) : ''}`);
    const wide = await page.evaluate(() => [...document.querySelectorAll('.d-scroll')].filter((s) => s.checkVisibility() && s.scrollWidth > s.clientWidth + 1)
      .map((s) => (s.closest('.d-sub')?.querySelector('h3')?.textContent || '?') + ' +' + (s.scrollWidth - s.clientWidth) + 'px'));
    console.log(`     ${name} mobile tables scrolling sideways (visible by default):`, wide.length ? wide : 'none');
    const tog = page.locator('td.d-tog-sm button:visible').first();
    if (await tog.count()) { await tog.click(); ok((await tog.getAttribute('aria-expanded')) === 'true', `${name} mobile: minor columns open in the row detail`); }
    await ctx.close();
  }
}

async function desktop(browser, file, name) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await ctx.newPage();
  const errs = []; page.on('pageerror', (e) => errs.push(e.message));
  await page.goto(url(file));
  // folded groups: closed by default, open on click
  const fold = page.locator('details.d-fold').first();
  ok(!(await fold.evaluate((d) => d.open)), `${name}: folded group closed by default`);
  await fold.locator(':scope > summary').click();
  ok(await fold.evaluate((d) => d.open && d.querySelector('.d-fold-body').checkVisibility()), `${name}: folded group opens on click`);
  // copy: success, then refusal (pages without full addresses, e.g. Aether, have no copy buttons)
  const nCopy = await page.locator('.d-copy:visible').count();
  if (nCopy) {
    const btn = page.locator('.d-copy:visible').first();
    const full = await btn.evaluate((b) => b.previousElementSibling.dataset.copy);
    await btn.click();
    await page.waitForFunction((b) => b.dataset.state, await btn.elementHandle());
    ok((await page.evaluate(() => navigator.clipboard.readText())) === full, `${name}: copy puts the full address on the clipboard`);
  }
  if (nCopy > 1) {
    await page.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); document.execCommand = () => false; });
    const b2 = page.locator('.d-copy:visible').nth(1);
    await b2.click();
    await page.waitForFunction((b) => b.dataset.state === 'fail', await b2.elementHandle());
    ok(await b2.evaluate((b) => b.previousElementSibling.textContent === b.previousElementSibling.dataset.copy), `${name}: refused copy shows the full address`);
  }
  // sorting: first visible sortable table with a numeric column
  const t = page.locator('table[data-sort]:visible').filter({ has: page.locator('th[data-type=num]') }).first();
  if (await t.count()) {
    const col = await t.evaluate((tb) => [...tb.tHead.rows[0].cells].findIndex((c) => c.dataset.type === 'num'));
    await t.locator('thead th').nth(col).locator('button').click();
    const seq = await t.evaluate((tb, i) => [...tb.tBodies[0].rows].map((r) => r.classList.contains('d-detail') ? 'D' : r.cells[i].dataset.v ?? 'NA'), col);
    const nums = seq.filter((x) => x !== 'D' && x !== 'NA').map(Number);
    ok(nums.every((x, i) => i === 0 || nums[i - 1] >= x), `${name}: numeric descending sort`);
    ok(seq.every((x, i) => x !== 'D' || (i > 0 && seq[i - 1] !== 'D')), `${name}: detail rows stay with their parent`);
    ok(seq.indexOf('NA') < 0 || seq.slice(seq.indexOf('NA')).every((x) => x === 'NA' || x === 'D'), `${name}: missing values last`);
  }
  const more = page.locator('.d-more:visible').first();
  if (await more.count()) { await more.click(); ok((await more.textContent()) === 'Show fewer', `${name}: show all expands`); }
  const det = page.locator('td.d-tog button:visible').first();
  if (await det.count()) { await det.click(); ok((await det.getAttribute('aria-expanded')) === 'true', `${name}: detail row opens`); }
  const last = page.locator('.d-nav a').last();
  const href = await last.getAttribute('href');
  await last.click(); await page.waitForTimeout(500);
  ok((await page.locator('.d-nav a[aria-current]').getAttribute('href')) === href, `${name}: nav marks the section in view`);
  const tip = page.locator('.d-col[data-tip]:visible, .d-band:visible').first();
  if (await tip.count()) { await tip.hover(); ok(/\n/.test(await page.locator('.d-tip').textContent()), `${name}: chart tooltip shows values`); }
  ok(!errs.length, `${name}: no page errors after interaction`);
  await ctx.close();
}

(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  for (const file of process.argv.slice(2)) {
    const name = path.basename(path.dirname(path.dirname(file)));
    await mobile(browser, file, name);
    await desktop(browser, file, name);
  }
  await browser.close();
  console.log(fails ? `${fails} FAILED` : 'all browser checks passed');
  process.exitCode = fails ? 1 : 0;
})();

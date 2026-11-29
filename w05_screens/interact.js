// Browser checks for the Orbio dashboard: real clicks (trusted user gestures) via Playwright + Chrome.
const path = require('path');
const { chromium } = require(path.join(process.env.APPDATA, 'npm/node_modules/@playwright/cli/node_modules/playwright-core'));
const ok = (c, m) => { if (!c) { console.log('FAIL', m); process.exitCode = 1; } else console.log('ok  ', m); };
(async () => {
  const url = 'file:///' + process.argv[2].split(String.fromCharCode(92)).join('/');
  const browser = await chromium.launch({ channel: 'chrome' });
  // mobile: which tables still scroll sideways
  let ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  let page = await ctx.newPage(); await page.goto(url);
  const wide = await page.evaluate(() => [...document.querySelectorAll('.d-scroll')].filter((s) => s.scrollWidth > s.clientWidth + 1 && s.checkVisibility())
    .map((s) => (s.closest('.d-sub')?.querySelector('h3')?.textContent || '?') + ' +' + (s.scrollWidth - s.clientWidth) + 'px'));
  console.log('mobile tables scrolling sideways:', wide.length ? wide : 'none');
  const navRows = await page.evaluate(() => new Set([...document.querySelectorAll('.d-nav li')].map((l) => l.offsetTop)).size);
  ok(navRows <= 2, `mobile nav shows all sections in ${navRows} rows`);
  const sm = page.locator('#holders table').first().locator('td.d-tog-sm button').first();
  ok(await sm.isVisible(), 'mobile: minor columns reachable via row toggle');
  await sm.click();
  ok(await page.locator('#holders tr.d-detail-sm.d-open').first().isVisible(), 'mobile: toggle opens the minor-column detail');
  await ctx.close();

  // desktop
  ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  page = await ctx.newPage(); await page.goto(url);
  ok(await page.locator('td.d-tog-sm button').first().isHidden(), 'desktop: minor-only toggles hidden');
  ok(!(await page.content()).includes('class="d-tag"'), 'no showcase component ids in production output');
  // copy: real click, success
  const btn = page.locator('#financial .d-copy').first();
  const full = await page.locator('#financial .d-addr[data-copy]').first().getAttribute('data-copy');
  await btn.click();
  await page.waitForFunction((b) => b.dataset.state, await btn.elementHandle());
  ok((await btn.textContent()) === 'Copied', 'copy button reports success');
  ok((await page.evaluate(() => navigator.clipboard.readText())) === full, 'clipboard holds the full address');
  // copy: clipboard refused (API rejects, legacy command fails)
  await page.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); document.execCommand = () => false; });
  const b2 = page.locator('#contracts .d-copy').first();
  const a2 = page.locator('#contracts .d-addr[data-copy]').first();
  await b2.click();
  await page.waitForFunction((b) => b.dataset.state, await b2.elementHandle());
  ok((await b2.getAttribute('data-state')) === 'fail' && /unavailable/.test(await b2.textContent()), 'refusal reported on the button');
  ok((await a2.textContent()) === (await a2.getAttribute('data-copy')), 'refusal: full address shown');
  ok((await page.evaluate(() => getSelection().toString())) === (await a2.getAttribute('data-copy')), 'refusal: full address selected for manual copy');
  // sorting: top-30 wallets by Activated, desc then asc; detail rows stay paired; missing last
  const t = page.locator('#research table').nth(2);
  const head = t.locator('thead th', { hasText: 'Activated' }).locator('button');
  await head.click();
  const read = () => t.evaluate((tb) => [...tb.tBodies[0].rows].map((r) => r.classList.contains('d-detail') ? 'D' : r.cells[5].dataset.v ?? 'NA'));
  let seq = await read();
  const nums = seq.filter((x) => x !== 'D' && x !== 'NA').map(Number);
  ok(nums.every((x, i) => i === 0 || nums[i - 1] >= x), 'numeric descending sort');
  ok(seq.every((x, i) => x !== 'D' || (i > 0 && seq[i - 1] !== 'D')), 'every detail row follows its parent');
  await head.click(); seq = await read();
  const n2 = seq.filter((x) => x !== 'D' && x !== 'NA').map(Number);
  ok(n2.every((x, i) => i === 0 || n2[i - 1] <= x), 'numeric ascending sort');
  // missing values last: bots activated_pct_of_bought has blanks -> use bots 'Signals'? use wallets 'Gap variation' via detail? test on holders scam? use bots table data-na in signals column
  const bots = page.locator('#research table').nth(3);
  await bots.locator('thead th', { hasText: 'Signals' }).locator('button').click();
  const na = await bots.evaluate((tb) => [...tb.tBodies[0].rows].filter((r) => !r.classList.contains('d-detail')).map((r) => r.cells[5].hasAttribute('data-na')));
  ok(na.indexOf(true) > 0 && na.slice(na.indexOf(true)).every(Boolean), 'missing values sort last (asc)');
  await bots.locator('thead th', { hasText: 'Signals' }).locator('button').click();
  const na2 = await bots.evaluate((tb) => [...tb.tBodies[0].rows].filter((r) => !r.classList.contains('d-detail')).map((r) => r.cells[5].hasAttribute('data-na')));
  ok(na2.slice(na2.indexOf(true)).every(Boolean), 'missing values sort last (desc)');
  // show all / detail toggle
  const more = page.locator('#holders .d-more').first();
  await more.click(); ok((await more.textContent()) === 'Show fewer', 'show all expands');
  const det = page.locator('#contracts td.d-tog button').first();
  await det.click(); ok((await det.getAttribute('aria-expanded')) === 'true', 'detail row opens');
  // nav marks the section in view
  await page.locator('.d-nav a[href="#holders"]').click(); await page.waitForTimeout(400);
  ok((await page.locator('.d-nav a[aria-current]').getAttribute('href')) === '#holders', 'nav marks current section');
  // tooltip on chart column
  await page.locator('#financial .d-col').nth(5).hover();
  ok(/Activation fee:/.test(await page.locator('.d-tip').textContent()), 'chart tooltip shows exact values');
  await browser.close();
})();

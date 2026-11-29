// node w06_screens/shoot.js <abs html path> <outdir> <prefix> [full|sections|all]
// Desktop 1280 and mobile 390 (@2x). Sections: the overview and every section present on the page (folded groups stay folded,
// as a reader first sees them). Prints console errors and page-level horizontal overflow.
const path = require('path');
const fs = require('fs');
const { chromium } = require(path.join(process.env.APPDATA, 'npm/node_modules/@playwright/cli/node_modules/playwright-core'));
(async () => {
  const [file, out, prefix, mode = 'all'] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const url = 'file:///' + file.split(String.fromCharCode(92)).join('/');
  const browser = await chromium.launch({ channel: 'chrome' });
  for (const [name, opts] of [['desktop', { viewport: { width: 1280, height: 900 } }],
    ['mobile', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 }]]) {
    const ctx = await browser.newContext({ ...opts, colorScheme: 'light' });
    const page = await ctx.newPage();
    const errs = []; page.on('pageerror', (e) => errs.push(e.message)); page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
    await page.goto(url);
    if (mode !== 'sections') await page.screenshot({ path: `${out}/${prefix}_${name}_full.png`, fullPage: true });
    if (mode !== 'full') {
      await page.addStyleTag({ content: '.d-nav{position:static}' });
      await page.locator('header.d-head').screenshot({ path: `${out}/${prefix}_${name}_top.png` });
      if (name === 'mobile') await page.screenshot({ path: `${out}/${prefix}_${name}_firstscreen.png` });
      for (const id of await page.$$eval('section.d-sec', (s) => s.map((x) => x.id))) {
        await page.locator('#' + id).screenshot({ path: `${out}/${prefix}_${name}_${id}.png` });
      }
    }
    const m = await page.evaluate(() => ({ overflow: document.documentElement.scrollWidth - innerWidth, height: document.documentElement.scrollHeight }));
    console.log(prefix, name, 'errors', errs.length ? errs : 'none', 'h-overflow', m.overflow, 'height', m.height);
    await ctx.close();
  }
  await browser.close();
})();

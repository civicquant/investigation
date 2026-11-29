// node shoot.js <html> <outdir> [full|sections]
const path = require('path');
const { chromium } = require(path.join(process.env.APPDATA, 'npm/node_modules/@playwright/cli/node_modules/playwright-core'));
(async () => {
  const [file, out, mode = 'full'] = process.argv.slice(2);
  const url = 'file:///' + file.split(String.fromCharCode(92)).join('/');
  const browser = await chromium.launch({ channel: 'chrome' });
  for (const [name, opts] of [['desktop', { viewport: { width: 1280, height: 900 } }], ['mobile', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 }]]) {
    for (const scheme of ['light', 'dark']) {
      if (scheme === 'dark' && mode !== 'full') continue;
      const ctx = await browser.newContext({ ...opts, colorScheme: scheme });
      const page = await ctx.newPage();
      const errs = []; page.on('pageerror', (e) => errs.push(e.message)); page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
      await page.goto(url);
      const sfx = scheme === 'dark' ? '_dark' : '';
      if (mode === 'full') await page.screenshot({ path: `${out}/${name}_full${sfx}.png`, fullPage: true });
      if (mode === 'sections' || mode === 'all') {
        await page.addStyleTag({ content: '.d-nav{position:static}' });
        for (const id of ['top', 'financial', 'activity', 'token', 'holders', 'treasury', 'research', 'contracts', 'sources']) {
          const el = id === 'top' ? page.locator('header.d-head') : page.locator('#' + id);
          await el.screenshot({ path: `${out}/${name}_${id}.png` });
        }
      }
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      console.log(name, scheme, 'errors', errs.length ? errs : 'none', 'h-overflow', overflow);
      await ctx.close();
    }
  }
  await browser.close();
})();

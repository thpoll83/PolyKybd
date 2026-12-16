const { chromium } = require('playwright');
(async () => {
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const b = await chromium.launch({ headless: false, proxy: proxy ? { server: proxy } : undefined,
    args: ['--window-position=330,120', '--window-size=1260,740', '--test-type'] , ignoreDefaultArgs: ['--enable-automation'] });
  const ctx = await b.newContext({ ignoreHTTPSErrors: true, viewport: null });
  const urls = ['https://www.google.com/gmail/about/', 'https://www.figma.com/'];
  for (const u of urls) { const p = await ctx.newPage(); try { await p.goto(u, { timeout: 45000 }); } catch (e) { console.log('fail', u, e.message); } }
  const pages = ctx.pages(); await pages[0].bringToFront();
  console.log('ready', (await Promise.all(pages.map(p => p.title()))).join(' | '));
  await new Promise(r => setTimeout(r, 36000000));
  await b.close();
})();

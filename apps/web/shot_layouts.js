const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const out = 'C:\\Users\\19082\\AppData\\Local\\Doubao\\User Data\\Default\\.doubao\\agent_mode\\workspace\\shots';
  for (const theme of ['linen', 'aplus', 'journal', 'sage']) {
    await page.goto('file:///' + path.join('C:\\Users\\19082\\Desktop\\www\\preview', theme + '.html'));
    await page.waitForTimeout(600);
    const el = await page.$('body');
    const box = await el.boundingBox();
    // 分段截图，避免超长图被过滤
    const total = Math.ceil(box.height / 1800);
    for (let i = 0; i < Math.min(total, 5); i++) {
      await page.screenshot({
        path: `${out}\\tpl-${theme}-${i + 1}.png`,
        fullPage: true,
        clip: { x: 0, y: i * 1800, width: 1440, height: Math.min(1800, box.height - i * 1800) },
      });
    }
    console.log(theme, Math.round(box.height), 'segments', Math.min(total, 5));
  }
  await browser.close();
})();

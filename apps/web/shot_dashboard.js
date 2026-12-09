const fs = require("fs");
const { chromium } = require("playwright");

const token = JSON.parse(
  fs.readFileSync(
    "C:/Users/19082/AppData/Local/Doubao/User Data/Default/.doubao/agent_mode/workspace/tokens.json",
    "utf8",
  ),
).user;

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  await page.goto("http://127.0.0.1:3000/dashboard", { waitUntil: "networkidle" });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: "C:/Users/19082/Desktop/www/shots/n-dashboard.png", fullPage: true });
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

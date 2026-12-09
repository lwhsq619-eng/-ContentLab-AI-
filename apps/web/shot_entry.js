const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const WEB = "http://127.0.0.1:3000";
const OUT = "C:/Users/19082/Desktop/www/shots";
const token = JSON.parse(fs.readFileSync(path.join("C:", "Users", "19082", "AppData", "Local", "Doubao", "User Data", "Default", ".doubao", "agent_mode", "workspace", "tokens.json"), "utf8")).user;

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  await page.goto(`${WEB}/apps`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1500);
  const panel = page.locator("div.max-h-\\[calc\\(100vh-186px\\)\\]").first();
  if (await panel.count()) {
    await panel.evaluate((el) => { el.scrollTop = Math.max(el.scrollHeight - el.clientHeight, 0); });
    await page.waitForTimeout(600);
  }
  await page.screenshot({ path: `${OUT}/apps-entry.png`, fullPage: true });

  const link = page.getByRole("link", { name: /打开预览/ }).first();
  if (await link.count()) {
    await link.click();
    await page.waitForTimeout(1500);
    console.log("navigated:", page.url());
  } else {
    console.log("no entry link found");
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

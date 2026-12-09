const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const WEB = "http://127.0.0.1:3000";
const OUT = "C:/Users/19082/Desktop/www/shots";
const token = JSON.parse(
  fs.readFileSync(
    path.join("C:", "Users", "19082", "AppData", "Local", "Doubao", "User Data", "Default", ".doubao", "agent_mode", "workspace", "tokens.json"),
    "utf8",
  ),
).user;

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1100 }, deviceScaleFactor: 2 });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  await page.goto(`${WEB}/products`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1000);
  const open = page.getByRole("button", { name: "打开" }).first();
  if (await open.count()) {
    await open.click();
    await page.waitForTimeout(1600);
  }
  const card = page.locator('section.card').filter({ has: page.locator('h2:text("实时预览")') }).first();
  await card.scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  await card.screenshot({ path: `${OUT}/n-products-phone-card.png` });
  console.log("card shot done");
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

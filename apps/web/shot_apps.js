const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const WEB = "http://127.0.0.1:3000";
const OUT = "C:/Users/19082/Desktop/www/shots";

function token() {
  const file = path.join(
    "C:", "Users", "19082", "AppData", "Local", "Doubao", "User Data", "Default", ".doubao", "agent_mode", "workspace", "tokens.json",
  );
  return JSON.parse(fs.readFileSync(file, "utf8")).user;
}

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await ctx.addCookies([{ name: "ai_studio_session", value: token(), domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (msg) => { if (msg.type() === "error") errors.push(msg.text()); });

  await page.goto(`${WEB}/apps`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: `${OUT}/n-apps.png`, fullPage: true });

  await page.click("text=InfiniTetalk 数字人");
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${OUT}/n-apps-talk.png`, fullPage: true });

  await page.click("text=LTX2.3 对口型");
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${OUT}/n-apps-ltx.png`, fullPage: true });

  console.log("console errors:", JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

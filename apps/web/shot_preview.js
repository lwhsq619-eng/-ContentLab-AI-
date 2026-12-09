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
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  await page.goto(`${WEB}/apps`, { waitUntil: "networkidle" });
  await page.locator('input[type="file"]').first().setInputFiles(`${OUT}/n-apps.png`);
  await page.waitForTimeout(2500);
  const broken = await page.locator("img").evaluateAll((nodes) =>
    nodes.map((n) => ({ src: n.currentSrc || n.src, ok: n.complete && n.naturalWidth > 0 })),
  );
  console.log(JSON.stringify(broken));
  await page.screenshot({ path: `${OUT}/n-apps-upload.png` });
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

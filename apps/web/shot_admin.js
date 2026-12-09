const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const ADMIN = "http://127.0.0.1:3001";
const OUT = "C:/Users/19082/Desktop/www/shots";

const token = JSON.parse(
  fs.readFileSync(
    "C:/Users/19082/AppData/Local/Doubao/User Data/Default/.doubao/agent_mode/workspace/admin_token.json",
    "utf8",
  ),
).user;

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1500, height: 1000 } });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (msg) => { if (msg.type() === "error") errors.push(msg.text()); });

  await page.goto(`${ADMIN}/admin`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1600);
  await page.screenshot({ path: `${OUT}/admin-overview.png`, fullPage: true });

  for (const [label, name] of [["用户", "admin-users"], ["任务", "admin-jobs"], ["点数流水", "admin-ledger"]]) {
    await page.click(`nav button:has-text("${label}")`);
    await page.waitForTimeout(700);
    await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: true });
  }

  console.log("console errors:", JSON.stringify(errors.slice(0, 5)));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

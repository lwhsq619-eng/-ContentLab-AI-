const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const WEB = "http://127.0.0.1:3000";
const OUT = process.env.SHOT_DIR;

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

  // 详情页整页，分两段（表单下半部分 + 预览）
  await page.goto(`${WEB}/products`, { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/n-products-2.png`, fullPage: true, clip: { x: 0, y: 900, width: 1440, height: 1000 } });

  await page.goto(`${WEB}/avatar`, { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/n-avatar.png`, fullPage: false });

  await page.goto(`${WEB}/credits`, { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/n-credits.png`, fullPage: false });

  await page.goto(`${WEB}/catalog`, { waitUntil: "networkidle" });
  await page.waitForTimeout(600);
  await page.click("text=+ 新建商品");
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${OUT}/n-catalog-form.png`, fullPage: false });

  await ctx.clearCookies();
  await page.goto(`${WEB}/login`, { waitUntil: "networkidle" });
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${OUT}/n-login.png`, fullPage: false });

  await browser.close();
  console.log("done");
})().catch((e) => {
  console.error(e);
  process.exit(1);
});

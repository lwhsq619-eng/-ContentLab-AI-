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
  page.on("pageerror", (err) => errors.push(String(err)));

  await page.goto(`${WEB}/detail/36`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1800);
  await page.screenshot({ path: `${OUT}/detail-top.png` });

  const scroller = page.locator("div.overflow-y-auto.overscroll-contain").first();
  await scroller.evaluate((el) => { el.scrollTop = el.scrollHeight - el.clientHeight - 260; });
  await page.waitForTimeout(900);
  await page.screenshot({ path: `${OUT}/detail-lower.png` });

  await page.getByRole("button", { name: "加入购物车" }).first().click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${OUT}/detail-sku.png` });
  await page.getByRole("button", { name: "确定加入购物袋" }).click();
  await page.waitForTimeout(500);

  await page.getByRole("button", { name: "领券购买" }).first().click();
  await page.waitForTimeout(500);
  await page.getByRole("button", { name: "确定，去结算" }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${OUT}/detail-checkout.png` });

  await page.getByRole("button", { name: "提交订单" }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${OUT}/detail-order.png` });

  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "关闭" }).first().click().catch(() => {});

  const mobile = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  await mobile.addCookies([{ name: "ai_studio_session", value: token(), domain: "127.0.0.1", path: "/" }]);
  const phone = await mobile.newPage();
  await phone.goto(`${WEB}/detail/36`, { waitUntil: "networkidle" });
  await phone.waitForTimeout(1600);
  await phone.screenshot({ path: `${OUT}/detail-mobile.png` });
  await phone.evaluate(() => {
    const el = document.querySelector("div.overflow-y-auto.overscroll-contain");
    if (el) el.scrollTop = el.scrollHeight - el.clientHeight - 200;
  });
  await phone.waitForTimeout(800);
  await phone.screenshot({ path: `${OUT}/detail-mobile-lower.png` });

  console.log("console errors:", JSON.stringify(errors.slice(0, 6)));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

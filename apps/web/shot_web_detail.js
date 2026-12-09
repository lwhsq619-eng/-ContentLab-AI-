const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const WEB = "http://127.0.0.1:3000";
const OUT = "C:/Users/19082/Desktop/www/shots";
const token = JSON.parse(fs.readFileSync(path.join("C:", "Users", "19082", "AppData", "Local", "Doubao", "User Data", "Default", ".doubao", "agent_mode", "workspace", "tokens.json"), "utf8")).user;

(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1050 } });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (msg) => { if (msg.type() === "error") errors.push(msg.text()); });
  page.on("pageerror", (err) => errors.push(String(err)));

  await page.goto(`${WEB}/detail/36`, { waitUntil: "networkidle" });
  await page.evaluate(() => window.localStorage.clear());
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForTimeout(1400);
  await page.screenshot({ path: `${OUT}/web-detail-top.png` });

  await page.getByRole("button", { name: "加入购物车" }).first().click();
  await page.waitForTimeout(450);
  await page.screenshot({ path: `${OUT}/web-sku.png` });
  await page.getByRole("button", { name: "确定加入购物车" }).click();
  await page.waitForTimeout(500);

  await page.getByRole("button", { name: /购物车/ }).first().click();
  await page.waitForTimeout(450);
  await page.screenshot({ path: `${OUT}/web-cart.png` });
  await page.getByLabel("关闭").click();
  await page.waitForTimeout(350);

  await page.getByRole("button", { name: "领券购买" }).first().click();
  await page.waitForTimeout(450);
  await page.getByRole("button", { name: "确定，领券去结算" }).click();
  await page.waitForTimeout(500);

  await page.getByPlaceholder("姓名").fill("李文豪");
  await page.getByPlaceholder("11 位手机号").fill("13800000000");
  await page.getByPlaceholder("省 / 市 / 区 + 详细地址").fill("陕西省汉中市汉台区东一环路 1 号");
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/web-checkout.png` });
  await page.getByRole("button", { name: /提交订单/ }).click();
  await page.waitForTimeout(1300);
  await page.screenshot({ path: `${OUT}/web-order-success.png` });
  await page.getByRole("button", { name: "我的订单" }).last().click();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: `${OUT}/web-orders.png` });

  await page.getByLabel("关闭").click();
  await page.waitForTimeout(300);
  await page.evaluate(() => window.scrollTo(0, 1200));
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/web-detail-flow.png` });

  const body = await page.locator("body").innerText();
  console.log("subtotal/price on success captured; errors:", JSON.stringify(errors.slice(0, 5)));
  console.log("has order text:", body.includes("待发货"));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });

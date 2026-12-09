const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const API = "http://127.0.0.1:8000/api/v1";
const WEB = "http://127.0.0.1:3000";

function login() {
  const file = path.join(
    "C:",
    "Users",
    "19082",
    "AppData",
    "Local",
    "Doubao",
    "User Data",
    "Default",
    ".doubao",
    "agent_mode",
    "workspace",
    "tokens.json",
  );
  return JSON.parse(fs.readFileSync(file, "utf8")).user;
}

async function api(token, path, init = {}) {
  const res = await fetch(`${API}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Cookie: `ai_studio_session=${token}`,
      ...(init.headers || {}),
    },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(`${path} ${res.status} ${JSON.stringify(data).slice(0, 200)}`);
  return data;
}

(async () => {
  const token = await login();
  const products = await api(token, "/products");
  if (!products.items.length) {
    const pages = await api(token, "/product-pages");
    const imgs = (pages.items || []).flatMap((p) => (p.image_paths || []).slice(0, 2)).slice(0, 4);
    await api(token, "/products", {
      method: "POST",
      body: JSON.stringify({
        name: "KONKA 便携剃须刀",
        price: "129",
        brand: "KONKA 康佳",
        category: "个护小电",
        selling_points: ["三刀头浮动贴面", "全身水洗", "Type-C 快充"],
        specifications: "刀头：三刀头浮动\n续航：60 天\n防水：IPX6",
        notes: "差旅随身，礼盒包装",
        theme: "linen",
        status: "ready",
        image_paths: imgs,
      }),
    });
    await api(token, "/products", {
      method: "POST",
      body: JSON.stringify({
        name: "Aurora 氛围落地灯",
        price: "399",
        brand: "Aurora",
        category: "家居照明",
        selling_points: ["三档暖光", "黄铜旋钮", "亚麻灯罩"],
        theme: "aplus",
        status: "draft",
        image_paths: [],
      }),
    });
  }

  const browser = await chromium.launch({ channel: "chrome" });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 1 });
  await ctx.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const page = await ctx.newPage();
  const out = process.env.SHOT_DIR;
  const targets = [
    ["/dashboard", "n-dashboard"],
    ["/catalog", "n-catalog"],
    ["/assets", "n-assets"],
    ["/products", "n-products"],
  ];
  for (const [path, name] of targets) {
    await page.goto(`${WEB}${path}`, { waitUntil: "networkidle" });
    await page.waitForTimeout(1200);
    await page.screenshot({ path: `${out}/${name}.png`, fullPage: false });
    console.log("shot", name);
  }
  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});

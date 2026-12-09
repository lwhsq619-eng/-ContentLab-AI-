const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");
const token = JSON.parse(fs.readFileSync(path.join("C:","Users","19082","AppData","Local","Doubao","User Data","Default",".doubao","agent_mode","workspace","tokens.json"),"utf8")).user;
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  const c = await b.newContext({ viewport: { width: 1440, height: 1100 } });
  await c.addCookies([{ name: "ai_studio_session", value: token, domain: "127.0.0.1", path: "/" }]);
  const p = await c.newPage();
  await p.goto("http://127.0.0.1:3000/products", { waitUntil: "domcontentloaded", timeout: 45000 });
  await p.waitForTimeout(5000);
  console.log("iframes", await p.locator("iframe").count(), "phone", await p.getByText("手机商详").count());
  const client = await c.newCDPSession(p);
  const shot = await client.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  fs.writeFileSync("C:/Users/19082/Desktop/www/shots/products-web-preview.png", Buffer.from(shot.data, "base64"));
  console.log("ok");
  await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });

const { chromium } = require("playwright-core");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");

async function check(browser, upstream) {
  const baseURL = upstream ? "http://127.0.0.1:8882" : "http://127.0.0.1:8881";
  const p = await browser.newPage({baseURL, viewport:{width:Number(process.env.WIDTH || 1280),height:810}});
  p.setDefaultTimeout(5000);
  const text = "Archive fixture " + Date.now();
  const body = p.getByText(text,{exact:true}).first();
  const more = p.getByRole("button",{name:"More",exact:true}).last();
  const menu = p.getByRole("menu",{name:"More"});
  const item = name => menu.getByRole("menuitem",{name,exact:true});
  async function action(name) {
    await more.click();
    await item(name).click();
  }
  async function openDetail() {
    await p.locator('a[href^="/memos/"]').first().click();
    await p.waitForURL(/\/memos\//);
    await body.waitFor();
  }
  try {
    await p.goto(upstream ? "/auth/signup" : "/");
    await p.locator("form input:visible").first().fill("archive"+Date.now());
    await p.fill("input[type=password]", randomUUID());
    await p.click(upstream ? "button[type=submit]" : "text=Sign up");
    if (upstream) await p.getByRole("button",{name:"Skip",exact:true}).click();
    const editor = p.locator(upstream ? "textarea:visible, [contenteditable=true]:visible":"#editor").first();
    await editor.fill(text);
    await editor.press("Control+Enter");
    await body.waitFor();
    await openDetail();
    await action("Archive");
    await p.waitForURL("/archived");
    await body.waitFor();
    await p.getByText("Archived",{exact:true}).first().waitFor();
    await p.reload();
    await body.waitFor();
    await more.click();
    await item("Restore").waitFor();
    for (const name of ["Edit","Pin","Archive"]) assert.equal(await item(name).count(),0);
    await p.keyboard.press("Escape");
    await openDetail();
    await action("Restore");
    await p.waitForURL("/");
    await body.waitFor();
    await p.getByText("Restored",{exact:true}).first().waitFor();
    await p.reload();
    await body.waitFor();
    await action("Archive");
    await body.waitFor({state:"hidden"});
    assert.equal(new URL(p.url()).pathname,"/");
    await p.getByText("Archived",{exact:true}).last().waitFor();
    await p.goto("/archived");
    await body.waitFor();
    await action("Restore");
    await body.waitFor({state:"hidden"});
    assert.equal(new URL(p.url()).pathname,"/archived");
    await p.goto("/");
    await body.waitFor();
    console.log(baseURL,"PASS");
  } catch(e) {
    console.error(p.url(),(await p.locator("body").ariaSnapshot()).slice(-1450));
    throw e;
  } finally {await p.close()}
}

(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROME});
  try {
    for (const upstream of [true,false]) await check(browser,upstream);
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

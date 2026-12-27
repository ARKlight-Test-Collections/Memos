const { chromium } = require("playwright-core");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");

async function check(browser, upstream) {
  const baseURL = upstream ? "http://127.0.0.1:8882" : (process.env.BASE_URL || "http://127.0.0.1:8881");
  const p = await browser.newPage({baseURL, viewport:{width:Number(process.env.WIDTH || 1280),height:810}});
  p.setDefaultTimeout(5000);
  const text = "Deletion fixture " + Date.now();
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
    const dialog = p.getByRole("alertdialog",{name:"Delete this memo?"});
    const cancel = dialog.getByRole("button",{name:"Cancel"});
    const remove = dialog.getByRole("button",{name:"Delete"});
    async function prompt() {
      await action("Delete");
      await dialog.waitFor();
      await dialog.getByText("This also removes its attachments, links, and references. This can't be undone.",{exact:true}).waitFor();
    }
    await prompt();
    assert(await cancel.evaluate(el=>el===document.activeElement));
    const geometry = await dialog.evaluate(async el=>{
      await Promise.all(el.getAnimations().map(animation=>animation.finished));
      return [el,...el.querySelectorAll("button")].map(x=>{
        const {left,top,width,height} = x.getBoundingClientRect();
        return [left,top,width,height].map(Math.round);
      });
    });
    console.log(baseURL,geometry);
    await p.mouse.click(2,2);
    await dialog.waitFor();
    await p.keyboard.press("Escape");
    await dialog.waitFor({state:"hidden"});
    await prompt();
    await cancel.click();
    await dialog.waitFor({state:"hidden"});
    await p.reload();
    await body.waitFor();
    await openDetail();
    await prompt();
    await remove.click();
    await p.waitForURL("/");
    await p.getByText("Memo deleted",{exact:true}).first().waitFor();
    await p.reload();
    await editor.waitFor();
    assert.equal(await body.count(),0);
    for (const [archived, detail] of [[false,false],[true,false],[true,true]]) {
      await p.goto("/");
      await editor.fill(text);
      await editor.press("Control+Enter");
      await body.waitFor();
      if (archived) {
        await action("Archive");
        await body.waitFor({state:"hidden"});
        await p.goto("/archived");
        await body.waitFor();
      }
      if (detail) await openDetail();
      await prompt();
      await remove.click();
      await p.getByText("Memo deleted",{exact:true}).first().waitFor();
      await p.waitForURL(archived ? "/archived" : "/");
      await body.waitFor({state:"hidden"});
    }
    return geometry;
  } catch(e) {
    console.error(p.url(),(await p.locator("body").ariaSnapshot()).slice(-1450));
    throw e;
  } finally {await p.close()}
}

(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROME});
  try {
    const reference = await check(browser,true);
    assert.deepEqual(await check(browser,false),reference);
    console.log("PASS");
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

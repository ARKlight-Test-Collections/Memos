const {chromium} = require("playwright-core");
const assert = require("node:assert/strict");
const baseURL = process.env.BASE_URL || "http://127.0.0.1:8871";
const seed = Date.now();
(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROME});
  try {
    async function account(index,width) {
      const p = await browser.newPage({baseURL,viewport:{width,height:810}});
      p.setDefaultTimeout(8000);
      p.on("pageerror",console.error);
      await p.goto("/");
      await p.fill('[placeholder="Username"]',"writer"+seed+index);
      await p.fill('[placeholder="Password"]',"test-password");
      await p.click("text=Sign up");
      await p.waitForSelector(".empty");
      return p;
    }
    const p = await account(1,1280);
    const samples = [];
    for(let i=0;i<11;i++){
      await p.fill("#editor","**Hello** #work "+i);
      const t = performance.now();
      await p.press("#editor","Control+Enter");
      await p.locator("article").filter({hasText:"#work "+i}).first().waitFor();
      samples.push(performance.now()-t);
    }
    console.log("save ms",samples);
    await p.reload();
    await p.locator("article strong").first().waitFor();
    assert.equal(await p.locator("article").count(),11);
    async function action(name, card=p.locator("article").first()) {
      await card.getByRole("button",{name:"More"}).click();
      await p.getByRole("menuitem",{name,exact:true}).click();
    }
    await action("Pin",p.locator("article").last());
    await p.locator("article").first().getByRole("img",{name:"Pinned"}).waitFor();
    await action("Edit");
    await p.fill("article textarea","Changed #test");
    await p.click("#edit-save");
    await p.waitForSelector("article:has-text('Changed')");
    await p.fill("#search","Changed");
    assert.equal(await p.locator("article").count(),1);
    const download = p.waitForEvent("download");
    await p.click("#export");
    assert.equal(await require("node:fs/promises").readFile(await (await download).path(),"utf8"),"Changed #test");
    await p.fill("#search","");
    await p.locator("article .chip").filter({hasText:"#test"}).click();
    assert.equal(await p.locator("article").count(),1);
    await p.setInputFiles("article input",{name:"sample.txt",mimeType:"text/plain",buffer:Buffer.from("file")});
    const file = await p.getByText("sample.txt").getAttribute("href");
    const path = await p.locator("article header a").getAttribute("href");
    await p.goto(path);
    await p.waitForSelector("article:has-text('Changed')");
    const q = await account(2,375);
    for (const url of [file,"/api"+path]) assert.equal((await q.request.get(url)).status(),404);
    await q.fill("#editor","mobile");
    await q.click("#save");
    await q.waitForSelector("article:has-text('mobile')");
    assert(await q.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await action("Archive");
    await p.waitForURL("/archived");
    await action("Restore");
    await p.waitForSelector(".empty");
    await p.click("#home");
    await action("Archive",p.locator("article").filter({hasText:"Changed"}));
    await p.waitForSelector("article:has-text('Changed')",{state:"detached"});
    await p.click("#archive");
    await action("Delete");
    await p.getByRole("alertdialog").getByRole("button",{name:"Delete"}).click();
    await p.waitForSelector(".empty");
    assert.equal((await p.request.get(file)).status(),404);
    await p.click("text=Sign out");
    await p.waitForSelector("#auth");
    assert.equal((await p.request.get("/api/session")).status(),401);
    await p.fill('[placeholder="Username"]',"writer"+seed+1);
    await p.fill('[placeholder="Password"]',"test-password");
    await p.getByRole("button",{name:"Sign in",exact:true}).click();
    await p.locator("article").first().waitFor();
    assert.equal(await p.locator("article").count(),10);
    console.log("PASS");
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

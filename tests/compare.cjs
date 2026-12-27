const {chromium} = require("playwright-core");
const {randomUUID} = require("node:crypto");
(async()=>{
  const b = await chromium.launch({executablePath:process.env.CHROME});
  let p;
  try {
    for (const upstream of [true,false]) {
      p = await b.newPage({viewport:{width:1280,height:810}});
      p.setDefaultTimeout(6000);
      await p.goto(upstream ? "http://127.0.0.1:8872/auth/signup":"http://127.0.0.1:8871/");
      await p.locator("form input:visible").first().fill("bench"+Date.now());
      await p.fill("input[type=password]",randomUUID());
      await p.click(upstream ? "button[type=submit]" : "text=Sign up");
      const editor = p.locator(upstream ? "textarea:visible, [contenteditable=true]:visible":"#editor").first();
      await editor.waitFor();
      const times = [];
      for(let i=0;i<=20;i++){
        const message = "Benchmark entry "+i;
        await editor.fill(message);
        const start = performance.now();
        await editor.press("Control+Enter");
        await p.locator("p, .body div").getByText(message,{exact:true}).or(p.locator("p, .body div").filter({hasText:new RegExp("^"+message+"$")})).first().waitFor();
        if(i) times.push(performance.now()-start);
      }
      times.sort((a,b)=>a-b);
      console.log(upstream?"Reference":"Port", "median", (times[9]+times[10])/2,"p95", times[18]);
      await p.reload();
      await p.getByText("Benchmark entry 20",{exact:true}).first().waitFor();
    }
  } catch(e) {
    console.error(p.url(),(await p.locator("body").innerText()).slice(0,500),e);
    process.exitCode=1;
  } finally {await b.close()}
})();

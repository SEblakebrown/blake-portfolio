const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,headless:true,args:['--no-sandbox']});
 try{
  for(const width of [390,768,1440]){
   const ctx=await browser.newContext({viewport:{width,height:900}});
   const page=await ctx.newPage();const errors=[];page.on('pageerror',err=>errors.push(err.message));
   await page.goto(process.env.DEMO_URL||'http://127.0.0.1:8769');
   await page.getByText('Ledger ready.').waitFor();
   await page.keyboard.press('Tab');assert.equal(await page.locator(':focus').textContent(),'Skip to operations');
   for(const label of ['Arm API failure','Place order','Deliver duplicate','Retry failed sync']){
    await page.getByRole('button',{name:label,exact:true}).click();
    await page.waitForFunction(()=>!document.querySelector('[data-action]').disabled);
   }
   assert.match(await page.locator('#stock').innerText(),/ERP 22 units \/ Channel 22 units \/ Difference 0/);
   assert.deepEqual(await page.locator('#metrics strong').allTextContents(),['1','1','1','0']);
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errors,[]);
   fs.mkdirSync('evidence',{recursive:true});
   if(width===1440)await page.screenshot({path:'evidence/dashboard.png'});
   console.log(width+'px: keyboard skip, incident controls, quantities, metrics, no page errors or horizontal overflow passed');
   await ctx.close();
  }
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});

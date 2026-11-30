const {chromium}=require('playwright');
const {AxeBuilder}=require('@axe-core/playwright');
const fs=require('node:fs');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({args:['--no-sandbox']});
 try {
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  await page.goto('http://localhost:8080');await page.getByRole('heading',{name:'Take the long way.'}).waitFor();
  await page.screenshot({path:'evidence/wordpress.png'});
  const scan=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze();
  fs.writeFileSync('evidence/axe.json',JSON.stringify(scan.violations));
  await page.getByRole('link',{name:'Contact',exact:true}).click();
  await page.getByLabel('Topic').selectOption('Membership');await page.getByLabel('Party size').fill('2');
  await page.getByRole('button',{name:'Send sample enquiry'}).click();
  await page.getByText('Your sample enquiry was recorded.').waitFor();
  const reply=await page.request.get('http://localhost:8080/?rest_route=/alpine/v1/itineraries');
  assert.ok((await reply.json()).length>0);
  console.log('WordPress home, demo enquiry and itinerary REST checks passed.');
 } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});

const {chromium}=require('playwright'),path=require('path'),assert=require('node:assert/strict'),dir=process.argv[2];
(async()=>{const browser=await chromium.launch({channel:'msedge'});
try{
 const p=await browser.newPage({viewport:{width:320,height:710},hasTouch:true,isMobile:true});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 p.setDefaultTimeout(8000);
 await p.route('**/*',r=>{
   let u=new URL(r.request().url());assert.equal(u.origin,'https://appassets.androidplatform.net');
   return r.fulfill({path:path.join(dir,'assets',u.pathname)});
 });
 await p.addInitScript(()=>{
   window.calls=[];window.LocalQwen={
    info:k=>JSON.stringify({ok:true,ready:true,fetch:-1,size:100,bytes:0}),
    run:(k,id,prompt)=>{calls.push('text');window.qwenReply(id,prompt.includes('贵门腺')?'贲门腺分泌粘液':'','')},
    readImage:(k,id,data,w,h)=>{calls.push([k,atob(data).length,w,h]);window.qwenReply(id,'1. 测试\nA. 甲\nB. 乙\n答案：A','')},
    finish:()=>{}
   };
   window.BankFiles={readPage:id=>window.bankReply(id,'','<main><p>返回首页</p><form><p>1. 测试</p><label>A. 贵门腺分泌粘液</label><label>B. 乙</label><p>答案：A</p></form><p>微信扫一扫</p></main>')};
 });
 const reset=async()=>{await p.goto('https://appassets.androidplatform.net/local.html');await p.waitForSelector('#engine')};
 const preview=async()=>{await p.click('#preview');await p.waitForSelector('#jump');assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))};
 for(const tab of [1,2]){
   await reset();await p.click('#via'+tab);
   assert.equal(await p.locator('#task').count(),0);
   await p.selectOption('#engine',{index:1});
   if(tab===1)await p.fill('#url','https://example.org/questions');
   else await p.fill('#raw','1. 测试\nA. 贵门腺分泌粘液\nB. 乙\n答案：A');
   await preview();assert.match(await p.inputValue('#opts'),/贲门/);assert.equal(await p.inputValue('#answer'),'A');
   if(tab===1)assert.match(await p.innerText('#local'),/过滤 2 行/);
 }
 await reset();await p.setInputFiles('#file',path.join(dir,'1.doc'));await preview();
 assert.equal(await p.locator('#jump option').count(),197);
 await reset();await p.selectOption('#engine',{index:2});await p.selectOption('#task',{index:1});
 await p.setInputFiles('#file',path.join(dir,'J消化4.jpeg'));await preview();
 const calls=await p.evaluate(()=>window.calls);assert(calls.length>=2);
 for(const [k,bytes,w,h] of calls){assert(k===1&&bytes===w*h*3&&w<=1024&&h<=1024)}
 assert.deepEqual(errors,[]);console.log('web, paste, doc and RGB tiles passed',calls);
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})
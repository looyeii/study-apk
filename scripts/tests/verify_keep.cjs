const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('path');
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
 const p=await b.newPage({viewport:{width:320,height:735},isMobile:true});
 const origin='https://appassets.androidplatform.net',errs=[];p.setDefaultTimeout(4500);
 await p.route('**/*',r=>{const u=new URL(r.request().url());assert.equal(u.origin,origin);return r.fulfill({path:path.join(process.argv[2],'assets',u.pathname)})});
 p.on('pageerror',e=>errs.push(e.message));p.on('dialog',d=>d.accept());
 await p.addInitScript(()=>{
  let k=-1;
  window.LocalQwen={info:n=>JSON.stringify({ok:true,ready:true,fetch:-1,bytes:1,size:1,busy:false,resident:k,pinned:k>=0}),
   startModel:(i,v)=>{k=i+(v?2:0)},stopModel:()=>{k=-1}};
  window.CloudImport={has:()=>true};
 });
 await p.goto(origin+'/local.html');await p.waitForSelector('#engine');
 await p.setInputFiles('#file',{name:'A.png',mimeType:'image/png',buffer:await p.screenshot()});
 await p.selectOption('#engine',{index:1});await p.selectOption('#task',{index:1});
 await p.click('#preload');assert.match(await p.innerText('#engineState'),/2B.*读图已开启/);
 await p.check('#auditOn');await p.fill('#auditTimes','5');
 await p.click('#via2');await p.fill('#raw','1. 测试题\nA.甲\nB.乙\n答案：B');
 await p.selectOption('#engine','cloud');await p.selectOption('#provider',{index:2});
 await p.click('#via0');assert.equal(await p.evaluate(()=>document.querySelector('#file').files[0].name),'A.png');
 assert.equal(await p.inputValue('#auditTimes'),'5');assert.equal(await p.inputValue('#task'),'读图分题');
 await p.click('#unload');assert(await p.isVisible('#preload'));
 await p.selectOption('#engine',{index:2});await p.selectOption('#task',{index:0});await p.click('#preload');
 assert.match(await p.innerText('#engineState'),/4B.*文字已开启/);
 await p.click('#via2');assert.equal(await p.inputValue('#remoteModel'),'deepseek-flash');
 await p.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
 assert.match(await p.inputValue('#raw'),/测试题/);await p.selectOption('#engine',{index:0});
 await p.click('#preview');await p.click('#again');assert.match(await p.inputValue('#raw'),/测试题/);
 await p.click('#preview');await p.fill('#name','测试');await p.click('#commit');await p.click('#start');
 assert.equal(await p.locator('.mobile-tabs:visible,.app-bar:visible').count(),0);
 assert.deepEqual(await p.locator('.local-turn button').allTextContents(),['上一题','目录','下一题']);
 await p.click('#exit');await p.waitForSelector('.mobile-tabs:visible');
 await p.goto(origin+'/genetics/checklist.html#s4');await p.waitForSelector('#s4:visible');
 assert.equal(await p.locator('.mobile-tabs:visible,.app-bar:visible').count(),0);
 await p.evaluate(()=>{document.querySelector('#s4 details').open=true;scrollTo(0,370)});
 await p.waitForTimeout(120);const y=await p.evaluate(()=>scrollY);
 await p.click('#s4 footer a:last-child');await p.waitForSelector('#s4',{state:'hidden'});await p.goBack();await p.waitForSelector('#s4:visible');
 assert(await p.evaluate(()=>document.querySelector('#s4 details').open));
 assert(Math.abs((await p.evaluate(()=>scrollY))-y)<8);
 assert.deepEqual(errs,[]); console.log('model controls, files, drafts, review options, local and chapter navigation passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

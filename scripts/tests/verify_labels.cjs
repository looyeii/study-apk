const {chromium}=require('playwright'),path=require('path'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({channel:'msedge'});
try{
 const p=await b.newPage({viewport:{width:320,height:740},isMobile:true});
 p.setDefaultTimeout(3500);
 const origin='https://appassets.androidplatform.net';
 await p.route('**/*',r=>{const u=new URL(r.request().url());assert.equal(u.origin,origin);return r.fulfill({path:path.join(process.argv[2],'assets',u.pathname)})});
 await p.addInitScript(()=>{
 window.CloudImport={has:()=>false};
 window.LocalQwen={info:()=>JSON.stringify({ok:true,ready:true,fetch:-1}),run:(k,id)=>window.qwenReply(id,'',''),finish:()=>{}};
 });
 for(let i=0;i<3;i++){
 await p.goto(origin+'/local.html');await p.click('#via2');await p.selectOption('#engine',{index:i});
 await p.fill('#raw','1. 主要离子？ A 钠 B 钾 C 钙 D 镁\n答案：B');await p.click('#preview');
 assert.equal(await p.inputValue('#stem'),'主要离子？');assert.equal(await p.inputValue('#opts'),'钠\n钾\n钙\n镁');assert.equal(await p.inputValue('#answer'),'B');
 }
 await p.goto(origin+'/local.html');await p.selectOption('#engine','cloud');
 for(const i of [0,1,2,3]){
 await p.selectOption('#provider',{index:i});assert.equal(await p.locator('#guide li').count(),4);
 assert.match(await p.innerText('#guide'),[/魔搭/,/openrouter\/free/,/DeepSeek/,/Credits/][i]);
 assert.match(await p.innerText('#privacy'),/本地识别[\s\S]*云端识别/);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 }
 console.log('All three offline modes, privacy and provider instructions passed');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})

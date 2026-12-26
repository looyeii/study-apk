const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('path');
(async()=>{
const b=await chromium.launch({channel:'msedge'});
try{
 const origin='https://appassets.androidplatform.net',ctx=await b.newContext({viewport:{width:320,height:750},isMobile:true});
 let dialogs=0,requests=0;
 const errors=[];
 await ctx.route('**/*',r=>{const u=new URL(r.request().url());assert.equal(u.origin,origin);return r.fulfill({path:path.join(process.argv[2],'assets',u.pathname)})});
 await ctx.addInitScript(()=>{window.CloudImport={has:()=>true,run:(p,id,m,d,i)=>{window.count=(window.count||0)+1;cloudReply(id,JSON.stringify({questions:[{no:'1',stem:'测试',options:{A:'甲',B:'乙'},answer:'A'}]}),'')}}});
 for(let pass=0;pass<3;pass++){
 const p=await ctx.newPage();p.setDefaultTimeout(5000);
 p.on('pageerror',e=>errors.push(e.message));p.on('dialog',d=>{dialogs++;return dialogs===1?d.dismiss():d.accept()});
 await p.goto(origin+'/local.html');await p.click('#via2');
 assert.deepEqual(await p.locator('#privacy h2').allTextContents(),['本地识别','云端识别','特别声明']);
 assert.equal(await p.locator('#privacy p').count(),3);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await p.fill('#raw','1. 测试 A. 甲 B. 乙 答案：A');
 if(!pass){
 await p.selectOption('#engine','cloud');await p.selectOption('#provider',{index:0});await p.fill('#remoteModel','demo/test-vl');
 await p.check('#auditOn');await p.selectOption('#auditProvider',{index:3});await p.fill('#auditModel','demo/review');await p.fill('#auditTimes','3');
 await p.click('#preview');assert.equal(dialogs,1);assert.equal(await p.evaluate(()=>window.count||0),0);
 }else{
 assert.equal(await p.inputValue('#engine'),'cloud');assert.equal(await p.inputValue('#remoteModel'),'demo/test-vl');assert(await p.isChecked('#auditOn'));
 if(pass===1){assert.equal(await p.inputValue('#auditModel'),'demo/review');assert.equal(await p.inputValue('#auditTimes'),'3');await p.selectOption('#auditProvider',{index:1});await p.selectOption('#freeRoute',{index:2});await p.fill('#auditTimes','2')}
 else{assert.equal(await p.inputValue('#auditTimes'),'2');assert.equal(await p.inputValue('#auditModel'),'google/gemma-4-31b-it:free')}
 }
 await p.click('#preview');await p.waitForSelector('#jump');assert.equal(dialogs,2);requests+=await p.evaluate(()=>window.count);await p.close();
 }
 assert.equal(requests,10);assert.deepEqual(errors,[]);console.log('Three sections, cancellation, one combined consent, saved providers/IDs/rounds and no repeat on reopen passed');
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

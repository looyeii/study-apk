// Exercise the signed WebView assets with deterministic JNI responses.
const {chromium}=require('playwright');
const assert=require('node:assert/strict'),path=require('node:path');
const origin='https://appassets.androidplatform.net';
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
  const p=await b.newPage({viewport:{width:320,height:735},isMobile:true});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('dialog',d=>d.accept());
  p.setDefaultTimeout(6500);
  await p.route('**/*',r=>{
   const url=new URL(r.request().url());
   assert.equal(url.origin,origin);
   return r.fulfill({path:path.join(process.argv[2],'assets',url.pathname)});
  });
  await p.addInitScript(()=>{
   window.calls=[];
   window.LocalQwen={info:()=>JSON.stringify({ok:true,ready:true,fetch:-1}),finish:()=>{},
    run:(k,id,prompt)=>{calls.push(prompt);qwenReply(id,'2. 第二题？\nA.甲\nB.乙\nC.丙','')}};
   window.CloudImport={has:()=>true,run:(k,id,m,data)=>{
    calls.push(data);
    const questions=calls.length===1?
     [{no:'1',stem:'第一题？',options:['钠','钾']},{no:'2',stem:'第二题？',options:{A:'甲',C:'丙'}}]:
     [{no:'2',stem:'第二题？',options:['甲','乙','丙']}];
    cloudReply(id,JSON.stringify({questions}),'');
   }};
  });
  async function preview(text,engine=0){
   await p.goto(origin+'/local.html');await p.click('#via2');
   await p.selectOption('#engine',{index:engine});
   await p.fill('#raw',text);await p.click('#preview');await p.waitForSelector('#jump');
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  const count=()=>p.locator('#jump option').count();
  await preview('1. 第一题？ A.甲 B.乙 2. 第二题？ A.丙 B.丁');
  assert.equal(await count(),2);
  await preview('（1～2题共用题干）\n患者出现发热。\n1. 先查什么？\nA.甲 B.乙\n2. 如何处理？\nA.丙 B.丁');
  await p.click('#next');assert.match(await p.inputValue('#stem'),/患者出现发热。.*如何处理/s);
  await preview('B1型题\n（1～2题共用备选答案）\nA.甲 B.乙 C.丙 D.丁\n1. 问题一？\n2. 问题二？\n答案表\n题号 1 2\n答案 B A');
  assert.equal(await p.inputValue('#answer'),'B');await p.click('#next');
  assert.equal(await p.inputValue('#opts'),'甲\n乙\n丙\n丁');assert.equal(await p.inputValue('#answer'),'A');
  await preview('1. 第一题？\nA.甲 B.乙\n第二题内容？\nA.丙 B.丁');
  assert.equal(await count(),2);
  await preview('1. 第一题？ A.钠 B.钾\n2. 第二题？ A.甲 B.乙 C.丙\n答案表\n1.A 2.C',3);
  const calls=await p.evaluate(()=>calls);
  assert.equal(calls.length,2);assert(!calls[1].includes('第一题'));
  await p.click('#next');assert.equal(await p.inputValue('#opts'),'甲\n乙\n丙');
  assert.equal(await p.inputValue('#answer'),'C');
  await preview('1. 第一题？ A.钠 B.钾\n2. 第二题？ A.甲 C.丙',1);
  assert.equal(await p.evaluate(()=>calls.length),1);
  await p.click('#next');assert.equal(await p.inputValue('#opts'),'甲\n\n丙');
  const joined=await p.evaluate(()=>medical.local(medical.stitch([{text:'1. 第一题？\nA.钠'},{text:'1.（续）\nB.钾\n答案：B'}])));
  assert.deepEqual(joined[0].options,['钠','钾']);
  assert.deepEqual(errors,[]);
  console.log('Medical groups, missing numbers, joined questions, targeted retries, source guard, page joins and keys passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

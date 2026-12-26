const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('path');
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
 const p=await b.newPage({viewport:{width:320,height:750},isMobile:true});
 p.setDefaultTimeout(4000);
 const origin='https://appassets.androidplatform.net',errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/*',r=>{const u=new URL(r.request().url());assert.equal(u.origin,origin);return r.fulfill({path:path.join(process.argv[2],'assets',u.pathname)})});
 await p.addInitScript(()=>{
  window.calls=[];
  window.CloudImport={has:()=>true,run:(provider,id,m,d,image)=>{
    calls.push([provider,m,image]);
    const q={no:'1',stem:'该选哪一项？',options:{A:'血红蛋白',B:'氨基酸'},answer:'B'};
    if(window.kind==='tie'&&calls.length===2)q.options.A='血红旦白';
    const error=window.kind==='error'&&calls.length===2?'HTTP 429':'';
    setTimeout(()=>window.cloudReply(id,JSON.stringify({questions:[q]}),error),60);
  }};
 });
 for(const k of ['normal','tie','error','skip','invalid','image','stop']){
  await p.goto(origin+'/local.html');await p.evaluate(()=>localStorage.clear());await p.reload();
  await p.evaluate(k=>{window.kind=k},k);
  if(k==='image'){
   await p.setInputFiles('#file',{name:'page.png',mimeType:'image/png',buffer:await p.screenshot()});
   await p.evaluate(()=>{window.readDocument=async(file,status,range,force,vision)=>[{ocr:true,text:vision?await vision(document.createElement('canvas')):'1. 该选哪一项？\nA.血红旦白\nB.氨基酸\n答案：A'}]});
  }else{await p.click('#via2');await p.fill('#raw','1. 该选哪一项？\nA.血红旦白\nB.氨基酸\n答案：A')}
  assert.equal(await p.isChecked('#auditOn'),false);await p.check('#auditOn');
  await p.selectOption('#auditProvider',{index:2});await p.fill('#auditTimes',k==='invalid'?'1.5':k==='tie'?'2':'3');
  assert.match(await p.innerText('#auditFee'),/Token/);
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  if(k!=='invalid')p.once('dialog',d=>k==='skip'?d.dismiss():d.accept());
  await p.click('#preview');
  if(k==='invalid'){assert.match(await p.innerText('#notice'),/正整数/);continue}
  if(k==='stop')await p.getByText('停止复核，保留初次结果',{exact:true}).click();
  await p.waitForSelector('#jump');
  const calls=await p.evaluate(()=>window.calls);
  for(const a of calls)assert.deepEqual(a,[2,'deepseek-flash',k==='image']);
  if(k!=='stop')assert.equal(calls.length,k==='skip'?0:k==='tie'||k==='error'?2:3);
  else assert(calls.length<3);
  const corrected=k==='normal'||k==='image';
  assert.match(await p.inputValue('#opts'),corrected?/血红蛋白/:/血红旦白/);
  assert.equal(await p.inputValue('#answer'),'A');
  if(corrected){
   await p.getByText('查看 AI 修改',{exact:true}).click();p.once('dialog',d=>d.accept());await p.click('#restoreAI');assert.match(await p.inputValue('#opts'),/血红旦白/);
  }
  console.log(k,calls.length);
 }
 assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

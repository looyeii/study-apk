// UI integration smoke test: replay locally collected response pairs, without network or Android.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const dir=process.argv[2],origin='https://appassets.androidplatform.net';
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
  const p=await b.newPage({viewport:{width:320,height:735},isMobile:true,hasTouch:true});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  p.on('dialog',d=>d.accept());
  await p.route('**/*',r=>{
    const u=new URL(r.request().url());
    if(u.origin!==origin){errors.push(u.host);return r.abort()}
    return r.fulfill({path:path.join(dir,'assets',decodeURIComponent(u.pathname))});
  });
  const raw=JSON.parse(fs.readFileSync(path.join(dir,'J消化2.jpeg.json'),'utf8'));
  const logs=JSON.parse(fs.readFileSync(path.join(dir,'2B/log.json'),'utf8')).filter(v=>v.src==='J消化2');
  await p.addInitScript(entries=>{
    const installed=[false,false]; window.calls=[];
    window.LocalQwen={
      info:k=>JSON.stringify({ok:true,ready:installed[k],fetch:-1,bytes:0,size:1280835840}),
      download:k=>{installed[k]=true},remove:k=>{installed[k]=false},
      finish:()=>calls.push('end'),
      run:(k,id,prompt)=>{
        calls.push(k);
        const item=entries.find(v=>prompt.includes('\n'+v.s+'<|im_end|>'));
        setTimeout(()=>window.qwenReply(id,item?.content||'',''),0);
      }
    };
  },logs);
  await p.goto(origin+'/local.html');await p.waitForSelector('#engine');
  assert.equal(await p.locator('#engine option').count(),3);
  assert.equal(await p.locator('#engine').evaluate(e=>e.selectedIndex),0);
  await p.selectOption('#engine',{index:2});await p.click('#modelFetch');await p.click('#modelDelete');
  await p.selectOption('#engine',{index:1});await p.click('#modelFetch');
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.evaluate(pages=>{window.readDocument=async()=>pages},raw);
  await p.setInputFiles('#file',path.join(dir,'J消化2.jpeg'));await p.click('#preview');
  await p.waitForSelector('#jump');
  const calls=await p.evaluate(()=>window.calls);assert.equal(calls.at(-1),'end');assert(calls.slice(0,-1).every(v=>v===0));
  assert.match(await p.inputValue('#opts'),/贲门/);
  await p.getByText('查看 AI 修改',{exact:true}).click();await p.click('#restoreAI');
  assert.match(await p.inputValue('#opts'),/贵门/);assert.equal(await p.inputValue('#answer'),'D');
  assert.deepEqual(errors,[]);console.log('AI controls and restore passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

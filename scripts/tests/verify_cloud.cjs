const {chromium}=require('playwright'),path=require('path'),assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
 const p=await b.newPage({viewport:{width:320,height:710},hasTouch:true,isMobile:true});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(4000);
 const origin='https://appassets.androidplatform.net';
 await p.route('**/*',r=>{let u=new URL(r.request().url());assert.equal(u.origin,origin);return r.fulfill({path:path.join(process.argv[2],'assets',u.pathname)})});
 await p.addInitScript(()=>{
   window.calls=[];window.saved=[];
   window.CloudImport={has:i=>saved.includes(i),edit:i=>saved.push(i),run:(i,id,m,d,img)=>{
    calls.push([i,m,img,d.slice(0,16)]);
    window.cloudReply(id,JSON.stringify({questions:[{no:1,stem:'选择题',options:[{label:'B',text:'钾'},{label:'A',text:'钠'}]},{no:2,stem:'另一题',options:{A:'甲',B:'乙'}}],answers:[{no:2,answer:'B'}]}),'')
   }};
 });
 for(const image of [false,true]){
   await p.goto(origin+'/local.html');await p.evaluate(()=>localStorage.clear());await p.reload();
   if(!image){await p.click('#via2');await p.fill('#raw','选择题 A 钠 B 钾')}
   else await p.setInputFiles('#file', {name:'test.png',mimeType:'image/png',buffer:await p.screenshot()});
   await p.selectOption('#engine','cloud');
   for(const i of [0,3,1,2]){
    await p.selectOption('#provider',{index:i});
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.match(await p.getAttribute('#apply','href'),/^https:/);await p.click('#keyEdit');
   }
   if(!image)await p.selectOption('#provider',{index:1});
   p.once('dialog',d=>d.dismiss());await p.click('#preview');
   assert.deepEqual(await p.evaluate(()=>calls),[]);
   p.once('dialog',d=>d.accept());await p.click('#preview');await p.waitForSelector('#jump');
   const results=await p.evaluate(()=>calls);console.log(results);
   assert.equal(results[0][1],image?'deepseek-flash':'openrouter/free');
   assert.equal(results[0][2],image);assert.equal(await p.inputValue('#answer'),'');
   assert.equal(await p.inputValue('#stem'),'选择题');assert.equal(await p.inputValue('#opts'),'钠\n钾');await p.click('#next');assert.equal(await p.inputValue('#answer'),'B');
 }
 assert.deepEqual(errors,[]);console.log('Cloud UI passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

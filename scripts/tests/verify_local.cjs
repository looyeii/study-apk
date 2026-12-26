const {chromium}=require('playwright'),zip=require('jszip'),path=require('path'),assert=require('node:assert/strict'),fs=require('fs');
const dir=process.argv[2],origin='https://appassets.androidplatform.net';
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
 const ctx=await b.newContext({viewport:{width:320,height:735},hasTouch:true,isMobile:true}),p=await ctx.newPage();
 p.setDefaultTimeout(4300);
 const errors=[];
 p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
 p.on('dialog',async d=>d.accept());
 await p.route('**/*',r=>r.fulfill({path:path.join(dir,'assets',decodeURIComponent(new URL(r.request().url()).pathname))}));
 await p.addInitScript(()=>{window.BankFiles={
   output:(title,json,share)=>window.sent={title,json,share},
   readPage:(id,url)=>window.bankReply(id,'','<article><p>1. 网页题</p><p>A. 甲 B. 乙</p><p>答案：B</p><script>window.evil=true</script></article>')
 }});
 const snap=async id=>{await p.screenshot({path:path.join(dir,id+'.png')});assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),id)};
 const click=s=>p.locator(s).first().click(), val=s=>p.locator(s).inputValue(),go=async()=>{await p.goto(origin+'/bank.html');await p.locator('.import-btn').waitFor()};
 const next=()=>click('#next');
 await go();await snap('empty');assert.equal(await p.locator('.book').count(),0);
 await click('.import-btn');await p.waitForSelector('#via2');await snap('import');await click('#via2');
 await p.fill('#name','医学基础期末复习');
 await p.fill('#raw','第一章 绪论\n1. 哪一项属于嘌呤碱基？ A.腺嘌呤 B.胸腺嘧啶\n参考答案：A\n解析：腺嘌呤和鸟嘌呤属于嘌呤碱基。\n2、第二题 A.甲 B.乙 C.丙【答案】AC【解析】多项\n3. 这是判断题\n答案：错\n第二章 其他\n4. 简述概念\n答案：参考文字');
 await click('#preview');await p.locator('#commit').waitFor();
 assert.equal(await val('#opts'),'腺嘌呤\n胸腺嘧啶');assert.equal(await val('#answer'),'A');
 await snap('preview');await next();
 assert.equal(await val('#type'),'多选题');assert.equal(await val('#answer'),'AC');
 await next();assert.equal(await val('#type'),'判断题');await next();await p.fill('#note','改过的解析');
 await click('#commit');await p.waitForSelector('#start');await snap('overview');
 await click('#start');await click('[data-letter=B]');await p.waitForSelector('strong.bad');await snap('answer');
 await next();await click('[data-letter=A]');await click('[data-letter=C]');await click('#grade');await p.waitForSelector('strong.good');
 await next();await click('[data-letter=B]');await p.waitForSelector('strong.good');
 await next();await click('#reveal');assert.match(await p.innerText('.explain'),/改过/);await click('#yes');
 await click('#exit');await click('#wrong');assert.equal(await p.locator('.explain:visible').count(),0);
 await click('[data-letter=A]');await p.waitForSelector('strong.good');await click('#fav');await click('#exit');
 await click('#local details summary');await click('#share');const sent=await p.evaluate(()=>window.sent);assert.equal(sent.share,true);assert.ok(!sent.json.includes('wrong'));
 await click('#export');assert.equal(await p.evaluate(()=>window.sent.share),false);
 await go();await p.waitForSelector('.book');await snap('library');
 await click('.import-btn');await p.setInputFiles('#file',{name:'review.json',mimeType:'application/json',buffer:Buffer.from(sent.json)});
 await click('#preview');await p.waitForSelector('#jump');assert.equal(await p.locator('#jump option').count(),4);
 await go();await click('.import-btn');await click('#via1');await p.fill('#url','https://example.com/');await click('#preview');await p.waitForSelector('#jump');assert.equal(await val('#stem'),'网页题');assert.equal(await p.evaluate(()=>!!window.evil),false);
 const doc=new zip();doc.file('word/document.xml','<w:document xmlns:w="w" xmlns:r="r" xmlns:a="a"><w:body>'+['1. Word题','A. 甲','B. 乙','2. 新题 A.是 B.否','答案：','1.A 2.B'].map((t,i)=>'<w:p><w:r><w:t>'+t+'</w:t>'+(i===0?'<a:blip r:embed="img"/>':'')+'</w:r></w:p>').join('')+'</w:body></w:document>');
 doc.file('word/_rels/document.xml.rels','<Relationships><Relationship Id="img" Target="media/q.png"/></Relationships>');doc.file('word/media/q.png',fs.readFileSync(path.join(dir,'assets/physiology/app-icon-192.png')));
 await go();await click('.import-btn');await p.setInputFiles('#file',{name:'exam.docx',mimeType:'application/octet-stream',buffer:await doc.generateAsync({type:'nodebuffer'})});
 await click('#preview');await p.waitForSelector('#jump');assert.equal(await val('#answer'),'A');await click('#look summary');await p.locator('#look img').waitFor();await next();assert.equal(await val('#answer'),'B');
 await click('#commit');await click('#start');await p.locator('.question img').waitFor();
 const touch=await ctx.newCDPSession(p);
 for(let i=0;i<7;i++)await touch.send('Input.dispatchTouchEvent',{type:i?'touchMove':'touchStart',touchPoints:[{x:270-35*i,y:290}]});
 await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
 await p.getByText('新题',{exact:true}).waitFor();
 await p.goto(origin+'/mistakes.html');await p.locator('.book').waitFor();await click('.book');await p.waitForSelector('.question');assert.equal(await p.locator('.explain:visible').count(),0);
 assert.deepEqual(errors,[]);console.log('local bank passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

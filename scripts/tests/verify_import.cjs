const {chromium}=require('playwright'),zip=require('jszip'),path=require('path'),assert=require('node:assert/strict'),fs=require('fs');
const dir=process.argv[2],origin='https://appassets.androidplatform.net';
(async()=>{
 const b=await chromium.launch({channel:'msedge'});
 try{
 const p=await b.newPage({viewport:{width:320,height:735},hasTouch:true,isMobile:true});
 p.setDefaultTimeout(125000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('dialog',d=>d.accept());
 await p.route('**/*',r=>{
 const u=new URL(r.request().url());
 if(u.origin!==origin){errors.push('remote '+u.host);return r.abort()}
 return r.fulfill({path:path.join(dir,'assets',decodeURIComponent(u.pathname))})});
 for(const [file,count,answer] of [['C042.pdf',10,'D'],['g.docx',288,'C'],['P037.pdf',15,'E'],['J消化2.jpeg',10,'D']]){
 await p.goto(origin+'/local.html');
 await p.setInputFiles('#file',path.join(dir,file));
 if(file==='P037.pdf'){await p.click('#pdfOptions summary');await p.fill('#pages','1')}
 await p.click('#preview');
 await p.waitForSelector('#jump');
 const actual=await p.locator('#jump option').count(),a=await p.inputValue('#answer');
 console.log(file,actual,a);
 assert.equal(actual,count);assert.equal(a,answer);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 if(file.endsWith('jpeg')){
   await p.selectOption('#jump',{index:4});
   assert.equal(await p.inputValue('#answer'),'B');assert.equal((await p.inputValue('#opts')).split('\n').length,5);
 }
 }
 const res=await p.evaluate(async bytes=>{
  const doc=new JSZip();
  doc.file('word/document.xml','<w:document xmlns:w="test"><w:body><w:p><w:r><w:t>1. 测试</w:t></w:r></w:p><w:p><w:r><w:rPr><w:color w:val="FF0000"/></w:rPr><w:t>A. 甲</w:t></w:r></w:p><w:p><w:r><w:t>B. 乙</w:t></w:r></w:p></w:body></w:document>');
  const q=parse((await docx(await doc.generateAsync({type:'uint8array'}))).text)[0];
  const row=cells=>'<w:tr>'+cells.map(v=>'<w:tc><w:p><w:r><w:t>'+v+'</w:t></w:r></w:p></w:tc>').join('')+'</w:tr>';
  doc.file('word/document.xml','<w:document xmlns:w="test"><w:body><w:tbl>'+row(['题干','A','B','答案'])+row(['问题','甲','乙','B'])+'</w:tbl></w:body></w:document>');
  const t=parse((await docx(await doc.generateAsync({type:'uint8array'}))).text)[0];
  return [q.answer,q.check,t.answer,t.stem,parse('1. 问题a\nA. 甲 B. 乙\n答案：甲')[0].answer]
 });
 assert.deepEqual(res,['A','Word 格式标记','B','问题','A']);assert.deepEqual(errors,[]);console.log('offline imports OK');
 } finally {await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
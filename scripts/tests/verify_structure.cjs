const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const dir=process.argv[2]||'import';
const {readQuestions,splitLabels,parse}=vm.runInNewContext(['parse','structure'].map(f=>fs.readFileSync(dir+'/'+f+'.js','utf8')).join('\n')+'\n;({readQuestions,splitLabels,parse})');
const run=(...chunks)=>readQuestions(chunks.map(x=>JSON.stringify(x)));
const rows=run({questions:[{no:1,stem:'离子？',options:{A:'钠',C:'钙',B:'钾'}},{no:2,stem:'多选',options:{A:'甲',C:'丙'}}]},{questions:[{continued:true,no:2,options:{D:'丁'}}],answers:[{no:2,answer:'AC'}]});
assert.equal(rows[0].options.join(','),'钠,钾,钙');assert.equal(rows[0].answer,'');assert.match(rows[0].check,/顺序/);
assert.equal(rows[1].options.join(','),'甲,,丙,丁');assert.equal(rows[1].type,'多选题');assert.match(rows[1].check,/缺少 B/);
assert.equal(rows[1].answer,'AC');assert.equal(rows.length,2);
const r=run({questions:[{no:1,stem:'题干',options:[{label:'Ａ',text:'甲'},{label:'B',text:'乙'}],answer:'B'}],answers:[{no:1,answer:'A'}]})[0];
assert.equal(r.answer,'');assert.match(r.note,/冲突/);
assert.throws(()=>readQuestions(['{"questions":']),/格式/);
for(const s of ['1. 离子？A.钠B.钾C.钙','1. 离子？（A）钠（B）钾（C）钙']){
 const t=parse(splitLabels(s))[0];assert.equal(t.stem,'离子？');assert.equal(t.options.join(','),'钠,钾,钙');
}
assert.equal(splitLabels('1. 维生素A的作用？'),'1. 维生素A的作用？');
console.log('structured questions passed')

"""Place practice material next to the section that teaches it."""
from collections import defaultdict
import base64
import re
from lxml import html

# Section number in the new lecture, vocabulary rows, questions, short answer.
INDEX = """
1.1 1,122,123 37
1.2 2 13
1.3 4-8
1.4 3,18
2.1 19-27,53,60,61 6,27,39,109
2.2 28-42,52 41,99
2.3 10-13,43-45,47-51 35,42,122,128
2.4 14,46,141 2,15,30,63,132
2.5 54-59,62-64,157,191 38,102
3.1 65 40
3.2 -
3.3 77-83 22,50
3.4 66-70 9,49 3
4.1 75,84-98,279 21,51,56
4.2 9,99-112 29,78,130 4
4.3 - 11,69,113
4.4 - 68,92
5.1 113-121,126,127 1,64,94
5.2 124,125,135,137-140 89,93
5.3 130-132,134 36,54 5
5.4 15-17,128,129,133,142,146 53,55,123
6.1 143-145,147-150 57,59
6.2 151-153 58
6.3 154,155 124
6.4 - 34
8.1 168-170 16,19,60
8.2 171-173 61 8
8.3 - 18,25,119
8.4 174-177 23,118
8.5 178-190 7,17,24,62
9.1 192-194 4
9.2 - 28,73,90,117,120,127 9
9.3 136 14,72
9.4 - 70,71,101,106,131
10.1 195-202,219 79,80,82,98
10.2 203-216
10.4 217,218 81
11.1 221 20
11.2 - 32,84,85
11.3 158,222,223 83,105,126
11.4 224 - 11
11.5 225-228
12.1 229-237 26
12.2 220,239-241,247-252 3,8,74,100,111
12.3 238,253 75,112
12.4 242-246,254 76,77,107
13.1 255-263
13.3 264-268 103
13.4 - 12,86
14.1 159,160 67
14.2 161-165 66,114
14.3 166,167 - 7
14.4 - 65,91
15.1 280,295
15.2 71-74,76 33,44,45,46,47,52,104,121
15.3 156 48,95,110
15.4 269,281-283,297 - 15
16.1 - 87
16.2 -
16.3 - 31,129 16
17.1 288-294,296,298-300 5,88
17.3 284-287
E1 270-272,275-278 10,43,108
E2 - 116
E3 273,274 56,115
E4 - 125
"""

# Keep the chapter-specific terms which do not occur in the numbered glossary.
EXTRA = {
 '1.2':'congenital 先天性|familial 家族性',
 '3.1':'chromatin 染色质|centromere 着丝粒', '3.2':'chromatid 染色单体',
 '4.1':'mosaicism 嵌合现象', '5.1':'proband 先证者', '5.4':'anticipation 遗传早现',
 '8.1':'gene pool 基因库','9.1':'inborn errors of metabolism 先天性代谢缺陷',
 '9.2':'thalassemia 地中海贫血','10.3':'oxidative stress 氧化应激',
 '11.3':'haplotype 单倍型|histocompatibility 组织相容性','11.5':'immunodeficiency 免疫缺陷',
 '12.2':'proto-oncogene 原癌基因','12.3':'two-hit hypothesis 二次打击假说',
 '13.2':'teratogen 致畸因子','16.2':'enzyme replacement therapy 酶替代治疗',
 '16.3':'gene therapy 基因治疗|somatic cell 体细胞','17.1':'carrier screening 携带者筛查',
 '17.2':'recurrence risk 再发风险','E4':'X inactivation X 染色体失活',
}
FIX = {
 7:'mitochondrial genetic disorders 线粒体遗传病',9:'chromosomal structural variation 染色体结构变异',
 15:'pleiotropy 多效性',18:'hypothesis of hereditary factors 遗传因子假说',
 28:'DNA replication 脱氧核糖核酸复制',45:'stop codon mutation 终止密码子突变',
 46:'fragile X syndrome 脆性 X 综合征',50:'SOS repair 细菌的 SOS 修复',52:'open reading frame, ORF 开放阅读框',
 56:'satellite DNA 卫星 DNA',57:'minisatellite DNA 小卫星 DNA',58:'microsatellite DNA 微卫星 DNA',
 65:'supersolenoid 超螺线管',72:'primed in situ labeling, PRINS 引物原位标记',
 75:'uniparental disomy, UPD 单亲二体',92:'monosomy 单体',94:'trisomy 三体',
 123:'phenotype 表型',118:'homozygous 纯合的',119:'homozygote 纯合子',120:'heterozygous 杂合的',121:'heterozygote 杂合子',
 137:'cystic fibrosis, CF 囊性纤维化',139:'incontinentia pigmenti 色素失调症',
 146:'codominant 共显性的',150:'regression toward the mean 向均值回归',160:'semi-autonomy 半自主性',
 171:'sexual reproduction 有性生殖',172:'infinite population size 无限大的群体',
 176:'inbreeding coefficient, F 近交系数',191:'restriction fragment length polymorphism, RFLP 限制性片段长度多态性',
 192:'biochemical genetics 生化遗传学',196:'diathesis 易感素质',197:'pharmacokinetics 药物代谢动力学',
 198:'pharmacodynamics 药物效应动力学',204:'toxic reaction 毒性反应',
 229:'cancer genetics 肿瘤遗传学',242:'clonal evolution 克隆演化',
 251:'homogeneously staining region 均染区',259:'disruption 破坏',262:'association 联合征',
 265:'spina bifida 脊柱裂',266:'spina bifida occulta 隐性脊柱裂',267:'meningocele 脊膜膨出',
 269:'non-invasive prenatal testing, NIPT 无创产前检测',272:'DNA methylation 脱氧核糖核酸甲基化',
 275:'chromatin remodeling 染色质重塑',278:'epigenetic clock 表观遗传学时钟',
 284:'prior probability 先验概率',285:'conditional probability 条件概率',287:'posterior probability 后验概率',
 298:'DNA banking 遗传物质样本保存',
}

# Figure numbers refer to the original images, independent of PDF page breaks.
FIGURES = [
 ('14.4',[1,2,3],'三种线粒体病有哪些鉴别线索？','图一至图三依次配合 Leigh 综合征、MERRF 和 KSS 的病例。结合题干辨认，发育倒退伴基底节受累提示 Leigh 综合征，肌阵挛伴破碎红纤维提示 MERRF，上睑下垂伴进行性眼外肌麻痹提示 KSS。不能仅凭外貌判断病名。'),
 ('3.4',[4],'怎样用带纹辨认染色体？','对照模式图和实物图，先看着丝粒位置，再从着丝粒向两端逐段核对深浅带的顺序。'),
 ('15.2',[5],'荧光信号的位置为何改变？','比较正常组和易位组。若探针所标记的片段随易位转移，信号位置也会改变。要结合探针所对应的区段解释。'),
 ('15.3',[6,7],'怎样区分两种测序图？','图一用不同长度的片段读出一段序列，也可用峰图表示各位点的碱基。图二在多个位置同时采集信号，体现了大规模并行测序的特点。'),
 ('4.4',[8,9,10],'哪些体征有助于区分 13 三体和 18 三体？','图一的唇腭裂、多指提示 13 三体。图二、图三的握拳、手指重叠及足部异常提示 18 三体。分型需要核型证据。'),
 ('4.3',[11,12,13],'哪些线索提示 21 三体？','结合肌张力低、鼻梁低平、通贯掌和足趾间距增宽等线索。不同个体的表现有差异，单一体征或照片不能确诊。'),
 ('4.4',[14,15],'小头伴特殊哭声与矮身材伴颈蹼分别提示什么？','图一结合婴儿猫叫样哭声，考虑 5p 缺失。图二结合身材矮小、颈蹼和卵巢发育不全，考虑 Turner 综合征。'),
 ('2.4',[16,17],'两种重复扩增分别发生在哪里？','图一联系亨廷顿病，HTT 编码区 CAG 扩增可使多聚谷氨酰胺链延长。图二联系强直性肌营养不良 1 型，DMPK 的 3′ 非翻译区 CTG 扩增可干扰 RNA 剪接调控。'),
 ('E3',[18],'同一染色体区域为何对应两种综合征？','左侧为 Prader–Willi 综合征，右侧为 Angelman 综合征。先分清 15q11–q13 区域中缺失的是父源基因的表达，还是神经元中母源 UBE3A 的功能。'),
 ('9.2',[19],'β 地中海贫血的轻重与什么有关？','结合图中重型、中间型和轻型的表现，分析 β 链合成减少的程度。严重贫血可导致骨髓代偿性增生，仅凭外观不能确定基因型。'),
 ('13.3',[20],'怎样按部位区分神经管缺陷？','观察缺损位于颅端还是脊柱。颅端闭合异常可出现无脑畸形，脊柱部位闭合异常可出现脊柱裂。'),
 ('12.3',[21],'白瞳与二次打击有什么联系？','眼底肿块和白瞳提示需考虑视网膜母细胞瘤。若患儿早发、双侧或多灶，结合 RB1 胚系变异与体细胞中第二次打击来解释。'),
 ('12.2',[22,23,24],'染色体不稳定综合征如何鉴别？','图一结合生长迟缓、面部红斑和姐妹染色单体交换增多，考虑 Bloom 综合征。图二结合肢体异常和骨髓衰竭，考虑 Fanconi 贫血。图三若同时有共济失调和眼结膜毛细血管扩张，考虑共济失调性毛细血管扩张症。三者都可涉及 DNA 损伤应答或修复异常。'),
]

def numbers(spec):
    if spec == '-':
        return
    for item in spec.split(','):
        pair = item.split('-')
        yield from range(int(pair[0]), int(pair[-1])+1)


def block(kind, label):
    box = html.Element('details', {'class': kind})
    title = html.Element('summary')
    title.text = label
    box.append(title)
    return box


def integrate(page, source, folder):
    pictures = source.xpath('//section/img')
    words = [line.strip() for p in source.xpath('//*[@id="s6"]/details/p')
             for line in p.text_content().splitlines() if line.strip()]
    if len(words) != 300 or len(pictures) != 24:
        raise ValueError('Review the handout figure and term order')
    nav = page.xpath('//nav')[0]
    branches = html.Element('ol', {'class':'branches'})
    nav.append(branches)
    for a in nav.xpath('./a'):
        li = html.Element('li')
        branches.append(li)
        li.append(a)
        a.set('class','map-node')
        no, name = a.text.split(' ', 1)
        a.text = None
        tag = html.Element('b', {'class':'node-index'})
        tag.text, tag.tail = no, ' ' + name
        a.append(tag)

    links = {a.get('href')[-3:]:a for a in page.xpath('//details[@class="refs"]/a')}
    practice = {e.get('id'):e for e in page.xpath('//details[@class="quiz practice"]')}
    for node in page.xpath('//details[@class="refs" or @class="quiz practice" or summary="先认英文术语"]'):
        node.getparent().remove(node)
    slots = {}
    for ch in page.xpath('//main/section'):
        for title in ch.xpath('./h3[span]'):
            key = title[0].text.replace('专题 ', 'E')
            slots[key] = title.xpath('following-sibling::*[self::h3 or @class="case" or @class="lab"][1]')[0]
    # Text-only examples in the old figure handout also belong with their topics.
    for key, text in [
        ('2.4','重复扩增还可见于部分遗传性脊髓小脑性共济失调。遇到进行性步态不稳和家族中代代发病的病例，要结合受累系统及重复序列所在的基因，与亨廷顿病和强直性肌营养不良相鉴别。'),
        ('11.5','以 X 连锁无丙种球蛋白血症为例，B 细胞的发育可停在前 B 细胞阶段。成熟 B 细胞显著减少，抗体产生不足，因而患儿容易反复发生化脓性细菌感染。'),
        ('12.2','儿童出现无痛性腹部肿块时，病例题可能考查肾母细胞瘤（Wilms 瘤）。部分病例与 WT1 缺失或突变有关。WT1 编码的转录因子参与胚胎期肾脏和性腺的发育。'),
        ('12.4','家族性腺瘤性息肉病常呈常染色体显性遗传。APC 功能缺失使结直肠易形成多发腺瘤，部分腺瘤在积累其他基因改变后可进展为癌。'),
        ('13.3','神经管在胚胎发育早期形成并闭合。分析神经管缺陷的病因时，要同时考虑遗传易感性、围受孕期叶酸状况及母体代谢等因素。母体血清甲胎蛋白和超声检查提供的筛查信息不同，前者反映生化指标，后者可观察结构。'),
        ('14.4','MERRF 的破碎红纤维是肌肉组织的病理表现。异常线粒体在肌纤维内聚集，特殊染色后可见不规则的红色团块。'),
    ]:
        para = html.Element('p')
        para.text = text
        slots[key].addprevious(para)
    seen, used, groups = set(), set(), defaultdict(list)
    for key, ids, prompt, answer in FIGURES:
        box = block('illustration', '读图题　' + prompt)
        for n in ids:
            image = pictures[n-1]
            meta, data = image.get('src').split(',',1)
            file = 'figure-%02d.' % n + {'data:image/png;base64':'png','data:image/jpeg;base64':'jpg'}[meta]
            (folder/file).write_bytes(base64.b64decode(data,validate=True))
            image.attrib.update({'src':file, 'alt':prompt + '（图%d）' % (ids.index(n)+1)})
            box.append(image)
        solution = block('solution', '查看解析')
        p = html.Element('p')
        p.text = answer
        solution.append(p)
        box.append(solution)
        groups[key].append(box)
    for row in INDEX.strip().splitlines():
        key, vocab, qids, short = (row.split()+['-','-'])[:4]
        anchor = slots[key]
        entries = []
        for num in numbers(vocab):
            seen.add(num)
            entries.append(FIX.get(num, words[num-1]))
        if key in EXTRA:
            entries.extend(EXTRA[key].split('|'))
        if entries:
            glossary = block('terms','英文词汇')
            for entry in dict.fromkeys(entries):
                en, zh = re.split(r'\s*(?=[一-龥])',entry,1)
                item = html.Element('div')
                term = html.Element('span',lang='en')
                term.text = re.sub(r',\s*', ', ', en).strip()
                term.tail = ' ' + zh
                item.append(term)
                glossary.append(item)
            anchor.addprevious(glossary)
        for box in groups.pop(key,[]):
            anchor.addprevious(box)
        if short != '-':
            anchor.addprevious(practice.pop('practice'+short))
        if qids != '-':
            related = block('refs','往年题 · '+str(len(list(numbers(qids))))+' 题')
            for num in numbers(qids):
                qid = '%03d'%num
                used.add(qid)
                related.append(html.fromstring(html.tostring(links[qid],encoding='unicode')))
            anchor.addprevious(related)
    if groups or practice or set(links)!=used or seen!=set(range(1,301)):
        raise ValueError((groups.keys(),practice.keys(),set(links)^used,set(range(1,301))^seen))
    last = page.xpath('//main/section')[-1].find('footer')
    last.xpath('a[@href="recall.html"]')[0].drop_tree()
    last.xpath('a[@href="#top"]')[0].text = '返回章节目录'

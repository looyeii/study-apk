"""Offline question bank from the supplied review site, keyed by stable lecture anchors."""
from collections import Counter
from html import escape
import json
from pathlib import Path
import re
import shutil

from lxml import html
from genetics_chapters import CHAPTERS, topic_id

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'course-data' / 'genetics_source'
SITE = 'https://genetics-review-85291.app.workbuddy.host/?sharecode=SFYVDWIDXB#/chapter/m1?tab=learn'
TYPES = {'mcq': '选择', 'tf': '判断', 'def': '名解', 'short': '简答', 'image': '读图', 'recall': '回忆考点'}

# The website assigns a single topic to some very broad sections, and none to
# recall cards. These ranges identify individual questions, not display indices.
TOPICS = {
    'scope': 't09 r014', 'history': 't08 t10 r009 r184 r185', 'features': 's03 s13',
    's1': 'm01 m02 x12 t01-t03 d01 d03 e06 r001 r003 r004 r008 r010 r013',
    'expression': 't04 r011 r012', 'mutation': 'm03 t05-t07 d04 r005-r007 r015',
    'repeat': 'm04 d02 r016',
    '3.1': 'r043', '3.3': 'd06 r018 r019', '3.4': 'x09 t19 d05 e03 r036 r037',
    '4.1': 'm18 t11 t14-t16 d08 d09 s08 r022-r024 r028 r031 r034',
    '4.2': 'm17 t12 t13 d07 d10-d13 s07 r017 r020 r021 r025 r042',
    '4.3': 's01 m19 i01 r026 r027 r051',
    '4.4': 's06 t17 t18 i02-i04 r029 r030 r032 r033 r035 r038-r041 r044',
    '5.1': 'd14-d17 d19 e02 x10',
    '5.2': 'm05 m07 t23 t24 d20-d22 i20 r049 r052-r054 r069 r070',
    '5.3': 'm06 m08 m09 t22 t27 d18 r060 r061',
    '5.4': 't20 t21 t25 t26 d23 d24 s04 i05 i06 r002 r045 r046 r056-r059 r062 r067 r170',
    '6.1': 'm13 d25 d26 r073',
    '6.2': 'm15 t28', '6.3': 't29 r074 r076',
    '6.4': 'm14 m16 t30-t32 i21 r071 r072 r075 r077 r078',
    '8.1': 'd28 d31 r068 r089 r092', '8.2': 't46 s12',
    '8.3': 'm20 m21 x02 t45 s05 r066',
    '8.4': 'x01 m22 t40 t43 t44 d30 d32 d33 e01 r055 r063 r088 r093 r095',
    '8.5': 't41 t42 d29 s11 r090 r091 r094',
    '9.1': 'd34-d36', '9.2': 'm23 t47 t48 s14 i12 i13 e10 r097 r104',
    '9.3': 's02 t49 i15 r101', '9.4': 'm24 t50-t54 s15 i11 i14 i16 i22 r096 r098-r100 r102 r103 r105-r109 r122',
    '10.1': 'd37 r110 r118 r120 r121',
    '10.2': 't66 t69 t70 r112 r117 r119', '10.3': 't67 r113',
    '10.4': 'x07 t68 t71 r111 r114-r116',
    '11.1': 't60 r124', '11.2': 't62-t64 d38 e05 r123 r125 r126 r129',
    '11.3': 'x04 t61 t65 r127 r128 r132 r133', '11.4': 'r131', '11.5': 'r130',
    '12.1': 'x08 e04 r139 r140',
    '12.2': 'x03 t56-t58 d39-d41 i19 r134-r136 r141 r143 r147-r149 r152',
    '12.3': 't55 i07 r137 r145 r146 r151',
    '12.4': 'x11 t59 d42 r138 r142 r144 r150',
    '13.1': 'd43', '13.2': 't73 r154 r157 r158 r160 r162 r163',
    '13.3': 't72 i09 r153 r155 r156 r161 r164',
    '13.4': 't74 t75 s16 r165',
    '14.1': 'm10 t33', '14.2': 'm11 t34-t36 d27 s09 r082-r084 r086',
    '14.3': 'm12 t37 e09', '14.4': 't38 t39 s10 i17 i18 r064 r085 r087',
    '15.1': 'd46', '15.2': 'x06 m25 t85 i08 e08 r065 r175 r176 r182',
    '15.3': 'r079-r081 r180 r181 r183', '15.4': 't87 d47',
    '16.3': 't82-t84 r177-r179', '17.1': 't86 d49 r186', '17.2': 'd48',
    'E1': 'x05 d44 d45 e07 t77 r167 r169', 'E2': 't81 r173',
    'E3': 't78 t79 i10 r047 r048 r050 r159 r171 r172 r174',
    'E4': 't76 t80 r166 r168',
}

# Fifteen site cards have an answer and a title but an empty question field.
# The study prompts use only the supplied topic and the data in that answer.
PROMPTS = {
    's03': '遗传病有哪些主要特征？哪些特征并非每个患者都具备？',
    's13': '比较遗传性、先天性和家族性，分别举例说明它们之间的关系。',
    's06': '比较常染色体病与性染色体病的临床特征，并说明共同机制。',
    's07': '母亲为 13/14 平衡易位携带者。如何判断胎儿核型？列出可能的结果。',
    's08': '比较染色体丢失与不分离的发生机制及结果。',
    's04': '一对听力正常的父母生了先天性耳聋的女儿。她与另一名先天性耳聋患者婚后生下听力正常的孩子。怎样用遗传异质性解释？',
    's09': '简述线粒体遗传的七项特征。',
    's10': '列出 mtDNA 变异的主要类型，并举出相关疾病。',
    's05': '男性红绿色盲患病率为 7%。按伴 X 隐性遗传平衡模型，求女性患者和携带者频率。',
    's11': '108 名软骨发育不全患者共生育 27 个孩子，457 名正常同胞共生育 582 个孩子。求相对适合度和选择系数。',
    's12': '一个群体中 AA、Aa 和 aa 分别占 60%、20% 和 20%。计算等位基因频率，比较观察值与平衡预期值。',
    's02': '说明经典苯丙酮尿症的遗传方式、分子机制、尿液异味原因和主要表现。',
    's14': '比较 α 地贫和 β 地贫的分子机制、分型和临床表现。',
    's15': '列举血友病的类型，并说明最常见类型的遗传方式、分子基础及主要表现。',
    's16': '说明出生缺陷三级预防各自的目标和措施。',
}

# Preserve site answers separately from the course notes. For a defective
# true/false item, the local grading key follows the annotated statement.
NOTES = {
    't03': 'GT–AG 是典型接头，并非所有内含子都遵循这一规则。按“每个”这一限定判断为错。',
    'm02': '这里讨论典型内含子，少数内含子使用其他接头。',
    'd01': '假基因通常失去原有的蛋白质编码能力，部分假基因仍然可以转录。',
    'r001': 'TATA 盒是部分基因的核心启动子元件，通常位于转录起始位点上游。',
    'r004': '外显子包括编码区，也可包含非翻译区。',
    'r002': '修饰基因改变另一基因所对应性状的表现程度或外显率。原站只记录了术语。',
    'r015': 'HbS 的经典变异为编码链 GAG→GTG，对应 mRNA 为 GAG→GUG。',
    's03': '课件将致病性遗传物质改变作为病因，垂直传递、先天性和家族聚集性为常见特征。病程因病种而异。',
    't12': 'q− 表示长臂缺失。原题的总数 45 与这一简式不一致。单纯长臂缺失通常不会减少染色体条数。',
    's07': '原站列出常见的几种结果。完整推导还包括单体等不平衡组合，不能按配子种类直接推出活产概率。',
    'r025': '罗伯逊易位涉及近端着丝粒染色体，14 和 21 是常见组合之一。',
    'r033': '这组线索提示脆性 X 综合征。确认病因要结合 FMR1 重复序列检测。',
    'r034': 'UPD 指单亲二体，既有母源也有父源。母源 15 号单亲二体是 PWS 的一种机制。',
    'r070': '按两个独立位点的常规模型，AABB 与 aabb 的配子分别只有 AB 和 ab，子代均为 AaBb。若求四种配子，应先说明是 AaBb 形成的配子。',
    'r067': '原回忆缺少基因型和家系信息，不能据此计算再发风险。先区分遗传性耳聋、环境因素和线粒体遗传易感性。',
    'r086': '同质性是同一细胞中所考察位点的 mtDNA 拷贝序列一致，异质性指存在不同序列。',
    'r184': '基因组文库保存 DNA 片段克隆，属于研究材料。',
    'r185': '遗传图、物理图、基因定位图及序列图用于描述基因组结构。原站只列出回忆选项。',
    'm09': '按题源解法假定父亲为短指杂合子、两位点独立且完全外显。',
    'i05': '按常染色体显性遗传，男女均可传递给儿子或女儿。父系传递更容易发生扩增，并不代表以父传子为主。',
    'r077': '在题设的适用范围内，Edwards 经验公式为 f≈√P，P 先换成小数。',
    't29': '遗传度描述特定群体和环境中，性状或易患性差异的遗传方差占比。',
    't33': 'mtDNA 不与典型核组蛋白结合，但与 TFAM 等蛋白组成拟核。D 环所在的控制区是主要非编码区。',
    't34': '题源按 mtDNA 相关疾病讨论。核基因导致的线粒体病可遵循孟德尔遗传。',
    'm22': '堂兄妹的共同祖先经男方父系传递，父亲给儿子的是 Y，因此这一条路径对 X 连锁位点的近交系数贡献为零。',
    's12': '题设为精确比例。真实抽样数据需要评估抽样误差。两性等位基因频率一致时，一代随机婚配即可达到常染色体单个位点的平衡比例。',
    't52': '凝血因子Ⅷ的编码基因是 F8。FVIII 指凝血因子Ⅷ。',
    'r122': '常见类型为血友病 A，涉及凝血因子Ⅷ。血友病 B 涉及凝血因子Ⅸ。',
    'r112': '慢乙酰化者的 NAT2 活性较低，不能笼统理解为完全缺少该酶。',
    't67': '不同药物的溶血风险不同。此处考查氧化应激机制，具体药物应按品种和临床评估判断。',
    'r126': '常规 ABO 模型下，O 型母亲只能传递 i，不能生出常规 AB 型子女。典型 ABO 溶血组合是 O 型母亲和 A 型或 B 型胎儿。',
    'r132': 'HLA Ⅰ类分子由一条 α 链与 β₂ 微球蛋白组成。Ⅱ类分子由 α 链和 β 链组成。',
    'r131': 'IgG 在血清免疫球蛋白中含量最高，分泌型 IgM 通常是分子量较大的五聚体。',
    't61': '题源按课程配型例题作答。移植类型和受者抗体状况会影响各位点的重要性。',
    'x04': '按原题选 HLA-DR。不同移植场景的配型要求有差异。',
    'r134': 'Ph 阴性本身不足以判断预后，应结合 BCR::ABL1 检测与具体诊断。',
    'r146': '遗传型视网膜母细胞瘤可有一次胚系改变和一次体细胞改变。典型散发型的两次改变都发生于体细胞。',
    'r152': '原回忆记录中的判断有误。正常参与细胞增殖调控的是原癌基因，异常激活后可成为癌基因。',
    't73': '器官形成敏感期常按受精后第 3～8 周计算。临床孕周通常比受精龄多约两周。',
    'r163': '这一条是原站独立列出的选项，结合上一条滋养层分化考点，相关基因为 CDX2。',
    'r162': '滋养层分化相关转录因子为 CDX2。',
    'r157': '与滋养层分化相关的基因是 CDX2。',
    't78': '单亲二体的方向要分清。PWS 可由母源单亲二体引起，AS 可由父源单亲二体引起。原站解析中的两个方向写反了。',
    'r174': '印记调节特定位点的亲本来源表达，不能把整条父源染色体一概视作不表达。',
    'i08': '有针对性的 FISH 探针可识别部分平衡易位。单一探针结果不能排除所有重排。',
    't85': 'Sanger 适合对已知短片段进行分析和验证。多基因或未知位点的检测可使用并行测序。',
    'r176': 'FISH 是荧光原位杂交，利用核酸互补配对识别靶序列。',
    'r182': '原题选项不全。对于已知区域的点变异，Sanger 测序可用于检测和验证。',
    'r183': '家系连锁分析可帮助缩小候选区间，测序用于寻找候选变异。定位与鉴定是不同步骤。',
    'r186': '强制建议违背遗传咨询的非指令性原则。',
    'r047': 'UBE3A 是 Angelman 综合征（AS）的母源表达基因，不是 PWS 致病基因；PWS 为父源 15q11–q13 缺失或母源 UPD，关键区含 SNORD116、SNRPN 等。',
    'r058': '勘误：基底节+脑干变性、婴儿期高乳酸典型提示 Leigh 综合征（线粒体脑肌病）；Huntington 病表现为尾状核/纹状体与皮质萎缩、成人起病舞蹈样动作与痴呆。',
    'r064': '药物性/氨基糖苷类耳聋相关基因为线粒体 12S rRNA 基因（MT-RNR1，常见位点 m.1555A>G），呈母系遗传。',
    'r065': '50 kb 拷贝数缺失超出常规 G 显带分辨率（5–10 Mb），可选 CMA/aCGH 或靶向 CNV 检测（已知位点也可用针对性 FISH）。',
    'r072': '按 Carter 效应，低发性别（女性）阈值高、患者携带更多易感基因，其子女风险高于男性患者子女；且儿子阈值更低，故女性患者的儿子患病风险最高，而非女儿。',
    'r085': 'CPEO 常由 mtDNA 大片段缺失（>1000 bp，常见 4977 bp）引起；CPEO 可为 KSS 核心表现之一，但不能把 CPEO 直接等同于 KSS。',
    'r121': '材料中的 SFDA 多与药物警戒及药物基因组学应用相关，核心是“用药前/中检测、监测并报告不良反应、实现个体化用药”。',
    'r140': 'RB1 视网膜母细胞瘤、WT1 肾母细胞瘤、NF1、FAP（APC）等属遗传性肿瘤；着色性干皮病（XP）本质是 DNA 核苷酸切除修复缺陷病，题库口径常作为排除项。',
    'r154': '规范发育顺序为：桑椹胚 → 囊胚 → 外层滋养层细胞 → 胎盘。',
    'r156': '围受孕期补充叶酸（0.4 mg/d，高危 4 mg/d）主要用于预防神经管缺陷（NTD，如无脑儿、脊柱裂）。',
    'r170': '修饰基因本身不决定性状，但可加强或减弱主基因的外显率或表现度。',
}

def topic_lookup():
    mapping = {}
    for number, spec in TOPICS.items():
        anchor = topic_id(number) if number[0].isdigit() or number.startswith('E') else number
        for token in spec.split():
            start, _, end = token.partition('-')
            if not end:
                keys = [start]
            else:
                keys = [start[0] + str(n).zfill(len(start)-1)
                        for n in range(int(start[1:]), int(end[1:])+1)]
            for key in keys:
                if key in mapping:
                    raise ValueError('Duplicate question mapping: ' + key)
                mapping[key] = anchor
    return mapping


def plain(value):
    root = html.fragment_fromstring(value, create_parent='div')
    for node in root.xpath('.//p|.//br'):
        node.tail = '\n' + (node.tail or '')
    return root.text_content().strip()


def make_bank(page, folder, mark, tabs):
    questions = json.loads((SOURCE / 'questions.json').read_text('utf8'))
    mapping = topic_lookup()
    if len(questions) != len(mapping) or set(mapping) != {q['id'] for q in questions}:
        raise ValueError('Unmapped question IDs: ' + str(set(mapping) ^ {q['id'] for q in questions}))
    lecture = {}
    for ch in page.xpath('//main/section'):
        for kp in ch.xpath('./article[contains(concat(" ",@class," ")," g-kp ")][@id]'):
            lecture[kp.get('id')] = (ch.get('id'), kp.get('data-kp-title'))
        for h in ch.xpath('./h3[@id]'):
            title = h.find('span').text + ' ' + (h.find('span').tail or '').strip()
            lecture[h.get('id')] = (ch.get('id'), title)
    rows = []
    counts = Counter()
    kp_counts_all = Counter()
    kp_counts_default = Counter()
    for q in questions:
        key = q['id']
        anchor = mapping[key]
        chapter, heading = lecture[anchor]
        counts[chapter] += 1
        kp_counts_all[anchor] += 1
        if q['type'] in ('mcq', 'tf', 'image'):
            kp_counts_default[anchor] += 1
        stem = plain(q['stem']) or PROMPTS[key]
        answer = plain(q['answerHtml'])
        row = dict(id=key, chapter=chapter, anchor=anchor, heading=heading, type=TYPES[q['type']],
                   prompt=stem, explanation=answer, source=q['source'])
        if key in NOTES:
            row['note'] = NOTES[key]
        if q['type'] == 'mcq':
            row.update(options=q['options'], answer=q['answerIndex'])
        elif q['type'] == 'tf':
            row.update(options=['正确', '错误'], answer=0 if q['answerBool'] and key != 't03' else 1)
        elif q['type'] == 'def':
            row['explanation'] = q['cn'] + '\n' + answer
        elif q['type'] == 'image':
            row['images'] = []
            for image in q['images']:
                name = Path(image['src']).name
                shutil.copyfile(SOURCE / name, folder / name)
                row['images'].append(name)
            row['caption'] = q['caption']
        elif q.get('inline'):
            row['inline'] = True
            if stem == answer:
                row['explanation'] = ''
        if q['type'] == 'recall' and not q.get('inline') and stem == answer:
            row.update(inline=True, explanation='')
        if not row['prompt'] or ('options' in row and not 0 <= row['answer'] < len(row['options'])):
            raise ValueError(key)
        rows.append(row)
    if set(counts) != set(CHAPTERS):
        raise ValueError('Missing genetics chapter')
    links = []
    for n, (cid, (name, _)) in enumerate(CHAPTERS.items(), 1):
        links.append(f'<li><a class="map-node" href="#{cid}" data-chapter-id="{cid}">'
                     f'<span class="node-index">{n:02d}</span>'
                     f'<span class="node-body"><strong>{name}</strong><small>{counts[cid]} 道题</small></span></a></li>')
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    doc = f"""<!doctype html><html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>医学遗传学 · 题库</title>
<link rel="stylesheet" href="/physiology/themes.css"><link rel="stylesheet" href="/physiology/android.css">
<link rel="stylesheet" href="/courses.css"><link rel="stylesheet" href="reader.css">
<script src="/preferences.js"></script><script defer src="/course-switch.js"></script></head>
<body class="android-app genetics" data-screen="bank" data-view="map" data-bank-slug="genetics" data-bank-key="genetics-site-bank-v1">
<div class="app-bar"><div class="app-bar-inner">{mark}<a href="checklist.html">复习讲义</a></div></div>
<div class="reader" data-page="bank">
<section id="bank-map" class="study-map" data-bank-slug="genetics" data-bank-key="genetics-site-bank-v1">
<header class="map-root"><h1>医学遗传学题库</h1><p id="bank-count"></p></header>
<ul class="branches" aria-label="题库章节">{''.join(links)}</ul>
<div class="credit">本题库与读图资料整理自 <a href="{escape(SITE)}">医学遗传学 · 考前速通复习站</a>，谨向原作者致以诚挚谢意。</div>
</section>
<div id="bank-study" hidden></div></div>{tabs}
<script type="application/json" id="question-data">{data}</script>
<script src="genetics_bank.js"></script><script src="/swipe.js"></script></body></html>"""
    (folder / 'bank.html').write_text(doc, encoding='utf8')
    shutil.copyfile(ROOT / 'web' / 'genetics_bank.js', folder / 'genetics_bank.js')
    from genetics_enhance import attach_kp_question_counts
    attach_kp_question_counts(page, kp_counts_all, kp_counts_default)
    return set(counts) | set(mapping)

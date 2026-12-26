"""Mobile projection of the handout. Source labels stay in the desktop documents."""
import re
from lxml import html

ANSWERS = {
    'practice3': '平衡易位携带者的遗传物质总量通常没有明显增减。减数分裂时，重排染色体可能不均衡分离，使配子同时带有片段缺失和重复。受精后，子代相关基因的剂量发生改变，可能影响正常发育。',
    'practice5': '外显率指某种基因型的携带者中，出现相应表型的人所占的比例。外显不全时，部分携带者完全没有可识别的表现。表现度差异则指已经发病的人症状或严重程度不同。例如母子都发病而孩子症状更重，属于表现度差异。',
    'practice7': '同一卵细胞内可以同时存在正常和变异的线粒体 DNA。遗传瓶颈使不同卵细胞获得的变异比例不同，复制分离又使各组织的变异比例发生变化。当某组织的能量供应不能满足需要时，就会出现功能障碍。因此同胞的症状和严重程度可能不同。',
    'practice9': 'β 链合成减少，使多余的 α 链无法配对。游离 α 链在红系前体细胞中沉淀并造成损伤，导致无效造血。进入循环的红细胞寿命也会缩短，两者共同造成贫血。贫血进一步刺激骨髓代偿性增生。',
    'practice11': '重链可变区由不同的 V、D、J 片段重排而成，轻链可变区由 V、J 片段重排而成。片段连接处的碱基增减以及不同重链和轻链的配对进一步增加组合数。抗原刺激后，体细胞高频突变还可继续改变可变区序列。',
    'practice16': '基因补充提供一个有功能的拷贝，原有变异可以保留。基因修正则以恢复受影响位点的正常序列为目标。两项局限是治疗基因可能难以长期稳定表达，以及免疫反应可能造成损害，因此需要随访疗效和安全性。',
}


def clean_text(text):
    text = re.sub(r'见第 *\d+ *章第 *[\d–、]+ *张。|第 *\d+ *章第 *[\d–、]+ *张。|见绪论第 24 张。', '', text)
    text = re.sub(r'按第 *\d+ *章第 *[\d–、]+ *张给出的|沿用课件第 *[\d–]+ *张的|按课件第 19 页，|第 *[\d–]+ *页(?:把|要求|再问)?', '', text)
    for old, new in {
        '课件 Holzinger':'Holzinger','按第 3 章第 35 张的分辨率选':'可选',
        '英文词汇 · 原资料顺序':'英文词汇','原版考点':'重点回顾','考前速记 · 重点回顾':'考前速记','课件中的':'','课件的 ':'','按课件的':'按',
        '在课件例子中':'','按课件公式':'按公式','课件以点突变为主':'以点突变为主','课件案例':'本例',
        '课件给出 B 项':'答案是','课件另举':'考虑','按本课第 25 张幻灯片记':'记',
        '按本课简化模型':'按简化模型','思考题还要求区分':'区分','按课件分类，':'',
        '课件用':'用','旧课件中可见 PGD 一词':'旧称 PGD','按课件时间轴做配伍题':'产前检查的时间与取样',
        '课件列出的复习时间窗为':'','课件时间窗只用于课程记忆。':'','课件以':'以',
        '读题时留意课件末行另列的 2.75%。':'','课件 AR':'AR','简化假设。若':'若',
        '课件给定的技术中如何选':'怎样选择检测技术','课件列常规':'常规','原稿只纠正了外显子。':'',
        '原稿判对，截图中有不同表述。':'','此题保留原判，复习时注意检测方法和题干年代。':'',
        '截图中':'','投稿未附该病原考图。':'','原选项缺失。':'','按回忆指':'',
        '回忆题问器官移植配型中重点关注的 HLA 位点，原答是什么':'器官移植配型中重点关注哪个 HLA 位点',
        '回忆答 ':'','原稿举无脑儿，':'','文字稿记高通量测序，截图另列连锁分析。':'',
        '截图的血友病 A 例给':'以血友病 A 为例，若男性患病率为','，文字稿本题未给数值':'',
        '文字稿只给了中文名。补写功能时举':'举例可写','原稿写“细胞色素氧化酶”，':'',
        '回忆原句不清，':'','投稿答案冲突。':'','回忆涉及':'考虑','回忆指向':'提示','回忆中哪种':'哪种',
        '投稿表述有差异，':'','回忆举 O 母 A 子。':'','第 5 篇另考虑 α 地贫。':'',
        '按照本课 Rh 课件，':'Rh 系统中，','按第 11 章幻灯片 25 为对。这里记录课程口径。':'对。D 抗原的免疫原性最强。',
        '回忆稿用“最常用”，此处只考技术归类。':'','投稿记为第 2 个候选，理由是五人共有。缺原始电泳图，仅能记录回忆，共有条带不等于致病证据。':'五人共有的条带可用于筛选候选基因，但共有条带不能单独证明致病。',
        '2026 投稿还列 CNV。':'','截图提及 SNP、RFLP、STR，对 CNV 的记录不一致。':'',
        '2024 补充　':'','2024 问法':'换个问法','原题未细分':'需看具体条件',
        '参看本地《医学遗传学读图题》开头线粒体病组。':'','回忆列 ':'可用的标记包括 ',
        '不同投稿用词有差异。':'','投稿两种写法都有。':'','三小问合为一组。':'',
    }.items():
        text = text.replace(old, new)
    return text.replace('假设若二人','若二人').replace('随体大小、次缢痕和着丝粒周围异染色质差异作为多态性例子','随体大小、次缢痕和着丝粒周围异染色质差异均可体现多态性')


def simplify(page, name):
    body = page.find('body')
    for el in page.xpath('//a[starts-with(@href,"https:")]|//aside|//details/small'):
        el.drop_tree()
    for el in page.xpath('//details[@open]'):
        del el.attrib['open']
    if name == 'checklist.html':
        guide(page)
    else:
        # The chapter links point directly at a question or an illustrated topic.
        units = page.xpath('//article[@id]' if name == 'recall.html' else '//section[@id]')
        body.clear()
        for unit in units:
            uid = unit.get('id')
            if name == 'recall.html':
                if uid in ('Q096','Q097'):  # duplicate submission indices
                    continue
                for el in unit.xpath('./small|./a[@href="#idx"]'):
                    el.drop_tree()
            elif uid == 's5':  # desktop PDF page index
                continue
            unit.set('hidden','')
            body.append(unit)
        body.append(html.fragment_fromstring('<footer class="turn"><button>上一项</button><span></span><button>下一项</button></footer>'))
    for el in body.xpath('.//p|.//summary|.//h2|.//h3|.//h4|.//b|.//a'):
        if el.text:
            el.text = clean_text(el.text)


def style_chapter(ch):
    # Keep title text and anchors in the HTML, including when styles are off.
    banner = html.Element('div', {'class': 'chapter-title'})
    banner.append(ch.find('small'))
    banner.append(ch.find('h2'))
    ch.insert(0, banner)
    for heading in ch.xpath('./h3'):
        number, sep, title = heading.text.partition('　')
        if sep:
            heading.text = None
            index = html.Element('span', {'class': 'section-number'})
            index.text = number
            index.tail = ' ' + title
            heading.insert(0, index)
    for heading in ch.xpath('./div[@class="case"]/h3'):
        heading.text = re.sub(r'^例题\s*', '', heading.text)
        badge = html.Element('span', {'class': 'example-label'})
        badge.text = '例题'
        heading.getparent().insert(0, badge)


def guide(page):
    chapters = page.xpath('//main/section')
    if len(chapters) != 17 or len(page.xpath('//details[@class="quiz practice"]')) != 9:
        raise ValueError('Check the course guide chapter and practice structure')
    script = page.xpath('//script')[0]
    core, marker, _ = script.text.partition("const sel=document.querySelector('select');")
    if not marker:
        raise ValueError('Check the handout navigation script')
    script.text = core[:core.index('function allOpen')] + core[core.index('const percent='):]
    for el in page.xpath('//div[@class="tools"]|//*[@id="training"]'):
        el.drop_tree()
    header = page.xpath('//header')[0]
    header.clear()
    header.append(html.fragment_fromstring("""
      <div class="scores"><h1>期末分值 <span>100 分</span></h1>
        <div><b>60</b>选择题<small>60 题 × 1 分</small></div>
        <div><b>24</b>中文简答<small>3 题 × 8 分</small></div>
        <div><b>16</b>英文简答<small>2 题 × 8 分</small></div>
      </div>"""))
    header.append(html.fragment_fromstring('<h2>章节目录</h2>'))
    page.xpath('//nav')[0].set('aria-label','章节目录')
    names = {el.get('href')[1:]:el.text_content() for el in page.xpath('//nav/a')}
    # Keep the original anchor IDs even when the course order changes.
    for ch in chapters:
        key = ch.get('id')
        ch.set('hidden','')
        ch.xpath('./small')[0].text = names[key]
        style_chapter(ch)
        for el in ch.xpath('./div[@class="study"]/small|./details[article[@class="new"]]'):
            # The 2024 variants remain available once, in the linked questions.
            el.drop_tree()
        for el in ch.xpath('./details[@class="quiz practice"]'):
            if el[0].text.startswith('英文'):
                el[1].text = ANSWERS[el.get('id')]
        for link in ch.xpath('./footer/a[@href="#top"]'):
            link.text = '章节目录'


"""Upgrade the genetics study guide into a structured, scenario-driven, high-yield reader.

Blends:
1. Clear numbered knowledge-point cards (分标知识点) & high-yield exam tags modeled on
   the Genetics Review Station (考前速通复习站).
2. Scenario-based clinical & problem understanding (情景式理解 + 题目情景剖析) from
   the local 26级 handout and past-exam case prompts.
3. Supplementary exam synthesis from the 36-page Medical Genetics Final Review DOCX
   (13 yellow-marked terms, 5 yellow-marked short answers, 11 high-frequency short
   answers, gene-locus & formula tables, image quick-IDs, and Chapter 12 errata).
4. Unified study-map directory, mastery checkboxes, cross-chapter search, and
   scenario-matched semantic callout boxes for both APK (mobile) and EXE (desktop).
"""
from __future__ import annotations

import json
import re
from html import escape
from lxml import etree, html

# Chapter metadata: (chapter_id, display_num, title, tag, accent_key)
CHAPTER_META = {
    's0':  ('01', '总论与分子基础',     '必考地基', 'teal'),
    's2':  ('02', '遗传的细胞学基础',   '核型显带', 'cobalt'),
    's3':  ('03', '染色体畸变与染色体病', '读图大户', 'terracotta'),
    's4':  ('04', '单基因遗传病',       '系谱必考', 'amber'),
    's5':  ('05', '多基因遗传病',       '计算高频', 'violet'),
    's7':  ('06', '群体遗传学',         '计算必练', 'emerald'),
    's8':  ('07', '生化遗传学',         '生化高频', 'rust'),
    's9':  ('08', '药物遗传学',         '五个经典', 'sage'),
    's10': ('09', '免疫遗传学',         'ABO / HLA', 'ocean'),
    's11': ('10', '肿瘤遗传学',         '机制高频', 'crimson'),
    's12': ('11', '出生缺陷',           '三级预防', 'ochre'),
    's6':  ('12', '线粒体遗传病',       '7 大特征', 'plum'),
    's14': ('13', '遗传病的诊断',       '技术选择', 'indigo'),
    's15': ('14', '遗传病的治疗',       '基因治疗', 'jade'),
    's16': ('15', '遗传咨询与预防',     '贝叶斯',   'slate'),
    's13': ('16', '表观遗传学',         '印记机制', 'magenta'),
}

# Crisp, searchable knowledge-point metadata:
# anchor -> (num, title, stars, badge, lead)
KP_META = {
    # Chapter 1 (s0)
    'scope': (
        '1.1', '医学遗传学研究对象与分支学科', 2, '基础必知',
        '先分清「基因型 vs 表型」与「研究对象决定学科分支」：看染色体选细胞遗传学，测酶/代谢物选生化遗传学，算群体频率选群体遗传学。',
    ),
    'history': (
        '1.2', '遗传学发展史、HGP 与基因组学', 2, '高频判断',
        '把关键人物与实验结果精准配对，并牢记「基因组文库是工具材料，不是基因组学分支学科」。',
    ),
    'features': (
        '1.3', '遗传病特征及与先天性、家族性疾病辨析', 3, '★★★ 标黄简答',
        '判断三者的核心标尺各不相同：遗传病看病因（遗传物质改变）、先天病看时间（出生即有）、家族病看分布（家系聚集），三者交叉而不等同。',
    ),
    'types': (
        '1.4', '五类遗传病的分类线索', 2, '框架建立',
        '拿到一道病历题，先锁定改变发生在「整条/片段染色体」「单个主效基因」「多基因+环境」「mtDNA」还是「仅体细胞」。',
    ),
    'environment': (
        '1.5', '遗传因素与环境因素的相对作用', 1, '情景理解',
        '同一单基因缺陷（如 G6PD 缺乏）平时可完全无症状，吃蚕豆或用氧化药才诱发急性溶血——这就是「遗传基础 + 环境诱因」。',
    ),
    'clinical': (
        '1.6', '临床遗传学三原则：多效性、变异性与异质性', 2, '易混辨析',
        '读题先圈「相同」和「不同」修饰谁：一因多果＝多效性；同变异轻重不一＝变异性；异因同果＝遗传异质性。',
    ),
    's1': (
        '1.7', '基因结构、断裂基因、TATA 盒与 GT–AG 法则', 3, '★★★ 2026 名解',
        '把一个真核基因按「基因组 DNA → 前体 mRNA → 成熟 mRNA」读三遍，瞬间分清外显子、内含子、UTR、TATA 盒、GT–AG 与假基因。',
    ),
    'expression': (
        '1.8', '基因表达：中心法则、转录加工与遗传密码', 2, '选择常考',
        '做序列推导题先看链的方向（5′→3′ 还是 3′→5′）和链名（编码链直接 T→U；模板链先 3′→5′ 互补），再记 AUG 起始与 AAA/AAG 赖氨酸。',
    ),
    'mutation': (
        '1.9', '基因突变分类：碱基替换、移码与剪接突变', 3, '★★★ 必考选择',
        '同一处碱基变化可同时从「碱基类别（转换/颠换）」「位置（剪接/启动子）」「蛋白后果（同义/错义/无义/移码）」三个维度命名。',
    ),
    'repair': (
        '1.10', 'DNA 损伤、五大修复途径与修复缺陷病', 2, '病例联想',
        '人类清除紫外线嘧啶二聚体靠核苷酸切除修复（NER，不是光复活），对应经典病例为着色性干皮病（XP）。',
    ),
    'repeat': (
        '1.11', '动态突变、三核苷酸扩增与遗传早现', 3, '★★★ 2026 名解',
        '三核苷酸串联重复在代际传递中扩增导致遗传早现；锁定「HTT-CAG 编码区」「FMR1-CGG 5′UTR」「DMPK-CTG 3′UTR」三条致病路径。',
    ),

    # Chapter 2 (s2)
    'g3-1': (
        '2.1', '染色质包装、核小体与 Barr 小体（Lyon 假说）', 2, '高频概念',
        '分清「常染色质（松散活跃）vs 常染色体（非性染色体）」，记住 Barr 小体数＝X 染色体数 − 1。',
    ),
    'g3-2': (
        '2.2', '同源染色体、姐妹染色单体与分裂期 DNA 计数', 2, '计数必会',
        '染色体条数看「着丝粒个数」，核 DNA 分子数看「染色单体总条数」：复制后 G2 期仍是 46 条染色体，但有 92 个 DNA 分子。',
    ),
    'g3-3': (
        '2.3', '减数分裂分期、交叉互换与配子发生', 2, '名解高频',
        '减Ⅰ分开同源染色体（粗线期交叉互换），减Ⅱ分开姐妹染色单体；减数分裂不分离是染色体数目异常的核心细胞学基础。',
    ),
    'g3-4': (
        '2.4', '染色体核型、区带命名（1q25）与显带技术', 3, '★★★ 2026 名解',
        '从着丝粒向末端编号：1q25＝1 号染色体长臂 2 区 5 带；G 显带分辨率约 5–10 Mb，FISH 约 100–200 kb，CMA 可到 kb 级。',
    ),

    # Chapter 3 (s3)
    'g4-1': (
        '3.1', '染色体数目畸变：多倍体、非整倍体、嵌合体与 UPD', 3, '★★★ 高频简答',
        '先判「整套改变（三倍体 69 / 四倍体 92）」还是「个别增减（三体最常见）」；卵裂期不分离或丢失形成嵌合体。',
    ),
    'g4-2': (
        '3.2', '染色体结构畸变：缺失、倒位、易位与罗伯逊易位', 3, '★★★ 必考大题',
        '熟记 del / dup / inv / ins / t / i / r / rob 八大符号；13/14、14/21 罗伯逊易位携带者仅 45 条染色体且表型正常，但生育易产不平衡配子。',
    ),
    'g4-3': (
        '3.3', '21 三体综合征（唐氏综合征）分型与确诊预防', 3, '★★★ 标黄简答',
        '见到「眼距宽、鼻梁低平、伸舌流涎、通贯掌、肌张力低下、先心」秒定 21 三体；确诊首选 G 显带核型分析（NIPT/唐筛仅筛查）。',
    ),
    'g4-4': (
        '3.4', '常见常染色体与性染色体综合征鉴别速查', 3, '★★★ 读图大户',
        '抓「最特异题眼」秒杀读图与选择：18 三体握拳摇椅足、13 三体唇腭裂多指、5p− 猫叫、Turner 矮小蹼颈、Klinefelter 小睾丸、脆性 X 巨睾大耳。',
    ),

    # Chapter 4 (s4)
    'g5-1': (
        '4.1', '系谱符号、先证者与纯合/杂合基础概念', 3, '★★★ 2026 名解',
        '系谱图中的「圆心黑点/半涂」常标记伴 X 隐性女性携带者，「双横线」为近亲婚配；区分 homozygous（形容词）与 homozygotes（名词）。',
    ),
    'g5-2': (
        '4.2', '五种单基因遗传方式特征与系谱四步判别', 3, '★★★ 系谱必考',
        '无中生有→隐性，代代相传→显性；男传男排 X 连锁，女病父必病→XR，父病女全病→XD，全男父传子→Y 连锁。',
    ),
    'g5-3': (
        '4.3', '外显率、表现度、延迟显性与独立概率计算', 3, '★★★ 计算必练',
        '外显率答「发不发病（全或无）」，表现度答「病得轻还是重」；算两病并发概率用乘法原理，算健康同胞携带 AR 用 2/3 条件概率。',
    ),
    'g5-4': (
        '4.4', '多效性、遗传异质性、修饰基因与遗传早现', 3, '★★★ 高频简答',
        '两聋哑患者生出正常孩子＝基因座异质性（AAbb×aaBB→AaBb）；DMD 与 BMD 同基因不同突变＝等位基因异质性。',
    ),

    # Chapter 5 (s5)
    'g6-1': (
        '5.1', '数量性状与质量性状、多基因累加效应', 2, '名解常考',
        '质量性状分 2–3 群（不连续，如 ABO 血型）；数量性状呈单峰连续正态分布，由多对微效基因累加效应 + 环境共同决定。',
    ),
    'g6-2': (
        '5.2', '易患性、发病阈值与正态分布模型', 2, '选择高频',
        '易感性只看遗传，易患性＝遗传 + 环境；正态分布曲线上「阈值右侧尾部面积」即群体发病率。',
    ),
    'g6-3': (
        '5.3', '遗传度（h²）与双生子估算', 2, '概念辨析',
        '遗传度衡量群体易患性变异中遗传因素的相对贡献，h² 越大遗传作用越大；用双生子一致率估算 h²=(C_MZ−C_DZ)/(1−C_DZ)。',
    ),
    'g6-4': (
        '5.4', '多基因病再发风险：Edward 公式与 Carter 效应', 3, '★★★ 计算高频',
        '先验条件再套 Edward 公式 f=√P（P=0.1%~1%，h²=70%~80%）；Carter 效应记清「低发性别阈值高→患者子女风险高→儿子更易达低阈值」。',
    ),

    # Chapter 6 (s7)
    'g8-1': (
        '6.1', '孟德尔群体、基因库与基因频率直接计算', 2, '计算地基',
        '共显性位点（如 MN 血型）无需假设平衡，直接按等位基因份数算：p = (2×AA + Aa) / (2N)。基因库是全部等位基因，不是全部基因型。',
    ),
    'g8-2': (
        '6.2', 'Hardy–Weinberg 遗传平衡定律与 χ² 检验', 3, '★★★ 高频简答',
        '大群体、随机婚配、无突变/选择/迁移时 p²+2pq+q²=1；做 χ²=Σ(O−E)²/E（df=1），大于 3.84 拒绝平衡（越大越不平衡）。',
    ),
    'g8-3': (
        '6.3', '群体患病率、携带率与 XR（红绿色盲）反推计算', 3, '★★★ 标黄简答',
        '先定遗传方式再反推：AR 患者=q²、携带≈2q；XR 男患者=q、女携带=2pq、女患者=q²（男 7%→女携带 13.02%、女患 0.49%）。',
    ),
    'g8-4': (
        '6.4', '改变基因频率的因素：迁移、漂变、近亲婚配（F 值）', 3, '★★★ 2026 名解',
        '小群体随机抽样→遗传漂变；群体合并按人数加权平均；近婚系数常染色体表兄妹 F=1/16，X 连锁姨表 3/16、舅表 1/8、姑表/堂表 0。',
    ),
    'g8-5': (
        '6.5', '自然选择、相对适合度（f）、选择系数（s）与遗传负荷', 3, '★★★ 2026 名解',
        '适合度 f＝患者平均子女数 / 正常同胞平均子女数，选择系数 s＝1−f；选择对隐性基因清除慢（隐藏在杂合子中）。',
    ),

    # Chapter 7 (s8)
    'g9-1': (
        '7.1', '生化遗传学：分子病与先天性代谢缺陷（IMD）', 3, '★★★ 2026 名解',
        'Pauling 提出「分子病」（蛋白结构/数量异常），Garrod 提出「先天性代谢缺陷 IMD」（酶缺陷致底物蓄积/产物缺乏/旁路增多）。',
    ),
    'g9-2': (
        '7.2', '血红蛋白病：镰状细胞贫血（HbS）与 α/β 地中海贫血', 3, '★★★ 高频简答',
        '一句话分清：HbS 是 HBB 第 6 位 GAG→GTG（Glu→Val）错义突变；α 地贫（16p13.3）以缺失为主（4 缺=Hb Bart′s 水肿）；β 地贫（11p15.4）以点突变为主。',
    ),
    'g9-3': (
        '7.3', '苯丙酮尿症（PKU）分子机制、临床与筛查治疗', 3, '★★★ 标黄简答',
        'AR、PAH（12q23.2）缺陷→Phe 不能转 Tyr→旁路苯丙酮酸/苯乙酸蓄积（鼠尿味）+ 黑色素少（毛发浅）+ 智力落后；新生儿筛查+低 Phe 饮食。',
    ),
    'g9-4': (
        '7.4', '常考代谢病与分子病：Wilson、G6PD、DMD、血友病与溶酶体病', 3, '★★★ 读图必考',
        '用「基因—酶/蛋白—标志体征」一一锚定：Wilson=ATP7B+K-F 环、半乳糖血症=GALT+白内障、DMD=Xp21.2+Gowers 征、血友病 A=F8+关节血肿、Gaucher=β-葡糖脑苷脂酶。',
    ),

    # Chapter 8 (s9)
    'g10-1': (
        '8.1', '药物遗传学基础：药动学、药效学与Ⅰ/Ⅱ相代谢酶', 2, '基础必知',
        'Ⅰ相反应（氧化还原水解）以肝细胞色素 CYP450 为主；Ⅱ相反应（结合反应）包括 NAT2、UGT、TPMT；「性格」不是药动/药效影响因素。',
    ),
    'g10-2': (
        '8.2', '经典药物代谢多态性：异烟肼（NAT2）、华法林与琥珀酰胆碱', 3, '★★★ 高频选择',
        '异烟肼慢灭活（NAT2 活性低）易多发性神经炎；华法林看 CYP2C9（代谢）+ VKORC1（靶点）；琥珀酰胆碱敏感为丁酰胆碱酯酶缺陷致呼吸暂停延长。',
    ),
    'g10-3': (
        '8.3', 'G6PD 缺乏症（蚕豆病）的氧化溶血机制', 2, '机制常考',
        'G6PD（Xq28，X 连锁不完全显性）缺乏→磷酸戊糖途径 NADPH↓→还原型谷胱甘肽 GSH↓→遇蚕豆/伯氨喹/磺胺发急性溶血与 Heinz 小体。',
    ),
    'g10-4': (
        '8.4', '基因-环境相互作用：乙醇代谢（ALDH2）与恶性高热（RYR1）', 3, '★★★ 2025 实考',
        'ALDH2 催化乙醛→乙酸，活性低者乙醛蓄积脸红心悸；恶性高热与 RYR1 钙通道异常相关，术前查 CPK/家族史，丹曲林为特效药。',
    ),

    # Chapter 9 (s10)
    'g11-1': (
        '9.1', '红细胞血型遗传：ABO、孟买型、MN 与 Rh 系统', 2, '经典推断',
        'ABO 位于 9q34.2（IA/IB 共显性、i 隐性），孟买型（hh）缺 H 抗原表型为 O 却可传 IA/IB；Rh（1p36.11）抗原强度 D>E>C>c>e。',
    ),
    'g11-2': (
        '9.2', '新生儿溶血症（HDN）：ABO 溶血 vs Rh 溶血', 3, '★★★ 2025 实考',
        'ABO 溶血最常见于「O 型母 + A 型（或 B 型）婴」，第一胎即可发生；Rh 溶血为 Rh 阴母 + Rh 阳婴，第一胎致敏、第二胎 IgG 抗 D 溶血重。',
    ),
    'g11-3': (
        '9.3', 'HLA 复合体、单倍型遗传与器官移植配型', 3, '★★★ 高频选择',
        'HLA（6p21.3）高度多态、共显性、单倍型连锁遗传；同胞完全相同 1/4、半相同 1/2、完全不同 1/4；器官移植配型最重要位点为 HLA-DR。',
    ),
    'g11-4': (
        '9.4', '免疫球蛋白（Ig）结构与抗体多样性产生机制', 2, '重点理解',
        'IgG 血清含量最高且唯一过胎盘，IgM 五聚体分子量最大；抗体多样性源于 V(D)J 重排、连接多样性、轻重链组合与体细胞高频突变。',
    ),
    'g11-5': (
        '9.5', '免疫缺陷病与自身免疫病遗传基础', 1, '补充辨析',
        'X 连锁 SCID（IL2RG）最常见，ADA-SCID（20q13，AR）是 1990 年首例基因治疗疾病；强直性脊柱炎强关联 HLA-B27。',
    ),

    # Chapter 10 (s11)
    'g12-1': (
        '10.1', '肿瘤遗传易感性与遗传性肿瘤综合征辨析', 2, '2025 实考',
        '肿瘤本质是体细胞遗传/表观改变；识别常见遗传性肿瘤（RB/Wilms/NF1/FAP），注意着色性干皮病（XP）本质为 DNA 修复缺陷病而非“遗传性恶性肿瘤本身”。',
    ),
    'g12-2': (
        '10.2', '原癌基因、癌基因、抑癌基因（RB1/TP53）与 Ph 染色体', 3, '★★★ 2026 名解',
        '2026 新考 oncogene 与 TSG 两道名解！记清原癌基因≠癌基因，p53 为「基因组卫士」，Ph 染色体为 t(9;22)(q34;q11.2) 形成 BCR-ABL1 融合基因。',
    ),
    'g12-3': (
        '10.3', 'Knudson 二次打击假说与视网膜母细胞瘤（RB）', 3, '★★★ 读图高频',
        'RB1（13q14.2）在细胞水平呈隐性（双等位失活才癌变）、在家系水平呈显性易感；遗传型双侧早发（1次胚系+1次体细胞），散发型单侧晚发（2次均体细胞）。',
    ),
    'g12-4': (
        '10.4', '肿瘤单克隆起源、干系/旁系与多步骤损伤演进', 2, '名解选择',
        '多数肿瘤源自单个突变细胞（单克隆起源），随克隆演化形成占优势的干系（stem line）；结肠癌「正常→腺瘤→癌」印证多步骤损伤假说。',
    ),

    # Chapter 11 (s12)
    'g13-1': (
        '11.1', '出生缺陷定义与四类发育异常（畸形/变形/畸化/发育不良）', 3, '★★★ 2026 名解',
        '出生缺陷指胚胎发育异常、出生即存的结构/功能/代谢/精神行为异常；区分畸形（内在异常）、变形（机械压迫）、畸化（外因破坏）、发育不良（组织异常）。',
    ),
    'g13-2': (
        '11.2', '胚胎发育关键期、滋养层分化（CDX2）与致畸敏感窗', 2, '高频判断',
        '器官发生关键期为受精后第 3–8 周（心脏最敏感期在孕早期，非孕中期）；受精后 3–4 天卵裂异常可致嵌合体；滋养层关键转录因子为 CDX2。',
    ),
    'g13-3': (
        '11.3', '神经管缺陷（NTD）、先天性心脏病与唇腭裂', 3, '★★★ 读图高频',
        '神经管由外胚层第 3–4 周闭合形成，围孕期补叶酸（0.4 mg/d，高危 4 mg/d）防 NTD；无脑儿/脊柱裂产筛看母血 AFP↑ + B 超 + 羊水 AChE↑。',
    ),
    'g13-4': (
        '11.4', 'WHO 出生缺陷三级预防体系', 3, '★★★ 标黄简答',
        '一级孕前防发生（叶酸/婚检/风疹疫苗），二级产前减出生（唐筛/NIPT/B 超/羊穿），三级产后减致残（PKU/甲低/G6PD/听力新生儿筛查+早治）。',
    ),

    # Chapter 12 (s6)
    'g14-1': (
        '12.1', '线粒体基因组（mtDNA）结构特点与高突变率', 2, '选择高频',
        '人 mtDNA 为 16,569 bp 双链闭环（H 链/L 链），37 个基因（13 蛋白+22 tRNA+2 rRNA），无内含子、唯一非编码区 D-loop、无组蛋白且缺修复→高突变率。',
    ),
    'g14-2': (
        '12.2', '线粒体遗传七大特征与同质性/异质性', 3, '★★★ 高频简答',
        '背熟七大特征：半自主性、遗传密码不同、异质性、母系遗传、复制分离、高突变率、阈值效应；区分 homoplasmy（全相同）与 heteroplasmy（共存）。',
    ),
    'g14-3': (
        '12.3', '遗传瓶颈、复制分离与组织阈值效应', 2, '机制必懂',
        '卵子发生期 mtDNA 拷贝数骤减（遗传瓶颈）+ 分裂随机分配（复制分离）→同胞间突变比例迥异；能量需求越高阈值越低（脑>骨骼肌>心脏>胰腺/肾>肝）。',
    ),
    'g14-4': (
        '12.4', 'mtDNA 突变类型与典型线粒体病鉴别', 3, '★★★ 高频简答',
        '点突变看 LHON / MELAS（卒中样+高乳酸）/ MERRF（肌阵挛+破碎红纤维）/ 链霉素耳聋（m.1555A>G）；大片段缺失看 KSS / CPEO；Leigh 累及基底节+脑干。',
    ),

    # Chapter 13 (s14)
    'g15-1': (
        '13.1', '遗传病诊断路径、对象与分子诊断定义', 2, '名解常考',
        '基因诊断（gene diagnosis）用分子生物学技术检测 DNA/RNA 结构或表达变化以诊断疾病；诊断覆盖现症、症状前、携带者及产前/植入前。',
    ),
    'g15-2': (
        '13.2', '细胞与分子检测技术选择：核型、FISH、CMA、PCR 与测序', 3, '★★★ 读图选择',
        '按尺度选技术：数目/平衡易位→G 显带（5–10 Mb）；已知微缺失/融合→FISH（100–200 kb）；全基因组微缺失/UPD→CMA（不能查平衡易位）；点突变验证→Sanger；PCR 特异性取决于引物。',
    ),
    'g15-3': (
        '13.3', '定位克隆、连锁分析与关联分析（GWAS）', 2, '高频辨析',
        '家系连锁分析粗定位候选区间（配合图谱与测序精确定位致病基因）；群体关联分析（GWAS）找易感位点，相关性不直接等于因果致病。',
    ),
    'g15-4': (
        '13.4', '产前筛查（NIPT）、产前诊断（CVS/羊穿）与 PGT', 2, '名解判断',
        'NIPT/唐筛只是筛查，阳性须经绒毛活检（10–13⁺⁶ 周）或羊水穿刺（16–22 周）确诊；PGD/PGT 是在 IVF 胚胎植入前活检筛选正常胚胎；携带者筛查不属于产前诊断。',
    ),

    # Chapter 14 (s15)
    'g16-1': (
        '14.1', '遗传病治疗原则、层次与分类轴', 1, '框架理解',
        '按干预环节区分临床水平（手术/饮食）、生化代谢水平（限底物/补产物/酶替代）与基因水平（基因治疗/基因编辑）；不同分类轴勿混用。',
    ),
    'g16-2': (
        '14.2', '代谢调控、饮食限制、酶替代与器官移植', 1, '临床联系',
        'PKU 限制而非彻底去除苯丙氨酸（必需氨基酸）；Gaucher 用酶替代；Wilson 用青霉胺/锌剂排铜；重型地贫/SCID 可行造血干细胞移植。',
    ),
    'g16-3': (
        '14.3', '基因治疗（ADA-SCID）、靶细胞原则与基因编辑', 3, '★★★ 高频判断',
        '靶细胞原则上只能用体细胞、禁止生殖细胞；1990 年首例成功基因治疗为 ADA 缺乏症（ADA-SCID）；CRISPR/Cas9、TALEN、ZFN 为基因编辑，Array-CGH 不是。',
    ),
    'g16-4': (
        '14.4', '地中海贫血综合治疗与干细胞策略', 1, '拓展整合',
        '结合地贫串联三层目标：输血+去铁纠正贫血与铁过载，异基因造血干细胞移植重建正常造血，慢病毒/基因编辑重激活胎儿血红蛋白（HbF）。',
    ),

    # Chapter 15 (s16)
    'g17-1': (
        '15.1', '遗传咨询定义、步骤与五大伦理原则', 3, '★★★ 2026 名解',
        '2026 新考 genetic counseling 名解！核心伦理原则为「知情同意、非指令性、平等公开、隐私保护、持续支持」——强制建议违背非指令性原则。',
    ),
    'g17-2': (
        '15.2', '再发风险评估与孟德尔规律推导', 2, '名解常考',
        '再发风险评估是遗传咨询核心：先明确先证者诊断与遗传方式，区分单基因病（家系推导）与多基因病（经验风险/Edward 公式）。',
    ),
    'g17-3': (
        '15.3', '贝叶斯（Bayes）条件概率风险计算', 2, '动手实练',
        '四行表搞定贝叶斯：先验概率 → 条件概率（已有健康子女等新信息）→ 联合概率（相乘）→ 后验概率（归一化）。',
    ),
    'g17-4': (
        '15.4', '迟发病与外显不全的年龄校正风险', 1, '进阶应用',
        '面对 Huntington 等迟发显性病，把「活到某年龄仍未发病」作为条件概率纳入贝叶斯更新，后验携带风险随无症状年龄增长而下降。',
    ),
    'g17-5': (
        '15.5', '遗传筛查与阳性预测值（贝叶斯解读）', 1, '进阶应用',
        '罕见病群体筛查即使灵敏度与特异度都很高，阳性预测值仍受低患病率制约，因此筛查阳性必须经确诊试验验证。',
    ),

    # Chapter 16 (s13)
    'gE1': (
        '16.1', '表观遗传学定义、DNA 甲基化（5mC）与组蛋白修饰', 3, '★★★ 2026 名解',
        'DNA 序列未改变而基因表达发生可遗传、潜在可逆的改变；5mC 主要位于启动子 CpG 岛胞嘧啶 C5 位（抑制转录），检测金标准为重亚硫酸盐（BS）转化测序。',
    ),
    'gE2': (
        '16.2', '非编码 RNA：短链（miRNA/siRNA/piRNA）与长链（lncRNA）', 2, '高频判断',
        '短链 ncRNA（约 20–30 nt）包括 miRNA、siRNA、piRNA；lncRNA（>200 nt，如 Xist）属于长链非编码 RNA，不属于短链！',
    ),
    'gE3': (
        '16.3', '基因组印记与印记病：PWS、Angelman 与 BWS', 3, '★★★ 读图必考',
        '印记在生殖细胞形成时清除并按性别重建；15q11–q13 父源失表达（父缺/母 UPD）→ PWS，母源 UBE3A 失表达（母缺/父 UPD）→ Angelman；11p15.5→BWS。',
    ),
    'gE4': (
        '16.4', 'X 染色体失活（Lyon 假说）、脆性 X 与 Rett 综合征', 3, '★★★ 高频选择',
        'X 失活由 Xist lncRNA 介导，属表观遗传现象；脆性 X（FMR1 CGG>200 启动子高甲基化沉默）和 Rett（MECP2）属表观机制，5p− 猫叫综合征与表观遗传无关。',
    ),
}

# Scenario-matched supplementary callout boxes injected per knowledge point.
# Each entry: (kind, badge, title, items_or_html)
# kind in ('warn', 'formula', 'scene', 'steps')
KP_CALLOUTS = {
    'history': [
        ('warn', '易错避坑', '两大高频判断陷阱', [
            '<b>三大定律归属</b>：孟德尔提出<mark class="g-hl">分离定律、自由组合定律</mark>；摩尔根完善<mark class="g-hl">连锁与互换定律</mark>，切勿写成“全由孟德尔提出”。',
            '<b>基因组学分支</b>：结构/功能/比较基因组学是分支学科；<strong class="g-warn-txt">基因组文库</strong>是保存 DNA 片段克隆的研究工具，不是分支学科。HGP 四图＝遗传图、物理图、序列图、转录图（无“三维转录图”）。',
        ]),
    ],
    'features': [
        ('scene', '标黄简答情景', '考场标准答题骨架：遗传病特征 & 三概念辨析', [
            '<b>遗传病四特征</b>：① <mark class="g-hl">遗传物质改变</mark>（基因突变或染色体畸变，最根本）；② 垂直传递；③ 先天性倾向；④ 家族聚集性。',
            '<b>必补一句话（采分点）</b>：并非所有遗传病都先天起病（如 Huntington 成年起病），也非所有先天病/家族病都是遗传病（如风疹致畸、地方性甲状腺肿），散发新发变异也可无家族史。',
        ]),
    ],
    's1': [
        ('warn', '易错避坑', 'GT–AG 与 TATA 盒 3 个必躲陷阱', [
            '<b>内含子 vs 外显子</b>：GT–AG 法则位于<mark class="g-hl">内含子</mark>的 5′ 端（GT 供体）和 3′ 端（AG 受体），不是外显子！RNA 中写作 GU–AG；且仅适用于典型内含子。',
            '<b>编码序列范围</b>：DNA 编码序列只包括外显子的 CDS，<strong class="g-warn-txt">不含内含子</strong>；5′/3′ UTR 属外显子，能转录但不翻译。',
            '<b>TATA 盒定位</b>：核心启动子元件，位于转录起点上游约 <mark class="g-hl">−25~−30 bp</mark>，结合 TBP/TFIID 定位起始，不是转录起点本身。',
        ]),
    ],
    'mutation': [
        ('warn', '易错避坑', '突变类型辨析与 HbS 碱基纠错', [
            '<b>HbS 经典错义突变</b>：HBB 第 6 位密码子编码链 <mark class="g-hl">GAG→GTG</mark>（mRNA <mark class="g-hl">GAG→GUG</mark>，Glu→Val），是颠换＋错义（旧笔记写成 GAA→GUA 是错的！）。',
            '<b>无义 vs 延长</b>：无义突变＝编码密码子→终止密码子（提前终止）；终止密码突变＝终止→有义（肽链延长）。倒位/易位属染色体结构畸变，不属“点突变”。',
        ]),
    ],
    'repeat': [
        ('formula', '阈值速查', '四大动态突变与亲源效应速记', [
            '<b>脆性 X（FMR1, Xq27.3）</b>：5′UTR <mark class="g-hl">CGG</mark> 扩增，全突变 >200（母源扩增→甲基化沉默）。',
            '<b>Huntington（HTT, 4p16.3）</b>：编码区 <mark class="g-hl">CAG</mark> 扩增，≥40 致病（父源传递更易早现）。',
            '<b>强直性肌营养不良 1 型（DMPK, 19q13.3）</b>：3′UTR <mark class="g-hl">CTG</mark> 扩增，≥50 致病（母源更重，可先天型）。',
            '<b>SCA1（ATXN1, 6p22.3）</b>：编码区 <mark class="g-hl">CAG</mark> 扩增（父源偏多）。口诀：「FMR1/CTG 母源，HTT/SCA 父源」。',
        ]),
    ],
    'g3-4': [
        ('formula', '分辨率速查', '染色体检测四档分辨率一眼分清', [
            '<b>G 显带核型分析</b>：约 <mark class="g-hl">5–10 Mb</mark>（金标准，看数目 + 大片段 + 平衡易位，不能看微缺失/点突变）。',
            '<b>FISH（荧光原位杂交）</b>：约 <mark class="g-hl">100–200 kb</mark>（快速定位微缺失/融合；注意中文是“荧光原位杂交”，不是免疫荧光！不能查 UPD/LOH）。',
            '<b>CMA / aCGH / SNP array</b>：<mark class="g-hl">kb 级</mark>（查全基因组微缺失/微重复，SNP array 还可查 UPD/LOH；<strong class="g-warn-txt">不能查平衡易位</strong>）。',
            '<b>Sanger / NGS</b>：<mark class="g-hl">1 bp</mark>（点突变与精细定位）。',
        ]),
    ],
    'g4-1': [
        ('steps', '推导步骤', '染色体不分离 vs 染色体丢失（英文简答/中文高频）', [
            '<b>减Ⅰ不分离（同源染色体未分）</b> → 产生 <mark class="g-hl">2 个 (n+1) + 2 个 (n−1)</mark> 配子（全异常）。',
            '<b>减Ⅱ不分离（姐妹单体未分）</b> → 产生 <mark class="g-hl">1 个 (n+1) + 1 个 (n−1) + 2 个正常 n</mark> 配子。',
            '<b>卵裂期有丝分裂不分离</b> → 第一次卵裂形成 45/47 两系嵌合；第二次及以后形成 45/46/47 三系嵌合。',
            '<b>染色体丢失（后期滞后）</b> → 形成 1 个单体 (2n−1) + 1 个正常 (2n) 子细胞（如 45,X/46,XX）。',
        ]),
    ],
    'g4-2': [
        ('scene', '高频简答情景', '13/14 罗伯逊易位携带者怀孕 40 天怎么答？', [
            '<b>孕期检查路径</b>：现孕 40 天可行遗传咨询，后续可先做 NIPT（筛查，不能确诊）+ 超声，关键于 <mark class="g-hl">孕 10–13⁺⁶ 周绒毛活检</mark> 或 <mark class="g-hl">孕 16–22 周羊水穿刺</mark> 行胎儿核型分析确诊（下次备孕可选 PGT）。',
            '<b>胎儿可能核型</b>：① 正常 46,XX/XY；② 平衡易位携带者 <mark class="g-hl">45,XX(XY),−13,−14,+rob(13;14)</mark>（表型正常）；③ 易位型 13 三体（46,−14,+rob）；④ 易位型 14 三体或 13/14 单体（多早期流产）。',
        ]),
        ('warn', '易错避坑', '两处核型勘误必记', [
            '<b>46,XXq−</b>（短臂/长臂缺失）属于<mark class="g-hl">染色体结构畸变</mark>，不是数目变异。',
            '<b>罗伯逊易位</b>只发生在 D 组（13–15）与 G 组（21、22）近端着丝粒染色体之间；<strong class="g-warn-txt">t(9;22) 是相互易位（Ph 染色体）</strong>，切勿混入罗伯逊易位！',
        ]),
    ],
    'g4-3': [
        ('scene', '标黄简答情景', '3 个月男婴特殊面容 + 母亲反复流产（2026 标黄必背）', [
            '<b>病例题眼</b>：眼距宽、鼻梁低平、眼裂小外眦上斜、张口伸舌流涎、低位耳、全身<mark class="g-hl">肌张力低下</mark>、通贯掌、先心杂音 + 母亲反复早期流产。',
            '<b>三步标准答法</b>：① <b>诊断</b>：21 三体综合征（Down 综合征）；② <b>首选确诊</b>：<mark class="g-hl">外周血染色体核型分析（G 显带）</mark>（区分标准型 92.5% / 易位型 5% / 嵌合型 2%；FISH 快速辅助；切勿答 NIPT/唐筛确诊！）；③ <b>预防</b>：高龄/反复流产夫妇核型排查 + 孕期唐筛/NIPT + 高危羊穿/绒毛确诊 + 易位携带者 PGT。',
        ]),
        ('warn', '易错避坑', '“身材明显肥胖”不是 21 三体特征！', [
            '选择题常把「身材明显肥胖」混入唐氏选项作为干扰项——21 三体典型是<mark class="g-hl">肌张力低下、通贯掌、特殊面容、智力低下、约 50% 伴先心</mark>；幼儿期肥胖贪食提示的是 <b>Prader–Willi 综合征</b>。',
        ]),
    ],
    'g4-4': [
        ('warn', '易错避坑', '小睾丸 vs 巨睾丸：别把 Klinefelter 和脆性 X 写反', [
            '<b>Klinefelter（47,XXY）</b>：身材瘦高、<mark class="g-hl">小睾丸</mark>、无精不育、乳房发育、X 染色质阳 + Y 荧光阳。',
            '<b>脆性 X（FMR1, Xq27.3）</b>：长脸、大耳、巨大下颌、<mark class="g-hl">青春期后巨睾丸</mark>、语言障碍/孤独样行为。',
            '<b>微小畸变综合征</b>：22q11.2（DiGeorge，先心+腭裂+胸腺/甲状旁腺发育不良低钙）、15q11–q13（PWS/AS，详见 16.3）。',
        ]),
    ],
    'g5-2': [
        ('steps', '系谱四步法', '30 秒锁定任意系谱遗传方式', [
            '<b>第 1 步 · 定显隐</b>：双亲正常生患儿（无中生有）→ <mark class="g-hl">隐性</mark>；代代连续传、患者双亲至少一病 → <mark class="g-hl">显性</mark>。',
            '<b>第 2 步 · 排伴性</b>：出现「父病子病（男传男）」→ 立刻排除 X 连锁（转向常染色体或 Y 连锁）。',
            '<b>第 3 步 · 判 X 连锁</b>：隐性中「女病父必病、母病子全病、男远多于女」→ <mark class="g-hl">XR</mark>；显性中「父病女全病、子全正常、女多于男」→ <mark class="g-hl">XD</mark>；仅有男性父传子 → <mark class="g-hl">Y 连锁</mark>。',
            '<b>第 4 步 · 看符号细节</b>：发现圆心黑点/半涂符号直接提示 <mark class="g-hl">XR 女性携带者</mark>；双横线提示近亲婚配（AR 风险↑）。',
        ]),
    ],
    'g5-4': [
        ('warn', '易错避坑', '基底节/脑干变性归属纠错（DOCX 勘误）', [
            '<b>Leigh 综合征（线粒体脑肌病）</b>：婴儿期起病、高乳酸、<mark class="g-hl">基底节 + 脑干对称性变性</mark>。',
            '<b>Huntington 病（HTT, 4p16.3）</b>：成人 30–50 岁起病、延迟显性 + 父源早现、<mark class="g-hl">尾状核/纹状体与皮质萎缩</mark>、舞蹈样动作与痴呆。旧题库将“基底节+脑干退化”归到 Huntington 属口径偏差，答题时注意区分！',
        ]),
    ],
    'g6-4': [
        ('formula', '公式速查', 'Edward 公式与 Carter 效应必背模板', [
            '<b>Edward 经验公式</b>：群体发病率 P 在 <mark class="g-hl">0.1%–1%</mark>、遗传度 <mark class="g-hl">70%–80%</mark> 时，一级亲属再发风险 <mark class="g-hl">f ≈ √P</mark>（如 P=0.49%=0.0049 → f=7%；唇裂 P=0.17% → f≈4.1%）。',
            '<b>Carter 效应（幽门狭窄：男 0.5% > 女 0.19%）</b>：低发性别（女性）阈值高→患者携带更多易感基因→<mark class="g-hl">女性患者的子女</mark>风险高于男性患者子女；且儿子阈值更低，故<strong class="g-warn-txt">女性患者的儿子风险最高</strong>（选“女性患者所生女儿最高”是错的！）。',
            '<b>唇腭裂再发风险排序</b>：双侧完全性唇裂伴腭裂 > 单侧完全性 > 单纯唇裂（病情越重、患者越多、亲缘越近，风险越高）。',
        ]),
    ],
    'g8-2': [
        ('scene', '高频计算情景', 'MN 血型 200 / 200 / 600 是否处于 HWE？（标准四步）', [
            '<b>① 算等位基因频率</b>：N=1000，p(M)=(2×200+200)/2000=<mark class="g-hl">0.3</mark>，q(N)=<mark class="g-hl">0.7</mark>。',
            '<b>② 算平衡期望人数 E</b>：MM=1000×0.3²=90，MN=1000×2×0.3×0.7=420，NN=1000×0.7²=490。',
            '<b>③ 算 χ² 检验量（df=1）</b>：χ²=(200−90)²/90 + (200−420)²/420 + (600−490)²/490 ≈ <mark class="g-hl">274.4</mark>。',
            '<b>④ 下结论</b>：χ² 远大于界值 <mark class="g-hl">3.84</mark>（P<0.05）→ <strong class="g-warn-txt">拒绝 HWE，不是平衡群体</strong>（注意：χ² 越大越偏离平衡，切勿记反！理想条件下随机婚配 1 代即可恢复平衡）。',
        ]),
    ],
    'g8-3': [
        ('formula', '标黄计算模板', '红绿色盲（XR）与常隐（AR）反推秒杀公式', [
            '<b>XR（红绿色盲，男患 7%）</b>：男性半合子 q = 0.07，p = 0.93 → 女性携带者 <mark class="g-hl">2pq = 2×0.93×0.07 = 13.02%</mark>；女性患者 <mark class="g-hl">q² = 0.0049 = 0.49%</mark>。',
            '<b>XR 速算例</b>：男患 1/12 → 女患 1/144；男患 1/5000 → 女患 1/25,000,000。',
            '<b>AR（白化病，10 万人 10 例）</b>：q² = 1/10000 → q = 0.01 → 携带者 2pq ≈ 2q = <mark class="g-hl">1/50（2%）</mark>。',
        ]),
    ],
    'g8-4': [
        ('formula', '必背数值表', '群体合并与近婚系数 F（常染色体 vs X 连锁）', [
            '<b>两群体合并</b>：p = (N₁p₁ + N₂p₂) / (N₁ + N₂)。例：75 人(0.8) + 25 人(0.2) → <mark class="g-hl">0.65</mark>（按人数加权，非直接平均）。',
            '<b>常染色体近婚系数 F</b>：同胞/亲子 <mark class="g-hl">1/4</mark>；半同胞/叔侄 <mark class="g-hl">1/8</mark>；一级表/堂兄妹 <mark class="g-hl">1/16</mark>；二级表亲 1/64。',
            '<b>X 连锁近婚系数 F（切勿全写 3/16！）</b>：姨表（两姐妹子女）<mark class="g-hl">3/16</mark>；舅表 <mark class="g-hl">1/8</mark>；<strong class="g-warn-txt">姑表 / 堂表（经父系男性阻断 X）F = 0</strong>。',
        ]),
    ],
    'g8-5': [
        ('scene', '高频计算情景', '软骨发育不全适合度 f 与选择系数 s（必会大题）', [
            '<b>题干数据</b>：患者 108 例共生育 27 个子女；正常同胞 457 人共生育 582 个子女。',
            '<b>两步算出满分</b>：患者平均子女 27/108 = 0.25；正常同胞 582/457 ≈ 1.2735 → 相对适合度 <mark class="g-hl">f = 0.25 / 1.2735 ≈ 0.196 ≈ 0.2</mark>；选择系数 <mark class="g-hl">s = 1 − f ≈ 0.8</mark>（取值 0≤f≤1，遗传病 f 通常 <1）。',
        ]),
    ],
    'g9-2': [
        ('formula', '基因座与分型速查', '血红蛋白病核心考点一览', [
            '<b>正常血红蛋白</b>：HbA=α₂β₂（成人），HbF=α₂γ₂（胎儿），HbA₂=α₂δ₂；α 基因簇 <mark class="g-hl">16p13.3</mark>（4 拷贝 αα/αα），β 基因簇 <mark class="g-hl">11p15.4</mark>（旧课件常写 11p15.5）。',
            '<b>α 地贫（缺失为主）</b>：缺 1 个=静止型；缺 2 个=轻型；缺 3 个（--/-α）=<mark class="g-hl">HbH 病（β₄）</mark>；缺 4 个（--/--）=<mark class="g-hl">Hb Bart′s 水肿胎（γ₄，致死）</mark>。',
            '<b>β 地贫（点突变为主）</b>：生后 <mark class="g-hl">3–6 个月</mark>（HbF→HbA 转换后）发病，重型见特殊地贫面容、肝脾大、铁过载，HbA₂/HbF 升高。',
        ]),
    ],
    'g9-3': [
        ('scene', '标黄简答情景', 'PKU 五大采分点（2026 标黄必背）', [
            '<b>① 遗传与基因</b>：常染色体隐性遗传（AR），<mark class="g-hl">PAH 基因（12q23.2）</mark>点突变为主（非典型为 BH₄ 辅因子缺陷）。',
            '<b>② 机制与鼠尿味</b>：肝苯丙氨酸羟化酶缺乏 → Phe 不能转 Tyr → 旁路生成<mark class="g-hl">苯丙酮酸、苯乙酸、苯乳酸</mark>蓄积并经尿/汗排出，呈鼠尿味。',
            '<b>③ 临床与筛治</b>：生后 3–6 个月出现智力落后、毛发/皮肤/虹膜色浅、湿疹；新生儿足跟血筛查（属三级预防）+ <mark class="g-hl">早期低苯丙氨酸饮食</mark>。',
        ]),
    ],
    'g9-4': [
        ('formula', '高频配对口诀', '七大生化/分子病「基因—酶—题眼」一键连线', [
            '<b>肝豆状核变性（Wilson）</b>：AR，<mark class="g-hl">ATP7B（13q14.3）</mark>→ 铜蓝蛋白↓、角膜 <mark class="g-hl">K-F 环</mark>、肝硬化+锥体外系震颤。',
            '<b>半乳糖血症</b>：AR，<mark class="g-hl">GALT（9p13.3）</mark>→ 喂奶厌食黄疸、肝大、<mark class="g-hl">白内障</mark>（半乳糖醇蓄积）。',
            '<b>DMD / BMD</b>：均为 <mark class="g-hl">XR</mark>（<strong class="g-warn-txt">BMD 不是 AD！</strong>），<mark class="g-hl">DMD（Xp21.2）</mark>→ 鸭步、Gowers 征、腓肠肌假性肥大、CK↑（DMD 多移码重型，BMD 多框内轻型）。',
            '<b>血友病 A / B</b>：均为 XR，<mark class="g-hl">A 型最常见（约 80–85%，F8，Xq28，常见内含子 22 倒位）</mark>，B 型为 F9（Xq27.1）；关节腔积血致畸、APTT↑。',
            '<b>Lesch–Nyhan / Gaucher / 尿黑酸尿症</b>：Lesch–Nyhan=XR、HPRT1、自毁容貌高尿酸；Gaucher=AR、GBA1、β-葡糖脑苷脂酶↓；尿黑酸尿症=AR、HGD、黑尿/褐黄病。',
        ]),
    ],
    'g10-1': [
        ('warn', '易错避坑', 'Ⅰ相 vs Ⅱ相代谢酶别混！', [
            '<b>Ⅰ相反应</b>：氧化、还原、水解 → 核心酶是 <mark class="g-hl">CYP450 酶系</mark>（肝为主）。',
            '<b>Ⅱ相反应</b>：结合反应 → <mark class="g-hl">NAT2（N-乙酰基转移酶）</mark>、UGT、GST、TPMT 均属Ⅱ相（旧笔记误将 NAT2 归入Ⅰ相！）。影响药动/药效的因素包括体重、年龄、性别、遗传、肝肾功能，不包括“性格”。',
        ]),
    ],
    'g11-2': [
        ('warn', '易错避坑', 'ABO 溶血 vs Rh 溶血三大必考点', [
            '<b>母婴组合</b>：ABO-HDN 最常见于 <mark class="g-hl">O 型母 + A 型（或 B 型）婴</mark>（母 O 常规不可能生出 AB 型子！）；<mark class="g-hl">第一胎即可发病</mark>但症状较轻。',
            '<b>抗体类型</b>：致病抗体均是可过胎盘的 <mark class="g-hl">IgG</mark>（注意天然抗 A/B 多为 IgM 不过胎盘，但 O 型母亲易含 IgG 抗 A/B）。',
            '<b>Rh-HDN</b>：Rh 阴母（缺 D 抗原）+ Rh 阳婴，第一胎致敏少发病、第二胎 IgG 抗 D 迅速升高溶血重；产后 72h 内肌注抗 D 免疫球蛋白预防。',
        ]),
    ],
    'g12-2': [
        ('warn', '易错避坑', '2026 实考名解纠偏：癌基因 ≠ 原癌基因', [
            '<b>原癌基因（proto-oncogene）</b>：正常细胞中调控生长、增殖、分化的<mark class="g-hl">正常基因</mark>；经点突变/扩增/易位激活后才变成<mark class="g-hl">癌基因（oncogene）</mark>。判断题若写“癌基因是正常细胞内控制增殖的基因”→ <strong class="g-warn-txt">错！</strong>',
            '<b>肿瘤根本原因</b>：是<mark class="g-hl">体细胞遗传/表观改变的多步骤积累</mark>；染色体不稳定综合征（Bloom/Fanconi/AT）只是易感因素，不是肿瘤发生的根本原因。',
            '<b>Ph 染色体</b>：t(9;22)(q34;q11.2) 产生 BCR-ABL1（约 95% CML），用于诊断与预后评估（初诊 Ph 阴性 CML 预后差；治疗后转阴代表缓解，不是“Ph 阴性 CML”）。',
        ]),
    ],
    'g13-2': [
        ('warn', '易错避坑', '发育时间窗与滋养层标志基因', [
            '<b>心脏发育最敏感期</b>：为<mark class="g-hl">孕早期（受精后 3–8 周）</mark>，不是孕中期！神经管闭合在第 3–4 周，唇腭裂在 4–10 周。',
            '<b>滋养层发育</b>：规范顺序为 桑椹胚 → 囊胚 → 外层滋养层细胞 → 胎盘；滋养层关键转录因子为 <mark class="g-hl">CDX2</mark>（Oct4/Nanog 维持内细胞团多能性）。',
        ]),
    ],
    'g13-4': [
        ('steps', '标黄简答骨架', 'WHO 出生缺陷三级预防（2026 标黄必背）', [
            '<b>一级预防（孕前/孕早期 · 防止发生）</b>：婚前/孕前检查、遗传咨询、健康教育、围孕期补叶酸（0.4 mg/d）、风疹疫苗接种、控慢病、避致畸物/射线。',
            '<b>二级预防（产前 · 减少出生）</b>：产前筛查（唐筛、NIPT、母血 AFP、B 超）与产前诊断（绒毛活检、羊水穿刺、脐血穿刺），严重缺陷知情选择终止妊娠。',
            '<b>三级预防（产后 · 减少致残）</b>：新生儿筛查（PKU、先天性甲低、G6PD 缺乏、CAH、先天性耳聋）+ 早诊早治与康复干预。',
        ]),
    ],
    'g14-2': [
        ('warn', '易错避坑', '并非所有线粒体病都呈母系遗传！', [
            '<b>严格母系遗传</b>：仅适用于 <mark class="g-hl">mtDNA 突变</mark>所致疾病（受精卵 mtDNA 几乎全来自卵细胞；母亲传给所有子女，父不传）。',
            '<b>核基因所致线粒体病</b>：如 SURF1 突变所致 Leigh 综合征、呼吸链复合体核基因缺陷，遵循常染色体隐性（AR）或 X 连锁孟德尔遗传！',
        ]),
    ],
    'g15-2': [
        ('warn', '易错避坑', '技术局限性 4 句口诀（选择/判断高危）', [
            '<b>G 显带核型</b>：能查数目、大结构与平衡易位，不能查微缺失（<5 Mb）和点突变。',
            '<b>FISH</b>：荧光原位杂交（不是免疫荧光），能查已知位点微缺失/融合，常规不能查 UPD/LOH。',
            '<b>CMA / aCGH</b>：能查微缺失/微重复（SNP array 还可查 UPD/LOH），<strong class="g-warn-txt">不能查平衡易位与点突变</strong>。',
            '<b>PCR 与测序</b>：PCR 特异性首先取决于<mark class="g-hl">引物序列</mark>；Sanger 是单基因点突变验证金标准；NGS 适合大规模并行检测。',
        ]),
    ],
    'g16-3': [
        ('warn', '易错避坑', '基因治疗与基因编辑三大必记判断', [
            '<b>靶细胞原则</b>：只能用<mark class="g-hl">体细胞</mark>，严禁生殖细胞。',
            '<b>里程碑案例</b>：1990 年首例成功基因治疗为 <mark class="g-hl">ADA 缺乏症（ADA-SCID）</mark>。',
            '<b>基因编辑技术</b>：CRISPR/Cas9、TALEN、ZFN 属于基因编辑；<strong class="g-warn-txt">Array-CGH 是拷贝数检测芯片，不是基因编辑技术</strong>！',
        ]),
    ],
    'gE3': [
        ('warn', '易错避坑', 'PWS vs Angelman 方向与基因千万别写反！', [
            '<b>Prader–Willi（PWS）</b>：15q11–q13 <mark class="g-hl">父源缺失 / 母源 UPD</mark> → 关键区含 SNORD116/SNRPN（<strong class="g-warn-txt">不是 UBE3A！</strong>）→ 婴儿肌张力低、幼儿贪食肥胖、小手足、性腺发育差。',
            '<b>Angelman（AS）</b>：15q11–q13 <mark class="g-hl">母源缺失 / 父源 UPD</mark> → 关键基因 <mark class="g-hl">UBE3A（母源脑内表达）</mark>失活 → 严重智障、失语、不合时宜大笑、共济失调、癫痫。',
            '<b>非表观遗传干扰项</b>：<strong class="g-warn-txt">5p−（猫叫综合征）与 21 三体</strong>属染色体结构/数目异常，与表观遗传无关。',
        ]),
    ],
}

# Rich HTML for the dedicated Exam Sprint & High-Yield Reference section (#sprint)
SPRINT_HTML = """<section id="sprint" class="sprint-section" data-accent="teal" hidden>
  <div class="chapter-title" data-accent="teal">
    <small>第 00 章 · 考前速览与高频速查（融合 2026 标黄重点与勘误）</small>
    <h2>医学遗传学 · 考前冲刺总览</h2>
  </div>
  <div class="g-lead">
    <span class="g-lead-badge">复习路线</span>
    <div class="g-lead-body"><p><b>只剩 1 天</b>：先过本页 <mark class="g-hl">13 个标黄名解 + 5 道标黄简答 + 公式表 + 避坑勘误</mark>；<b>2–3 天</b>：再结合下方 16 章分标知识点与题库默认「选择 + 判断 + 读图」刷透；<b>考前 10 分钟</b>：直接复盘第 0.5 节 20 条核心结论。</p></div>
  </div>
  <div class="chapter-map">
    <a href="#sp-terms">13 标黄名解</a>
    <a href="#sp-shorts">5 标黄简答</a>
    <a href="#sp-loci">必背基因座</a>
    <a href="#sp-formulas">公式与阈值</a>
    <a href="#sp-top20">考前 20 条</a>
    <a href="#sp-errata">高频勘误</a>
  </div>

  <article class="g-kp" id="sp-terms" data-stars="3">
    <header class="g-kp-head">
      <label class="g-kp-check"><input type="checkbox" data-kp="sp-terms" aria-label="标记已掌握：13 个标黄必背英文名解"></label>
      <span class="g-kp-num">0.1</span>
      <h3>★★★ 标黄必背 13 个英文名解（2026 实考 10 + 高频 3）</h3>
      <span class="g-kp-stars">★★★</span>
      <span class="g-kp-tag">英文默写</span>
    </header>
    <div class="g-box" data-kind="table">
      <div class="g-box-head"><span class="g-box-badge">名解速查</span><h4>英文术语、中文名与考场一句话必背定义</h4></div>
      <div class="wrap"><table>
        <thead><tr><th>英文术语</th><th>中文</th><th>必背定义（直接写）</th></tr></thead>
        <tbody>
          <tr><td><span class="g-en" lang="en">pseudogene</span></td><td>假基因</td><td>基因组中与编码基因序列高度相似、但一般不转录或已丧失原有蛋白编码功能的 DNA 拷贝，常见于多基因家族。</td></tr>
          <tr><td><span class="g-en" lang="en">dynamic mutation</span></td><td>动态突变</td><td>三核苷酸串联重复（如 CAG、CGG、CTG）拷贝数在世代传递中明显扩增，导致基因功能改变并常伴遗传早现。</td></tr>
          <tr><td><span class="g-en" lang="en">karyotype</span></td><td>核型</td><td>一个体细胞中的全部染色体，按大小、着丝粒位置和带纹形态特征顺序排列所构成的图像。</td></tr>
          <tr><td><span class="g-en" lang="en">homozygous</span></td><td>纯合性</td><td>同一基因座上两个等位基因相同的状态（纯合子个体称 <span class="g-en" lang="en">homozygotes</span>；杂合子称 <span class="g-en" lang="en">heterozygote</span>）。</td></tr>
          <tr><td><span class="g-en" lang="en">pedigree</span></td><td>系谱</td><td>从先证者出发，追溯调查家族成员数目、亲缘关系及疾病/性状分布，用统一符号绘制的图解。</td></tr>
          <tr><td><span class="g-en" lang="en">genetic load</span></td><td>遗传负荷</td><td>群体中由于致死基因或有害基因的存在，使其平均适合度降低的现象。</td></tr>
          <tr><td><span class="g-en" lang="en">genetic drift</span></td><td>遗传漂变</td><td>小群体中因配子随机抽样等偶然事件，导致基因频率随机波动的现象；群体越小越显著。</td></tr>
          <tr><td><span class="g-en" lang="en">biochemical genetics</span></td><td>生化遗传学</td><td>在蛋白质、酶和代谢水平研究遗传物质理化性质及其异常引起表型的学科。</td></tr>
          <tr><td><span class="g-en" lang="en">tumor suppressor gene (TSG)</span></td><td>肿瘤抑制基因</td><td>正常细胞中负向调控细胞增殖、分裂和分化的基因；失活后易促肿瘤发生（如 RB1、TP53）。</td></tr>
          <tr><td><span class="g-en" lang="en">oncogene</span></td><td>癌基因</td><td>能导致细胞无限增殖、恶性转化和癌变的基因（2026 新考；正常细胞对应基因为原癌基因 <span class="g-en" lang="en">proto-oncogene</span>）。</td></tr>
          <tr><td><span class="g-en" lang="en">birth defect</span></td><td>出生缺陷</td><td>因胚胎发育异常，出生时就存在的结构、功能、代谢、精神或行为异常。</td></tr>
          <tr><td><span class="g-en" lang="en">epigenetics</span></td><td>表观遗传学</td><td>研究在 DNA 序列未改变的情况下，可遗传且潜在可逆的基因表达或表型改变的科学。</td></tr>
          <tr><td><span class="g-en" lang="en">genetic counseling</span></td><td>遗传咨询</td><td>就遗传病的病因、遗传方式、诊断、治疗、预防、再发风险及预后等与咨询者沟通并提供非指令性建议的过程（2026 新考）。</td></tr>
        </tbody>
      </table></div>
    </div>
  </article>

  <article class="g-kp" id="sp-shorts" data-stars="3">
    <header class="g-kp-head">
      <label class="g-kp-check"><input type="checkbox" data-kp="sp-shorts" aria-label="标记已掌握：5 道标黄必背简答"></label>
      <span class="g-kp-num">0.2</span>
      <h3>★★★ 标黄必背 5 道简答骨架（2026 实考 4 + 红绿色盲高频）</h3>
      <span class="g-kp-stars">★★★</span>
      <span class="g-kp-tag">大题模板</span>
    </header>
    <div class="g-box" data-kind="scene">
      <div class="g-box-head"><span class="g-box-badge">采分骨架</span><h4>按「结论 → 机制/分点 → 补救/预防」作答</h4></div>
      <ol class="g-ol">
        <li class="g-li"><span class="g-li-no">01</span><div class="g-li-main"><span class="g-term">21 三体病例</span>① <b>诊断</b>：21 三体综合征（唐氏综合征）；② <b>首选确诊</b>：<mark class="g-hl">外周血染色体核型分析（G 显带）</mark>（FISH 快速辅助，NIPT/唐筛仅筛查）；③ <b>预防</b>：高龄/反复流产核型排查 → 孕期唐筛/NIPT → 高危羊穿/绒毛确诊 → 易位携带者 PGT。</div></li>
        <li class="g-li"><span class="g-li-no">02</span><div class="g-li-main"><span class="g-term">苯丙酮尿症 PKU</span>AR，<mark class="g-hl">PAH（12q23.2）</mark>点突变为主 → 苯丙氨酸羟化酶缺乏 → Phe 蓄积并旁路生成苯丙酮酸/苯乙酸/苯乳酸 → <b>鼠尿味</b> + 智力落后 + 毛发虹膜色浅 + 湿疹；新生儿筛查 + 早期低 Phe 饮食。</div></li>
        <li class="g-li"><span class="g-li-no">03</span><div class="g-li-main"><span class="g-term">遗传病主要特点</span>① <mark class="g-hl">遗传物质改变</mark>（最根本）；② 垂直传递；③ 先天性倾向；④ 家族聚集性。<b>补一句</b>：并非所有遗传病都先天起病（Huntington 成年发病），也非所有先天病/家族病都是遗传病。</div></li>
        <li class="g-li"><span class="g-li-no">04</span><div class="g-li-main"><span class="g-term">WHO 出生缺陷三级预防</span><b>一级（孕前防发生）</b>：婚检、遗传咨询、叶酸、风疹疫苗、避致畸物；<b>二级（产前减出生）</b>：唐筛/NIPT/B 超 + 羊穿/绒毛确诊；<b>三级（产后减致残）</b>：新生儿筛查（PKU/甲低/G6PD/CAH/听力）+ 早诊早治。</div></li>
        <li class="g-li"><span class="g-li-no">05</span><div class="g-li-main"><span class="g-term">红绿色盲 XR 频率计算</span>男患 7% → q=0.07，p=0.93 → 女性携带者 <mark class="g-hl">2pq = 13.02%</mark>；女性患者 <mark class="g-hl">q² = 0.49%</mark>。</div></li>
      </ol>
    </div>
  </article>

  <article class="g-kp" id="sp-loci" data-stars="3">
    <header class="g-kp-head">
      <label class="g-kp-check"><input type="checkbox" data-kp="sp-loci" aria-label="标记已掌握：必背基因座速查"></label>
      <span class="g-kp-num">0.3</span>
      <h3>必背疾病—基因—染色体定位速查表</h3>
      <span class="g-kp-stars">★★★</span>
      <span class="g-kp-tag">基因定位</span>
    </header>
    <div class="g-box" data-kind="formula">
      <div class="g-box-head"><span class="g-box-badge">定位分组口诀</span><h4>按染色体区段打包记，选择题秒锁定</h4></div>
      <ol class="g-ol">
        <li class="g-li"><span class="g-li-no">11</span><div class="g-li-main"><span class="g-term">11p</span><mark class="g-hl">11p15.4</mark> = HBB（β 地贫/镰贫，课件常写 11p15.5）；<mark class="g-hl">11p15.5</mark> = BWS（IGF2/H19）；<mark class="g-hl">11p13</mark> = WT1（Wilms 瘤）；11q22.3 = ATM（AT）。</div></li>
        <li class="g-li"><span class="g-li-no">12-17</span><div class="g-li-main"><span class="g-term">12–17 号</span><mark class="g-hl">12q23.2</mark> = PAH（PKU）；<mark class="g-hl">13q14.2</mark> = RB1；<mark class="g-hl">13q14.3</mark> = ATP7B（Wilson）；<mark class="g-hl">15q11–q13</mark> = PWS/AS；<mark class="g-hl">16p13.3</mark> = HBA1/HBA2（α 地贫）；<mark class="g-hl">17p13.1</mark> = TP53；<mark class="g-hl">17q11.2</mark> = NF1。</div></li>
        <li class="g-li"><span class="g-li-no">4/5/7</span><div class="g-li-main"><span class="g-term">4 / 5 / 7 / 19 号</span><mark class="g-hl">4p16.3</mark> = HTT（Huntington）与 FGFR3（软骨发育不全）；<mark class="g-hl">5q22.2</mark> = APC（FAP）；<mark class="g-hl">7q31.2</mark> = CFTR（囊性纤维化）；<mark class="g-hl">19q13.3</mark> = DMPK（DM1）。</div></li>
        <li class="g-li"><span class="g-li-no">X</span><div class="g-li-main"><span class="g-term">X 染色体</span><mark class="g-hl">Xp21.2</mark> = DMD；<mark class="g-hl">Xq27.3</mark> = FMR1（脆性 X）；<mark class="g-hl">Xq27.1</mark> = F9（血友病 B）；<mark class="g-hl">Xq28</mark> = F8（血友病 A）、G6PD、MECP2（Rett）、IKBKG（色素失调）、红绿色盲。</div></li>
      </ol>
    </div>
  </article>

  <article class="g-kp" id="sp-formulas" data-stars="3">
    <header class="g-kp-head">
      <label class="g-kp-check"><input type="checkbox" data-kp="sp-formulas" aria-label="标记已掌握：必背公式与阈值"></label>
      <span class="g-kp-num">0.4</span>
      <h3>必背公式与核心数值速查</h3>
      <span class="g-kp-stars">★★★</span>
      <span class="g-kp-tag">考前必算</span>
    </header>
    <div class="g-box" data-kind="table">
      <div class="g-box-head"><span class="g-box-badge">公式清单</span><h4>计算题保分顺序：先写公式 → 求 p/q → 算期望/风险 → 写结论与单位</h4></div>
      <div class="wrap"><table>
        <thead><tr><th>项目</th><th>核心公式 / 数值</th><th>应用场景与提醒</th></tr></thead>
        <tbody>
          <tr><td>Hardy–Weinberg</td><td>p + q = 1；p² + 2pq + q² = 1；χ² = Σ(O−E)²/E（df=1）</td><td>χ² > 3.84 拒绝平衡；一代随机婚配达平衡</td></tr>
          <tr><td>XR 频率</td><td>男患 = q；女患 = q²；女携带 = 2pq</td><td>红绿色盲 q=0.07 → 女携带 13.02%、女患 0.49%</td></tr>
          <tr><td>合并群体</td><td>p = (N₁p₁ + N₂p₂) / (N₁ + N₂)</td><td>75×0.8 + 25×0.2 → 0.65（按人数加权）</td></tr>
          <tr><td>适合度 / 选择系数</td><td>f = 患者生育率 / 正常同胞生育率；s = 1 − f</td><td>软骨发育不全 (27/108)/(582/457) ≈ 0.2，s ≈ 0.8</td></tr>
          <tr><td>近婚系数 F</td><td>常染色体：表兄妹 1/16，同胞 1/4，半同胞 1/8</td><td>X 连锁：姨表 3/16，舅表 1/8，姑表/堂表 0</td></tr>
          <tr><td>Edward 公式</td><td>f ≈ √P（P = 0.1%–1%，h² = 70%–80%）</td><td>仅限一级亲属；P=0.49% → f=7%</td></tr>
          <tr><td>双生子遗传度</td><td>h² = (C_MZ − C_DZ) / (1 − C_DZ)</td><td>MZ 23/28≈82.1%，DZ 2/23≈8.7% → h²≈80%</td></tr>
          <tr><td>关键发育期与叶酸</td><td>神经管 3–4 周；心脏 3–8 周；叶酸 0.4 mg/d（高危 4 mg/d）</td><td>孕早期是器官发育最敏感期</td></tr>
        </tbody>
      </table></div>
    </div>
  </article>

  <article class="g-kp" id="sp-top20" data-stars="3">
    <header class="g-kp-head">
      <label class="g-kp-check"><input type="checkbox" data-kp="sp-top20" aria-label="标记已掌握：考前 10 分钟 20 条"></label>
      <span class="g-kp-num">0.5</span>
      <h3>考前 10 分钟：只看这 20 条高频结论</h3>
      <span class="g-kp-stars">★★★</span>
      <span class="g-kp-tag">极速复盘</span>
    </header>
    <div class="g-box" data-kind="points">
      <div class="g-box-head"><span class="g-box-badge">考前必过</span><h4>覆盖全卷 80%+ 核心得分点</h4></div>
      <ol class="g-ol">
        <li class="g-li"><span class="g-li-no">01</span><div class="g-li-main"><b>中心法则与密码子</b>：DNA→mRNA→蛋白质；起始 AUG；终止 UAA/UAG/UGA；赖氨酸 AAA/AAG。</div></li>
        <li class="g-li"><span class="g-li-no">02</span><div class="g-li-main"><b>GT–AG 与 TATA 盒</b>：内含子 5′ GT、3′ AG（非外显子）；TATA 盒在 −25~−30 bp 结合 TBP 定位转录起始。</div></li>
        <li class="g-li"><span class="g-li-no">03</span><div class="g-li-main"><b>突变与动态突变</b>：移码=非 3 倍数插缺；无义=提前终止；错义=改氨基酸（HbS GAG→GTG）；动态突变看 CGG/CAG/CTG。</div></li>
        <li class="g-li"><span class="g-li-no">04</span><div class="g-li-main"><b>三体与性染色体病</b>：21 三体通贯手+肌张力低+先心；18 三体握拳摇椅足；13 三体唇腭裂多指；Klinefelter(47,XXY)小睾丸；Turner(45,X)矮小蹼颈；脆性 X 巨睾长脸大耳。</div></li>
        <li class="g-li"><span class="g-li-no">05</span><div class="g-li-main"><b>印记与表观</b>：PWS=父源 15q11-q13 缺/母 UPD（肥胖低肌张力）；AS=母源缺/父 UPD/UBE3A 失活（大笑癫痫）；5p− 与表观无关。</div></li>
        <li class="g-li"><span class="g-li-no">06</span><div class="g-li-main"><b>生化与分子病</b>：PKU(PAH/鼠尿味)、Wilson(ATP7B/K-F 环)、半乳糖血症(GALT/白内障)、DMD(Xp21.2/Gowers 征/XR)、血友病 A(F8/最常见)、Hb Bart′s(4α 缺失)。</div></li>
        <li class="g-li"><span class="g-li-no">07</span><div class="g-li-main"><b>线粒体病</b>：16.6 kb 闭环无组蛋白、七大特征、母系遗传；MELAS 高乳酸卒中样、MERRF 肌阵挛破碎红纤维、KSS/CPEO 大片段缺失、LHON 视神经萎缩。</div></li>
        <li class="g-li"><span class="g-li-no">08</span><div class="g-li-main"><b>群体与多基因</b>：χ²>3.84 拒绝平衡；软骨发育不全 f≈0.2/s≈0.8；Carter 效应女患者儿子风险最高；Edward f=√P。</div></li>
        <li class="g-li"><span class="g-li-no">09</span><div class="g-li-main"><b>免疫、药遗与肿瘤</b>：ABO 溶血母 O 子 A 第一胎可发；HLA-DR 移植最重要；NAT2 属Ⅱ相；原癌基因≠癌基因；Ph=t(9;22) CML；RB 二次打击。</div></li>
        <li class="g-li"><span class="g-li-no">10</span><div class="g-li-main"><b>诊断、治疗与预防</b>：G 显带(5–10 Mb/查平衡易位)、FISH(100–200 kb)、CMA(不能查平衡易位)；体细胞基因治疗首例 ADA-SCID；WHO 出生缺陷三级预防。</div></li>
      </ol>
    </div>
  </article>

  <article class="g-kp" id="sp-errata" data-stars="3">
    <header class="g-kp-head">
      <label class="g-kp-check"><input type="checkbox" data-kp="sp-errata" aria-label="标记已掌握：高频易错勘误"></label>
      <span class="g-kp-num">0.6</span>
      <h3>高频易错勘误：考场直接避开 10 个经典坑</h3>
      <span class="g-kp-stars">★★★</span>
      <span class="g-kp-tag">必看避坑</span>
    </header>
    <div class="g-box" data-kind="warn">
      <div class="g-box-head"><span class="g-box-badge">考场避坑</span><h4>旧题库与常见记忆误区逐一纠偏</h4></div>
      <ol class="g-ol">
        <li class="g-li"><span class="g-li-no">✕</span><div class="g-li-main">「癌基因是正常细胞内控制增殖的基因」→ <strong class="g-warn-txt">错！</strong>正常细胞中是<b>原癌基因</b>，异常激活后才为癌基因。</div></li>
        <li class="g-li"><span class="g-li-no">✕</span><div class="g-li-main">「PWS 致病基因是 UBE3A」→ <strong class="g-warn-txt">错！</strong>UBE3A 是 <b>Angelman（AS）</b>母源表达基因；PWS 为父源缺失/母源 UPD。</div></li>
        <li class="g-li"><span class="g-li-no">✕</span><div class="g-li-main">「χ² 大于界值说明符合 HWE」→ <strong class="g-warn-txt">错！</strong>χ² &gt; 3.84 是<b>拒绝平衡</b>（差异越大越不平衡）。</div></li>
        <li class="g-li"><span class="g-li-no">✕</span><div class="g-li-main">「NAT2 属于Ⅰ相代谢酶」→ <strong class="g-warn-txt">错！</strong>Ⅰ相以 CYP450 为主，NAT2 为<b>Ⅱ相结合酶</b>。</div></li>
        <li class="g-li"><span class="g-li-no">✕</span><div class="g-li-main">「FISH 是免疫荧光检测 / CMA 可检出平衡易位」→ <strong class="g-warn-txt">均错！</strong>FISH 是<b>荧光原位杂交</b>；CMA <b>不能检出平衡易位</b>。</div></li>
        <li class="g-li"><span class="g-li-no">✕</span><div class="g-li-main">「ABO 溶血不会发生在第一胎 / 幽门狭窄女性所生女儿风险最高」→ <strong class="g-warn-txt">均错！</strong>ABO 溶血<b>第一胎可发生</b>；Carter 效应中<b>女性患者的儿子</b>风险最高。</div></li>
      </ol>
    </div>
  </article>
  <footer></footer>
</section>"""


def _build_callout(kind: str, badge: str, title: str, items: list[str]) -> etree._Element:
    box = html.Element('div', {'class': 'g-box', 'data-kind': kind})
    head = etree.SubElement(box, 'div', {'class': 'g-box-head'})
    b = etree.SubElement(head, 'span', {'class': 'g-box-badge'})
    b.text = badge
    h4 = etree.SubElement(head, 'h4')
    h4.text = title
    ol_cls = 'g-chain' if kind == 'steps' else 'g-ol'
    ol = etree.SubElement(box, 'ol', {'class': ol_cls})
    for idx, item_html in enumerate(items, 1):
        li = etree.SubElement(ol, 'li', {'class': 'g-step' if kind == 'steps' else 'g-li'})
        no = etree.SubElement(li, 'span', {'class': 'g-step-no' if kind == 'steps' else 'g-li-no'})
        no.text = f'{idx:02d}'
        main_div = etree.SubElement(li, 'div', {'class': 'g-step-main' if kind == 'steps' else 'g-li-main'})
        frag = html.fragment_fromstring(f'<span>{item_html}</span>')
        main_div.append(frag)
    return box


def _style_inline_box(node: etree._Element) -> None:
    """Upgrade legacy .study / .case / .wrap tables into cohesive scenario boxes."""
    cls = node.get('class', '')
    if 'case' in cls.split():
        # Ensure scenario badge exists
        if not node.xpath('./span[@class="example-label"]'):
            badge = html.Element('span', {'class': 'example-label'})
            badge.text = '情景剖析'
            node.insert(0, badge)
        else:
            node.xpath('./span[@class="example-label"]')[0].text = '例题情景'
    elif 'study' in cls.split():
        if not node.xpath('./span[@class="study-badge"]'):
            badge = html.Element('span', {'class': 'study-badge'})
            badge.text = '拓展拆解'
            node.insert(0, badge)


def _highlight_key_patterns(el: etree._Element) -> None:
    """Lightly highlight gene loci and karyotypes inside plain paragraph text nodes."""
    # Only touch <p> and <td> text to avoid disrupting code/scripts/existing marks.
    pattern = re.compile(
        r'(?<![A-Za-z0-9_])('
        r'\d{1,2}[pq]\d{1,2}(?:\.\d+)?(?:[–-][pq]?\d{1,2}(?:\.\d+)?)?'
        r'|X[pq]\d{1,2}(?:\.\d+)?(?:[–-][pq]?\d{1,2})?'
        r'|4[567],X[XY]+(?:,\+\d+)?'
        r'|t\(\d+;\d+\)(?:\([^)]+\))?'
        r'|rob\(\d+;\d+\)(?:\([^)]+\))?'
        r')'
    )
    for p in el.xpath('.//p|.//td'):
        if p.xpath('./ancestor::code|./ancestor::script|./ancestor::table[@id="cross"]'):
            continue
        if len(p) == 0 and p.text and pattern.search(p.text):
            raw = escape(p.text)
            replaced = pattern.sub(r'<code class="g-locus">\1</code>', raw)
            if replaced != raw:
                frag = html.fragment_fromstring(f'<span>{replaced}</span>')
                p.text = frag.text
                for child in list(frag):
                    p.append(child)


def enhance_guide(page: etree._Element) -> None:
    """Transform the prepared genetics checklist DOM into the v2 structured guide."""
    reader = page.xpath('//div[@class="reader"]')[0] if page.xpath('//div[@class="reader"]') else page.find('body')
    main = page.xpath('//main')[0]
    sections = main.xpath('./section')

    # 1. Wrap each h3[@id] + its sibling content into an <article class="g-kp" id="...">
    kp_index = []  # for global search JSON
    chapter_kp_counts = {}

    for sec in sections:
        cid = sec.get('id')
        if cid not in CHAPTER_META:
            continue
        ch_num, ch_title, ch_tag, ch_accent = CHAPTER_META[cid]
        sec.set('data-accent', ch_accent)
        sec.set('data-chapter-num', ch_num)
        sec.set('data-chapter-title', ch_title)

        banner = sec.xpath('./div[@class="chapter-title"]')
        if banner:
            banner[0].set('data-accent', ch_accent)
            sm = banner[0].find('small')
            if sm is not None:
                sm.text = f'第 {ch_num} 章 · {ch_tag} · {ch_title}'

        # Style intro as .g-lead
        for intro in sec.xpath('./div[@class="intro"]|./p[@class="intro"]'):
            if intro.tag == 'p':
                wrap = html.Element('div', {'class': 'g-lead'})
                b = etree.SubElement(wrap, 'span', {'class': 'g-lead-badge'})
                b.text = '本章导读'
                body_d = etree.SubElement(wrap, 'div', {'class': 'g-lead-body'})
                p_new = etree.SubElement(body_d, 'p')
                p_new.text = intro.text
                intro.getparent().replace(intro, wrap)
            else:
                intro.set('class', 'g-lead')
                body_d = html.Element('div', {'class': 'g-lead-body'})
                for child in list(intro):
                    body_d.append(child)
                b = html.Element('span', {'class': 'g-lead-badge'})
                b.text = '情景导读'
                intro.append(b)
                intro.append(body_d)

        # Remove redundant legacy "本章要点" dump (since each KP card now carries crisp points + sprint summary)
        for summary_dump in sec.xpath('./details[summary="本章要点"]'):
            summary_dump.drop_tree()

        # Partition children into: pre-KP header items, KP groups, post-KP footer items
        children = list(sec)
        kp_groups = []
        current_kp = None
        post_items = []
        in_post = False

        for child in children:
            if child.tag == 'h3' and child.get('id'):
                current_kp = [child]
                kp_groups.append(current_kp)
                in_post = False
            elif current_kp is not None and not in_post:
                # Detect start of chapter-end quiz/bank/practice/footer block
                is_end = (
                    (child.tag == 'h3' and not child.get('id'))
                    or child.tag == 'footer'
                    or 'chapter-bank' in child.get('class', '').split()
                    or 'chapter-practice' in child.get('class', '').split()
                    or (child.tag == 'details' and 'quiz' in child.get('class', '').split())
                )
                if is_end:
                    in_post = True
                    post_items.append(child)
                else:
                    current_kp.append(child)
            elif in_post:
                post_items.append(child)

        # Rebuild each KP group as a rich <article class="g-kp" id="...">
        chapter_kp_counts[cid] = len(kp_groups)
        first_post = post_items[0] if post_items else None

        # Refresh the chapter-map quick links inside the chapter to use crisp KP titles
        cmap = sec.xpath('./div[@class="chapter-map"]')
        if cmap:
            cmap[0].clear()
            cmap[0].set('class', 'chapter-map')

        for grp in kp_groups:
            h3 = grp[0]
            anc = h3.get('id')
            orig_title = h3.text_content().strip()
            meta = KP_META.get(anc)
            if meta:
                kp_num, kp_title, stars, badge_txt, lead_txt = meta
            else:
                sp = h3.find('span')
                kp_num = sp.text.strip() if sp is not None and sp.text else ''
                kp_title = (sp.tail or '').strip() if sp is not None else orig_title
                stars, badge_txt, lead_txt = 2, '', ''

            article = html.Element('article', {
                'class': 'g-kp',
                'id': anc,
                'data-kp-num': kp_num,
                'data-kp-title': f'{kp_num} {kp_title}',
                'data-stars': str(stars),
            })

            # Header row inside .g-kp
            head = etree.SubElement(article, 'header', {'class': 'g-kp-head'})
            chk_lbl = etree.SubElement(head, 'label', {'class': 'g-kp-check'})
            chk = etree.SubElement(chk_lbl, 'input', {
                'type': 'checkbox',
                'data-kp': anc,
                'aria-label': f'标记已掌握：{kp_title}',
            })
            num_el = etree.SubElement(head, 'span', {'class': 'g-kp-num'})
            num_el.text = kp_num
            new_h3 = etree.SubElement(head, 'h3')
            # Keep a hidden span.section-number so legacy readers/scripts still work if inspected
            new_h3.text = kp_title
            if stars >= 2:
                st = etree.SubElement(head, 'span', {'class': 'g-kp-stars'})
                st.text = '★' * stars
            if badge_txt:
                bg = etree.SubElement(head, 'span', {'class': 'g-kp-tag'})
                bg.text = badge_txt
            # Placeholder practice jump link (filled with exact count after make_bank)
            jump = etree.SubElement(head, 'a', {
                'class': 'g-kp-practice',
                'href': f'bank.html?topic={anc}#{cid}',
                'data-kp-link': anc,
                'hidden': '',
            })
            jump.text = '练题 ↗'

            # Upfront crisp lead callout
            if lead_txt:
                lead = etree.SubElement(article, 'div', {'class': 'g-kp-lead'})
                lb = etree.SubElement(lead, 'span', {'class': 'g-kp-lead-tag'})
                lb.text = '核心抓手'
                lp = etree.SubElement(lead, 'p')
                lp.text = lead_txt

            # Move original KP content nodes into .g-kp-body
            body_wrap = etree.SubElement(article, 'div', {'class': 'g-kp-body'})
            for node in grp[1:]:
                _style_inline_box(node)
                body_wrap.append(node)

            # Inject scenario-matched supplementary callout boxes (warn/formula/scene/steps)
            for kind, bdg, ctitle, citems in KP_CALLOUTS.get(anc, ()):
                body_wrap.append(_build_callout(kind, bdg, ctitle, citems))

            _highlight_key_patterns(body_wrap)

            # Replace old h3 with article
            h3.getparent().replace(h3, article)

            # Add to chapter-map pill bar
            if cmap:
                a_pill = etree.SubElement(cmap[0], 'a', {'href': '#' + anc})
                a_pill.text = f'{kp_num} {kp_title.split("：")[0].split("（")[0]}'

            # Index for global search
            text_snippet = re.sub(r'\s+', ' ', article.text_content())[:260]
            kp_index.append({
                'id': anc,
                'chapter': cid,
                'chNum': ch_num,
                'chTitle': ch_title,
                'num': kp_num,
                'title': kp_title,
                'stars': stars,
                'tag': badge_txt,
                'text': text_snippet,
            })

        # Wrap post-KP self-check quizzes cleanly
        quiz_nodes = [n for n in post_items if n.tag == 'details' and 'quiz' in n.get('class', '').split()]
        quiz_heading = [n for n in post_items if n.tag == 'h3' and not n.get('id')]
        if quiz_nodes:
            qbox = html.Element('div', {'class': 'g-quiz-box'})
            qhead = etree.SubElement(qbox, 'div', {'class': 'g-quiz-head'})
            qh = etree.SubElement(qhead, 'h3')
            qh.text = '合上讲义 · 自测快答'
            anchor_el = quiz_heading[0] if quiz_heading else quiz_nodes[0]
            anchor_el.addprevious(qbox)
            for qh_old in quiz_heading:
                qh_old.drop_tree()
            for qn in quiz_nodes:
                qbox.append(qn)

    # 2. Insert the #sprint section at the start of <main>
    sprint_el = html.fragment_fromstring(SPRINT_HTML)
    main.insert(0, sprint_el)

    # Add sprint items to global search index
    for sp_art in sprint_el.xpath('./article[@class="g-kp"]'):
        sid = sp_art.get('id')
        snum = sp_art.xpath('string(./header/span[@class="g-kp-num"])').strip()
        stitle = sp_art.xpath('string(./header/h3)').strip()
        kp_index.insert(0, {
            'id': sid,
            'chapter': 'sprint',
            'chNum': '00',
            'chTitle': '考前速览与高频速查',
            'num': snum,
            'title': stitle,
            'stars': 3,
            'tag': '考前必看',
            'text': re.sub(r'\s+', ' ', sp_art.text_content())[:260],
        })

    # 3. Rebuild directory <header> and <nav> into unified MedPsych/Physiology Study-Map style!
    header = page.xpath('//header')[0]
    nav = page.xpath('//nav[@aria-label="章节目录"]')[0]
    total_kps = sum(chapter_kp_counts.values())

    header.clear()
    header.set('class', 'study-map-head')
    header.append(html.fragment_fromstring(f"""
      <div class="map-root" id="guide-map-root">
        <div>
          <h1>医学遗传学复习讲义</h1>
          <p>16 章 · {total_kps} 个分标知识点 · 融情景剖析、考频星标与易错勘误</p>
        </div>
      </div>"""))
    header.append(html.fragment_fromstring("""
      <div class="map-actions" aria-label="快捷入口">
        <a class="map-primary" href="#sprint">⚡ 考前速览与高频速查</a>
        <a href="bank.html">进入遗传学题库</a>
        <a href="recall.html">往年回忆题</a>
      </div>"""))
    header.append(html.fragment_fromstring("""
      <section class="exam-blueprint" aria-label="期末分值分布">
        <div class="bp-head"><strong>期末卷面 100 分</strong><span>期末 70% + 平时 30% · 附 2026 标黄重点</span></div>
        <div class="bp-grid">
          <a class="bp-chip" href="bank.html"><span class="bp-top"><span class="bp-name">选择题（单选/判断/读图）</span><span class="bp-score">60 分</span></span><span class="bp-detail">60 题 × 1 分 · 题库默认聚焦</span></a>
          <a class="bp-chip" href="#sp-shorts"><span class="bp-top"><span class="bp-name">中文简答题</span><span class="bp-score">24 分</span></span><span class="bp-detail">3 题 × 8 分 · 5 道标黄模板</span></a>
          <a class="bp-chip" href="#sp-terms"><span class="g-bp-top bp-top"><span class="bp-name">英文简答与名解</span><span class="bp-score">16 分</span></span><span class="bp-detail">2 题 × 8 分 · 13 个标黄术语</span></a>
          <a class="bp-chip" href="#sp-errata"><span class="bp-top"><span class="bp-name">读图与易错勘误</span><span class="bp-score">必拿分</span></span><span class="bp-detail">24 张原图 + 高频避坑清单</span></a>
        </div>
      </section>"""))
    for frag_el in html.fragments_fromstring("""
      <div class="guide-search-bar" role="search">
        <input type="search" id="guide-search" placeholder="搜索知识点、疾病、基因（如 PAH、FMR1、21三体、Carter、Ph）" aria-label="搜索讲义知识点">
        <select id="guide-star-filter" aria-label="按重要程度筛选">
          <option value="">全部重要度</option>
          <option value="3">仅看 ★★★ 高频</option>
          <option value="2">★★ 及以上</option>
        </select>
        <label class="guide-pending-toggle"><input type="checkbox" id="guide-only-pending"> 仅未掌握</label>
      </div>
      <div id="guide-search-results" class="guide-search-results" hidden></div>"""):
        header.append(frag_el)

    # Rebuild <nav> chapter cards with .node-index + .node-body (matching MedPsych & Physiology!)
    nav.clear()
    nav.set('class', 'study-map-nav')
    ol = etree.SubElement(nav, 'ul', {'class': 'branches', 'aria-label': '讲义章节目录'})

    # 00 Sprint card first in nav (visible in chapter rail too!)
    li0 = etree.SubElement(ol, 'li')
    a0 = etree.SubElement(li0, 'a', {'href': '#sprint', 'class': 'map-node is-sprint-node', 'data-chapter-id': 'sprint'})
    idx0 = etree.SubElement(a0, 'span', {'class': 'node-index is-sprint-badge'})
    idx0.text = '速览'
    nb0 = etree.SubElement(a0, 'span', {'class': 'node-body'})
    st0 = etree.SubElement(nb0, 'strong')
    st0.text = '考前速览与高频速查'
    sm0 = etree.SubElement(nb0, 'small')
    sm0.text = '13 名解 · 5 简答 · 基因座 · 公式 · 勘误'

    for cid, (ch_num, ch_title, ch_tag, ch_accent) in CHAPTER_META.items():
        kp_n = chapter_kp_counts.get(cid, 0)
        li = etree.SubElement(ol, 'li')
        a = etree.SubElement(li, 'a', {
            'href': '#' + cid,
            'class': 'map-node',
            'data-chapter-id': cid,
            'data-accent': ch_accent,
        })
        idx_el = etree.SubElement(a, 'span', {'class': 'node-index'})
        idx_el.text = ch_num
        nb = etree.SubElement(a, 'span', {'class': 'node-body'})
        st = etree.SubElement(nb, 'strong')
        st.text = ch_title
        sm = etree.SubElement(nb, 'small')
        sm.text = f'{kp_n} 个知识点 · {ch_tag}'

    # Embed KP search index JSON in body
    idx_script = html.Element('script', {'type': 'application/json', 'id': 'kp-index-data'})
    idx_script.text = json.dumps(kp_index, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    page.find('body').append(idx_script)


def attach_kp_question_counts(page: etree._Element, counts_all: dict[str, int], counts_default: dict[str, int]) -> None:
    """Annotate each KP card's practice button with its exact question count."""
    for link in page.xpath('//a[@data-kp-link]'):
        anc = link.get('data-kp-link')
        n_all = counts_all.get(anc, 0)
        n_def = counts_default.get(anc, 0)
        if n_all > 0:
            if 'hidden' in link.attrib:
                del link.attrib['hidden']
            if n_def > 0:
                link.text = f'练 {n_def} 题（共{n_all}）↗'
            else:
                link.text = f'查看 {n_all} 题 ↗'

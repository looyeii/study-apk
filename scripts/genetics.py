"""Adapt the course handout and its two study companions to the shared offline reader."""
import base64
import json
import re
from pathlib import Path
from urllib.parse import unquote

from lxml import html
from genetics_mobile import simplify
from genetics_inline import integrate
from genetics_edits import proofread
from genetics_chapters import prepare_chapters
from genetics_enhance import enhance_guide
from genetics_bank import make_bank

WORK = Path(__file__).resolve().parent
WEB = WORK.parent / 'web'


def add_first_chapter(page):
    chapter = html.fragment_fromstring((WORK / 'genetics_ch1.html').read_text('utf-8'))
    questions = json.loads((WORK / 'genetics_ch1.json').read_text('utf-8'))
    ids = {q['id'] for q in questions}
    topics = set(chapter.xpath('./h3/@id'))
    if len(ids) != len(questions) or not set(chapter.xpath('.//@data-quick')) <= ids:
        raise ValueError('Check the first chapter question IDs')
    for q in questions:
        if q['topic'] not in topics or ('options' in q and not 0 <= q['answer'] < len(q['options'])):
            raise ValueError(q['id'])
    data = html.Element('script', type='application/json')
    data.text = json.dumps(questions, ensure_ascii=False).replace('<', r'\u003c')
    chapter.insert(0, data)
    old = page.xpath('//main/section[@id="s0"]')[0]
    old.getparent().replace(old, chapter)
    # Keep the vocabulary and original figures from the molecular genetics handout.
    molecular = page.xpath('//main/section[@id="s1"]')[0]
    terms = molecular.xpath('./details[@class="terms"]')
    for target, glossary in zip(('s1', 'expression', 'mutation', 'repeat', 's1'), terms, strict=True):
        slot = chapter.xpath(f'./h3[@id="{target}"]/following-sibling::div[@data-quick][1]')[0]
        if glossary is terms[-1]:
            glossary.find('summary').text = '英文词汇 · 基因组与遗传标记'
        slot.addprevious(glossary)
    chapter.xpath('./div[@data-quick="repeat-location"]')[0].addprevious(
        molecular.xpath('./details[@class="illustration"]')[0])
    molecular.drop_tree()
    for refs in page.xpath('//main//details[@class="refs"]'):
        refs.drop_tree()
    nav = page.xpath('//nav')[0]
    nav.xpath('.//a[@href="#s0"]/b')[0].tail = ' 总论与分子基础'
    nav.xpath('.//a[@href="#s1"]')[0].getparent().drop_tree()
    nav.xpath('.//ol')[0].addnext(html.fragment_fromstring('<a class="map-node bank-link-entry" href="bank.html">医学遗传学题库</a>'))
    nav.append(html.fragment_fromstring('<a class="map-node past-papers" href="recall.html">往年题</a>'))
    page.find('body').append(html.Element('script', src='genetics_study.js'))


def package_guide(root, folder, mark, tabs, bank_mark=None, bank_tabs=None):
    folder.mkdir(parents=True)
    notes = root / '01 考试知识点'
    pages = {
        notes / '01 按章复习.html': 'checklist.html',
        notes / '02 读图与英文.html': 'figures.html',
        root / '02 往年题库' / '01 往年回忆题.html': 'recall.html',
    }
    routes = {src.name: target for src, target in pages.items()}
    anchors, references = {}, []
    for source, target in pages.items():
        if target == 'figures.html':
            continue  # All diagrams and terms now live inside the guide.
        page = html.fromstring(source.read_text(encoding='utf-8'))
        guide = target == 'checklist.html'
        for elem in page.xpath('//style'):
            elem.drop_tree()
        for link in page.xpath('//a[@href]'):
            path, _, anchor = unquote(link.get('href')).partition('#')
            if path.startswith('https://'):
                continue
            if path.startswith('../../') or '未标年份' in path:
                # Desktop-only originals (PPT, PDF and the unreviewed Word collection).
                link.drop_tree()
                continue
            dest = routes[Path(path).name] if path else target
            if path:
                link.set('href', dest + ('#' + anchor if anchor else ''))
        # Both question figures use different viewports into a single source image.
        for el in page.xpath('//div[@role="img"][@style]'):
            def extract(match):
                data = base64.b64decode(match.group(1), validate=True)
                file = folder / 'exam.png'
                if file.exists() and file.read_bytes() != data:
                    raise ValueError('Expected one shared examination figure sheet')
                file.write_bytes(data)
                return 'url(exam.png)'
            el.set('style', re.sub(r'url\(data:image/png;base64,([A-Za-z0-9+/=]+)\)', extract, el.get('style')))
        simplify(page, target)
        proofread(page)
        if guide:
            diagrams = html.fromstring((notes / "02 读图与英文.html").read_text(encoding='utf-8'))
            integrate(page, diagrams, folder)
            add_first_chapter(page)
            prepare_chapters(page)
            enhance_guide(page)
            anchors['bank.html'] = make_bank(page, folder, bank_mark or mark, bank_tabs or tabs)
        for href in page.xpath('//a/@href'):
            dest, _, anchor = href.partition('#')
            dest = dest.split('?', 1)[0]
            if anchor:
                references.append((dest or target, anchor))
        action = '' if guide else '<a href="checklist.html">返回讲义</a>'
        body = page.find('body')
        anchors[target] = set(page.xpath('//@id'))
        content = ''.join(html.tostring(el, encoding='unicode') for el in body)
        title = page.findtext('head/title')
        screen_attr = ' data-screen="checklist"' if guide else ''
        doc = f"""<!doctype html><html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<link rel="stylesheet" href="/physiology/themes.css">
<link rel="stylesheet" href="/physiology/android.css">
<link rel="stylesheet" href="/courses.css">
<link rel="stylesheet" href="reader.css">
<script src="/preferences.js"></script><script defer src="/course-switch.js"></script></head>
<body class="android-app genetics"{screen_attr} id="top">
<div class="app-bar"><div class="app-bar-inner">{mark}{action}</div></div>
<div class="reader" data-page="{target[:-5]}">{content}</div>{tabs}
<script src="reader.js"></script><script src="/swipe.js"></script></body></html>"""
        (folder / target).write_bytes(doc.encode('utf-8'))
    for dest, anchor in references:
        if anchor not in anchors[dest]:
            raise ValueError(f'Broken handout link: {dest}#{anchor}')
    for name in ('reader.css', 'reader.js', 'genetics_study.js'):
        (folder / name).write_bytes((WEB / name).read_bytes())


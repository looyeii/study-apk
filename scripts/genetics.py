"""Adapt the course handout and its two study companions to the shared offline reader."""
import base64
import re
from pathlib import Path
from urllib.parse import unquote

from lxml import html
from genetics_mobile import simplify
from genetics_inline import integrate
from genetics_edits import proofread

WORK = Path(__file__).resolve().parent


def package_guide(root, folder, mark, tabs):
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
        for href in page.xpath('//a/@href'):
            dest, _, anchor = href.partition('#')
            if anchor:
                references.append((dest or target, anchor))
        action = '' if guide else '<a href="checklist.html">返回讲义</a>'
        body = page.find('body')
        anchors[target] = set(page.xpath('//@id'))
        content = ''.join(html.tostring(el, encoding='unicode') for el in body)
        title = page.findtext('head/title')
        doc = f"""<!doctype html><html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<link rel="stylesheet" href="/physiology/themes.css">
<link rel="stylesheet" href="/physiology/android.css">
<link rel="stylesheet" href="/courses.css">
<link rel="stylesheet" href="reader.css">
<script src="/preferences.js"></script></head>
<body class="android-app genetics" id="top">
<div class="app-bar"><div class="app-bar-inner">{mark}{action}</div></div>
<div class="reader" data-page="{target[:-5]}">{content}</div>{tabs}
<script src="reader.js"></script><script src="/swipe.js"></script></body></html>"""
        (folder / target).write_bytes(doc.encode('utf-8'))
    for dest, anchor in references:
        if anchor not in anchors[dest]:
            raise ValueError(f'Broken handout link: {dest}#{anchor}')
    for name in ('reader.css', 'reader.js'):
        (folder / name).write_bytes((WORK / name).read_bytes())


"""Package the Medical English review course into Android APK assets with a mobile-first UI."""

import os
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
WEB_DIR = SCRIPTS_DIR.parent / "web"
MEDENGLISH_DATA_DIR = Path(os.environ.get("COURSE_MEDENGLISH_DIR", str(SCRIPTS_DIR.parent / "course-data" / "medenglish")))


def package_medenglish(folder, checklist_mark, class_mark, tabs):
    folder.mkdir(parents=True, exist_ok=True)
    data_src = MEDENGLISH_DATA_DIR / "data.json"
    if not data_src.is_file():
        raise FileNotFoundError(f"Missing Medical English data asset (set COURSE_MEDENGLISH_DIR): {data_src}")
    (folder / "data.json").write_bytes(data_src.read_bytes())

    mobile_js = WEB_DIR / "medenglish_mobile.js"
    if not mobile_js.is_file():
        raise FileNotFoundError(f"Missing Android mobile script: {mobile_js}")
    (folder / "english.js").write_bytes(mobile_js.read_bytes())
    (folder / "english.css").write_bytes((WEB_DIR / "medenglish.css").read_bytes())

    checklist_doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="theme-color" content="#fbfbf8">
  <title>医学英语 · 复习清单</title>
  <link rel="stylesheet" href="/physiology/themes.css">
  <link rel="stylesheet" href="/physiology/android.css">
  <link rel="stylesheet" href="/courses.css">
  <link rel="stylesheet" href="/medenglish/english.css">
  <script src="/preferences.js"></script>
</head>
<body class="android-app home-app course-landing english-hub">
  <header class="app-bar">
    <div class="app-bar-inner">{checklist_mark}<a class="m-bar-btn" href="/checklist.html">学科清单</a></div>
  </header>
  <main>
    <section class="hero english-hero">
      <div>
        <h1>医学英语</h1>
        <p>词源与构词法全融入 · 轻触卡片即可自测复习</p>
      </div>
    </section>
    <section class="study-menu english-class-list" aria-label="班级清单">
      <a class="english-class-card" href="/medenglish/b-class.html">
        <span class="english-class-badge" aria-hidden="true">B</span>
        <div class="english-class-copy">
          <strong>大二上B班</strong>
          <small>U1、U2、U3、U4、U6、U7 词汇、替换与短语（全含构词法词源记忆）</small>
          <div class="english-class-stats">
            <span class="english-stat"><b>133</b> 词汇</span>
            <span class="english-stat"><b>110</b> 替换</span>
            <span class="english-stat"><b>60</b> 互译</span>
            <span class="english-stat"><b>12</b> 构词表</span>
          </div>
        </div>
      </a>
    </section>
  </main>
  {tabs}
</body>
</html>
"""
    (folder / "checklist.html").write_bytes(checklist_doc.encode("utf-8"))

    bclass_doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="theme-color" content="#fbfbf8">
  <title>大二上B班 · 医学英语</title>
  <link rel="stylesheet" href="/physiology/themes.css">
  <link rel="stylesheet" href="/physiology/android.css">
  <link rel="stylesheet" href="/courses.css">
  <link rel="stylesheet" href="/medenglish/english.css">
  <script src="/preferences.js"></script>
  <script defer src="/medenglish/english.js"></script>
  <script defer src="/swipe.js"></script>
</head>
<body class="android-app english-review">
  <header class="app-bar">
    <div class="app-bar-inner">
      {class_mark}
      <div class="m-bar-actions">
        <button type="button" class="m-bar-btn is-icon" id="m-search-toggle" aria-label="搜索" aria-pressed="false">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/></svg>
        </button>
        <button type="button" class="m-bar-btn" id="m-mask-toggle" aria-pressed="false">遮义自测</button>
      </div>
    </div>
  </header>
  <main>
    <p id="load-status" role="status">正在载入复习资料…</p>
    <div id="m-workspace" hidden>
      <div class="m-sticky-header">
        <nav class="m-segmented" id="m-tabs" aria-label="复习模块">
          <button type="button" data-tab="words" aria-pressed="true">词汇 <span id="m-word-count">133</span></button>
          <button type="button" data-tab="synonyms" aria-pressed="false">替换 <span id="m-syn-count">110</span></button>
          <button type="button" data-tab="phrases" aria-pressed="false">互译 <span id="m-phr-count">60</span></button>
          <button type="button" data-tab="morph" aria-pressed="false">构词 <span id="m-morph-count">12</span></button>
        </nav>
        <div class="m-search-wrap" id="m-search-wrap" hidden>
          <input id="m-search-input" type="search" placeholder="搜索单词、释义或构词词根…" aria-label="搜索复习内容" autocomplete="off">
          <button type="button" class="m-search-clear" id="m-search-clear" aria-label="清空搜索" hidden>×</button>
        </div>
      </div>

      <nav class="m-pill-strip" id="m-unit-strip" aria-label="选择单元或主题"></nav>
      <div class="m-sub-bar" id="m-sub-bar"></div>
      <div id="m-stream" aria-live="polite"></div>
      <nav class="m-footer-nav" id="m-footer-nav" aria-label="切换单元" hidden></nav>
      <p class="m-source-note">大二上B班医学英语词汇汇总（构词法与词源记忆版）</p>
    </div>
  </main>
  <button type="button" class="m-back-top" id="m-back-top" aria-label="回到顶部" hidden>↑</button>
  {tabs}
</body>
</html>
"""
    (folder / "b-class.html").write_bytes(bclass_doc.encode("utf-8"))

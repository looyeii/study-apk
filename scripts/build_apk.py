"""Build the Course Pocket Android APK (minSdk 24, targetSdk 35, v2/v3 signed).

Open-source build script supporting two modes:
  1. Standalone shell + local import/OCR/AI mode (default when COURSE_SOURCES_DIR is unset):
     Compiles all Java sources, JNI libraries, WebView UI, offline PP-OCRv5 + RL import engine,
     and generates a self-contained Android APK with no external course data required.
  2. Full course-pack mode (set COURSE_SOURCES_DIR to a directory containing course assets):
     Packages optional subject packs (physiology, medpsych, genetics, medenglish) alongside the shell.

Environment variables:
  COURSE_REVIEW_TOOLCHAIN  Directory containing jdk-*/, tools/**/aapt2, platform/**/android.jar
  ANDROID_SDK_ROOT         Standard Android SDK root (used if COURSE_REVIEW_TOOLCHAIN is unset)
  JAVA_HOME                JDK 17+ home directory (used with ANDROID_SDK_ROOT)
  COURSE_SOURCES_DIR       Optional directory with subject packs (physiology/medpsych/genetics/medenglish)
  COURSE_REVIEW_KEYSTORE   Optional PKCS12 (.p12/.jks) keystore path (auto-generates local dev key if unset)
  COURSE_REVIEW_KEY_ALIAS  Optional keystore alias (default: course-review)
  COURSE_REVIEW_APK_PASSWORD Optional keystore password
"""

import argparse
from dataclasses import dataclass
import hashlib
from html import escape
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
ANDROID_DIR = REPO_ROOT / "android"
JAVA_SRC_DIR = ANDROID_DIR / "src" / "org" / "codex" / "course" / "review"
RES_DIR = ANDROID_DIR / "res"
NATIVE_PREBUILT_DIR = REPO_ROOT / "native" / "qwen" / "prebuilt"
WEB_DIR = REPO_ROOT / "web"
DIST_DIR = REPO_ROOT / "dist"
OUTPUT = DIST_DIR / "course-pocket-android.apk"

MANIFEST = ANDROID_DIR / "AndroidManifest.xml"
APP = ElementTree.parse(MANIFEST).getroot()
VERSION = APP.attrib["{http://schemas.android.com/apk/res/android}versionName"]
TITLE = "课程随身练"
ICON = "/app-icon.png"
TABS = (
    ("/index.html", "首页"),
    ("/checklist.html", "复习清单"),
    ("/bank.html", "题库"),
    ("/settings.html", "设置"),
)


@dataclass(frozen=True)
class Course:
    folder: str
    title: str
    apk: str
    checklist: str
    bank: str
    bank_query: str
    wrong_query: str


COURSES = (
    Course("physiology", "生理学", "生理学复习.apk", "生理学复习清单.html",
           "生理学题库.html", "?map=1", "?mode=wrong&map=1"),
    Course("medpsych", "医学心理学", "医学心理学随身练-安卓版.apk", "checklist.html",
           "bank.html", "", "?mode=mistakes"),
)


def resolve_toolchain():
    """Locate JDK bin dir, Android build-tools dir (aapt2/d8/zipalign/apksigner), and android.jar."""
    exe = ".exe" if os.name == "nt" else ""
    tc_env = os.environ.get("COURSE_REVIEW_TOOLCHAIN", "").strip()
    if tc_env:
        tc = Path(tc_env)
        java_bin = next(tc.glob(f"jdk-*/bin/javac{exe}")).parent
        tools_dir = next((tc / "tools").rglob(f"aapt2{exe}")).parent
        platform_jar = next((tc / "platform").rglob("android.jar"))
        return java_bin, tools_dir, platform_jar

    sdk_env = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    if not sdk_env:
        raise RuntimeError(
            "Android toolchain not configured. Set ANDROID_SDK_ROOT (with JAVA_HOME) "
            "or COURSE_REVIEW_TOOLCHAIN."
        )
    sdk = Path(sdk_env)
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        java_bin = Path(java_home) / "bin"
    else:
        javac = shutil.which("javac")
        if not javac:
            raise RuntimeError("javac not found. Set JAVA_HOME to JDK 17+.")
        java_bin = Path(javac).resolve().parent

    build_tools = sorted((sdk / "build-tools").glob("*"), reverse=True)
    tools_dir = next((d for d in build_tools if (d / f"aapt2{exe}").is_file()), None)
    if not tools_dir:
        raise FileNotFoundError(f"No Android build-tools containing aapt2 found under {sdk / 'build-tools'}")

    platforms = sorted((sdk / "platforms").glob("android-*"), reverse=True)
    platform_jar = next((d / "android.jar" for d in platforms if (d / "android.jar").is_file()), None)
    if not platform_jar:
        raise FileNotFoundError(f"No android.jar found under {sdk / 'platforms'}")

    return java_bin, tools_dir, platform_jar


def tabs(current, *, course_page=False):
    links = []
    for href, label in TABS:
        selected = ""
        if href == current:
            selected = ' aria-current="location"' if course_page else ' aria-current="page"'
        links.append(f'<a href="{href}"{selected}>{label}</a>')
    return '<nav class="mobile-tabs" aria-label="应用导航">' + "".join(links) + "</nav>"


def brand(href="/index.html", title=TITLE, *, switch=False):
    extra = " course-switch" if switch else ""
    label = f' aria-label="切换学科，当前学科{title}"' if switch else ""
    return (f'<a class="app-mark{extra}" href="{href}"{label}>'
            f'<img src="{ICON}" width="28" height="28" alt="">{title}</a>')


def hero(title, subtitle):
    return f'<section class="hero"><div><h1>{title}</h1><p>{subtitle}</p></div></section>'


def write_standalone_pages(assets):
    """Generate clean self-contained HTML shell pages when optional course packs are omitted."""
    template = (WEB_DIR / "landing.html").read_text(encoding="utf-8")
    has_genetics = (assets / "genetics/bank.html").is_file()
    if not has_genetics:
        template = template.replace('href="/physiology/themes.css"', 'href="/courses.css"')
        template = template.replace('href="/physiology/android.css"', 'href="/sync.css"')

    def genetics_link(route):
        if not has_genetics:
            return ""
        return (f'<nav class="study-menu course-choices" aria-label="选择学科">'
                f'<a class="tile" href="/genetics/{route}"><strong>医学遗传学</strong></a></nav>')

    def write(target, title, content):
        doc = template
        for k, v in {"title": title, "brand": brand(), "content": content, "tabs": tabs("/" + target)}.items():
            doc = doc.replace("{{" + k + "}}", v)
        (assets / target).write_bytes(doc.encode("utf-8"))

    entries = [
        ("/checklist.html", "复习清单", "按章节浏览与复习"),
        ("/bank.html", "题库与导入", "导入 Word / PDF / 图片 / JSON 离线刷题"),
        ("/mistakes.html", "错题集", "重做时先隐藏答案"),
    ]
    links = [
        f'<a class="tile" href="{href}"><strong>{label}</strong><small>{detail}</small></a>'
        for href, label, detail in entries
    ]
    write("index.html", TITLE, hero(TITLE, "离线 OCR 导题 · 强化学习智能分题 · 移动刷题工作台")
          + '<nav class="study-menu" aria-label="学习入口">' + "".join(links) + "</nav>")

    write("checklist.html", f"复习清单 · {TITLE}",
          hero("复习清单", "按章节浏览与复习") + genetics_link('checklist.html'))

    for target, label in (("bank.html", "题库"), ("mistakes.html", "错题集")):
        write(target, f"{label} · {TITLE}",
              hero(label, "选择学科或本地题库" if has_genetics else "本地导入与自建题库")
              + genetics_link('bank.html?mode=wrong' if target == 'mistakes.html' else 'bank.html')
              + '<div id="library"></div><script defer src="/import/local.js"></script>')

    updates_html = (WEB_DIR / "updates.html").read_text(encoding="utf-8").replace("{{version}}", VERSION)
    write("settings.html", f"设置 · {TITLE}",
          hero("设置", f"课程随身练 Android v{VERSION}") + updates_html)


def run(*command, **kwargs):
    return subprocess.run([os.fspath(arg) for arg in command], check=True, **kwargs)


def sign(java_bin, tools_dir, aligned, signed):
    exe = ".exe" if os.name == "nt" else ""
    keystore_env = os.environ.get("COURSE_REVIEW_KEYSTORE", "").strip()
    alias = os.environ.get("COURSE_REVIEW_KEY_ALIAS", "course-review").strip() or "course-review"
    env_var = "COURSE_REVIEW_APK_PASSWORD"

    if keystore_env:
        key = Path(keystore_env)
        if not key.is_file():
            raise FileNotFoundError(f"Keystore not found: {key}")
        if env_var not in os.environ:
            raise RuntimeError(f"Set {env_var} when using COURSE_REVIEW_KEYSTORE")
        env = dict(os.environ)
    else:
        private = DIST_DIR / ".signing"
        private.mkdir(parents=True, exist_ok=True)
        key = private / "dev-debug.p12"
        pw_file = private / "dev-password.txt"
        if not pw_file.exists():
            pw_file.write_text(secrets.token_urlsafe(32), encoding="ascii")
        env = {**os.environ, env_var: pw_file.read_text(encoding="ascii").strip()}
        if not key.exists():
            run(java_bin / f"keytool{exe}", "-genkeypair", "-alias", alias, "-keyalg", "RSA",
                "-keysize", "3072", "-validity", "10000", "-storetype", "PKCS12", "-keystore", key,
                "-storepass:env", env_var, "-dname", "CN=Course Pocket Dev", env=env)

    signer = tools_dir / "lib" / "apksigner.jar"
    run(java_bin / f"java{exe}", "-jar", signer, "sign", "--ks", key, "--ks-pass", f"env:{env_var}",
        "--v1-signing-enabled", "false", "--v4-signing-enabled", "false", "--out", signed, aligned, env=env)
    run(java_bin / f"java{exe}", "-jar", signer, "verify", "--verbose", "--print-certs", signed)


def build(stage, *, output_path=OUTPUT):
    exe = ".exe" if os.name == "nt" else ""
    java_bin, tools_dir, platform_jar = resolve_toolchain()
    assets = stage / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    # Copy icon & standalone shell pages
    shutil.copy2(RES_DIR / "drawable-nodpi" / "app_icon.png", assets / "app-icon.png")
    courses = Path(os.environ.get("COURSE_SOURCES_DIR", REPO_ROOT / "course-data"))
    if (courses / "genetics/bank.html").is_file():
        shutil.copytree(courses / "genetics", assets / "genetics")
        shutil.copytree(courses / "physiology", assets / "physiology")
    write_standalone_pages(assets)

    # Inject import CSS & local.html importer page
    for page in ("bank.html", "mistakes.html"):
        dest = assets / page
        doc = dest.read_text(encoding="utf-8").replace(
            "</head>", '<link rel="stylesheet" href="/import/local.css"></head>'
        )
        dest.write_bytes(doc.encode("utf-8"))
        if page == "bank.html":
            local = re.sub(r"<main>.*?</main>", '<main id="local"></main>', doc, flags=re.S)
            local = local.replace(
                "</body>",
                '<script src="/import/jszip.min.js"></script>'
                '<script src="/import/parse.js"></script><script src="/import/doc.js"></script>'
                '<script src="/import/webfilter.js"></script><script src="/import/read.js"></script>'
                '<script src="/import/enhance.js"></script><script src="/import/label_weights.js"></script>'
                '<script src="/import/separate.js"></script><script src="/import/structure.js"></script>'
                '<script src="/import/explain.js"></script><script src="/import/cloud.js"></script>'
                '<script src="/import/model.js"></script><script src="/import/boundaries.js"></script>'
                '<script src="/import/medical.js"></script><script src="/import/segment-quality.js"></script>'
                '<script src="/import/word-segments.js"></script><script src="/import/deepseek-vision.js"></script>'
                '<script src="/import/import-progress.js"></script><script src="/import/recognition-about.js"></script>'
                '<script src="/import/local.js"></script><script src="/swipe.js"></script></body>',
            )
            (assets / "local.html").write_bytes(local.encode("utf-8"))

    # Copy offline OCR & import engine
    shutil.copytree(WEB_DIR / "import", assets / "import")

    # Copy core web assets
    for name in ("courses.css", "updates.js", "swipe.js", "progress.js", "sync.js", "sync.css", "preferences.js", "packs.js"):
        shutil.copy2(WEB_DIR / name, assets / name)
    vendor_sdk = WEB_DIR / "vendor" / "workbuddy-cloud-sdk.global.js"
    if vendor_sdk.is_file():
        (assets / "vendor").mkdir(parents=True, exist_ok=True)
        shutil.copy2(vendor_sdk, assets / "vendor" / "workbuddy-cloud-sdk.global.js")

    bundled = ("progress.js", "sync.js", "course-switch.js", "practice-hooks.js")
    (assets / "course-switch.js").write_bytes(b"\n".join((WEB_DIR / n).read_bytes() for n in bundled))

    override_reader = assets / "pack-overrides" / "genetics" / "reader.js"
    override_reader.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(WEB_DIR / "reader.js", override_reader)

    # Empty PackIndex when built without bundled subject packs
    (stage / "PackIndex.java").write_text(
        "package org.codex.course.review; class PackIndex { static final String[][] DATA = {}; }",
        encoding="utf-8",
    )

    # Compile resources with aapt2
    res_stage = stage / "res"
    shutil.copytree(RES_DIR, res_stage)
    resources, unsigned = stage / "resources.zip", stage / "unsigned.apk"
    manifest = stage / "AndroidManifest.xml"
    shutil.copy2(MANIFEST, manifest)
    run(tools_dir / f"aapt2{exe}", "compile", "--dir", res_stage, "-o", resources)
    run(tools_dir / f"aapt2{exe}", "link", "-I", platform_jar, "--manifest", manifest, "-o", unsigned, resources)

    # Compile all Java sources -> DEX
    ort_aar = WEB_DIR / "vendor" / "onnxruntime-android" / "onnxruntime-android-1.31.1.aar"
    if not ort_aar.is_file():
        raise FileNotFoundError(f"Missing ONNX Runtime Android AAR: {ort_aar}")
    ort_jar = stage / "onnxruntime-android-classes.jar"
    with ZipFile(ort_aar) as aar:
        ort_jar.write_bytes(aar.read("classes.jar"))
    classes, dex = stage / "classes", stage / "dex"
    classes.mkdir()
    dex.mkdir()
    javac_cp = f"{platform_jar}{os.pathsep}{ort_jar}"
    java_sources = sorted(JAVA_SRC_DIR.glob("*.java")) + [stage / "PackIndex.java"]
    run(java_bin / f"javac{exe}", "-encoding", "UTF-8", "--release", "8",
        "-classpath", javac_cp, "-d", classes, *java_sources)

    compiled = stage / "classes.jar"
    with ZipFile(compiled, "w", ZIP_DEFLATED) as archive:
        for file in sorted(classes.rglob("*.class")):
            archive.write(file, file.relative_to(classes))
    run(java_bin / f"java{exe}", "-cp", tools_dir / "lib" / "d8.jar", "com.android.tools.r8.D8",
        "--min-api", "24", "--lib", platform_jar, "--output", dex, compiled, ort_jar)

    # Pack DEX, prebuilt native JNI libs, and web assets
    packed = {f"assets/{f.relative_to(assets).as_posix()}": f for f in assets.rglob("*") if f.is_file()}
    with ZipFile(unsigned, "a", ZIP_DEFLATED) as archive:
        for dex_file in sorted(dex.glob("classes*.dex")):
            archive.write(dex_file, dex_file.name)
        for abi in ("arm64-v8a", "x86_64", "armeabi-v7a", "x86"):
            abi_dir = NATIVE_PREBUILT_DIR / abi
            if abi_dir.is_dir():
                for lib in sorted(abi_dir.glob("*.so")):
                    archive.write(lib, f"lib/{abi}/{lib.name}")
        with ZipFile(ort_aar) as aar:
            for abi in ("arm64-v8a", "x86_64"):
                for so_name in ("libonnxruntime.so", "libonnxruntime4j_jni.so"):
                    archive.writestr(
                        f"lib/{abi}/{so_name}",
                        aar.read(f"jni/{abi}/{so_name}"),
                        compress_type=ZIP_DEFLATED,
                    )
        for name, file in sorted(packed.items()):
            archive.write(file, name)

    # Zipalign + v2/v3 Sign + Verify
    aligned, signed = stage / "aligned.apk", stage / "signed.apk"
    run(tools_dir / f"zipalign{exe}", "-P", "16", "-f", "4", unsigned, aligned)
    sign(java_bin, tools_dir, aligned, signed)
    run(tools_dir / f"zipalign{exe}", "-c", "-P", "16", "4", signed)
    run(tools_dir / f"aapt2{exe}", "dump", "badging", signed)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(signed, output_path)
    digest = hashlib.sha256(output_path.read_bytes()).hexdigest()
    print(f"Built {output_path} ({output_path.stat().st_size:,} bytes, SHA-256: {digest})", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Build Course Pocket Android APK")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT, help="Output signed APK path")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="course-pocket-android-", ignore_cleanup_errors=True) as tmp:
        build(Path(tmp), output_path=args.output)


if __name__ == "__main__":
    main()

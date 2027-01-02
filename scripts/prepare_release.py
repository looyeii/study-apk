"""Stage the signed APK, update manifest and direct deltas for the study repository."""

import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile

from build_apk import APP, OUTPUT, VERSION, resolve_toolchain

VERSION_CODE = int(APP.attrib["{http://schemas.android.com/apk/res/android}versionCode"])


def sha256(data):
    return hashlib.sha256(data).hexdigest().upper()


def entries(path, data):
    with ZipFile(path) as archive:
        for item in sorted(archive.infolist(), key=lambda entry: entry.header_offset):
            # The local header's extra field includes zipalign padding.
            name, extra = struct.unpack_from("<HH", data, item.header_offset + 26)
            start = item.header_offset + 30 + name + extra
            yield item.filename, (start, start + item.compress_size)


def make_delta(previous, old, current, new):
    # CRD1: target size, then (source offset, length) or (-1, length, literal).
    # Copy compressed members verbatim so the APK signing block stays valid.
    offsets = dict(entries(previous, old))
    delta = bytearray(struct.pack(">4sI", b"CRD1", len(new)))
    cursor = 0

    def literal(end):
        if end > cursor:
            delta.extend(struct.pack(">iI", -1, end - cursor))
            delta.extend(new[cursor:end])

    for name, (start, end) in entries(current, new):
        if name not in offsets or end - start < 64:
            continue
        left, right = offsets[name]
        if old[left:right] != new[start:end]:
            continue
        literal(start)
        delta.extend(struct.pack(">II", left, right - left))
        cursor = end
    literal(len(new))
    return gzip.compress(delta, mtime=0)


def version_of(apk):
    aapt = resolve_toolchain()[1] / ("aapt2.exe" if os.name == "nt" else "aapt2")
    line = subprocess.check_output([aapt, "dump", "badging", apk]).splitlines()[0].decode()
    match = re.match(r"package: name='org\.codex\.course\.review' versionCode='(\d+)' versionName='([^']+)'", line)
    if not match:
        raise ValueError(f"Unexpected package: {apk}")
    return int(match[1]), match[2]


def select_bases(study, count):
    versions = {}
    for apk in study.glob("course-*.apk"):
        code, name = version_of(apk)
        if apk.name != f"course-{name}.apk" or code in versions or code > VERSION_CODE:
            raise ValueError(f"Conflicting release: {apk}")
        if code == VERSION_CODE and (name != VERSION or apk.read_bytes() != OUTPUT.read_bytes()):
            raise ValueError(f"Different build already exists: {apk}")
        versions[code] = apk
    return [(code, versions[code]) for code in sorted(versions, reverse=True)
            if code < VERSION_CODE][:count]


def prepare(study, destination, description, count=5):
    if count < 1:
        raise ValueError("Patch count must be positive")
    previous = json.loads((study / "latest.json").read_text(encoding="utf-8-sig"))
    base = previous["url"]
    source = study / Path(urlsplit(base).path).name
    if (version_of(source) != (previous["versionCode"], previous["versionName"])
            or sha256(source.read_bytes()) != previous["sha256"].upper()
            or source.stat().st_size != previous["size"]):
        raise ValueError("Check the previous release hash and version before packaging")
    if version_of(OUTPUT) != (VERSION_CODE, VERSION):
        raise ValueError("Build version differs from AndroidManifest.xml")
    bases = select_bases(study, count)
    new = OUTPUT.read_bytes()
    name = f"course-{VERSION}.apk"
    if previous["versionCode"] == VERSION_CODE:
        if source.name != name or previous["sha256"].upper() != sha256(new):
            raise ValueError("Different build already exists for this version")
        description = previous.get("description", description)
    elif not bases or bases[0][1] != source:
        raise ValueError("latest.json does not identify the latest previous APK")
    info = dict(versionCode=VERSION_CODE, versionName=VERSION, url=urljoin(base, name),
                description=description, sha256=sha256(new), size=len(new))
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as temp:
        stage = Path(temp)
        with ZipFile(OUTPUT) as apk:
            dex = apk.read("classes.dex")
            names = set(apk.namelist())
            bundled_genetics = "assets/genetics/bank.html" in names
            bundled_medenglish = "assets/medenglish/checklist.html" in names
        for subject in ("physiology", "medpsych", "genetics", "medenglish", "anatomy"):
            if subject == "genetics" and bundled_genetics:
                continue
            if subject == "medenglish" and bundled_medenglish:
                continue
            pack, = [f for f in OUTPUT.parent.glob(subject + "-*.zip")
                     if f.stem.split("-")[-1].encode() in dex]
            data = pack.read_bytes()
            if sha256(data).lower() != pack.stem.split("-")[-1]:
                raise ValueError("Course archive hash mismatch")
            (stage / pack.name).write_bytes(data)
        if max(len(new), *(f.stat().st_size for f in stage.iterdir())) >= 100_000_000:
            raise ValueError("Release file exceeds upload limit")
        (stage / name).write_bytes(new)
        info["deltas"] = []
        for code, apk in bases:
            old = apk.read_bytes()
            patch = make_delta(apk, old, OUTPUT, new)
            if len(patch) >= len(new):
                continue
            patch_name = f"{apk.stem}-to-{VERSION}.patch"
            (stage / patch_name).write_bytes(patch)
            info["deltas"].append(dict(fromCode=code, fromSha256=sha256(old),
                                       url=urljoin(base, patch_name), sha256=sha256(patch), size=len(patch)))
        # Keep the nearest usable patch available to clients that only read delta.
        if info["deltas"]:
            info["delta"] = info["deltas"][0]
        for asset in stage.iterdir():
            asset.replace(destination / asset.name)
        manifest = stage / "latest.json"
        manifest.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        manifest.replace(destination / manifest.name)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="directory containing the previous latest.json and APK")
    parser.add_argument("destination", type=Path)
    parser.add_argument("description")
    args = parser.parse_args()
    prepare(args.study, args.destination, args.description)

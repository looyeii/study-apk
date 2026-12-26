"""Regression for the 2.6.0 shell-reference change and trusted legacy course recovery."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED


WORK = Path(__file__).resolve().parent
OUT = WORK.parent / "outputs"
TOOLCHAIN = Path(os.environ.get("COURSE_REVIEW_TOOLCHAIN", os.environ.get("ANDROID_TOOLCHAIN_DIR", "")))
OLD_APK = Path(r"D:\study\course-2.4.1.apk")
CANONICAL = {
    "physiology": "866efaae9d034ed40d91653f6fde31a1bbc01a50fc891b1a83e259a966a8710c",
    "medpsych": "67c746199b1609aa8034784c8fe903072ae0d260b268688283b3df9fb3727331",
    "genetics": "264a1deae2a6b7c5703553756e4052e7170c43754b5e2fb7b96b6804bf459e7b",
}
VARIANTS = {
    "physiology": "b84af39d5af1723a1c4f5217d49c8868472be6ac9bb57f401b7532e4c009500b",
    "medpsych": "884c83afe6f72a1fb5a3dd1e0c81339fb4cadfc3656ae92c5c36586e4d999c62",
    "genetics": "5542465d689cd2ed54c7b9ff2818a6f34025a282528760fc5a5ed5afc6fe7611",
}


def pack(key, digest):
    result = OUT / f"{key}-{digest}.zip"
    assert hashlib.sha256(result.read_bytes()).hexdigest() == digest
    return result


HARNESS = r'''
package org.codex.course.review;
import java.io.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;

public final class RecoveryCheck {
    static void require(boolean ok, String label) { if (!ok) throw new AssertionError(label); }
    static String hex(byte[] data) { StringBuilder text = new StringBuilder(); for (byte b : data) text.append(String.format("%02x", b & 255)); return text.toString(); }
    static void checkAll() throws Exception {
        CoursePacks packs = new CoursePacks();
        for (String[] row : PackIndex.DATA) {
            require(packs.status(row[0]).equals("ready"), row[0] + " not mounted");
            for (String line : row[4].split("\n")) {
                String[] member = line.split(":", 3);
                try (InputStream in = CoursePacks.open(member[2])) {
                    byte[] data = in.readAllBytes();
                    require(data.length == Long.parseLong(member[0]), "size " + member[2]);
                    require(hex(MessageDigest.getInstance("SHA-256").digest(data)).equals(member[1]), "hash " + member[2]);
                }
            }
        }
    }
    public static void main(String[] args) throws Exception {
        String mode = args[0]; File files = new File(args[1]);
        File overrideDir = new File(args[2]);
        CoursePacks.init(files, path -> new FileInputStream(new File(overrideDir, path)));
        if (mode.equals("legacy") || mode.equals("variant-apk")) {
            require(CoursePacks.recover(new File(args[3])) == 3, "APK restore count");
            checkAll(); require(CoursePacks.recover(new File(args[3])) == 0, "repeat restore");
        } else if (mode.equals("cached")) {
            require(CoursePacks.recoverExisting() == 3, "cached conversion count");
            checkAll(); require(CoursePacks.recoverExisting() == 0, "repeat cached conversion");
        } else if (mode.equals("canonical")) {
            checkAll(); require(CoursePacks.recoverExisting() == 0, "canonical cached reuse");
        } else {
            require(CoursePacks.recoverExisting() == 0, "tampered zip accepted");
            require(!new CoursePacks().status("physiology").equals("ready"), "invalid archive mounted");
        }
        System.out.println("PASS " + mode);
    }
}
'''


def main():
    java = next(TOOLCHAIN.glob("jdk-*/bin/java.exe"))
    javac = java.with_name("javac.exe")
    originals = {key: pack(key, digest) for key, digest in CANONICAL.items()}
    variants = {key: pack(key, digest) for key, digest in VARIANTS.items()}
    with TemporaryDirectory(prefix="course-recovery-") as temp:
        stage = Path(temp)
        rows = []
        for key, source in originals.items():
            with ZipFile(source) as archive:
                index = "".join(f"{i.file_size}:{hashlib.sha256(archive.read(i)).hexdigest()}:{i.filename}\n" for i in archive.infolist())
            row = json.dumps([key, CANONICAL[key], str(source.stat().st_size), hashlib.sha256(index.encode()).hexdigest(), index], ensure_ascii=False)
            rows.append("{" + row[1:-1] + "}")
        (stage / "PackIndex.java").write_text("package org.codex.course.review; class PackIndex { static final String[][] DATA = {" + ",".join(rows) + "}; }", encoding="utf-8")
        (stage / "JavascriptInterface.java").write_text("package android.webkit; public @interface JavascriptInterface {}", encoding="utf-8")
        (stage / "RecoveryCheck.java").write_text(HARNESS, encoding="utf-8")
        classes = stage / "classes"
        classes.mkdir()
        subprocess.run([javac, "-encoding", "UTF-8", "-d", classes, WORK / "CoursePacks.java", stage / "PackIndex.java", stage / "JavascriptInterface.java", stage / "RecoveryCheck.java"], check=True)

        override_dir = stage / "pack-overrides"
        override_reader = override_dir / "genetics" / "reader.js"
        override_reader.parent.mkdir(parents=True, exist_ok=True)
        override_reader.write_bytes((WORK / "reader.js").read_bytes())

        def run(mode, *args):
            subprocess.run([java, "-cp", classes, "org.codex.course.review.RecoveryCheck", mode, stage / mode, override_dir, *args], check=True)

        def cache(mode):
            target = stage / mode / "course-packs"
            target.mkdir(parents=True)
            return target

        run("legacy", OLD_APK)
        target = cache("canonical")
        for source in originals.values():
            shutil.copyfile(source, target / source.name)
        run("canonical")
        target = cache("cached")
        for source in variants.values():
            shutil.copyfile(source, target / source.name)
        run("cached")
        variant_apk = stage / "variant.apk"
        with ZipFile(variant_apk, "w", ZIP_DEFLATED) as out:
            for source in variants.values():
                with ZipFile(source) as archive:
                    for name in archive.namelist():
                        out.writestr("assets/" + name, archive.read(name))
        run("variant-apk", variant_apk)
        target = cache("tampered")
        with ZipFile(variants["physiology"]) as source, ZipFile(target / "physiology-tampered.zip", "w", ZIP_DEFLATED) as out:
            altered = False
            for name in source.namelist():
                data = source.read(name)
                if name.endswith(".html") and not altered:
                    data = bytes([data[0] ^ 1]) + data[1:]
                    altered = True
                out.writestr(name, data)
            assert altered
        run("tampered")


if __name__ == "__main__":
    main()

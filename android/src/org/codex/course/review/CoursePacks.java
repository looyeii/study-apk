package org.codex.course.review;

import android.webkit.JavascriptInterface;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.*;

/** Only APK-pinned, complete archives are visible to the WebView. */
public final class CoursePacks {
    interface OverrideSource { InputStream open(String path) throws IOException; }
    private static final Map<String, Pack> packs = new HashMap<>();
    private static final String SYNC_REFERENCE = "<link rel=\"stylesheet\" href=\"/sync.css\"><script defer src=\"/sync.js\"></script>";
    private static final int SYNC_REFERENCE_BYTES = SYNC_REFERENCE.getBytes(StandardCharsets.US_ASCII).length;
    private static final char[] HEX = "0123456789abcdef".toCharArray();
    private static volatile OverrideSource overrides;

    static synchronized void init(File files) {
        init(files, null);
    }

    static synchronized void init(File files, OverrideSource source) {
        if (source != null) overrides = source;
        if (!packs.isEmpty()) return;
        File dir = new File(files, "course-packs");
        dir.mkdirs();
        for (String[] row : PackIndex.DATA) {
            Pack pack = new Pack(dir, row);
            packs.put(row[0], pack);
        }
    }

    @JavascriptInterface public String status(String id) {
        Pack p = packs.get(id);
        return p == null ? "" : p.progress();
    }

    @JavascriptInterface public void download(String id) {
        Pack p = packs.get(id);
        if (p != null) p.start();
    }

    static int recover(File apk) throws IOException {
        int count = 0;
        try (ZipFile source = new ZipFile(apk)) {
            for (Pack p : packs.values()) if (p.restore(source, "assets/")) count++;
        }
        return count;
    }

    static int recoverExisting() {
        int count = 0;
        for (Pack p : packs.values()) if (p.restoreCached()) count++;
        return count;
    }

    private static String hex(byte[] data) {
        char[] out = new char[data.length * 2];
        for (int i = 0; i < data.length; i++) {
            int v = data[i] & 255;
            out[i * 2] = HEX[v >>> 4];
            out[i * 2 + 1] = HEX[v & 15];
        }
        return new String(out);
    }

    private static InputStream openOverride(String path) {
        OverrideSource source = overrides;
        if (source == null) return null;
        try { return source.open(path); }
        catch (IOException missing) { return null; }
    }

    static InputStream open(String path) throws IOException {
        int slash = path.indexOf('/');
        Pack p = slash < 0 ? null : packs.get(path.substring(0, slash));
        ZipFile zip = p == null ? null : p.archive;
        if (zip == null) throw new FileNotFoundException(path);
        ZipEntry entry = zip.getEntry(path);
        if (entry == null) throw new FileNotFoundException(path);
        return zip.getInputStream(entry);
    }

    private static final class Pack {
        final File file, temp, restored;
        final String index;
        volatile long received;
        long sampleTime, sampleBytes, speed;
        final String id, hash, url, label;
        final long size;
        volatile ZipFile archive;
        volatile String state;
        boolean running;

        Pack(File dir, String[] row) {
            id = row[0];
            hash = row[1];
            size = Long.parseLong(row[2]);
            label = size < 100000L
                    ? String.format(Locale.ROOT, "下载完整包 · %.0f KB", Math.max(1.0, size / 1000.0))
                    : String.format(Locale.ROOT, "下载完整包 · %.1f MB", size / 1e6);
            file = new File(dir, row[0] + "-" + hash + ".zip");
            temp = new File(dir, row[0] + ".part");
            url = "https://looyeii.github.io/study/" + file.getName();
            state = label;
            restored = new File(dir, row[0] + "-" + row[3] + ".local.zip");
            index = row[4];
            temp.delete();
            if (file.length() == size) tryMount(file);
            if (archive == null && restored.isFile()) tryMount(restored);
        }

        void tryMount(File source) {
            try { mount(source); } catch (IOException bad) { state = label; }
        }

        void mount(File source) throws IOException {
            archive = new ZipFile(source);
            state = "ready";
        }

        synchronized String progress() {
            if (!"downloading".equals(state)) return state;
            long now = System.nanoTime(), elapsed = now - sampleTime, bytes = received;
            if (elapsed >= 350000000L) {
                speed = (bytes - sampleBytes) * 1000000000L / elapsed;
                sampleTime = now;
                sampleBytes = bytes;
            }
            return "downloading:" + bytes + ":" + size + ":" + speed;
        }

        // Older releases may already have downloaded a compatible archive under another hash.
        boolean restoreCached() {
            if (archive != null) return false;
            File[] candidates = file.getParentFile().listFiles((dir, name) -> name.startsWith(id + "-") && name.endsWith(".zip"));
            if (candidates == null) return false;
            for (File candidate : candidates) {
                if (archive != null) return false;
                if (!candidate.isFile() || candidate.equals(file) || candidate.equals(restored)) continue;
                try (ZipFile source = new ZipFile(candidate)) {
                    if (restore(source, "")) return true;
                } catch (IOException ignored) {}
            }
            return false;
        }

        // Read only named course members; both APK and cached ZIP imports use the pinned index.
        boolean restore(ZipFile source, String prefix) {
            if (source.getEntry(prefix + index.split("\n", 2)[0].split(":", 3)[2]) == null) return false;
            synchronized (this) {
                if (running || archive != null) return false;
                running = true;
                state = "正在恢复学科资源…";
            }
            try {
                byte[] buf = new byte[65536];
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                try (ZipOutputStream out = new ZipOutputStream(new BufferedOutputStream(new FileOutputStream(temp)))) {
                    for (String line : index.split("\n")) {
                        if (line.isEmpty()) continue;
                        String[] spec = line.split(":", 3);
                        long expectedSize = Long.parseLong(spec[0]);
                        long remaining = expectedSize;
                        ZipEntry entry = source.getEntry(prefix + spec[2]);
                        if (entry == null) return false;
                        // Allow substituting a bundled reader/script from the signed APK's own canonical copy.
                        InputStream overrideIn = openOverride(spec[2]);
                        boolean syncVariant = overrideIn == null && spec[2].endsWith(".html") && entry.getSize() == expectedSize + SYNC_REFERENCE_BYTES;
                        if (overrideIn == null && entry.getSize() != expectedSize && !syncVariant) return false;
                        digest.reset();
                        out.putNextEntry(new ZipEntry(spec[2]));
                        try (InputStream in = overrideIn != null ? overrideIn : source.getInputStream(entry)) {
                            if (overrideIn == null && syncVariant) {
                                // 2.5.x/2.6.0 added these two shell references to four course pages.
                                // Strip only the exact known insertion and still validate every canonical byte.
                                byte[] head = new byte[(int)Math.min(entry.getSize(), buf.length)];
                                new DataInputStream(in).readFully(head);
                                int at = new String(head, StandardCharsets.ISO_8859_1).indexOf(SYNC_REFERENCE);
                                if (at < 0) return false;
                                int tail = at + SYNC_REFERENCE_BYTES;
                                digest.update(head, 0, at);
                                digest.update(head, tail, head.length - tail);
                                out.write(head, 0, at);
                                out.write(head, tail, head.length - tail);
                                remaining -= head.length - SYNC_REFERENCE_BYTES;
                                if (remaining < 0) return false;
                            }
                            for (int n; (n = in.read(buf)) != -1;) {
                                if ((remaining -= n) < 0) return false;
                                digest.update(buf, 0, n);
                                out.write(buf, 0, n);
                            }
                        }
                        if (remaining != 0 || !hex(digest.digest()).equals(spec[1])) return false;
                        out.closeEntry();
                    }
                }
                if (!temp.renameTo(restored)) return false;
                mount(restored);
                return true;
            } catch (Exception e) {
                return false;
            } finally {
                temp.delete();
                synchronized (this) {
                    running = false;
                    if (archive == null) state = label;
                }
            }
        }

        synchronized void start() {
            if (running || archive != null) return;
            running = true;
            received = sampleBytes = speed = 0;
            sampleTime = System.nanoTime();
            state = "downloading";
            new Thread(() -> {
                try {
                    fetch();
                    if (!temp.renameTo(file)) throw new IOException();
                    mount(file);
                } catch (Exception e) {
                    // Publish the retry action only after cleanup.
                } finally {
                    temp.delete();
                    synchronized (this) {
                        running = false;
                        if (archive == null) state = "下载失败，点击重试";
                    }
                }
            }, "course-download").start();
        }

        void fetch() throws Exception {
            HttpURLConnection conn = (HttpURLConnection)new URL(url).openConnection();
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(30000);
            conn.setRequestProperty("Accept-Encoding", "identity");
            try {
                if (conn.getResponseCode() != 200) throw new IOException();
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                long count = 0;
                try (InputStream in = conn.getInputStream();
                     FileOutputStream out = new FileOutputStream(temp)) {
                    byte[] buf = new byte[65536];

                    for (int n; (n = in.read(buf)) != -1;) {
                        count += n;
                        if (count > size) throw new IOException();
                        digest.update(buf, 0, n);
                        out.write(buf, 0, n);
                        received = count;

                    }
                    out.getFD().sync();
                }
                if (count != size || !hash.equals(hex(digest.digest()))) throw new IOException();
            } finally { conn.disconnect(); }
        }
    }
}

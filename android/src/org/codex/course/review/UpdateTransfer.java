package org.codex.course.review;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InterruptedIOException;
import java.io.OutputStream;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.net.ssl.HttpsURLConnection;

final class UpdateTransfer {
    static final int MAX_APK_SIZE = 512 * 1024 * 1024;
    private static final Pattern RANGE = Pattern.compile("bytes (\\d{1,10})-(\\d{1,10})/(\\d{1,10})");

    interface Progress {
        void report(String phase, int bytes, long total, double speed);
    }

    static URL https(String value) throws IOException {
        try {
            URI uri = URI.create(value);
            if (value.length() <= 2048 && "https".equalsIgnoreCase(uri.getScheme())
                    && uri.getHost() != null && uri.getUserInfo() == null
                    && uri.getFragment() == null && uri.getPort() <= 65535 && uri.getPort() != 0) {
                return new URL(uri.toASCIIString());
            }
        } catch (IllegalArgumentException invalid) {
            throw new IOException("地址格式错误", invalid);
        }
        throw new IOException("请使用有效的 HTTPS 地址");
    }

    static void checkCancelled() throws InterruptedIOException {
        if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
    }

    private static HttpsURLConnection open(URL url) throws IOException {
        HttpsURLConnection connection = (HttpsURLConnection) url.openConnection();
        connection.setConnectTimeout(10000);
        connection.setReadTimeout(20000);
        connection.setUseCaches(false);
        connection.setInstanceFollowRedirects(false);
        connection.setRequestProperty("Accept-Encoding", "identity");
        connection.setRequestProperty("Cache-Control", "no-cache");
        return connection;
    }

    static String manifest(String address) throws IOException {
        HttpsURLConnection connection = open(https(address));
        try {
            if (connection.getResponseCode() != 200) throw new IOException("版本信息不可用");
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            try (InputStream input = connection.getInputStream()) {
                copy(input, buffer, 0, connection.getContentLengthLong(), 65536, "", null);
            }
            return new String(buffer.toByteArray(), StandardCharsets.UTF_8);
        } finally {
            connection.disconnect();
        }
    }

    static boolean matches(File file, String expected) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError(impossible);
        }
        try (InputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[65536];
            for (int n; (n = input.read(buffer)) != -1;) {
                checkCancelled();
                digest.update(buffer, 0, n);
            }
        }
        StringBuilder actual = new StringBuilder();
        for (byte part : digest.digest()) {
            actual.append(Character.forDigit((part & 255) >> 4, 16));
            actual.append(Character.forDigit(part & 15, 16));
        }
        return expected.equalsIgnoreCase(actual.toString());
    }

    // A partial file belongs to one exact digest, even across process restarts.
    static synchronized File obtain(File cache, File base, URL url, String hash, int size,
                                    ApkDelta delta, Progress progress) throws IOException {
        checkCancelled();
        File directory = new File(cache, "course-downloads");
        if (!directory.isDirectory() && !directory.mkdirs()) throw new IOException("无法创建下载目录");
        File full = new File(directory, hash + ".apk");
        File patch = delta == null ? null : new File(directory, delta.hash + ".patch");
        File[] stale = directory.listFiles();
        if (stale != null) {
            for (File item : stale) if (!item.equals(full) && !item.equals(patch)) item.delete();
        }
        if (delta != null && !full.exists()) {
            File result = File.createTempFile("merged-", ".apk", directory);
            boolean verified = false;
            try {
                progress.report("正在检查本机版本", 0, -1, 0);
                if (matches(base, delta.baseHash)) {
                    download(delta.url, patch, delta.hash, delta.size, "增量下载", progress);
                    checkCancelled();
                    progress.report("正在合成安装包", 0, -1, 0);
                    ApkDelta.apply(base, patch, result, size);
                    verified = matches(result, hash);
                    patch.delete();
                    if (verified) return result;
                }
            } catch (IOException failure) {
                checkCancelled();
                // A partial patch can resume if the full download is also unavailable.
                if (patch.length() >= delta.size) patch.delete();
            } finally {
                if (!verified) result.delete();
            }
            progress.report("已切换为完整下载", 0, -1, 0);
        }
        checkCancelled();
        download(url, full, hash, size, "完整下载", progress);
        return full;
    }

    static void download(URL url, File file, String hash, int size, String phase, Progress progress)
            throws IOException {
        // Legacy manifests without a digest cannot establish partial-file identity.
        int start = !hash.isEmpty() && file.length() <= MAX_APK_SIZE ? (int) file.length() : 0;
        if (start > 0 && start == size && matches(file, hash)) return;
        if (size > 0 && start >= size) start = 0;
        for (int attempt = 0; attempt < 2; attempt++) {
            checkCancelled();
            progress.report(phase, start, size, 0);
            HttpsURLConnection connection = open(url);
            try {
                if (start > 0) connection.setRequestProperty("Range", "bytes=" + start + "-");
                int code = connection.getResponseCode();
                long length = connection.getContentLengthLong();
                long total = size > 0 ? size : length;
                if (start > 0 && (code == 416 || code == 206)) {
                    String header = connection.getHeaderField("Content-Range");
                    Matcher range = RANGE.matcher(header == null ? "" : header);
                    if (code == 416 || !range.matches() || Long.parseLong(range.group(1)) != start
                            || Long.parseLong(range.group(2)) + 1 != Long.parseLong(range.group(3))) {
                        start = 0;
                        continue;
                    }
                    total = Long.parseLong(range.group(3));
                } else if (code == 200) {
                    start = 0; // The server ignored Range. Replace rather than append.
                } else {
                    throw new IOException("下载地址返回 HTTP " + code);
                }
                if ((size > 0 && total != size) || (length >= 0 && start + length != total)
                        || total > MAX_APK_SIZE || (total >= 0 && total <= start)) {
                    throw new IOException("文件大小与版本信息不符");
                }
                try (InputStream input = connection.getInputStream();
                     OutputStream output = new FileOutputStream(file, start > 0)) {
                    copy(input, output, start, total, MAX_APK_SIZE, phase, progress);
                }
            } finally {
                connection.disconnect();
            }
            if (hash.isEmpty() || matches(file, hash)) return;
            file.delete();
            if (start == 0) break;
            start = 0;
        }
        throw new IOException("文件校验失败，请重新下载");
    }

    private static void copy(InputStream input, OutputStream output, int start, long total, int limit,
                             String phase, Progress progress) throws IOException {
        if (total > limit) throw new IOException("文件过大");
        byte[] buffer = new byte[65536];
        int received = start;
        int lastBytes = start;
        long lastTime = System.nanoTime();
        double speed = 0;
        for (int n; (n = input.read(buffer)) != -1;) {
            checkCancelled();
            received += n;
            if (received > limit || (total >= 0 && received > total)) throw new IOException("文件过大");
            output.write(buffer, 0, n);
            long now = System.nanoTime();
            if (progress != null && (now - lastTime >= 400000000L || received == total)) {
                double rate = (received - lastBytes) * 1e9 / Math.max(1, now - lastTime);
                speed = speed == 0 ? rate : 0.65 * speed + 0.35 * rate;
                progress.report(phase, received, total, speed);
                lastBytes = received;
                lastTime = now;
            }
        }
        if (received == start || (total >= 0 && received != total)) throw new IOException("文件下载不完整");
    }

    static String describe(long bytes, long total, double speed) {
        String amount = amount(bytes) + (total > 0 ? " / " + amount(total) : "");
        if (speed <= 0) return amount + "\n正在连接…";
        long seconds = (long) Math.ceil((total - bytes) / speed);
        String eta = total <= 0 ? "剩余时间未知" : seconds >= 60
                ? "预计剩余 " + seconds / 60 + " 分 " + seconds % 60 + " 秒"
                : "预计剩余 " + seconds + " 秒";
        return amount + "\n" + amount((long) speed) + "/s · " + eta;
    }

    private static String amount(long bytes) {
        return bytes < 1048576 ? String.format(Locale.ROOT, "%.1f KB", bytes / 1024.0)
                : String.format(Locale.ROOT, "%.2f MB", bytes / 1048576.0);
    }
}

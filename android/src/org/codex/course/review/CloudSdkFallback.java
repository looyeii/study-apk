package org.codex.course.review;

import android.content.Context;
import android.net.Uri;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Multi-mirror + disk-cache + bundled fallback loader for the official WorkBuddy CDN scripts.
 * Only intercepts cdn.jsdelivr.net/npm/@tencent-ai/workbuddy-* requests inside the cloud WebViews.
 */
final class CloudSdkFallback {
    private static final Pattern SDK_PATH = Pattern.compile(
        "^/npm/(@tencent-ai/workbuddy-(?:cloud-sdk|analytics)@[a-zA-Z0-9._-]+/[a-zA-Z0-9._/-]+\\.js)$"
    );
    private static final String[] PRIMARY_MIRRORS = {
        "https://fastly.jsdelivr.net/npm/",
        "https://cdn.jsdelivr.net/npm/",
        "https://gcore.jsdelivr.net/npm/"
    };
    private static final String[] FALLBACK_MIRRORS = {
        "https://unpkg.com/"
    };
    private static final String BUNDLED_CLOUD_SDK_ASSET = "vendor/workbuddy-cloud-sdk.global.js";
    private static final long MEM_TTL_MS = 30L * 60L * 1000L;
    private static final int MAX_SCRIPT_BYTES = 2 * 1024 * 1024;
    private static final ConcurrentHashMap<String, CacheEntry> MEM_CACHE = new ConcurrentHashMap<>();
    private static final ExecutorService POOL = Executors.newCachedThreadPool(r -> {
        Thread t = new Thread(r, "cloud-sdk-mirror");
        t.setDaemon(true);
        return t;
    });

    private static final class CacheEntry {
        final byte[] bytes;
        final long at;
        CacheEntry(byte[] bytes, long at) {
            this.bytes = bytes;
            this.at = at;
        }
    }

    private CloudSdkFallback() {}

    static void clearMemoryCache() {
        MEM_CACHE.clear();
    }

    static WebResourceResponse intercept(Context context, WebResourceRequest request) {
        if (context == null || request == null) return null;
        String method = request.getMethod();
        if (method != null && !"GET".equalsIgnoreCase(method)) return null;
        Uri uri = request.getUrl();
        if (uri == null) return null;
        if (!"https".equalsIgnoreCase(uri.getScheme()) || !"cdn.jsdelivr.net".equalsIgnoreCase(uri.getHost())) {
            return null;
        }
        String path = uri.getPath();
        if (path == null || path.contains("..")) return null;
        Matcher m = SDK_PATH.matcher(path);
        if (!m.matches()) return null;

        String pkgPath = m.group(1);
        boolean isCloudSdk = pkgPath.startsWith("@tencent-ai/workbuddy-cloud-sdk@");
        byte[] payload = resolve(context.getApplicationContext(), pkgPath, isCloudSdk);
        if (payload == null) {
            if (!isCloudSdk) {
                return jsResponse("/* analytics unavailable */".getBytes(StandardCharsets.UTF_8), 200, "OK");
            }
            return jsResponse("/* official sdk unavailable */".getBytes(StandardCharsets.UTF_8), 502, "Bad Gateway");
        }
        return jsResponse(payload, 200, "OK");
    }

    private static WebResourceResponse jsResponse(byte[] bytes, int status, String reason) {
        Map<String, String> headers = new HashMap<>();
        headers.put("Access-Control-Allow-Origin", "*");
        headers.put("Cache-Control", "no-store");
        return new WebResourceResponse(
            "application/javascript",
            "UTF-8",
            status,
            reason,
            headers,
            new ByteArrayInputStream(bytes)
        );
    }

    private static byte[] resolve(Context app, String pkgPath, boolean isCloudSdk) {
        long now = System.currentTimeMillis();
        CacheEntry hit = MEM_CACHE.get(pkgPath);
        if (hit != null && now - hit.at < MEM_TTL_MS) return hit.bytes;

        byte[] live = fetchPrimaryMirrors(pkgPath, isCloudSdk);
        if (live == null && isCloudSdk) {
            for (String base : FALLBACK_MIRRORS) {
                live = fetchSingleMirror(base + pkgPath, true, 4000);
                if (live != null) break;
            }
        }
        if (live != null) {
            MEM_CACHE.put(pkgPath, new CacheEntry(live, System.currentTimeMillis()));
            writeDiskCache(app, pkgPath, live);
            return live;
        }

        byte[] cached = readDiskCache(app, pkgPath, isCloudSdk);
        if (cached != null) {
            MEM_CACHE.put(pkgPath, new CacheEntry(cached, System.currentTimeMillis()));
            return cached;
        }
        if (isCloudSdk) {
            byte[] bundled = readBundledCloudSdk(app);
            if (bundled != null) {
                MEM_CACHE.put(pkgPath, new CacheEntry(bundled, System.currentTimeMillis()));
                return bundled;
            }
        }
        return null;
    }

    private static byte[] fetchPrimaryMirrors(String pkgPath, boolean isCloudSdk) {
        final int timeoutMs = isCloudSdk ? 4500 : 3000;
        CompletionService<byte[]> ecs = new ExecutorCompletionService<>(POOL);
        List<Future<byte[]>> futures = new ArrayList<>(PRIMARY_MIRRORS.length);
        for (String base : PRIMARY_MIRRORS) {
            final String url = base + pkgPath;
            futures.add(ecs.submit(() -> fetchSingleMirror(url, isCloudSdk, timeoutMs)));
        }
        long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(timeoutMs);
        byte[] winner = null;
        try {
            for (int i = 0; i < futures.size(); i++) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) break;
                Future<byte[]> done = ecs.poll(remaining, TimeUnit.NANOSECONDS);
                if (done == null) break;
                try {
                    byte[] data = done.get();
                    if (data != null) {
                        winner = data;
                        break;
                    }
                } catch (Exception ignored) {}
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            for (Future<byte[]> f : futures) {
                if (!f.isDone()) f.cancel(true);
            }
        }
        return winner;
    }

    private static byte[] fetchSingleMirror(String rawUrl, boolean isCloudSdk, int timeoutMs) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(rawUrl);
            conn = (HttpURLConnection) url.openConnection();
            conn.setInstanceFollowRedirects(true);
            conn.setConnectTimeout(timeoutMs);
            conn.setReadTimeout(timeoutMs);
            conn.setUseCaches(false);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("Accept", "*/*");
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) return null;
            byte[] data = readAll(conn.getInputStream());
            return isValidJs(data, isCloudSdk) ? data : null;
        } catch (Exception ignored) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static boolean isValidJs(byte[] data, boolean isCloudSdk) {
        if (data == null || data.length <= 50 || data.length > MAX_SCRIPT_BYTES) return false;
        String text = new String(data, StandardCharsets.UTF_8);
        String trimmed = text.trim();
        if (trimmed.isEmpty() || trimmed.charAt(0) == '<') return false;
        if (isCloudSdk) {
            return text.contains("WorkBuddyCloud") && text.contains("createWorkBuddyCloud");
        }
        return true;
    }

    private static File cacheFile(Context app, String pkgPath) {
        String safe = pkgPath.replaceAll("[^a-zA-Z0-9._-]+", "_");
        return new File(new File(app.getFilesDir(), "cloud-sdk-cache"), safe);
    }

    private static byte[] readDiskCache(Context app, String pkgPath, boolean isCloudSdk) {
        File file = cacheFile(app, pkgPath);
        if (!file.isFile()) return null;
        try (InputStream in = new FileInputStream(file)) {
            byte[] data = readAll(in);
            return isValidJs(data, isCloudSdk) ? data : null;
        } catch (Exception ignored) {
            return null;
        }
    }

    private static void writeDiskCache(Context app, String pkgPath, byte[] data) {
        File file = cacheFile(app, pkgPath);
        File dir = file.getParentFile();
        if (dir != null && !dir.exists() && !dir.mkdirs()) return;
        File tmp = new File(dir, file.getName() + ".tmp");
        try (FileOutputStream out = new FileOutputStream(tmp)) {
            out.write(data);
            out.flush();
        } catch (Exception ignored) {
            tmp.delete();
            return;
        }
        if (!tmp.renameTo(file)) {
            file.delete();
            if (!tmp.renameTo(file)) tmp.delete();
        }
    }

    private static byte[] readBundledCloudSdk(Context app) {
        try (InputStream in = app.getAssets().open(BUNDLED_CLOUD_SDK_ASSET)) {
            byte[] data = readAll(in);
            return isValidJs(data, true) ? data : null;
        } catch (Exception ignored) {
            return null;
        }
    }

    private static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(8192);
        byte[] buf = new byte[8192];
        int total = 0;
        int n;
        while ((n = in.read(buf)) >= 0) {
            total += n;
            if (total > MAX_SCRIPT_BYTES) throw new IOException("SDK payload too large");
            out.write(buf, 0, n);
        }
        return out.toByteArray();
    }
}

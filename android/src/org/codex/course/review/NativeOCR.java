package org.codex.course.review;

import android.app.Activity;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.FileReader;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Android WebView bridge for multi-threaded native onnxruntime-android inference.
 * Exposes window.AndroidNativeOCR for session lifecycle and routes binary tensor
 * payloads over a per-process 127.0.0.1:<ephemeralPort> HTTP channel guarded by a
 * random 256-bit Bearer token and Origin check (zero Base64 overhead).
 */
final class NativeOCR {
    private static final Map<String, String> ASSET_MODELS;
    static {
        Map<String, String> m = new HashMap<>();
        m.put("det", "import/paddle/det.onnx");
        m.put("rec", "import/paddle/rec.onnx");
        m.put("layout", "import/paddle/exam_layout.onnx");
        m.put("struct", "import/paddle/exam_struct_int8.onnx");
        ASSET_MODELS = Collections.unmodifiableMap(m);
    }

    private final Activity host;
    private final File cacheDir;
    private final long appVersionCode;
    private final OrtBridgeEngine engine;
    private volatile String activeSessionId;
    private volatile boolean closed;

    NativeOCR(Activity activity, WebView webView) {
        this.host = activity;
        this.appVersionCode = resolveVersionCode(activity);
        this.cacheDir = new File(activity.getNoBackupFilesDir(), "ort-models-v" + appVersionCode);
        this.engine = new OrtBridgeEngine(this::extractModelAsset);
        webView.addJavascriptInterface(this, "AndroidNativeOCR");
    }

    private static long resolveVersionCode(Activity activity) {
        try {
            PackageInfo info = activity.getPackageManager().getPackageInfo(activity.getPackageName(), 0);
            return Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
        } catch (Throwable t) {
            return 1L;
        }
    }

    private static boolean isSupportedAbi() {
        if (!android.os.Process.is64Bit()) return false;
        String[] abis = Build.SUPPORTED_64_BIT_ABIS;
        if (abis == null || abis.length == 0) return false;
        for (String abi : abis) {
            if ("arm64-v8a".equals(abi) || "x86_64".equals(abi)) return true;
        }
        return false;
    }

    private static String primaryAbi() {
        String[] abis = Build.SUPPORTED_ABIS;
        return (abis != null && abis.length > 0) ? abis[0] : "unknown";
    }

    /**
     * Picks 2-4 threads based on big-core count (via cpufreq max frequencies) with safe fallback.
     */
    private static int recommendedThreads() {
        int cores = Math.max(1, Runtime.getRuntime().availableProcessors());
        if (cores <= 2) return cores;
        try {
            long[] freqs = new long[cores];
            long maxFreq = 0;
            int valid = 0;
            for (int i = 0; i < cores; i++) {
                File f = new File("/sys/devices/system/cpu/cpu" + i + "/cpufreq/cpuinfo_max_freq");
                if (!f.isFile()) continue;
                try (BufferedReader br = new BufferedReader(new FileReader(f))) {
                    String line = br.readLine();
                    if (line != null) {
                        long v = Long.parseLong(line.trim());
                        freqs[i] = v;
                        if (v > maxFreq) maxFreq = v;
                        valid++;
                    }
                } catch (Throwable ignored) {}
            }
            if (valid >= 4 && maxFreq > 0) {
                int bigCores = 0;
                long threshold = (long) (maxFreq * 0.72);
                for (long v : freqs) {
                    if (v >= threshold) bigCores++;
                }
                if (bigCores >= 2) {
                    return Math.max(2, Math.min(4, bigCores));
                }
            }
        } catch (Throwable ignored) {}
        return Math.max(2, Math.min(4, cores / 2));
    }

    private File extractModelAsset(String modelName) throws IOException {
        String assetPath = ASSET_MODELS.get(modelName);
        if (assetPath == null) throw new IOException("Unregistered model: " + modelName);
        if (!cacheDir.isDirectory() && !cacheDir.mkdirs() && !cacheDir.isDirectory()) {
            throw new IOException("Cannot create model cache dir");
        }
        File target = new File(cacheDir, modelName + ".onnx");
        if (target.isFile() && target.length() > 1024) {
            return target;
        }
        File tmp = new File(cacheDir, modelName + ".onnx.tmp");
        try (InputStream in = host.getAssets().open(assetPath);
             FileOutputStream out = new FileOutputStream(tmp)) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
            out.getFD().sync();
        } catch (IOException e) {
            tmp.delete();
            throw e;
        }
        if (target.exists()) target.delete();
        if (!tmp.renameTo(target)) {
            tmp.delete();
            throw new IOException("Failed to commit cached model: " + modelName);
        }
        return target;
    }

    boolean isLoopbackRequest(Uri url) {
        int activePort = engine.getPort();
        return activePort > 0
            && url != null
            && "http".equals(url.getScheme())
            && "127.0.0.1".equals(url.getHost())
            && url.getPort() == activePort;
    }

    @JavascriptInterface
    public String info() {
        try {
            JSONObject obj = new JSONObject();
            obj.put("supported", isSupportedAbi());
            obj.put("abi", primaryAbi());
            obj.put("cores", Runtime.getRuntime().availableProcessors());
            obj.put("defaultThreads", recommendedThreads());
            obj.put("protocol", 2);
            JSONArray provs = new JSONArray();
            if (isSupportedAbi()) {
                for (String p : OrtBridgeEngine.availableProviderNames()) provs.put(p);
            }
            obj.put("providers", provs);
            return obj.toString();
        } catch (Throwable t) {
            return "{\"supported\":false}";
        }
    }

    @JavascriptInterface
    public synchronized String open(String optionsJson) {
        JSONObject out = new JSONObject();
        try {
            if (closed) throw new IllegalStateException("NativeOCR closed");
            if (!isSupportedAbi()) {
                return out.put("ok", false)
                    .put("error", "当前设备为 32 位架构（" + primaryAbi() + "），原生离线引擎需要 64 位设备（arm64-v8a / x86_64）。")
                    .toString();
            }
            int reqThreads = recommendedThreads();
            boolean enableNnapi = false;
            List<String> preload = Arrays.asList("det", "rec");
            if (optionsJson != null && !optionsJson.trim().isEmpty()) {
                JSONObject opts = new JSONObject(optionsJson);
                if (opts.has("threads")) {
                    int t = opts.optInt("threads", reqThreads);
                    if (t >= 1 && t <= 4) reqThreads = t;
                }
                enableNnapi = opts.optBoolean("nnapi", false)
                    || "nnapi".equalsIgnoreCase(opts.optString("backend", ""));
                JSONArray modelsArr = opts.optJSONArray("models");
                if (modelsArr != null) {
                    preload = new ArrayList<>();
                    for (int i = 0; i < modelsArr.length(); i++) {
                        String m = modelsArr.optString(i, "");
                        if (ASSET_MODELS.containsKey(m)) preload.add(m);
                    }
                }
            }
            engine.start(reqThreads, enableNnapi, preload);
            String sid = UUID.randomUUID().toString();
            activeSessionId = sid;
            return out.put("ok", true)
                .put("id", sid)
                .put("url", "http://127.0.0.1:" + engine.getPort())
                .put("token", engine.getToken())
                .put("backend", engine.getBackend())
                .put("threads", engine.getThreads())
                .put("abi", primaryAbi())
                .put("protocol", 2)
                .toString();
        } catch (Throwable t) {
            String msg = t.getMessage() != null ? t.getMessage() : t.getClass().getSimpleName();
            try { return new JSONObject().put("ok", false).put("error", msg).toString(); }
            catch (Throwable ignored) { return "{\"ok\":false,\"error\":\"NativeOCR init failed\"}"; }
        }
    }

    @JavascriptInterface
    public synchronized void close(String sessionId) {
        if (sessionId == null || sessionId.equals(activeSessionId)) {
            activeSessionId = null;
            engine.resetSessions();
        }
    }

    synchronized void close() {
        closed = true;
        activeSessionId = null;
        engine.close();
    }
}

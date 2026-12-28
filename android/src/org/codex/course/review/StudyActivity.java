package org.codex.course.review;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Locale;

public final class StudyActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String BASE = "https://" + HOST + "/";
    private static final int EXPORT_SOURCE = 1;
    private static final int CHOOSE_FONT = 2;
    private ValueCallback<Uri[]> fontPicker;
    private WebView web;
    private AppUpdates updates;
    private BankTransfer banks;
    private BankTransfer importBanks;
    private PocketWindow pocket;
    private PocketSync bankSync;
    private OfflineAI offline;
    private NativeOCR nativeOcr;
    private CloudImport cloud;
    private WebView importer;
    private ImportRuntime importRuntime;

    private void showImport() {
        if(importer==null){
            importer=createStudyWeb();
            importBanks=new BankTransfer(this,importer);
            bankSync.attach(importer);
            offline=new OfflineAI(this,importer);
            nativeOcr=new NativeOCR(this,importer);
            cloud=new CloudImport(this,importer);
            importRuntime=new ImportRuntime(this,importer);
            importer.loadUrl(BASE+"local.html");
        }
        web.setVisibility(View.GONE);
        importer.setVisibility(View.VISIBLE);
        importRuntime.visible(true);
        importer.requestFocus();
        importer.evaluateJavascript("window.resumeImport && window.resumeImport()",null);
    }

    private void leaveImport(Uri target) {
        if(importRuntime!=null)importRuntime.visible(false);
        importer.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.requestFocus();
        if(target!=null&&!target.toString().equals(web.getUrl()))web.loadUrl(target.toString());
    }

    @Override protected void onStart() {
        super.onStart();
        if(importRuntime!=null)importRuntime.visible(importer.getVisibility()==View.VISIBLE);
    }

    @Override protected void onStop() {
        if(importRuntime!=null)importRuntime.visible(false);
        super.onStop();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);setIntent(intent);
        if(intent.getBooleanExtra("openImport",false))showImport();
    }

    @Override protected void onDestroy() {
        if(bankSync!=null)bankSync.close();
        if(pocket!=null)pocket.close();
        if(importRuntime!=null)importRuntime.close();
        if (cloud != null) cloud.close();
        if (importer != null) {layout.removeView(importer);importer.destroy();}
        if (nativeOcr != null) nativeOcr.close();
        if (offline != null) offline.close();
        if (updates != null) updates.close();
        super.onDestroy();
    }

    private LinearLayout layout;
    private String pendingSource;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        CoursePacks.init(getFilesDir(), path -> getAssets().open("pack-overrides/" + path)); LegacyImport.checkCache(this);
        layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(initialThemeBg());
        layout.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            }
            return insets;
        });
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Build.VERSION.SDK_INT >= 26 ? Color.TRANSPARENT : Color.rgb(23, 76, 66));
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR |
            (Build.VERSION.SDK_INT >= 26 ? View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR : 0));

        web = createStudyWeb();
        setContentView(layout);
        banks = new BankTransfer(this, web);
        pocket = new PocketWindow(this,web);
        bankSync = new PocketSync(this,pocket);
        bankSync.attach(web);

        updates = new AppUpdates(this, web);
        if (state == null) updates.checkOnLaunch();

        if (state != null) pendingSource = state.getString("pendingSource");
        if (state == null || web.restoreState(state) == null) web.loadUrl(BASE + "index.html");
        if(getIntent().getBooleanExtra("openImport",false))showImport();
    }

    private WebView createStudyWeb() {
        WebView web = new WebView(this);
        web.setBackgroundColor(initialThemeBg());
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        web.addJavascriptInterface(new Appearance(), "StudyAppearance");
        web.addJavascriptInterface(new CoursePacks(), "CoursePacks");
        web.setWebViewClient(new StudyClient());
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams request) {
                if (fontPicker != null) fontPicker.onReceiveValue(null);
                fontPicker = callback;
                Intent chooseFont = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                try { startActivityForResult(chooseFont, CHOOSE_FONT); }
                catch (ActivityNotFoundException missing) {
                    fontPicker = null;
                    callback.onReceiveValue(null);
                    Toast.makeText(StudyActivity.this, "找不到可用的文件管理器", Toast.LENGTH_SHORT).show();
                }
                return true;
            }
        });
        layout.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));

        return web;
    }
    private int themeBgColor(String theme) {
        if (theme == null) return 0xfff1f1ee;
        switch (theme) {
            case "warm": return 0xfffbefce;
            case "light": return 0xfff1f1ee;
            case "green": return 0xffe6ede4;
            case "blue": return 0xffe5edf4;
            case "dark": return 0xff0e0f10;
            default: return 0xfff1f1ee;
        }
    }

    private int initialThemeBg() {
        String saved = getSharedPreferences("appearance", MODE_PRIVATE).getString("theme", null);
        if (saved == null) {
            boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
            saved = dark ? "dark" : "light";
        }
        return themeBgColor(saved);
    }

    private final class Appearance {
        private String appliedTheme;
        @JavascriptInterface public boolean isSystemDark() {
            return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        }

        @JavascriptInterface public void setTheme(String theme) {
            if (theme == null || theme.equals(appliedTheme)) return;
            appliedTheme = theme;
            getSharedPreferences("appearance", MODE_PRIVATE).edit().putString("theme", theme).apply();
            final int bg = themeBgColor(theme);
            runOnUiThread(() -> {
                layout.setBackgroundColor(bg);
                web.setBackgroundColor(bg);
                if (importer != null) importer.setBackgroundColor(bg);
                int darkIcons = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR |
                    (Build.VERSION.SDK_INT >= 26 ? View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR : 0);
                getWindow().getDecorView().setSystemUiVisibility(theme.equals("dark") ? 0 : darkIcons);
            });
        }
    }

    private boolean isLocal(Uri address) {
        return "https".equals(address.getScheme()) && HOST.equals(address.getHost()) && address.getPort() == -1;
    }

    private String assetPath(Uri address) {
        String path = address.getPath();
        if (!isLocal(address) || path == null || !path.startsWith("/") || path.indexOf('\\') >= 0) return null;
        String asset = path.substring(1);
        for (String part : asset.split("/", -1)) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")) return null;
        }
        return asset;
    }

    private static final java.util.Map<String, String> IMMUTABLE_HEADERS = java.util.Collections.singletonMap("Cache-Control", "public, max-age=31536000, immutable");

    private WebResourceResponse cachedResponse(String type, InputStream stream) {
        String charset = type.startsWith("text/") || type.equals("application/javascript") || type.equals("application/json") ? "UTF-8" : null;
        if (type.startsWith("font/") || type.startsWith("image/")) {
            return new WebResourceResponse(type, charset, 200, "OK", IMMUTABLE_HEADERS, stream);
        }
        return new WebResourceResponse(type, charset, stream);
    }

    private InputStream openStudyFile(String file) throws IOException {
        try { return CoursePacks.open(file); }
        catch (java.io.FileNotFoundException missing) { return getAssets().open(file); }
    }

    private String mime(String path) {
        String suffix = path.substring(path.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
        switch (suffix) {
            case "html": return "text/html";
            case "css": return "text/css";
            case "js": return "application/javascript";
            case "json": return "application/json";
            case "otf": return "font/otf";
            case "woff": return "font/woff";
            case "svg": return "image/svg+xml";
            case "jpg": case "jpeg": return "image/jpeg";
            case "png": return "image/png";
            case "woff2": return "font/woff2";
            case "ttf": return "font/ttf";
            case "webp": return "image/webp";
            case "doc": return "application/msword";
            case "docx": return "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
            default: return "application/octet-stream";
        }
    }

    private final class StudyClient extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            if (nativeOcr != null && nativeOcr.isLoopbackRequest(request.getUrl())) return null;
            String file = assetPath(request.getUrl());
            if (file != null) {
                try {
                    String type = mime(file);
                    return cachedResponse(type, openStudyFile(file));
                } catch (IOException missing) {
                    return emptyResponse(404, "Not found");
                }
            }
            return emptyResponse(403, "Blocked");
        }

        @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri target = request.getUrl();
            String file = assetPath(target);
            if ("restore-courses".equals(file) && request.isForMainFrame() && request.hasGesture()) {
                LegacyImport.pick(StudyActivity.this);
                return true;
            }
            if (file != null && request.isForMainFrame() && file.endsWith(".html")) {
                if ("local.html".equals(file) && target.getQueryParameter("id")==null) {
                    showImport();
                    return true;
                }
                if (view==importer) {
                    leaveImport(target);
                    if ("local.html".equals(file)) importer.loadUrl(BASE+"local.html");
                    return true;
                }
            }
            if (file != null) {
                if (file.endsWith(".doc") || file.endsWith(".docx")) {
                    exportSource(file);
                    return true;
                }
                return false;
            }
            if (request.isForMainFrame() && "mailto".equals(target.getScheme())) {
                try { startActivity(new Intent(Intent.ACTION_SENDTO, target)); }
                catch (ActivityNotFoundException e) { Toast.makeText(StudyActivity.this, "找不到可用的邮件应用", Toast.LENGTH_SHORT).show(); }
            } else if (request.isForMainFrame() && ("http".equals(target.getScheme()) || "https".equals(target.getScheme()))) {
                try { startActivity(new Intent(Intent.ACTION_VIEW, target)); }
                catch (ActivityNotFoundException e) { Toast.makeText(StudyActivity.this, "找不到可用的浏览器", Toast.LENGTH_SHORT).show(); }
            }
            return true;
        }

    }

    private WebResourceResponse emptyResponse(int code, String reason) {
        return new WebResourceResponse("text/plain", "UTF-8", code, reason, java.util.Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
    }

    private void exportSource(String path) {
        pendingSource = path;
        Intent save = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(mime(path));
        save.putExtra(Intent.EXTRA_TITLE, path.substring(path.lastIndexOf('/') + 1));
        try { startActivityForResult(save, EXPORT_SOURCE); }
        catch (ActivityNotFoundException e) { pendingSource = null; Toast.makeText(this, "找不到可用的文件管理器", Toast.LENGTH_SHORT).show(); }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (LegacyImport.result(this, request, result, data)) return;
        if (banks.result(request, result, data) || (importBanks != null && importBanks.result(request, result, data))) return;
        if (request == AppUpdates.ALLOW_INSTALL) {
            updates.onPermissionResult();
            return;
        }
        if (request == CHOOSE_FONT) {
            ValueCallback<Uri[]> callback = fontPicker;
            fontPicker = null;
            if (callback != null) callback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
            return;
        }
        if (request != EXPORT_SOURCE) return;
        String file = pendingSource;
        pendingSource = null;
        if (result != RESULT_OK || file == null || data == null || data.getData() == null) return;
        try (InputStream in = openStudyFile(file); OutputStream out = getContentResolver().openOutputStream(data.getData())) {
            if (out == null) throw new IOException("export stream unavailable");
            byte[] buffer = new byte[8192];
            for (int size; (size = in.read(buffer)) != -1;) out.write(buffer, 0, size);
            Toast.makeText(this, "原资料已保存", Toast.LENGTH_SHORT).show();
        } catch (IOException | SecurityException failure) {
            Toast.makeText(this, "保存原资料失败", Toast.LENGTH_SHORT).show();
        }
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("pendingSource", pendingSource);
        web.saveState(state);
    }

    @Override public void onBackPressed() {
        if (importer!=null && importer.getVisibility()==View.VISIBLE) {
            leaveImport(null);
            return;
        }
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}

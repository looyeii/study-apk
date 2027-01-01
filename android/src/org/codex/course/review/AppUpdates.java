package org.codex.course.review;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.ProgressDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.Toast;
import java.io.File;
import java.io.IOException;
import java.net.URL;
import java.util.Arrays;
import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.json.JSONException;
import org.json.JSONArray;
import org.json.JSONObject;

final class AppUpdates {
    private static final String DEFAULT_ADDRESS = "https://looyeii.github.io/study/latest.json";
    static final int ALLOW_INSTALL = 41;
    private final Activity activity;
    private final SharedPreferences preferences;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final PackageInfo installed;
    private Future<?> task;
    private int generation;
    private AlertDialog dialog;
    private boolean awaitingPermission;

    AppUpdates(Activity activity, WebView web) {
        this.activity = activity;
        preferences = activity.getSharedPreferences("updates", Activity.MODE_PRIVATE);
        try {
            installed = activity.getPackageManager().getPackageInfo(
                    activity.getPackageName(), PackageManager.GET_SIGNATURES);
        } catch (PackageManager.NameNotFoundException impossible) {
            throw new IllegalStateException(impossible);
        }
        web.addJavascriptInterface(new Controls(), "CourseUpdates");
    }

    private String activeAddress() {
        String saved = preferences.getString("address", "");
        return saved.isEmpty() ? DEFAULT_ADDRESS : saved;
    }

    public final class Controls {
        @JavascriptInterface public String defaultAddress() {
            return DEFAULT_ADDRESS;
        }

        @JavascriptInterface public String address() {
            return activeAddress();
        }

        @JavascriptInterface public String addresses() {
            return new JSONArray(savedAddresses()).toString();
        }

        private Set<String> savedAddresses() {
            Set<String> list = new TreeSet<>(preferences.getStringSet("addresses", Collections.emptySet()));
            // Include custom addresses saved with 1.1.0.
            if (!DEFAULT_ADDRESS.equals(activeAddress())) list.add(activeAddress());
            return list;
        }

        @JavascriptInterface public boolean save(String address) {
            if (address == null || address.isEmpty()) return false;
            try {
                UpdateTransfer.https(address);
            } catch (IOException invalid) {
                return false;
            }
            Set<String> list = savedAddresses();
            if (!DEFAULT_ADDRESS.equals(address)) list.add(address);
            preferences.edit().putStringSet("addresses", list).putString("address", address).apply();
            activity.runOnUiThread(AppUpdates.this::cancel);
            return true;
        }

        @JavascriptInterface public void removeCurrent() {
            String current = activeAddress();
            if (DEFAULT_ADDRESS.equals(current)) return;
            Set<String> list = savedAddresses();
            list.remove(current);
            preferences.edit().putStringSet("addresses", list).remove("address").apply();
            activity.runOnUiThread(AppUpdates.this::cancel);
        }

        @JavascriptInterface public void check() {
            activity.runOnUiThread(() -> checkVersion(true));
        }
    }

    void checkOnLaunch() {
        checkVersion(false);
    }

    private void cancel() {
        generation++;
        if (task != null) task.cancel(true);
        if (dialog != null) dialog.dismiss();
        dialog = null;
        awaitingPermission = false;
    }

    void close() {
        cancel();
        worker.shutdownNow();
    }

    private void post(int id, Runnable action) {
        activity.runOnUiThread(() -> {
            if (id == generation && !activity.isFinishing() && !activity.isDestroyed()) action.run();
        });
    }

    private void message(String text) {
        Toast.makeText(activity, text, Toast.LENGTH_LONG).show();
    }

    private void checkVersion(boolean manual) {
        String endpoint = activeAddress();
        if (worker.isShutdown()) return;
        cancel();
        int id = generation;
        if (manual) message("正在检查更新…");
        task = worker.submit(() -> {
            try {
                JSONObject info = new JSONObject(UpdateTransfer.manifest(endpoint));
                int version = Integer.parseInt(info.getString("versionCode"));
                if (version < 1) throw new JSONException("versionCode");
                if (version <= installed.versionCode) {
                    if (manual) post(id, () -> message("已是最新版本"));
                    return;
                }
                String name = info.getString("versionName").trim();
                String notes = info.optString("description", "").trim();
                String hash = info.optString("sha256", "").trim();
                if (name.isEmpty() || name.length() > 64 || notes.length() > 4096
                        || (!hash.isEmpty() && !hash.matches("[0-9a-fA-F]{64}"))) {
                    throw new JSONException("metadata");
                }
                URL apk = UpdateTransfer.https(info.getString("url"));
                int size = info.optInt("size", -1);
                if (size > UpdateTransfer.MAX_APK_SIZE) throw new JSONException("size");
                ApkDelta delta = selectDelta(info, installed.versionCode, hash, size);
                post(id, () -> offer(version, name, notes, apk, hash, size, delta));
            } catch (JSONException | IllegalArgumentException invalid) {
                if (manual) post(id, () -> message("版本信息格式有误，请确认地址指向 latest.json"));
            } catch (IOException | SecurityException error) {
                if (manual) post(id, () -> message("检查失败，请检查网络和更新地址"));
            }
        });
    }

    static ApkDelta selectDelta(JSONObject info, int installedCode, String hash, int size) {
        if (hash.isEmpty()) return null;
        JSONArray deltas = info.optJSONArray("deltas");
        if (deltas != null) {
            for (int i = 0; i < deltas.length(); i++) {
                ApkDelta delta = readDelta(deltas.optJSONObject(i), installedCode, size);
                if (delta != null) return delta;
            }
        }
        // Older update sources advertise just one patch.
        return readDelta(info.optJSONObject("delta"), installedCode, size);
    }

    private static ApkDelta readDelta(JSONObject data, int installedCode, int size) {
        if (data == null || data.optInt("fromCode") != installedCode) return null;
        String base = data.optString("fromSha256");
        String patch = data.optString("sha256");
        int bytes = data.optInt("size");
        if (bytes <= 0 || bytes >= size || !base.matches("[0-9a-fA-F]{64}")
                || !patch.matches("[0-9a-fA-F]{64}")) return null;
        try {
            return new ApkDelta(UpdateTransfer.https(data.optString("url")), patch, base, bytes);
        } catch (IOException invalid) {
            return null;
        }
    }

    private void offer(int version, String name, String notes, URL url, String hash, int size, ApkDelta delta) {
        String detail = "当前版本 " + installed.versionName + "\n下载来源 " + url.getHost();
        if (!notes.isEmpty()) detail += "\n\n" + notes;
        dialog = new AlertDialog.Builder(activity)
                .setTitle("发现新版本 " + name)
                .setMessage(detail)
                .setNegativeButton("稍后再说", null)
                .setPositiveButton("立即更新", (prompt, button) -> download(version, name, url, hash, size, delta))
                .show();
    }

    private void download(int version, String name, URL url, String hash, int size, ApkDelta delta) {
        int id = generation;
        ProgressDialog progress = new ProgressDialog(activity);
        dialog = progress;
        progress.setTitle("正在下载 " + name);
        progress.setMessage("正在连接…");
        progress.setProgressStyle(ProgressDialog.STYLE_HORIZONTAL);
        progress.setIndeterminate(true);
        progress.setMax(100);
        progress.setProgressNumberFormat(null);
        progress.setCanceledOnTouchOutside(false);
        progress.setOnCancelListener(prompt -> cancel());
        progress.setButton(AlertDialog.BUTTON_NEGATIVE, "暂停", (prompt, button) -> {
            cancel();
            message("已暂停，再次检查更新可继续下载");
        });
        progress.show();
        task = worker.submit(() -> {
            File temporary = null;
            try {
                File base = new File(activity.getApplicationInfo().sourceDir);
                temporary = UpdateTransfer.obtain(activity.getCacheDir(), base, url, hash, size, delta,
                        (phase, bytes, total, speed) -> post(id, () -> {
                            progress.setTitle(phase + " · " + name);
                            progress.setMessage(total == -1 && speed == 0 && bytes == 0
                                    ? "请稍候…" : UpdateTransfer.describe(bytes, total, speed));
                            progress.setIndeterminate(total <= 0);
                            if (total > 0) progress.setProgress((int) (bytes * 100L / total));
                        }));
                post(id, () -> {
                    progress.setTitle("正在验证安装包…");
                    progress.setMessage("正在核对版本和签名");
                });
                if (!validPackage(temporary, version, name)) {
                    throw new IOException("安装包的应用、签名或版本不匹配");
                }
                if (Thread.currentThread().isInterrupted()) return;
                if (!temporary.renameTo(UpdateProvider.apk(activity))) throw new IOException("无法保存安装包");
                post(id, () -> {
                    progress.dismiss();
                    install();
                });
            } catch (IOException | RuntimeException error) {
                post(id, () -> {
                    progress.dismiss();
                    String reason = error.getClass() == IOException.class ? error.getMessage() : "请检查网络、地址和存储空间";
                    message("更新失败，" + reason);
                });
            } finally {
                if (temporary != null) temporary.delete();
            }
        });
    }

    private boolean validPackage(File file, int version, String name) {
        PackageInfo candidate = activity.getPackageManager().getPackageArchiveInfo(
                file.getAbsolutePath(), PackageManager.GET_SIGNATURES);
        return candidate != null && installed.packageName.equals(candidate.packageName)
                && candidate.versionCode == version && version > installed.versionCode
                && name.equals(candidate.versionName)
                && installed.signatures != null && installed.signatures.length > 0
                && Arrays.equals(installed.signatures, candidate.signatures);
    }

    private void install() {
        try {
            if (Build.VERSION.SDK_INT >= 26 && !activity.getPackageManager().canRequestPackageInstalls()) {
                awaitingPermission = true;
                Intent permission = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + installed.packageName));
                message("请允许课程随身练安装应用，然后返回继续更新");
                activity.startActivityForResult(permission, ALLOW_INSTALL);
                return;
            }
            Intent open = new Intent(Intent.ACTION_VIEW)
                    .setDataAndType(UpdateProvider.URI, UpdateProvider.MIME)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            activity.startActivity(open);
        } catch (android.content.ActivityNotFoundException | SecurityException failure) {
            message("无法打开系统安装界面，请检查安装权限");
        }
    }

    void onPermissionResult() {
        if (!awaitingPermission) return;
        awaitingPermission = false;
        if (Build.VERSION.SDK_INT >= 26 && activity.getPackageManager().canRequestPackageInstalls()) {
            install();
        } else {
            message("未获得安装权限，可稍后重新检查更新");
        }
    }
}

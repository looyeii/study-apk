package org.codex.course.review;

import android.app.Activity;
import android.content.Intent;
import android.widget.Toast;
import java.io.*;
import java.util.concurrent.atomic.AtomicBoolean;

final class LegacyImport {
    private static final int REQUEST = 4712;
    private static final AtomicBoolean checked = new AtomicBoolean();

    static void checkCache(Activity activity) {
        File cached = UpdateProvider.apk(activity);
        if (checked.compareAndSet(false, true)) {
            new Thread(() -> {
                CoursePacks.recoverExisting();
                if (cached.isFile()) try { CoursePacks.recover(cached); } catch (Exception ignored) {}
            }, "cached-courses").start();
        }
    }

    static void pick(Activity activity) {
        try {
            activity.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), REQUEST);
        } catch (android.content.ActivityNotFoundException e) {
            Toast.makeText(activity, "请先安装文件管理器", Toast.LENGTH_SHORT).show();
        }
    }

    static boolean result(Activity activity, int request, int result, Intent data) {
        if (request != REQUEST) return false;
        if (result != Activity.RESULT_OK || data == null || data.getData() == null) return true;
        Toast.makeText(activity, "正在检查旧安装包…", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            File copy = null;
            String message;
            try {
                copy = File.createTempFile("legacy-", ".apk", activity.getCacheDir());
                try (InputStream in = activity.getContentResolver().openInputStream(data.getData());
                     OutputStream out = new FileOutputStream(copy)) {
                    byte[] buf = new byte[65536];
                    long total = 0;
                    for (int n; (n = in.read(buf)) != -1;) {
                        if ((total += n) > 256L * 1024 * 1024) throw new IOException();
                        out.write(buf, 0, n);
                    }
                }
                int count = CoursePacks.recover(copy);
                message = count > 0 ? "已恢复 " + count + " 个学科，未恢复的学科可单独下载" : "未找到可恢复的学科，请选择含课程的旧版 APK";
            } catch (Exception e) {
                message = "无法读取旧安装包，请检查文件和可用空间";
            } finally {
                if (copy != null) copy.delete();
            }
            final String notice = message;
            activity.runOnUiThread(() -> Toast.makeText(activity, notice, Toast.LENGTH_LONG).show());
        }, "restore-courses").start();
        return true;
    }
}

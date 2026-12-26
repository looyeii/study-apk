package org.codex.course.review;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.net.URL;
import java.util.zip.GZIPInputStream;

final class ApkDelta {
    final URL url;
    final String hash;
    final String baseHash;
    final int size;

    ApkDelta(URL url, String hash, String baseHash, int size) {
        this.url = url;
        this.hash = hash;
        this.baseHash = baseHash;
        this.size = size;
    }

    // Matches prepare_release.py. Never unpack or re-encode signed ZIP members.
    static void apply(File base, File patch, File target, int expectedSize) throws IOException {
        try (RandomAccessFile old = new RandomAccessFile(base, "r");
             FileInputStream raw = new FileInputStream(patch);
             DataInputStream stream = new DataInputStream(new BufferedInputStream(new GZIPInputStream(raw)));
             BufferedOutputStream out = new BufferedOutputStream(new FileOutputStream(target))) {
            if (stream.readInt() != 0x43524431 || stream.readInt() != expectedSize
                    || expectedSize <= 0 || expectedSize > UpdateTransfer.MAX_APK_SIZE) {
                throw new IOException("补丁格式或目标大小错误");
            }
            int remaining = expectedSize;
            byte[] buffer = new byte[65536];
            int records = 0;
            while (remaining > 0) {
                int offset = stream.readInt();
                int length = stream.readInt();
                if (++records > 150000 || length <= 0 || length > remaining || offset < -1
                        || (offset >= 0 && offset + (long) length > old.length())) {
                    throw new IOException("补丁内容无效");
                }
                if (offset >= 0) old.seek(offset);
                remaining -= length;
                while (length > 0) {
                    UpdateTransfer.checkCancelled();
                    int count = Math.min(length, buffer.length);
                    if (offset < 0) stream.readFully(buffer, 0, count);
                    else old.readFully(buffer, 0, count);
                    out.write(buffer, 0, count);
                    length -= count;
                }
            }
            if (stream.read() != -1) throw new IOException("补丁包含多余数据");
        }
    }
}

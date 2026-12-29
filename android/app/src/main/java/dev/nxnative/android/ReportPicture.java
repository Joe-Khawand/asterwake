package dev.nxnative.android;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.net.Uri;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;

/** Only a picture chosen in the system picker. Re-encode the pixels, discarding the original metadata. */
final class ReportPicture {
    private ReportPicture() {}

    static byte[] read(Context c, Uri uri) throws IOException {
        if (uri == null || !"content".equals(uri.getScheme())) throw new IOException();
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (InputStream in = c.getContentResolver().openInputStream(uri)) {
            if (in == null) throw new IOException();
            byte[] buf = new byte[16384];
            for (int n; (n = in.read(buf)) > 0; ) {
                if (bytes.size() + n > 12 * 1024 * 1024) throw new IOException();
                bytes.write(buf, 0, n);
            }
        }
        ImageDecoder.Source source = ImageDecoder.createSource(ByteBuffer.wrap(bytes.toByteArray()));
        Bitmap bitmap = ImageDecoder.decodeBitmap(source, (decoder, info, src) -> {
            int w = info.getSize().getWidth(), h = info.getSize().getHeight();
            if (w < 1 || h < 1 || (long) w * h > 48000000 || info.isAnimated()) throw new IllegalArgumentException();
            double scale = Math.min(1, 1280.0 / Math.max(w, h));
            decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            decoder.setTargetSize(Math.max(1, (int) (w * scale)), Math.max(1, (int) (h * scale)));
        });
        try {
            for (int quality : new int[]{86, 72, 58, 42, 28}) {
                bytes.reset();
                if (!bitmap.compress(Bitmap.CompressFormat.JPEG, quality, bytes)) throw new IOException();
                if (bytes.size() <= ReportData.MAX_PICTURE) return bytes.toByteArray();
            }
            throw new IOException();
        } finally { bitmap.recycle(); }
    }
}

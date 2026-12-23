package io.github.stalbin.fehmarnshopping;

import android.content.Context;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * The price file {"t": {"date", ...}, "d": [...]}. The nightly GitHub job commits a new one to the repo;
 * the app downloads it when its own copy is more than a few hours old and keeps it in its files folder.
 * Until a download has worked, the copy packed in the app (assets/prices.json) is used.
 */
class Prices {
    static final String URL_ = "https://raw.githubusercontent.com/stalbin/fehmarnshopping/main/data/prices-v2.json";   // with ALDI; prices.json (without) is for app versions before ALDI
    private static final long MAX_AGE_MS = 6 * 3600_000L;   // the nightly job runs once a day
    private static final long WAIT_MS = 6000;                // how long the first screen waits for a download

    private final Context ctx;
    private final File file;
    private final CountDownLatch done = new CountDownLatch(1);

    Prices(Context ctx) {
        this.ctx = ctx.getApplicationContext();
        this.file = new File(this.ctx.getFilesDir(), "prices-v2.json");
    }

    /** Download a new file if ours is old. Does nothing (and waits for nothing) when it is fresh. */
    void refreshInBackground() {
        if (file.exists() && System.currentTimeMillis() - file.lastModified() < MAX_AGE_MS) {
            done.countDown();
            return;
        }
        new Thread(() -> {
            try {
                download();
            } catch (Exception ignored) {
                // offline or GitHub unreachable: keep what we have
            } finally {
                done.countDown();
            }
        }, "prices").start();
    }

    /** The newest prices we have, as JSON text. May wait a few seconds for a download in progress. */
    String current() throws Exception {
        done.await(WAIT_MS, TimeUnit.MILLISECONDS);
        String packed = read(ctx.getAssets().open("prices.json"));
        if (file.exists()) {
            // FileInputStream, not java.nio.file.Files: that class only exists from Android 8 (the app supports 7)
            String saved = read(new FileInputStream(file));
            // a newer app version may pack newer prices than an old download
            if (date(saved).compareTo(date(packed)) >= 0) return saved;
        }
        return packed;
    }

    private void download() throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(URL_).openConnection();
        c.setConnectTimeout(8000);
        c.setReadTimeout(20000);
        c.setRequestProperty("Accept", "application/json");
        try {
            if (c.getResponseCode() != 200) return;
            String text = read(c.getInputStream());
            JSONObject o = new JSONObject(text);            // never save a broken or cut-off file
            if (o.getJSONArray("d").length() < 100 || o.getJSONObject("t").getString("date").isEmpty()) return;
            File tmp = new File(file.getPath() + ".tmp");
            try (FileOutputStream out = new FileOutputStream(tmp)) {
                out.write(text.getBytes(StandardCharsets.UTF_8));
            }
            if (!tmp.renameTo(file)) tmp.delete();
        } finally {
            c.disconnect();
        }
    }

    /** "2026-12-06" from the start of the file ({"t":{"date":"2026-12-06",...). */
    private static String date(String json) {
        int i = json.indexOf("\"date\":\"");
        return i < 0 || i > 200 ? "" : json.substring(i + 8, Math.min(json.length(), i + 18));
    }

    private static String read(InputStream in) throws Exception {
        try (InputStream s = in) {
            ByteArrayOutputStream b = new ByteArrayOutputStream(1 << 20);
            byte[] buf = new byte[64 * 1024];
            for (int n; (n = s.read(buf)) > 0; ) b.write(buf, 0, n);
            return b.toString("UTF-8");
        }
    }
}

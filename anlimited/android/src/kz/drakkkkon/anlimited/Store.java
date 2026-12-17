package kz.drakkkkon.anlimited;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import org.json.JSONArray;
import org.json.JSONObject;

/** Каталог программ и игр: встроенный, затем свежая копия с GitHub. */
final class Store {
    static final String CATALOG_URL = "https://raw.githubusercontent.com/Drakkkkon/maymani/main/updates/anlimited_apps.json";
    private Store() {}

    static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) {
            out.write(buf, 0, n);
            if (out.size() > 4 * 1024 * 1024) throw new IOException("слишком большой ответ");
        }
        in.close();
        return out.toByteArray();
    }

    static synchronized JSONArray apps(Context c) {
        File f = new File(c.getFilesDir(), "catalog.json");
        try {
            if (f.exists()) return new JSONObject(new String(readAll(new FileInputStream(f)), StandardCharsets.UTF_8)).getJSONArray("apps");
        } catch (Exception e) { f.delete(); }
        try {
            return new JSONObject(new String(readAll(c.getAssets().open("catalog.json")), StandardCharsets.UTF_8)).getJSONArray("apps");
        } catch (Exception e) { return new JSONArray(); }
    }

    static boolean trusted(String url) {
        return url != null && (url.startsWith("https://raw.githubusercontent.com/Drakkkkon/")
                || url.startsWith("https://github.com/Drakkkkon/"));
    }

    private static JSONObject fetch(String url) throws Exception {
        if (!trusted(url)) throw new IOException("чужой адрес");
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setConnectTimeout(8000);
        h.setReadTimeout(12000);
        h.setUseCaches(false);
        try {
            if (h.getResponseCode() != 200) throw new IOException("HTTP " + h.getResponseCode());
            return new JSONObject(new String(readAll(h.getInputStream()), StandardCharsets.UTF_8));
        } finally { h.disconnect(); }
    }

    /** Сеть: вызывать не из главного потока. true, если каталог получен. */
    static boolean refresh(Context c) {
        JSONArray list;
        boolean ok = false;
        try { list = fetch(CATALOG_URL).getJSONArray("apps"); ok = true; }
        catch (Exception e) { list = apps(c); }
        java.util.concurrent.ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(6);
        for (int i = 0; i < list.length(); i++) {
            final JSONObject a = list.optJSONObject(i);
            if (a == null || !a.has("update")) continue;
            pool.execute(() -> {
                try {
                    JSONObject u = fetch(a.getString("update"));
                    synchronized (a) {
                        if (u.optLong("versionCode") > a.optLong("versionCode") && trusted(u.optString("url")) && u.optString("sha256").length() == 64) {
                            a.put("versionCode", u.getLong("versionCode"));
                            a.put("version", u.optString("version"));
                            a.put("url", u.getString("url"));
                            a.put("sha256", u.getString("sha256"));
                            if (u.has("size")) a.put("size", u.getLong("size"));
                        }
                    }
                } catch (Exception ignored) {}
            });
        }
        pool.shutdown();
        try { pool.awaitTermination(25, java.util.concurrent.TimeUnit.SECONDS); } catch (InterruptedException ignored) {}
        pool.shutdownNow();
        try {
            File tmp = new File(c.getFilesDir(), "catalog.tmp");
            try (FileOutputStream o = new FileOutputStream(tmp)) {
                o.write(new JSONObject().put("apps", list).toString().getBytes(StandardCharsets.UTF_8));
            }
            synchronized (Store.class) { tmp.renameTo(new File(c.getFilesDir(), "catalog.json")); }
        } catch (Exception e) { return false; }
        return ok;
    }

    static JSONObject find(Context c, String id) {
        JSONArray l = apps(c);
        for (int i = 0; i < l.length(); i++) {
            JSONObject a = l.optJSONObject(i);
            if (a != null && a.optString("id").equals(id)) return a;
        }
        return null;
    }

    /** -1, если не установлено. */
    static long installedCode(Context c, String pkg) {
        try {
            PackageInfo p = c.getPackageManager().getPackageInfo(pkg, 0);
            return android.os.Build.VERSION.SDK_INT >= 28 ? p.getLongVersionCode() : p.versionCode;
        } catch (PackageManager.NameNotFoundException e) { return -1; }
    }

    static boolean hasUpdate(Context c, JSONObject a) {
        long v = installedCode(c, a.optString("pkg"));
        return v >= 0 && v < a.optLong("versionCode");
    }

    static boolean launch(Context c, String pkg) {
        Intent i = c.getPackageManager().getLaunchIntentForPackage(pkg);
        if (i == null) return false;
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        c.startActivity(i);
        return true;
    }

    static Bitmap icon(Context c, JSONObject a) {
        int s = 144;
        Bitmap b = Bitmap.createBitmap(s, s, Bitmap.Config.ARGB_8888);
        Canvas cv = new Canvas(b);
        try {
            Drawable d = c.getPackageManager().getApplicationIcon(a.optString("pkg"));
            d.setBounds(0, 0, s, s);
            d.draw(cv);
            return b;
        } catch (Exception ignored) {}
        try (InputStream in = c.getAssets().open("icons/" + a.optString("id") + ".png")) {
            Bitmap src = BitmapFactory.decodeStream(in);
            Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            p.setShader(new BitmapShader(src, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP));
            cv.drawRoundRect(new RectF(0, 0, s, s), 38, 38, p);
            return b;
        } catch (IOException ignored) {}
        int[] colors = {0xFFE8A62B, 0xFF3A3553, 0xFF2F6B4F, 0xFFB8432B, 0xFF2D4F8B, 0xFF5B3A78};
        String name = a.optString("name", "?");
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(colors[Math.abs(name.hashCode() % colors.length)]);
        cv.drawRoundRect(new RectF(0, 0, s, s), 38, 38, p);
        p.setColor(0xFFFFFFFF);
        p.setTextSize(70);
        p.setFakeBoldText(true);
        p.setTextAlign(Paint.Align.CENTER);
        String clean = name.replace("Мое_", "").replace("Моя ", "").replace("My_", "");
        cv.drawText(clean.substring(0, 1).toUpperCase(), s / 2f, s / 2f - (p.ascent() + p.descent()) / 2, p);
        return b;
    }
}

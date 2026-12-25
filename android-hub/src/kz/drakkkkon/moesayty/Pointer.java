package kz.drakkkkon.moesayty;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** Единый подписанный указатель актуальных версий: тот же файл, что и на компьютере. */
final class Pointer {
    static final String ADDRESS = "https://raw.githubusercontent.com/Drakkkkon/maymani/main/updates/current.json";
    private static final int LIMIT = 2 * 1024 * 1024;
    private static JSONObject data;

    private Pointer() {}

    static byte[] read(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        for (int n; (n = in.read(buf)) > 0; ) {
            out.write(buf, 0, n);
            if (out.size() > LIMIT) throw new IOException("слишком большой ответ");
        }
        return out.toByteArray();
    }

    static byte[] hex(String s) {
        byte[] b = new byte[s.length() / 2];
        for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16);
        return b;
    }

    static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(String.format("%02x", x & 0xff));
        return s.toString();
    }

    /** Содержимое указателя, только если подпись издателя верна. */
    static JSONObject opened(byte[] raw, JSONArray publishers) throws Exception {
        JSONObject e = new JSONObject(new String(raw, StandardCharsets.UTF_8));
        String who = e.getString("publisher"), body = e.getString("payload");
        boolean known = false;
        for (int i = 0; i < publishers.length(); i++) known |= publishers.getString(i).equals(who);
        if (!known) throw new IOException("незнакомый издатель");
        if (!Ed.verify(hex(who), body.getBytes(StandardCharsets.UTF_8), hex(e.getString("signature")))) throw new IOException("подпись не совпала");
        JSONObject d = new JSONObject(body);
        if (d.getInt("format") != 1 || d.getJSONArray("apps").length() == 0) throw new IOException("незнакомый вид");
        return d;
    }

    private static JSONArray publishers(Context c) throws Exception {
        try (InputStream in = c.getAssets().open("trust.json")) {
            return new JSONObject(new String(read(in), StandardCharsets.UTF_8)).getJSONArray("publishers");
        }
    }

    static synchronized JSONObject load(Context c) {
        if (data != null) return data;
        JSONObject best = null;
        for (int i = 0; i < 2; i++) {
            try (InputStream in = i == 0 ? c.getAssets().open("current.json") : new FileInputStream(new File(c.getFilesDir(), "current.json"))) {
                JSONObject d = opened(read(in), publishers(c));
                if (best == null || d.getLong("serial") > best.getLong("serial")) best = d;
            } catch (Exception ignored) {
                // сохранённого указателя может не быть
            }
        }
        try {
            data = best == null ? new JSONObject("{\"serial\":0,\"apps\":[]}") : best;
        } catch (Exception e) {
            data = new JSONObject();
        }
        return data;
    }

    /** Свежий указатель. При любой ошибке остаётся прежний. Не из главного потока. */
    static synchronized void refresh(Context c) throws Exception {
        JSONObject now = load(c);
        android.content.SharedPreferences p = c.getSharedPreferences("pointer", Context.MODE_PRIVATE);
        File file = new File(c.getFilesDir(), "current.json");
        HttpURLConnection h = (HttpURLConnection) new URL(ADDRESS).openConnection();
        h.setConnectTimeout(15000);
        h.setReadTimeout(30000);
        h.setUseCaches(false);
        if (file.exists() && !p.getString("tag", "").isEmpty()) h.setRequestProperty("If-None-Match", p.getString("tag", ""));
        try {
            int code = h.getResponseCode();
            if (code != 304) {
                if (code != 200) throw new IOException("HTTP " + code);
                byte[] raw;
                try (InputStream in = h.getInputStream()) {
                    raw = read(in);
                }
                JSONObject d = opened(raw, publishers(c));
                if (d.getLong("serial") < now.getLong("serial")) throw new IOException("указатель старше сохранённого");
                File tmp = new File(c.getFilesDir(), "current.tmp");
                try (FileOutputStream out = new FileOutputStream(tmp)) {
                    out.write(raw);
                    out.getFD().sync();
                }
                if (!tmp.renameTo(file)) throw new IOException("не сохранилось");
                String tag = h.getHeaderField("ETag");
                p.edit().putString("tag", tag == null ? "" : tag).apply();
                data = d;
            }
            p.edit().putLong("at", System.currentTimeMillis()).apply();
        } finally {
            h.disconnect();
        }
    }

    static JSONObject app(Context c, String id) {
        JSONArray a = load(c).optJSONArray("apps");
        for (int i = 0; a != null && i < a.length(); i++) if (a.optJSONObject(i).optString("id").equals(id)) return a.optJSONObject(i);
        return null;
    }

    /** Подходит ли сборка этому телефону: версия Android и процессор. */
    static boolean fits(JSONObject g) {
        if (g == null || g.optInt("minSdk", 1) > Build.VERSION.SDK_INT) return false;
        JSONArray abis = g.optJSONArray("abis");
        if (abis == null || abis.length() == 0) return true;
        List<String> mine = Arrays.asList(Build.SUPPORTED_ABIS);
        for (int i = 0; i < abis.length(); i++) if (mine.contains(abis.optString(i))) return true;
        return false;
    }

    @SuppressWarnings("deprecation")
    static long code(Context c, String pkg) {
        try {
            PackageInfo p = c.getPackageManager().getPackageInfo(pkg, 0);
            return Build.VERSION.SDK_INT >= 28 ? p.getLongVersionCode() : p.versionCode;
        } catch (PackageManager.NameNotFoundException e) {
            return -1;
        }
    }

    static String version(Context c, String pkg) {
        try {
            String v = c.getPackageManager().getPackageInfo(pkg, 0).versionName;
            return v == null ? "" : v;
        } catch (PackageManager.NameNotFoundException e) {
            return "";
        }
    }

    /** Какой из известных идентификаторов программы стоит здесь. Личная сборка важнее общей. */
    static String installed(Context c, JSONObject g) {
        if (g == null) return null;
        JSONArray also = g.optJSONArray("also");
        List<String> names = new ArrayList<>();
        for (int i = 0; also != null && i < also.length(); i++) names.add(also.optString(i));
        names.add(g.optString("pkg"));
        for (String n : names) if (code(c, n) >= 0) return n;
        return null;
    }

    static boolean newer(Context c, JSONObject g) {
        String on = installed(c, g);
        return on != null && on.equals(g.optString("pkg")) && fits(g) && code(c, on) < g.optLong("versionCode");
    }

    /** Подпись установленной программы. Android не поставит обновление с другим ключом, поэтому предупреждаем заранее. */
    @SuppressWarnings("deprecation")
    static boolean sameKey(Context c, JSONObject g) {
        try {
            PackageManager pm = c.getPackageManager();
            String pkg = g.getString("pkg");
            if (code(c, pkg) < 0) return true;
            JSONArray more = g.optJSONArray("certs");
            List<String> good = new ArrayList<>();
            good.add(g.getString("cert"));
            for (int i = 0; more != null && i < more.length(); i++) good.add(more.getString(i));
            Signature[] s = Build.VERSION.SDK_INT >= 28
                    ? pm.getPackageInfo(pkg, PackageManager.GET_SIGNING_CERTIFICATES).signingInfo.getSigningCertificateHistory()
                    : pm.getPackageInfo(pkg, PackageManager.GET_SIGNATURES).signatures;
            for (Signature x : s) if (good.contains(hex(MessageDigest.getInstance("SHA-256").digest(x.toByteArray())))) return true;
            return false;
        } catch (Exception e) {
            return true; // решит сам Android
        }
    }

    static boolean launch(Context c, String pkg) {
        Intent i = c.getPackageManager().getLaunchIntentForPackage(pkg);
        if (i == null) return false;
        c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        return true;
    }

    static List<String> waiting(Context c) {
        List<String> out = new ArrayList<>();
        JSONArray a = load(c).optJSONArray("apps");
        for (int i = 0; a != null && i < a.length(); i++) if (newer(c, a.optJSONObject(i).optJSONObject("android"))) out.add(a.optJSONObject(i).optString("name"));
        return out;
    }
}

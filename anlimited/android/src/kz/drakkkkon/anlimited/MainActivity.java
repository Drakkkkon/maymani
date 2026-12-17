package kz.drakkkkon.anlimited;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.*;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.util.Base64;
import android.webkit.*;
import android.widget.Toast;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import org.json.JSONArray;
import org.json.JSONObject;

public class MainActivity extends Activity {
    static final String STATUS = "kz.drakkkkon.anlimited.INSTALL_STATUS";
    private WebView web;
    private boolean ready;
    private String pending;
    private volatile boolean busy;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        web.setBackgroundColor(0xFF0C0E13);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }
            @Override public void onPageFinished(WebView v, String url) {
                ready = true;
                push();
                if (pending != null) { String id = pending; pending = null; confirm(id); }
            }
        });
        web.addJavascriptInterface(new Bridge(), "A");
        web.loadUrl("file:///android_asset/index.html");
        setContentView(web);
        handle(getIntent());
        refresh(false);
    }

    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); handle(i); }

    @Override protected void onResume() {
        super.onResume();
        if (ready) push();
        WidgetProvider.updateAll(this);
    }

    private void handle(Intent i) {
        if (i == null) return;
        if (STATUS.equals(i.getAction())) { onInstallStatus(i); return; }
        String id = i.getStringExtra("install");
        if (id != null) {
            i.removeExtra("install");
            if (ready) confirm(id); else pending = id;
        }
    }

    private void confirm(String id) {
        JSONObject a = Store.find(this, id);
        if (a == null) return;
        boolean up = Store.hasUpdate(this, a);
        new AlertDialog.Builder(this)
                .setTitle(a.optString("name") + " " + a.optString("version"))
                .setMessage(up ? "Скачать и установить обновление?" : "Скачать и установить?")
                .setPositiveButton(up ? "Обновить" : "Скачать", (d, w) -> install(id))
                .setNegativeButton("Отмена", null).show();
    }

    private void push() {
        try {
            JSONArray src = Store.apps(this), out = new JSONArray();
            for (int k = 0; k < src.length(); k++) {
                JSONObject a = new JSONObject(src.getJSONObject(k).toString());
                long code = Store.installedCode(this, a.optString("pkg"));
                a.put("phone", code >= 0);
                a.put("update", code >= 0 && code < a.optLong("versionCode"));
                ByteArrayOutputStream png = new ByteArrayOutputStream();
                Store.icon(this, a).compress(android.graphics.Bitmap.CompressFormat.PNG, 100, png);
                a.put("icon", "data:image/png;base64," + Base64.encodeToString(png.toByteArray(), Base64.NO_WRAP));
                out.put(a);
            }
            js("render(" + out + ")");
        } catch (Exception e) { toast("Не получилось прочитать список: " + e.getMessage()); }
    }

    private void js(String code) {
        runOnUiThread(() -> { if (web != null) web.evaluateJavascript(code, null); });
    }

    private void toast(String t) {
        runOnUiThread(() -> Toast.makeText(this, t, Toast.LENGTH_LONG).show());
    }

    private void status(String t) { js("status(" + JSONObject.quote(t) + ")"); }

    private void refresh(boolean loud) {
        new Thread(() -> {
            boolean ok = Store.refresh(getApplicationContext());
            runOnUiThread(() -> {
                if (ready) push();
                WidgetProvider.updateAll(this);
                if (loud) toast(ok ? "Список обновлён" : "Свежий список не скачался, показываю сохранённый");
            });
        }).start();
    }

    private void install(String id) {
        final JSONObject a = Store.find(this, id);
        if (a == null) return;
        if (!getPackageManager().canRequestPackageInstalls()) {
            toast("Разрешите Анлимитеду устанавливать приложения, вернитесь и нажмите ещё раз");
            try {
                startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())));
            } catch (ActivityNotFoundException e) {
                startActivity(new Intent(Settings.ACTION_SECURITY_SETTINGS));
            }
            return;
        }
        if (busy) { toast("Подождите, предыдущая загрузка ещё идёт"); return; }
        busy = true;
        new Thread(() -> {
            File f = new File(getCacheDir(), "download.apk");
            String name = a.optString("name");
            try {
                String url = a.getString("url");
                if (!Store.trusted(url)) throw new IOException("чужой адрес");
                HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
                h.setConnectTimeout(15000);
                h.setReadTimeout(30000);
                if (h.getResponseCode() != 200) throw new IOException("GitHub ответил " + h.getResponseCode());
                long total = h.getContentLength(), done = 0;
                MessageDigest md = MessageDigest.getInstance("SHA-256");
                int shown = -1;
                try (InputStream in = h.getInputStream(); OutputStream out = new FileOutputStream(f)) {
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                        md.update(buf, 0, n);
                        done += n;
                        int p = total > 0 ? (int) (done * 100 / total) : 0;
                        if (p != shown) { shown = p; status(name + ": скачиваю " + p + "%"); }
                    }
                } finally { h.disconnect(); }
                StringBuilder hex = new StringBuilder();
                for (byte x : md.digest()) hex.append(String.format("%02x", x));
                if (!hex.toString().equalsIgnoreCase(a.optString("sha256"))) throw new IOException("файл не совпал с контрольной суммой, ставить не буду");
                android.content.pm.PackageInfo info = getPackageManager().getPackageArchiveInfo(f.getPath(), 0);
                if (info == null || !info.packageName.equals(a.optString("pkg"))) throw new IOException("в файле другое приложение, ставить не буду");

                status(name + ": устанавливаю");
                PackageInstaller pi = getPackageManager().getPackageInstaller();
                PackageInstaller.SessionParams sp = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                sp.setAppPackageName(a.getString("pkg"));
                int sid = pi.createSession(sp);
                try (PackageInstaller.Session session = pi.openSession(sid)) {
                    try (InputStream in = new FileInputStream(f); OutputStream out = session.openWrite("app.apk", 0, f.length())) {
                        byte[] buf = new byte[65536];
                        int n;
                        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                        session.fsync(out);
                    }
                    Intent cb = new Intent(this, MainActivity.class).setAction(STATUS);
                    int fl = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                    session.commit(PendingIntent.getActivity(this, sid, cb, fl).getIntentSender());
                }
            } catch (Exception e) {
                status("");
                toast(name + ": " + (e.getMessage() == null ? e.toString() : e.getMessage()));
            } finally {
                f.delete();
                busy = false;
            }
        }).start();
    }

    private void onInstallStatus(Intent i) {
        int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, -999);
        if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent ask = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (ask != null) startActivity(ask);
            return;
        }
        status("");
        if (st == PackageInstaller.STATUS_SUCCESS) {
            toast("Установлено");
        } else if (st == PackageInstaller.STATUS_FAILURE_ABORTED) {
            toast("Установка отменена");
        } else {
            String msg = String.valueOf(i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
            boolean sig = st == PackageInstaller.STATUS_FAILURE_CONFLICT || msg.contains("UPDATE_INCOMPATIBLE") || msg.contains("signatures");
            new AlertDialog.Builder(this).setTitle("Не установилось")
                    .setMessage(sig
                            ? "Скорее всего, установленная версия подписана другим ключом. Поверх она не встанет.\n\nНе удаляйте её сразу: вместе с ней сотрутся её данные. Сначала сохраните всё важное.\n\n" + msg
                            : msg)
                    .setPositiveButton("Понятно", null).show();
        }
        if (ready) push();
        WidgetProvider.updateAll(this);
    }

    @Override public void onBackPressed() { finish(); }

    class Bridge {
        @JavascriptInterface public void open(String id) {
            runOnUiThread(() -> {
                JSONObject a = Store.find(MainActivity.this, id);
                if (a != null && !Store.launch(MainActivity.this, a.optString("pkg"))) toast("Не получилось открыть");
            });
        }
        @JavascriptInterface public void get(String id) { runOnUiThread(() -> install(id)); }
        @JavascriptInterface public void refresh() { runOnUiThread(() -> MainActivity.this.refresh(true)); }
        @JavascriptInterface public void pin() {
            runOnUiThread(() -> {
                AppWidgetManager m = AppWidgetManager.getInstance(MainActivity.this);
                boolean ok = m.isRequestPinAppWidgetSupported()
                        && m.requestPinAppWidget(new ComponentName(MainActivity.this, WidgetProvider.class), null, null);
                if (!ok) toast("Зажмите пустое место на рабочем столе → Виджеты → Анлимитед");
            });
        }
    }
}

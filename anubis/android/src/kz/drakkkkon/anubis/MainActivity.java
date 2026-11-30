package kz.drakkkkon.anubis;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Iterator;

/**
 * Игра лежит внутри приложения и работает без интернета. Новые версии игры скачиваются с сайта
 * (update.json со списком файлов и их SHA-256) и подменяют встроенные после перезапуска страницы.
 */
public class MainActivity extends Activity {
    private static final String ORIGIN = "https://drakkkkon.github.io/maymani/anubis/";
    private static final String APK_URL = "https://drakkkkon.github.io/maymani/anubis.html";
    /** версия оболочки и встроенной игры; поднимать вместе с versionCode */
    private static final int SHELL = 10200;

    private WebView web;
    private SharedPreferences prefs;
    private volatile File dir;           // скачанная версия, которая сейчас открыта; null — встроенная
    private volatile boolean checking;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("anubis", MODE_PRIVATE);
        web = new WebView(this);
        web.setBackgroundColor(0xff1a120b);
        FrameLayout root = new FrameLayout(this);
        root.addView(web);
        // не залезаем под строку состояния и кнопки навигации
        root.setOnApplyWindowInsetsListener((View v, WindowInsets in) -> {
            v.setPadding(in.getSystemWindowInsetLeft(), in.getSystemWindowInsetTop(),
                    in.getSystemWindowInsetRight(), in.getSystemWindowInsetBottom());
            return in.consumeSystemWindowInsets();
        });
        setContentView(root);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setTextZoom(100);
        s.setMediaPlaybackRequiresUserGesture(false);
        web.setWebChromeClient(new WebChromeClient());
        web.addJavascriptInterface(new Bridge(), "AnubisApp");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                String url = req.getUrl().toString();
                return url.startsWith(ORIGIN) ? local(url.substring(ORIGIN.length())) : null;
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                if (req.getUrl().toString().startsWith(ORIGIN)) return false;
                browse(req.getUrl().toString());
                return true;
            }
        });
        if (prefs.getBoolean("migrated", false)) open();
        else web.loadUrl("file:///android_asset/migrate.html");
    }

    /** какую версию открывать: скачанную (если она новее и запускается) или встроенную */
    private void open() {
        int code = prefs.getInt("webCode", 0);
        File d = new File(getFilesDir(), "web-" + code);
        if (code > SHELL && d.isDirectory() && prefs.getInt("fails", 0) < 3) {
            dir = d;
            prefs.edit().putInt("fails", prefs.getInt("fails", 0) + 1).apply();
        } else {
            dir = null;
            if (code > SHELL) prefs.edit().putInt("badCode", code).remove("webCode").putInt("fails", 0).apply();
        }
        web.loadUrl(ORIGIN + "index.html");
    }

    private static boolean safe(String path) {
        return path.matches("[A-Za-z0-9_./-]+") && !path.contains("..") && !path.startsWith("/");
    }

    private InputStream source(File from, String path) throws IOException {
        if (from != null) {
            File f = new File(from, path);
            if (f.isFile()) return new FileInputStream(f);
        }
        return getAssets().open(path);
    }

    private WebResourceResponse local(String rest) {
        String path = rest.split("[?#]", 2)[0];
        if (path.isEmpty()) path = "index.html";
        try {
            if (!safe(path)) throw new IOException("path");
            String ext = path.substring(path.lastIndexOf('.') + 1);
            String mime = ext.equals("html") ? "text/html" : ext.equals("js") ? "application/javascript" : ext.equals("css") ? "text/css"
                    : ext.equals("png") ? "image/png" : ext.equals("ogg") ? "audio/ogg" : ext.equals("woff2") ? "font/woff2" : "application/octet-stream";
            return new WebResourceResponse(mime, "UTF-8", source(dir, path));
        } catch (IOException e) {
            return new WebResourceResponse("text/plain", "UTF-8", 404, "Not Found", null, new ByteArrayInputStream(new byte[0]));
        }
    }

    private static byte[] readAll(InputStream in) throws IOException {
        try (InputStream i = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n;
            while ((n = i.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (out.size() > 20_000_000) throw new IOException("слишком большой файл");
            }
            return out.toByteArray();
        }
    }

    private static byte[] download(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(30000);
        c.setUseCaches(false);
        try {
            if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode());
            return readAll(c.getInputStream());
        } finally {
            c.disconnect();
        }
    }

    private static String sha256(byte[] data) throws Exception {
        StringBuilder b = new StringBuilder();
        for (byte x : MessageDigest.getInstance("SHA-256").digest(data)) b.append(String.format("%02x", x & 0xff));
        return b.toString();
    }

    private static void delete(File f) {
        File[] list = f.listFiles();
        if (list != null) for (File x : list) delete(x);
        f.delete();
    }

    private void tell(String state, String version, int code) {
        String js = "window.Anubis && Anubis.onNative(" + JSONObject.quote(state) + "," + JSONObject.quote(version) + "," + code + ")";
        runOnUiThread(() -> { if (web != null) web.evaluateJavascript(js, null); });
    }

    private void update() {
        try {
            JSONObject m = new JSONObject(new String(download(ORIGIN + "update.json?t=" + System.currentTimeMillis()), "UTF-8"));
            int code = m.getInt("code");
            String version = m.getString("version");
            File active = dir;
            int running = active == null ? SHELL : Integer.parseInt(active.getName().substring(4));
            if (code <= running || code == prefs.getInt("badCode", 0)) { tell("latest", version, code); return; }
            if (m.optInt("minShell", 0) > SHELL) { tell("apk", version, code); return; }
            File target = new File(getFilesDir(), "web-" + code);
            if (!(target.isDirectory() && prefs.getInt("webCode", 0) == code)) {
                File tmp = new File(getFilesDir(), "web-tmp");
                delete(tmp);
                JSONObject files = m.getJSONObject("files");
                if (!files.has("index.html")) throw new IOException("нет index.html");
                for (Iterator<String> it = files.keys(); it.hasNext(); ) {
                    String path = it.next(), hash = files.getString(path);
                    if (!safe(path)) throw new IOException("path");
                    byte[] data = null;
                    try {
                        byte[] have = readAll(source(active, path));   // файл не менялся — не качаем
                        if (sha256(have).equals(hash)) data = have;
                    } catch (IOException ignored) {
                    }
                    if (data == null) data = download(ORIGIN + path + "?v=" + code);
                    if (!sha256(data).equals(hash)) throw new IOException("не совпала контрольная сумма " + path);
                    File out = new File(tmp, path);
                    out.getParentFile().mkdirs();
                    try (FileOutputStream o = new FileOutputStream(out)) {
                        o.write(data);
                    }
                }
                delete(target);
                if (!tmp.renameTo(target)) throw new IOException("rename");
                prefs.edit().putInt("webCode", code).putInt("fails", 0).apply();
                File[] old = getFilesDir().listFiles();
                if (old != null) for (File f : old) {
                    if (f.getName().startsWith("web-") && !f.equals(target) && !f.equals(active)) delete(f);
                }
            }
            tell("ready", version, code);
        } catch (Exception e) {
            tell("error", "", 0);
        } finally {
            checking = false;
        }
    }

    private void browse(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (Exception ignored) {
        }
    }

    private class Bridge {
        @JavascriptInterface
        public void booted() {
            prefs.edit().putInt("fails", 0).apply();
        }

        @JavascriptInterface
        public void check() {
            if (checking) return;
            checking = true;
            new Thread(MainActivity.this::update).start();
        }

        @JavascriptInterface
        public void restart() {
            runOnUiThread(() -> { web.clearCache(true); open(); });
        }

        @JavascriptInterface
        public void openApk() {
            runOnUiThread(() -> browse(APK_URL));
        }

        @JavascriptInterface
        public void migrate(String save) {
            prefs.edit().putString("oldSave", save).putBoolean("migrated", true).apply();
            runOnUiThread(MainActivity.this::open);
        }

        @JavascriptInterface
        public String takeOldSave() {
            return prefs.getString("oldSave", "");
        }
    }

    @Override
    protected void onPause() {
        web.evaluateJavascript("window.dispatchEvent(new Event('pagehide'))", null);
        web.onPause();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
        web.evaluateJavascript("window.Anubis && Anubis.resume()", null);
    }
}

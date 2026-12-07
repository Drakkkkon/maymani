package kz.drakkkkon.moeoblako;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.Settings;
import android.provider.MediaStore;
import android.util.Base64;
import android.util.SparseArray;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import org.json.JSONObject;

import java.util.HashMap;
import java.util.Map;

/** Оболочка «Мое_облако»: WebView с локальными файлами приложения (assets) и мост для сохранения файлов. */
public class MainActivity extends Activity {
    private static final String HOST = "https://moeoblako.local/";
    private WebView web;
    private final SparseArray<OutputStream> outs = new SparseArray<>();
    private final SparseArray<Uri> uris = new SparseArray<>();
    private final SparseArray<File> files = new SparseArray<>();
    private int next = 1;
    private Updater.Release pending;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.addJavascriptInterface(new Bridge(), "Native");
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                if (!u.startsWith(HOST)) return null;
                String path = r.getUrl().getPath();
                if (path == null || path.equals("/") || path.isEmpty()) path = "/index.html";
                try {
                    InputStream in = getAssets().open(path.substring(1));
                    Map<String, String> h = new HashMap<>();
                    h.put("Access-Control-Allow-Origin", "*");
                    return new WebResourceResponse(mime(path), "utf-8", 200, "OK", h, in);
                } catch (IOException e) {
                    return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", new HashMap<String, String>(), new java.io.ByteArrayInputStream(new byte[0]));
                }
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                if (u.startsWith(HOST)) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                } catch (ActivityNotFoundException e) {
                    Toast.makeText(MainActivity.this, "Нет приложения для открытия ссылки", Toast.LENGTH_SHORT).show();
                }
                return true;
            }
        });
        web.loadUrl(HOST + "index.html");
    }

    private static String mime(String p) {
        p = p.toLowerCase();
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".js")) return "application/javascript";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".woff2")) return "font/woff2";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".json")) return "application/json";
        return "application/octet-stream";
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("(window.onBack?window.onBack():false)", value -> {
            if (!"true".equals(value)) finish();
        });
    }

    @Override
    protected void onDestroy() {
        for (int i = 0; i < outs.size(); i++) {
            try { outs.valueAt(i).close(); } catch (IOException ignored) { }
        }
        web.destroy();
        super.onDestroy();
    }


    /** Передаёт скачанный APK установщику Android; если нет разрешения «Установка неизвестных приложений», открывает его настройку. */
    private void startInstall(JSONObject o) throws Exception {
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
            Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
            o.put("state", "perm");
            return;
        }
        Updater.install(getApplicationContext(), pending.file);
        o.put("state", "installing");
    }

    private void emit(final JSONObject o) {
        runOnUiThread(new Runnable() {
            public void run() {
                web.evaluateJavascript("window.__upd&&window.__upd(" + o.toString() + ")", null);
            }
        });
    }

    private static String safe(String n) {
        if (n == null || n.trim().isEmpty()) n = "file";
        n = n.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_");
        return n.length() > 120 ? n.substring(n.length() - 120) : n;
    }

    /** Мост для JavaScript: сохранение файлов кусками, открытие, цвета системных панелей. */
    private class Bridge {
        @JavascriptInterface
        public synchronized int beginSave(String name, String mime) {
            try {
                int h = next++;
                String n = safe(name);
                if (Build.VERSION.SDK_INT >= 29) {
                    ContentValues v = new ContentValues();
                    v.put(MediaStore.MediaColumns.DISPLAY_NAME, n);
                    v.put(MediaStore.MediaColumns.MIME_TYPE, mime == null ? "application/octet-stream" : mime);
                    v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Мое_облако");
                    v.put(MediaStore.MediaColumns.IS_PENDING, 1);
                    Uri u = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                    if (u == null) return -1;
                    OutputStream o = getContentResolver().openOutputStream(u);
                    if (o == null) return -1;
                    outs.put(h, o);
                    uris.put(h, u);
                } else {
                    File dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                    if (dir == null) return -1;
                    File f = new File(dir, n);
                    int k = 1;
                    while (f.exists()) {
                        int dot = n.lastIndexOf('.');
                        f = new File(dir, dot > 0 ? n.substring(0, dot) + " (" + k + ")" + n.substring(dot) : n + " (" + k + ")");
                        k++;
                    }
                    outs.put(h, new FileOutputStream(f));
                    files.put(h, f);
                }
                return h;
            } catch (Exception e) {
                return -1;
            }
        }

        @JavascriptInterface
        public synchronized void write(int h, String b64) {
            OutputStream o = outs.get(h);
            if (o == null) return;
            try { o.write(Base64.decode(b64, Base64.DEFAULT)); } catch (IOException ignored) { }
        }

        @JavascriptInterface
        public synchronized String end(int h, boolean ok) {
            OutputStream o = outs.get(h);
            outs.remove(h);
            if (o != null) {
                try { o.close(); } catch (IOException ignored) { }
            }
            Uri u = uris.get(h);
            File f = files.get(h);
            uris.remove(h);
            files.remove(h);
            if (u != null) {
                if (ok) {
                    ContentValues v = new ContentValues();
                    v.put(MediaStore.MediaColumns.IS_PENDING, 0);
                    getContentResolver().update(u, v, null, null);
                    return u.toString();
                }
                getContentResolver().delete(u, null, null);
                return "";
            }
            if (f != null) {
                if (!ok) { f.delete(); return ""; }
                return Uri.fromFile(f).toString();
            }
            return "";
        }

        @JavascriptInterface
        public String where() {
            return Build.VERSION.SDK_INT >= 29 ? "Загрузки/Мое_облако" : "Android/data/kz.drakkkkon.moeoblako/files/Download";
        }

        @JavascriptInterface
        public void open(final String uri, final String mime) {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        Intent i = new Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse(uri), mime == null || mime.isEmpty() ? "*/*" : mime);
                        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                        startActivity(Intent.createChooser(i, "Открыть в…").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                    } catch (Exception e) {
                        Toast.makeText(MainActivity.this, "Нет приложения для этого файла. Он лежит в папке «Загрузки»", Toast.LENGTH_LONG).show();
                    }
                }
            });
        }


        @JavascriptInterface
        public String version() {
            return Updater.installedName(MainActivity.this);
        }

        /** Проверка обновления. install=true: сразу скачать и передать установщику Android. Ответ приходит в window.__upd. */
        @JavascriptInterface
        public void checkUpdate(final boolean install) {
            new Thread(new Runnable() {
                public void run() {
                    JSONObject o = new JSONObject();
                    try {
                        Updater.Release r = Updater.fetch(getApplicationContext());
                        if (r == null) {
                            o.put("state", "none");
                        } else {
                            pending = r;
                            o.put("version", r.version);
                            o.put("notes", r.notes);
                            if (install) startInstall(o); else o.put("state", "ready");
                        }
                    } catch (Exception e) {
                        try { o.put("state", "error"); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
                    }
                    emit(o);
                }
            }).start();
        }

        /** Установить уже скачанную версию (после checkUpdate(false)). */
        @JavascriptInterface
        public void installUpdate() {
            new Thread(new Runnable() {
                public void run() {
                    JSONObject o = new JSONObject();
                    try {
                        if (pending == null) o.put("state", "error"); else { o.put("version", pending.version); startInstall(o); }
                    } catch (Exception e) {
                        try { o.put("state", "error"); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
                    }
                    emit(o);
                }
            }).start();
        }

        @JavascriptInterface
        public void bars(final String color, final boolean lightIcons) {
            runOnUiThread(new Runnable() {
                public void run() {
                    try {
                        int c = Color.parseColor(color);
                        getWindow().setStatusBarColor(c);
                        getWindow().setNavigationBarColor(c);
                        int fl = 0;
                        if (lightIcons) {
                            fl = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                            if (Build.VERSION.SDK_INT >= 26) fl |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                        }
                        getWindow().getDecorView().setSystemUiVisibility(fl);
                    } catch (Exception ignored) { }
                }
            });
        }
    }
}

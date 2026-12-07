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
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebStorage;
import android.widget.FrameLayout;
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
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Pattern;

/** Оболочка «Мое_облако»: WebView с локальными файлами приложения (assets) и мост для сохранения файлов. */
public class MainActivity extends Activity {
    private static final String HOST = "https://moeoblako.local/";
    private WebView web;
    private final SparseArray<OutputStream> outs = new SparseArray<>();
    private final SparseArray<Uri> uris = new SparseArray<>();
    private final SparseArray<File> files = new SparseArray<>();
    private int next = 1;
    private Updater.Release pending;
    private Vault secrets, pinVault;
    private PinGuard pin;
    private LockView lock;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private boolean locked, paused, secureWanted;
    private long leftAt;
    private String pinStage, pinFirst;
    private final Map<String, String[]> streams = new ConcurrentHashMap<>();
    private final Map<Integer, Pipe> pipes = new ConcurrentHashMap<>();
    private final AtomicInteger pipeId = new AtomicInteger(1);
    private static final Pattern TOKEN = Pattern.compile("[a-f0-9]{32}");
    private static final String CSP = "default-src 'none'; script-src 'self'; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; font-src 'self'; connect-src 'self' wss://*.web.telegram.org; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        secrets = new Vault(this, "secrets");
        pinVault = new Vault(this, "pin");
        pin = new PinGuard(new PinGuard.Store() {
            public String get(String k) { String v = pinVault.get(k); return v.isEmpty() ? null : v; }
            public void put(String k, String v) { pinVault.put(k, v); }
            public void remove(String k) { pinVault.remove(k); }
        }, new PinGuard.Clock() { public long now() { return System.currentTimeMillis(); } });
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        lock = new LockView(this);
        lock.setVisibility(View.GONE);
        root.addView(lock, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        WebView.setWebContentsDebuggingEnabled(false);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setGeolocationEnabled(false);
        s.setSaveFormData(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.addJavascriptInterface(new Bridge(), "Native");
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                if (!u.startsWith(HOST)) return blocked();
                String path = r.getUrl().getPath();
                if (!"GET".equals(r.getMethod())) return blocked();
                if (path != null && path.startsWith("/__s/")) return stream(r, path.substring(5));
                if (path == null || path.equals("/") || path.isEmpty()) path = "/index.html";
                if (path.contains("..") || path.contains("\\") || path.startsWith("/__")) return blocked();
                try {
                    InputStream in = getAssets().open(path.substring(1));
                    Map<String, String> h = new HashMap<>();
                    h.put("Content-Security-Policy", CSP);
                    h.put("X-Content-Type-Options", "nosniff");
                    h.put("Cache-Control", "no-store");
                    return new WebResourceResponse(mime(path), "utf-8", 200, "OK", h, in);
                } catch (IOException e) {
                    return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", new HashMap<String, String>(), new java.io.ByteArrayInputStream(new byte[0]));
                }
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                if (u.startsWith(HOST)) return false;
                if (!(u.startsWith("https://t.me/") || u.startsWith("tg://"))) return true;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                } catch (ActivityNotFoundException e) {
                    Toast.makeText(MainActivity.this, "Нет приложения для открытия ссылки", Toast.LENGTH_SHORT).show();
                }
                return true;
            }
        });
        if (pin.isSet()) showLock(); else locked = false;
        web.loadUrl(HOST + "index.html");
    }

    private WebResourceResponse blocked() {
        return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden", new HashMap<String, String>(), new java.io.ByteArrayInputStream(new byte[0]));
    }

    /** Байты файла для видео, фото и PDF: подгружаются из Telegram по мере чтения; поддерживает перемотку (Range). */
    private WebResourceResponse stream(WebResourceRequest r, String tok) {
        String[] info = TOKEN.matcher(tok).matches() ? streams.get(tok) : null;
        if (info == null) return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", new HashMap<String, String>(), new java.io.ByteArrayInputStream(new byte[0]));
        long size = Long.parseLong(info[0]);
        String rg = null;
        for (Map.Entry<String, String> e : r.getRequestHeaders().entrySet()) if ("range".equalsIgnoreCase(e.getKey())) rg = e.getValue();
        long start = 0, end = size > 0 ? size - 1 : -1;
        boolean partial = false;
        if (rg != null && size > 0 && rg.startsWith("bytes=")) {
            try {
                String[] p = rg.substring(6).split(",")[0].trim().split("-", -1);
                if (p[0].isEmpty()) { start = Math.max(0, size - Long.parseLong(p[1])); }
                else { start = Long.parseLong(p[0]); if (!p[1].isEmpty()) end = Math.min(end, Long.parseLong(p[1])); }
                partial = true;
            } catch (Exception ex) { start = 0; end = size - 1; partial = false; }
            if (start >= size || end < start) {
                Map<String, String> h = new HashMap<>();
                h.put("Content-Range", "bytes */" + size);
                return new WebResourceResponse("text/plain", "utf-8", 416, "Range Not Satisfiable", h, new java.io.ByteArrayInputStream(new byte[0]));
            }
        }
        final int id = pipeId.getAndIncrement();
        Pipe pipe = new Pipe(id, new Pipe.Closed() {
            public void run(final int i) {
                pipes.remove(i);
                runOnUiThread(new Runnable() { public void run() { web.evaluateJavascript("window.__scancel&&window.__scancel(" + i + ")", null); } });
            }
        });
        pipes.put(id, pipe);
        final String js = "window.__sreq('" + tok + "'," + id + "," + start + "," + end + ")";
        runOnUiThread(new Runnable() { public void run() { web.evaluateJavascript(js, null); } });
        Map<String, String> h = new HashMap<>();
        h.put("Accept-Ranges", "bytes");
        h.put("Cache-Control", "no-store");
        h.put("X-Content-Type-Options", "nosniff");
        if (end >= 0) h.put("Content-Length", String.valueOf(end - start + 1));
        if (partial) h.put("Content-Range", "bytes " + start + "-" + end + "/" + size);
        return new WebResourceResponse(info[1], null, partial ? 206 : 200, partial ? "Partial Content" : "OK", h, pipe);
    }

    // ---- экран блокировки ----
    private void applySecure() {
        boolean on = secureWanted || locked || (paused && pin.isSet());
        if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE); else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
    }

    private void setLocked(boolean v) {
        locked = v;
        web.setVisibility(v ? View.INVISIBLE : View.VISIBLE);
        web.setImportantForAccessibility(v ? View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS : View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
        if (!v) lock.setVisibility(View.GONE);
        applySecure();
    }

    private void showLock() {
        setLocked(true);
        pinStage = "unlock";
        lock.open("Введите код", false, new LockView.Listener() {
            public void onCode(String c) { checkCode(c); }
            public void onCancel() { }
        });
        countdown();
    }

    private void countdown() {
        long left = pin.lockedFor();
        if (left > 0 && "unlock".equals(pinStage) && locked) {
            lock.message("Слишком много попыток. Подождите " + ((left + 999) / 1000) + " с");
            ui.postDelayed(new Runnable() { public void run() { countdown(); } }, 1000);
        } else if (locked && "unlock".equals(pinStage)) {
            lock.message(pin.triesLeft() < PinGuard.MAX_FAILS ? "Осталось попыток: " + pin.triesLeft() : "");
        }
    }

    private void wipeAll() {
        secrets.wipe();
        pin.clear();
        pinVault.wipe();
        web.clearCache(true);
        WebStorage.getInstance().deleteAllData();
        CookieManager.getInstance().removeAllCookies(null);
        setLocked(false);
        Toast.makeText(this, "Слишком много неверных кодов: вход в Telegram удалён с этого телефона", Toast.LENGTH_LONG).show();
        web.loadUrl(HOST + "index.html");
    }

    /** Все этапы работы с кодом: вход, проверка старого, ввод нового и повтор. */
    private void checkCode(String c) {
        if ("unlock".equals(pinStage) || "off".equals(pinStage) || "change".equals(pinStage)) {
            PinGuard.Result r = pin.verify(c);
            if (r == PinGuard.Result.OK) {
                if ("unlock".equals(pinStage)) { pinStage = null; setLocked(false); }
                else if ("off".equals(pinStage)) { pin.clear(); closeLock(); emitPin("off"); }
                else askNew("Новый код");
            } else if (r == PinGuard.Result.WIPE) {
                wipeAll();
            } else {
                lock.reset();
                lock.message(r == PinGuard.Result.LOCKED ? "Подождите немного" : "Неверный код. Осталось попыток: " + pin.triesLeft());
                if (r == PinGuard.Result.LOCKED || pin.lockedFor() > 0) countdown();
            }
        } else if ("new1".equals(pinStage)) {
            pinFirst = c;
            pinStage = "new2";
            lock.open("Повторите код", true, listener());
        } else if ("new2".equals(pinStage)) {
            if (c.equals(pinFirst)) {
                pin.set(c);
                pinFirst = null;
                closeLock();
                emitPin("on");
            } else {
                pinFirst = null;
                askNew("Коды не совпали. Новый код");
            }
        }
    }

    private LockView.Listener listener() {
        return new LockView.Listener() {
            public void onCode(String c) { checkCode(c); }
            public void onCancel() { closeLock(); emitPin("cancel"); }
        };
    }

    private void askNew(String heading) {
        pinStage = "new1";
        lock.open(heading, true, listener());
    }

    private void closeLock() {
        pinStage = null;
        pinFirst = null;
        lock.setVisibility(View.GONE);
        setLocked(false);
    }

    private void emitPin(final String state) {
        runOnUiThread(new Runnable() { public void run() { web.evaluateJavascript("window.__pin&&window.__pin('" + state + "')", null); } });
    }

    @Override
    protected void onStart() {
        super.onStart();
        if (pin.isSet() && !locked && leftAt > 0 && SystemClock.elapsedRealtime() - leftAt > 10_000) showLock();
    }

    @Override
    protected void onStop() {
        leftAt = SystemClock.elapsedRealtime();
        super.onStop();
    }

    @Override
    protected void onPause() {
        paused = true;
        applySecure();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        paused = false;
        applySecure();
    }

    private static String mime(String p) {
        p = p.toLowerCase();
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".js") || p.endsWith(".mjs")) return "application/javascript";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".woff2")) return "font/woff2";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".json")) return "application/json";
        return "application/octet-stream";
    }

    @Override
    public void onBackPressed() {
        if (locked) { moveTaskToBack(true); return; }
        if (pinStage != null) { closeLock(); return; }
        web.evaluateJavascript("(window.onBack?window.onBack():false)", value -> {
            if (!"true".equals(value)) finish();
        });
    }

    @Override
    protected void onDestroy() {
        for (int i = 0; i < outs.size(); i++) {
            try { outs.valueAt(i).close(); } catch (IOException ignored) { }
        }
        for (Pipe p : pipes.values()) p.close();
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
        if (n.replace(".", "").trim().isEmpty()) n = "file";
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
            final Uri parsed = Uri.parse(uri == null ? "" : uri);
            final String sch = parsed.getScheme() == null ? "" : parsed.getScheme();
            boolean mine = sch.equals("content") && "media".equals(parsed.getAuthority())
                    || (sch.equals("file") && parsed.getPath() != null && getExternalFilesDir(null) != null && parsed.getPath().startsWith(getExternalFilesDir(null).getAbsolutePath() + "/"));
            if (!mine) return;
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


        // ---- потоковая отдача файлов ----
        @JavascriptInterface
        public void regStream(String token, double size, String mime) {
            if (token == null || !TOKEN.matcher(token).matches()) return;
            if (streams.size() > 64) streams.clear();
            String m = mime == null || mime.isEmpty() || mime.indexOf('\n') >= 0 ? "application/octet-stream" : mime;
            streams.put(token, new String[]{String.valueOf((long) Math.max(0, size)), m});
        }

        @JavascriptInterface
        public void dropStream(String token) {
            if (token != null) streams.remove(token);
        }

        @JavascriptInterface
        public int feed(int id, String b64) {
            Pipe p = pipes.get(id);
            if (p == null || p.closed) return -1;
            p.put(Base64.decode(b64, Base64.DEFAULT));
            return p.pending.get();
        }

        @JavascriptInterface
        public int pending(int id) {
            Pipe p = pipes.get(id);
            return p == null ? -1 : p.pending.get();
        }

        @JavascriptInterface
        public void feedEnd(int id, boolean ok) {
            Pipe p = pipes.get(id);
            if (p != null) p.finish(ok);
        }

        // ---- безопасность ----
        @JavascriptInterface
        public String secGet(String k) { return secrets.get(k); }

        @JavascriptInterface
        public void secSet(String k, String v) { secrets.put(k, v); }

        @JavascriptInterface
        public void secDel(String k) { secrets.remove(k); }

        @JavascriptInterface
        public void wipe() {
            secrets.wipe();
            runOnUiThread(new Runnable() { public void run() { web.clearCache(true); } });
        }

        @JavascriptInterface
        public void secure(final boolean on) {
            runOnUiThread(new Runnable() { public void run() { secureWanted = on; applySecure(); } });
        }

        @JavascriptInterface
        public boolean pinOn() { return pin.isSet(); }

        /** Включить код (спросит дважды) или, если уже включён, выключить (спросит текущий). */
        @JavascriptInterface
        public void pinToggle() {
            runOnUiThread(new Runnable() {
                public void run() {
                    if (locked || pinStage != null) return;
                    setLocked(true);
                    if (pin.isSet()) {
                        pinStage = "off";
                        lock.open("Введите код, чтобы выключить", true, listener());
                    } else askNew("Придумайте код из 4 цифр");
                }
            });
        }

        @JavascriptInterface
        public void pinChange() {
            runOnUiThread(new Runnable() {
                public void run() {
                    if (locked || pinStage != null || !pin.isSet()) return;
                    setLocked(true);
                    pinStage = "change";
                    lock.open("Введите текущий код", true, listener());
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

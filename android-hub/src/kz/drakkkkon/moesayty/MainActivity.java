package kz.drakkkkon.moesayty;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** «Мои сайты»: программы и обновления. Окно лежит внутри приложения и работает без интернета. */
public class MainActivity extends Activity {
    private static final String PAGE = "file:///android_asset/app/index.html";
    private static final int ASK = 1;
    private WebView web;
    private String afterPermission;
    private boolean checking;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        FrameLayout root = new FrameLayout(this);
        root.addView(web);
        // не залезаем под строку состояния, кнопки навигации и клавиатуру
        root.setOnApplyWindowInsetsListener((View v, WindowInsets in) -> {
            v.setPadding(in.getSystemWindowInsetLeft(), in.getSystemWindowInsetTop(), in.getSystemWindowInsetRight(), in.getSystemWindowInsetBottom());
            return in.consumeSystemWindowInsets();
        });
        setContentView(root);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false); // файлы самого приложения доступны и так
        s.setAllowContentAccess(false);
        s.setBlockNetworkLoads(true); // окну сеть не нужна: всё скачивает и проверяет Java
        web.setBackgroundColor(0);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return true; // окно никуда не уходит, сайты открывает браузер
            }
        });
        web.addJavascriptInterface(new Bridge(), "MSApp");
        Notify.channel(this);
        Notify.schedule(this);
        Jobs.changed = () -> runOnUiThread(this::refresh);
        web.loadUrl(PAGE + (updates(getIntent()) ? "#updates" : ""));
        if (System.currentTimeMillis() - getSharedPreferences("pointer", MODE_PRIVATE).getLong("at", 0) > 6 * 3600_000L) check();
    }

    private static boolean updates(Intent i) {
        return i != null && "updates".equals(i.getStringExtra("page"));
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        if (updates(i)) web.evaluateJavascript("go('updates')", null);
    }

    private void refresh() {
        if (!isDestroyed()) web.evaluateJavascript("window.draw&&draw()", null);
    }

    private void check() {
        if (checking) return;
        checking = true;
        refresh();
        Context c = getApplicationContext();
        new Thread(() -> {
            Notify.check(c);
            checking = false;
            runOnUiThread(this::refresh);
        }).start();
    }

    /** Мост доступен только окну из самого приложения: другие страницы в нём не открываются. */
    private class Bridge {
        @JavascriptInterface
        public String state() {
            Context c = getApplicationContext();
            JSONObject out = new JSONObject();
            try {
                JSONArray list = new JSONArray(), src = Pointer.load(c).optJSONArray("apps");
                Set<String> icons = new HashSet<>(java.util.Arrays.asList(getAssets().list("app/icons")));
                for (int i = 0; src != null && i < src.length(); i++) {
                    JSONObject a = src.getJSONObject(i), g = a.optJSONObject("android"), o = new JSONObject();
                    String on = Pointer.installed(c, g);
                    boolean fits = Pointer.fits(g);
                    if (on == null && !fits && a.optString("site").isEmpty()) continue; // на этом устройстве делать нечего
                    String id = a.getString("id");
                    o.put("id", id).put("name", a.getString("name")).put("about", a.optString("about")).put("site", a.optString("site"))
                            .put("icon", icons.contains(id + ".webp")).put("installed", on != null).put("version", on == null ? "" : Pointer.version(c, on))
                            .put("can", fits).put("update", Pointer.newer(c, g)).put("own", getPackageName().equals(on))
                            .put("notes", g == null || g.optJSONArray("notes") == null ? "" : g.getJSONArray("notes").optString(0));
                    list.put(o);
                }
                JSONObject jobs = new JSONObject(), failed = new JSONObject();
                synchronized (Jobs.all) {
                    for (Map.Entry<String, Jobs.Job> e : Jobs.all.entrySet()) jobs.put(e.getKey(), new JSONObject().put("text", e.getValue().text).put("part", e.getValue().part));
                    for (Map.Entry<String, String> e : Jobs.failed.entrySet()) failed.put(e.getKey(), e.getValue());
                }
                out.put("apps", list).put("jobs", jobs).put("failed", failed).put("checking", checking).put("offline", Notify.offline(c)).put("last", Notify.last(c))
                        .put("notify", Notify.on(c)).put("allowed", Notify.allowed(c)).put("version", Pointer.version(c, getPackageName()));
            } catch (Exception e) {
                // покажем то, что успели собрать
            }
            return out.toString();
        }

        @JavascriptInterface
        public void open(String id) {
            runOnUiThread(() -> {
                JSONObject a = Pointer.app(MainActivity.this, id);
                String on = a == null ? null : Pointer.installed(MainActivity.this, a.optJSONObject("android"));
                if (on == null || !Pointer.launch(MainActivity.this, on)) refresh();
            });
        }

        @JavascriptInterface
        public void install(String id) {
            runOnUiThread(() -> begin(id));
        }

        @JavascriptInterface
        public void cancel(String id) {
            Jobs.cancel(id);
        }

        @JavascriptInterface
        public void check() {
            runOnUiThread(MainActivity.this::check);
        }

        @JavascriptInterface
        public void site(String url) {
            if (!url.startsWith("https://drakkkkon.github.io/")) return;
            runOnUiThread(() -> {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (ActivityNotFoundException ignored) {
                    // на устройстве нет браузера
                }
            });
        }

        @JavascriptInterface
        public void notifySet(boolean on) {
            Notify.setOn(getApplicationContext(), on);
            runOnUiThread(() -> {
                if (on && Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED)
                    requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, ASK);
                refresh();
            });
        }
    }

    /** Разрешение на установку Android спрашивает один раз для этого приложения. Список через запятую для «Обновить всё». */
    private void begin(String ids) {
        if (!getPackageManager().canRequestPackageInstalls()) {
            afterPermission = ids;
            try {
                startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())));
            } catch (ActivityNotFoundException e) {
                afterPermission = null;
            }
            return;
        }
        for (String id : ids.split(",")) if (Pointer.app(this, id) != null) Jobs.start(getApplicationContext(), id);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (afterPermission != null) {
            String ids = afterPermission;
            afterPermission = null;
            if (getPackageManager().canRequestPackageInstalls()) begin(ids);
        }
        refresh();
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        refresh();
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("back()", r -> {
            if (!"true".equals(r)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onDestroy() {
        Jobs.changed = () -> {};
        web.destroy();
        super.onDestroy();
    }
}

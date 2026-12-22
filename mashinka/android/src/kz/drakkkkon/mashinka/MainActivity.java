package kz.drakkkkon.mashinka;

import android.app.Activity;
import android.content.*;
import android.os.*;
import android.util.AtomicFile;
import android.view.*;
import android.webkit.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

/** Оболочка: показывает core/index.html, хранит тексты в файле приложения, даёт буфер обмена и «Поделиться». Интернет не нужен. */
public class MainActivity extends Activity {
    private WebView web;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams p = getWindow().getAttributes();
            p.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(p);
        }
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        web = new WebView(this);
        web.setBackgroundColor(0xFFEFEADD);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.setHapticFeedbackEnabled(true);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        s.setSupportZoom(false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { recreate(); return true; }
        });
        web.addJavascriptInterface(new Bridge(), "Android");
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0, this::back);
        immersive();
    }

    private void immersive() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                c.hide(WindowInsets.Type.systemBars());
            }
        } else getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override public void onWindowFocusChanged(boolean f) { super.onWindowFocusChanged(f); if (f) immersive(); }
    private void back() { web.evaluateJavascript("window.goBack&&goBack()", v -> { if (!"true".equals(v)) moveTaskToBack(true); }); }
    @Override public void onBackPressed() { back(); }
    @Override protected void onPause() { web.evaluateJavascript("window.flushNow&&flushNow()", null); super.onPause(); }
    @Override protected void onDestroy() { web.destroy(); super.onDestroy(); }

    private final class Bridge {
        private final AtomicFile file = new AtomicFile(new File(getFilesDir(), "texts.json"));

        @JavascriptInterface public String load() {
            synchronized (file) {
                try { return new String(file.readFully(), StandardCharsets.UTF_8); } catch (IOException e) { return ""; }
            }
        }
        @JavascriptInterface public void save(String t) {
            synchronized (file) {
                FileOutputStream o = null;
                try { o = file.startWrite(); o.write(t.getBytes(StandardCharsets.UTF_8)); file.finishWrite(o); }
                catch (IOException e) { if (o != null) file.failWrite(o); }
            }
        }
        @JavascriptInterface public void copy(String t) {
            runOnUiThread(() -> ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("Печатная машинка", t)));
        }
        @JavascriptInterface public String paste() {
            ClipData c = ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).getPrimaryClip();
            if (c == null || c.getItemCount() == 0) return "";
            CharSequence s = c.getItemAt(0).coerceToText(MainActivity.this);
            return s == null ? "" : s.toString();
        }
        @JavascriptInterface public void share(String t) {
            runOnUiThread(() -> startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, t), null)));
        }
        @JavascriptInterface public void tick() { runOnUiThread(() -> web.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)); }
    }
}

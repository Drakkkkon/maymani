package kz.drakkkkon.bookplus;

import android.app.Activity;
import android.os.Bundle;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** Book Plus Android: окно WebView с экранами из assets/index.html. Запросы к программе на компьютере идут через Java, чтобы не мешали правила браузера (CORS, http). */
public class MainActivity extends Activity {
    private WebView web;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient());
        web.addJavascriptInterface(new Bridge(), "Native");
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    public void onBackPressed() {
        // кнопка «Назад» сначала просит экран вернуться на шаг назад
        web.evaluateJavascript("(window.__back&&window.__back())?'1':'0'", v -> {
            if (!"\"1\"".equals(v)) finish();
        });
    }

    private static String q(String s) {
        StringBuilder o = new StringBuilder("'");
        for (char c : s.toCharArray()) {
            if (c == '\\') o.append("\\\\");
            else if (c == '\'') o.append("\\'");
            else if (c == '\n') o.append("\\n");
            else if (c == '\r') o.append("\\r");
            else if (c == '\u2028') o.append("\\u2028");
            else if (c == '\u2029') o.append("\\u2029");
            else o.append(c);
        }
        return o.append("'").toString();
    }

    private class Bridge {
        @JavascriptInterface
        public String version() { return BuildConfigStub.VERSION; }

        @JavascriptInterface
        public void http(final String id, final String method, final String url, final String body) {
            new Thread(() -> {
                int status = 0;
                String text = "";
                try {
                    HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                    c.setConnectTimeout(5000);
                    c.setReadTimeout(15000);
                    c.setRequestMethod(method);
                    if (body != null && body.length() > 0) {
                        c.setDoOutput(true);
                        c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                        OutputStream os = c.getOutputStream();
                        os.write(body.getBytes("UTF-8"));
                        os.close();
                    }
                    status = c.getResponseCode();
                    InputStream is = status >= 400 ? c.getErrorStream() : c.getInputStream();
                    if (is != null) {
                        ByteArrayOutputStream bo = new ByteArrayOutputStream();
                        byte[] buf = new byte[8192];
                        int n;
                        while ((n = is.read(buf)) > 0) bo.write(buf, 0, n);
                        text = bo.toString("UTF-8");
                    }
                } catch (Exception e) {
                    status = 0;
                    text = String.valueOf(e.getMessage());
                }
                final String js = "window.__cb(" + q(id) + "," + status + "," + q(text) + ")";
                runOnUiThread(() -> web.evaluateJavascript(js, null));
            }).start();
        }
    }
}

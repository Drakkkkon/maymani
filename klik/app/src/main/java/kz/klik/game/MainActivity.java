package kz.klik.game;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Окно игры: хозяйство вокруг экрана — настройки, вход в облако, окна подтверждения, проверка обновлений. */
public class MainActivity extends Activity {
    private final Economy economy = new Economy();
    private GameView game;
    private SharedPreferences prefs;
    private Cloud.Session session;
    private Cloud.Update update;
    private boolean cloudBusy, conflictOpen;

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("klik", 0);
        Store.load(prefs, economy);
        game = new GameView(this, economy, prefs);
        game.th = prefs.getBoolean("dark", false) ? Theme.dark() : Theme.light();
        game.fs = prefs.getFloat("fs", 1f);
        loadSession();
        hideSystemBars();
        setContentView(game);
        checkUpdate(false);
        if (signedIn()) cloudCheckOnStart();
    }

    @Override protected void onPause() {
        super.onPause();
        game.pauseGame();
        if (signedIn()) cloudUpload(false);
    }

    @Override protected void onResume() { super.onResume(); hideSystemBars(); game.resumeGame(); }

    @Override public void onBackPressed() {
        if (game.settings) { game.settings = false; game.invalidate(); } else super.onBackPressed();
    }

    private void hideSystemBars() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    private void say(String text) { game.status = text; game.invalidate(); }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    // ---------------------------------------------------------------- настройки внешнего вида
    void setDark(boolean dark) {
        game.th = dark ? Theme.dark() : Theme.light();
        prefs.edit().putBoolean("dark", dark).apply();
    }

    void setFontScale(float f) {
        game.fs = f;
        prefs.edit().putFloat("fs", f).apply();
    }

    // ---------------------------------------------------------------- версия и обновления
    String versionName() {
        try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionName; } catch (Exception ex) { return "?"; }
    }

    @SuppressWarnings("deprecation")
    private int versionCode() {
        try { PackageInfo i = getPackageManager().getPackageInfo(getPackageName(), 0); return i.versionCode; } catch (Exception ex) { return 0; }
    }

    void checkUpdate(final boolean manual) {
        if (manual) say("Проверяю обновления…");
        new Thread(new Runnable() { public void run() {
            Cloud.Update u = null; String err = null;
            try { u = Cloud.fetchUpdate(); } catch (Cloud.CloudException ex) { err = ex.getMessage(); }
            final Cloud.Update fu = u; final String ferr = err;
            runOnUiThread(new Runnable() { public void run() {
                if (fu != null && fu.versionCode > versionCode() && fu.url.length() > 0) {
                    update = fu;
                    game.updateAvailable = true;
                    game.updateText = "Доступна версия " + fu.version + (fu.notes.isEmpty() ? "" : ": " + fu.notes);
                    if (manual) say("Нашлась новая версия " + fu.version + ".");
                } else {
                    game.updateAvailable = false;
                    if (manual) say(ferr != null ? ferr : "У вас последняя версия.");
                }
                game.invalidate();
            } });
        } }).start();
    }

    void openUpdate() {
        if (update == null) return;
        try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(update.url))); }
        catch (Exception ex) { say("Не удалось открыть ссылку: " + update.url); }
    }

    // ---------------------------------------------------------------- вход и регистрация
    private void loadSession() {
        String uid = prefs.getString("fb_uid", ""), rt = prefs.getString("fb_refresh", "");
        if (uid.isEmpty() || rt.isEmpty()) return;
        session = new Cloud.Session();
        session.uid = uid; session.refreshToken = rt; session.email = prefs.getString("fb_email", "");
    }

    private void saveSession() {
        SharedPreferences.Editor ed = prefs.edit();
        if (session == null) ed.remove("fb_uid").remove("fb_refresh").remove("fb_email").remove("cloud_ts");
        else ed.putString("fb_uid", session.uid).putString("fb_refresh", session.refreshToken).putString("fb_email", session.email);
        ed.apply();
    }

    boolean signedIn() { return session != null; }
    String email() { return session == null ? "" : session.email; }

    void showAuth(final boolean register) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(8), dp(20), 0);
        TextView hint = new TextView(this);
        hint.setText(register ? "Новый аккаунт. Пароль — не меньше 6 символов." : "Тот же аккаунт, что на сайтах.");
        box.addView(hint);
        final EditText mail = new EditText(this);
        mail.setHint("Почта");
        mail.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
        mail.setSingleLine(true);
        box.addView(mail, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        final EditText pass = new EditText(this);
        pass.setHint("Пароль");
        pass.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pass.setSingleLine(true);
        box.addView(pass, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        final AlertDialog d = new AlertDialog.Builder(this)
                .setTitle(register ? "Регистрация" : "Вход")
                .setView(box)
                .setPositiveButton(register ? "Зарегистрироваться" : "Войти", null)
                .setNegativeButton("Отмена", null)
                .create();
        d.show();
        d.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                String em = mail.getText().toString().trim(), pw = pass.getText().toString();
                if (em.isEmpty() || !em.contains("@")) { mail.setError("Введите почту"); return; }
                if (pw.length() < 6) { pass.setError("Не меньше 6 символов"); return; }
                d.dismiss();
                signInWith(em, pw, register);
            }
        });
    }

    private void signInWith(final String email, final String pw, final boolean register) {
        say(register ? "Создаю аккаунт…" : "Вхожу…");
        new Thread(new Runnable() { public void run() {
            Cloud.Session s = null; String err = null;
            try { s = register ? Cloud.signUp(email, pw) : Cloud.signIn(email, pw); }
            catch (Cloud.CloudException ex) { err = ex.getMessage(); }
            final Cloud.Session fs = s; final String ferr = err;
            runOnUiThread(new Runnable() { public void run() {
                if (fs == null) { say(ferr); return; }
                session = fs; saveSession();
                prefs.edit().remove("cloud_ts").apply();
                say("Вы вошли как " + fs.email + ".");
                cloudCheckOnStart();
            } });
        } }).start();
    }

    void signOut() {
        session = null; saveSession();
        game.cloudLine = "";
        say("Вы вышли из аккаунта. Прогресс остался на этом телефоне.");
    }

    // ---------------------------------------------------------------- облако
    private static String stamp(long t) { return new SimpleDateFormat("d MMM, HH:mm", new Locale("ru")).format(new Date(t)); }

    /** При входе и запуске: если в облаке есть более новое или чужое сохранение — спросить; если нет — просто сохранить. */
    private void cloudCheckOnStart() {
        if (cloudBusy) return;
        cloudBusy = true;
        final String local = Store.toJson(economy);
        final long knownTs = prefs.getLong("cloud_ts", 0);
        new Thread(new Runnable() { public void run() {
            Cloud.Remote r = null; String err = null; boolean expired = false;
            try { r = Cloud.read(session); } catch (Cloud.CloudException ex) { err = ex.getMessage(); expired = ex.sessionExpired; }
            final Cloud.Remote fr = r; final String ferr = err; final boolean fexp = expired;
            runOnUiThread(new Runnable() { public void run() {
                cloudBusy = false;
                if (ferr != null) { if (fexp) signOut(); say(ferr); return; }
                if (fr == null) { cloudUpload(true); return; }
                if (fr.updatedAt == knownTs) { cloudUpload(false); return; }
                askConflict(fr, local);
            } });
        } }).start();
    }

    /** Облако и телефон разошлись — пусть решит игрок. */
    private void askConflict(final Cloud.Remote remote, String localJson) {
        if (conflictOpen) return;
        conflictOpen = true;
        String msg = "В облаке (" + stamp(remote.updatedAt) + "): " + Store.summary(remote.json) + ".\n\nНа этом телефоне: "
                + Store.summary(localJson) + ".\n\nКакой прогресс оставить?";
        new AlertDialog.Builder(this).setTitle("Два сохранения").setMessage(msg).setCancelable(false)
                .setPositiveButton("Из облака", new DialogInterface.OnClickListener() { public void onClick(DialogInterface d, int w) {
                    conflictOpen = false; applyRemote(remote);
                } })
                .setNegativeButton("С телефона", new DialogInterface.OnClickListener() { public void onClick(DialogInterface d, int w) {
                    conflictOpen = false; cloudUpload(true);
                } })
                .setNeutralButton("Позже", new DialogInterface.OnClickListener() { public void onClick(DialogInterface d, int w) {
                    conflictOpen = false;
                } })
                .show();
    }

    private void applyRemote(Cloud.Remote remote) {
        if (Store.applyJson(economy, remote.json)) {
            prefs.edit().putLong("cloud_ts", remote.updatedAt).apply();
            Store.save(prefs, economy);
            game.cloudLine = "Загружено из облака: " + stamp(remote.updatedAt);
            say("Прогресс загружен из облака.");
        } else say("Сохранение в облаке повреждено, телефон не изменён.");
    }

    /** Раз в минуту и при сворачивании: тихо сохранить в облако, если там не появилось чужого. */
    void cloudAuto() { cloudUpload(false); }

    /** force = true — перезаписать облако, не проверяя, что там было. */
    private void cloudUpload(final boolean force) {
        if (session == null || cloudBusy) return;
        cloudBusy = true;
        final String json = Store.toJson(economy);
        final long ts = System.currentTimeMillis(), knownTs = prefs.getLong("cloud_ts", 0);
        final Cloud.Session s = session;
        new Thread(new Runnable() { public void run() {
            String err = null; boolean expired = false, changed = false; Cloud.Remote remote = null;
            try {
                long remoteTs = force ? knownTs : Cloud.readUpdatedAt(s);
                if (!force && remoteTs != 0 && remoteTs != knownTs) { changed = true; remote = Cloud.read(s); }
                else Cloud.write(s, json, ts);
            } catch (Cloud.CloudException ex) { err = ex.getMessage(); expired = ex.sessionExpired; }
            final String ferr = err; final boolean fexp = expired, fch = changed; final Cloud.Remote fr = remote;
            runOnUiThread(new Runnable() { public void run() {
                cloudBusy = false;
                saveSession();
                if (ferr != null) { if (fexp) signOut(); game.cloudLine = ferr; game.invalidate(); return; }
                if (fch && fr != null) { askConflict(fr, json); return; }
                prefs.edit().putLong("cloud_ts", ts).apply();
                game.cloudLine = "Сохранено в облако: " + stamp(ts);
                game.invalidate();
            } });
        } }).start();
    }

    void cloudSaveManual() {
        if (cloudBusy) { say("Подождите, облако занято."); return; }
        say("Сохраняю в облако…");
        cloudUpload(false);
    }

    void cloudLoadManual() {
        if (cloudBusy) { say("Подождите, облако занято."); return; }
        cloudBusy = true;
        say("Читаю облако…");
        new Thread(new Runnable() { public void run() {
            Cloud.Remote r = null; String err = null; boolean expired = false;
            try { r = Cloud.read(session); } catch (Cloud.CloudException ex) { err = ex.getMessage(); expired = ex.sessionExpired; }
            final Cloud.Remote fr = r; final String ferr = err; final boolean fexp = expired;
            runOnUiThread(new Runnable() { public void run() {
                cloudBusy = false;
                saveSession();
                if (ferr != null) { if (fexp) signOut(); say(ferr); return; }
                if (fr == null) { say("В облаке пока нет сохранения."); return; }
                new AlertDialog.Builder(MainActivity.this).setTitle("Загрузить из облака?")
                        .setMessage("В облаке (" + stamp(fr.updatedAt) + "): " + Store.summary(fr.json) + ".\n\nНа телефоне: "
                                + Store.summary(Store.toJson(economy)) + ".\n\nПрогресс на телефоне будет заменён.")
                        .setPositiveButton("Загрузить", new DialogInterface.OnClickListener() { public void onClick(DialogInterface d, int w) { applyRemote(fr); } })
                        .setNegativeButton("Отмена", null).show();
            } });
        } }).start();
    }

    // ---------------------------------------------------------------- престиж
    void confirmPrestige() {
        if (!economy.canPrestige()) return;
        final double next = Economy.PRESTIGE_MULT[economy.prestige + 1];
        new AlertDialog.Builder(this).setTitle("Получить престиж?")
                .setMessage("Деньги и уровни всех способностей обнулятся. Доход навсегда станет ×" + GameView.fmtMult(next)
                        + ". Автоулучшения останутся.")
                .setPositiveButton("Получить", new DialogInterface.OnClickListener() { public void onClick(DialogInterface d, int w) {
                    if (economy.doPrestige()) { Store.save(prefs, economy); game.page = 0; game.invalidate(); }
                } })
                .setNegativeButton("Отмена", null).show();
    }
}

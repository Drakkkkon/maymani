package kz.klik.game;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageInfo;
import android.graphics.Canvas;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.os.Vibrator;
import android.provider.Settings;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** Окно игры: хозяйство вокруг экрана — сохранения, настройки, перенос прогресса, вход в облако, окна подтверждения, проверка обновлений. */
public class MainActivity extends Activity {
    private static final int REQ_EXPORT = 1, REQ_IMPORT = 2;
    private final Economy economy = new Economy();
    private GameView game;
    private View head;
    private SharedPreferences prefs;
    private SaveFile files;
    /** Записывает сохранения по очереди вне главного потока, чтобы экран не замирал. */
    private final ExecutorService writer = Executors.newSingleThreadExecutor();
    private JSONObject dev = new JSONObject();
    private boolean dirty;
    private Cloud.Session session;
    private Cloud.Update update;
    /** choice — открыто окно выбора; cloudPaused — игрок отложил выбор, до следующего запуска не спрашиваем и ничего не пишем. */
    private boolean cloudBusy, choice, cloudPaused;
    private CloudSync.State sync;
    /** Прогресс на начало захода и решал ли игрок что-нибудь с тех пор: так отличаем «ничего нового» от своей игры. */
    private String startJson = "";
    private boolean touched;
    private long startT;
    private Sfx sfx;
    private Vibrator vibrator;
    private final Random rnd = new Random();

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        // на телефоне игра вертикальная, на планшете поворачивается свободно
        if (getResources().getConfiguration().smallestScreenWidthDp < 600) setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        prefs = getSharedPreferences("klik", 0);
        applyLanguage();
        Fmt.scientific = prefs.getBoolean("sci", false);
        files = new SaveFile(getFilesDir());
        String note = loadGame();
        game = new GameView(this, economy, prefs);
        int theme = prefs.getInt("theme", prefs.getBoolean("dark", false) ? 1 : 0);
        game.themeId = theme; game.accentId = prefs.getInt("accent", 0);
        game.th = Theme.make(game.themeId, game.accentId);
        // крупный текст из настроек Android работает и здесь, пока игрок не выбрал размер сам
        game.fs = prefs.getFloat("fs", getResources().getConfiguration().fontScale >= 1.15f ? 1.12f : 1f);
        game.animOn = prefs.getBoolean("anim", true);
        game.density = getResources().getDisplayMetrics().density;
        game.soundOn = prefs.getBoolean("sound", true); game.volume = prefs.getInt("volume", 60); game.vibOn = prefs.getBoolean("vib", true);
        game.splitHead = true;
        vibrator = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        game.hasVibration = vibrator != null && vibrator.hasVibrator();
        if (BuildConfig.CLOUD) loadSession();
        if (session != null) economy.flags |= Economy.FLAG_CLOUD;
        if (game.themeId == 1) economy.flags |= Economy.FLAG_NIGHT;
        startJson = Store.toJson(economy);
        head = new View(this) {
            @Override protected void onDraw(Canvas c) {
                long wait = game.drawHead(c);
                removeCallbacks(headFrame);
                if (wait > 0) postDelayed(headFrame, wait);
            }
        };
        FrameLayout root = new FrameLayout(this);
        root.addView(game); root.addView(head);
        setContentView(root);
        new Access(game, head);
        root.setOnApplyWindowInsetsListener((v, in) -> { readInsets(in); return in; });
        fullscreen();
        if (Build.VERSION.SDK_INT >= 33) getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0, this::goBack);
        if (note != null) say(note);
        // звук и сеть не нужны для первого кадра
        game.post(() -> {
            try { sfx = new Sfx(this); } catch (RuntimeException ex) { sfx = null; }
            if (!BuildConfig.CLOUD) return;
            if (System.currentTimeMillis() - prefs.getLong("upd_at", 0) > 12 * 3600000L || prefs.getLong("upd_at", 0) > System.currentTimeMillis()) checkUpdate(false);
        });
    }

    @Override protected void onPause() {
        super.onPause();
        game.pauseGame();
        cloud(false);
        startJson = Store.toJson(economy); touched = false;
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        if (sfx != null) sfx.release();
        writer.shutdown();   // уже поставленные записи завершатся
    }

    @Override protected void onResume() {
        super.onResume(); fullscreen();
        startT = SystemClock.elapsedRealtime();
        game.resumeGame();
        cloud(false);   // вдруг играли на другом устройстве
    }

    /** Для Android 12 и старше; на новых «Назад» приходит через OnBackInvokedDispatcher (см. onCreate). */
    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() { goBack(); }

    private void goBack() {
        if (!game.closeTop()) moveTaskToBack(true);
    }

    @Override public void onWindowFocusChanged(boolean has) { super.onWindowFocusChanged(has); if (has) fullscreen(); }

    @SuppressWarnings("deprecation")
    private void fullscreen() {
        WindowManager.LayoutParams lp = getWindow().getAttributes();
        if (Build.VERSION.SDK_INT >= 28 && lp.layoutInDisplayCutoutMode != WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES) {
            lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(lp);
        }
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) { c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); c.hide(WindowInsets.Type.systemBars()); }
        } else getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    /** Вырез камеры и видимые системные панели (например, в режиме двух окон) не должны закрывать игру. */
    private void readInsets(WindowInsets in) {
        int l = 0, t = 0, r = 0, b = 0;
        if (Build.VERSION.SDK_INT >= 30) {
            Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            l = i.left; t = i.top; r = i.right; b = i.bottom;
        } else if (Build.VERSION.SDK_INT >= 28 && in.getDisplayCutout() != null) {
            l = in.getDisplayCutout().getSafeInsetLeft(); t = in.getDisplayCutout().getSafeInsetTop();
            r = in.getDisplayCutout().getSafeInsetRight(); b = in.getDisplayCutout().getSafeInsetBottom();
        }
        game.padL = l; game.padT = t; game.padR = r; game.padB = b;
        game.redraw();
    }

    /**
     * Следующий кадр. Прежний заказ отменяется: до 2.0 каждое касание добавляло ещё одну бесконечную цепочку перерисовок,
     * и чем дольше шла игра, тем сильнее она грузила процессор.
     */
    void nextFrame(long wait) { game.removeCallbacks(gameFrame); game.postDelayed(gameFrame, wait); }
    private final Runnable gameFrame = () -> game.invalidate(), headFrame = () -> head.invalidate();

    void redrawHead() { if (head != null) head.invalidate(); }

    private void say(String text) { game.toast(text); }

    /** Сообщение внизу экрана вслух, если включена программа чтения с экрана. */
    @SuppressWarnings("deprecation")
    void announce(String text) { if (game != null && game.listen) game.announceForAccessibility(text); }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    /** Выполнить на экране, если окно ещё живо: ответ сети может прийти, когда игру уже закрыли. */
    private void ui(Runnable r) { runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) r.run(); }); }

    // ---------------------------------------------------------------- сохранение
    /** Загружает прогресс: файл, его копии или сохранение версий 0.2–0.4.2. Возвращает сообщение для игрока или null. */
    private String loadGame() {
        boolean[] broken = {false};
        SaveFile.Loaded l = files.load(broken);
        if (l != null) {
            Store.applyJson(economy, l.game); dev = l.dev;
            files.keepCopies(System.currentTimeMillis());
            return files.newer ? NEWER : l.source > 0 ? "Сохранение было повреждено. Восстановлена последняя целая копия." : null;
        }
        if (files.newer) return NEWER;
        if (Store.hasLegacy(prefs)) {
            Store.loadLegacy(prefs, economy);
            try { dev.put("wall", prefs.getLong("time", 0)); } catch (org.json.JSONException ignored) { }
            // старые ключи не трогаем: если вернуться на 0.4.2, прогресс там останется
            return broken[0] ? "Сохранение было повреждено. Восстановлен прогресс версии 0.4.2." : "Прогресс прошлой версии перенесён в «Клик» 2.0";
        }
        return broken[0] ? "Сохранение повреждено, целых копий нет. Игра началась заново." : null;
    }

    private static final String NEWER = "Сохранение сделано более новой версией игры. Оно не тронуто: обновите «Клик».";

    private int bootCount() { return Settings.Global.getInt(getContentResolver(), "boot_count", -1); }

    /** Сколько секунд игра была закрыта (см. SaveFile.awaySeconds). */
    double awaySeconds() {
        return SaveFile.awaySeconds(dev.optLong("wall", 0), dev.optLong("maxWall", 0), dev.optLong("elapsed", 0), dev.optInt("boot", -2),
                System.currentTimeMillis(), SystemClock.elapsedRealtime(), bootCount());
    }

    /** Игрок что-то решил: сохранить при ближайшей возможности. */
    void changed() { touched = true; saveLater(); }

    void saveLater() {
        if (dirty) return;
        dirty = true;
        game.postDelayed(() -> { if (dirty) saveSoon(); }, 700);
        game.redraw();
    }

    void saveSoon() {
        dirty = false;
        final String json = Store.toJson(economy);
        final JSONObject d = new JSONObject();
        try {
            long now = System.currentTimeMillis();
            d.put("wall", now).put("maxWall", SaveFile.maxWall(dev.optLong("maxWall", 0), now)).put("elapsed", SystemClock.elapsedRealtime()).put("boot", bootCount());
        } catch (org.json.JSONException ignored) { }
        dev = d;
        if (!writer.isShutdown()) writer.execute(() -> files.save(json, d));
    }

    /** При сворачивании: система может сразу закрыть игру, поэтому дожидаемся записи. */
    void saveNow() {
        saveSoon();
        try { writer.submit(() -> { }).get(); } catch (Exception ignored) { }
    }

    void exportFile() {
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream")
                .putExtra(Intent.EXTRA_TITLE, "klik-" + new SimpleDateFormat("yyyy-MM-dd-HHmm", Locale.US).format(new Date()) + ".klik");
        try { startActivityForResult(i, REQ_EXPORT); } catch (RuntimeException ex) { say("На этом устройстве нет окна выбора файлов. Скопируйте код."); }
    }

    void importFile() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        try { startActivityForResult(i, REQ_IMPORT); } catch (RuntimeException ex) { say("На этом устройстве нет окна выбора файлов. Вставьте код."); }
    }

    @Override protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (res != RESULT_OK || data == null || data.getData() == null) return;
        Uri u = data.getData();
        try {
            if (req == REQ_EXPORT) {
                OutputStream out = getContentResolver().openOutputStream(u);
                if (out == null) throw new java.io.IOException();
                try { out.write(SaveFile.exportCode(economy).getBytes("UTF-8")); } finally { out.close(); }
                economy.flags |= Economy.FLAG_CLOUD; changed();
                say("Прогресс сохранён в файл");
            } else if (req == REQ_IMPORT) askImport(SaveFile.read(getContentResolver().openInputStream(u)));
        } catch (Exception ex) { say(req == REQ_EXPORT ? "Не удалось записать файл" : "Не удалось прочитать файл"); }
    }

    void copyCode() {
        ClipboardManager c = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        c.setPrimaryClip(ClipData.newPlainText("Klik", SaveFile.exportCode(economy)));
        say("Код скопирован. Сохраните его в заметках или отправьте себе.");
    }

    void pasteCode() {
        ClipboardManager c = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        ClipData d = c.getPrimaryClip();
        CharSequence t = d == null || d.getItemCount() == 0 ? null : d.getItemAt(0).coerceToText(this);
        askImport(t == null || t.length() > 1 << 20 ? null : t.toString());
    }

    void restoreBackup() {
        final String[] file = {SaveFile.BAK, SaveFile.DAY, SaveFile.ALT}, label = {"Прошлый запуск (%s): %s", "Вчера (%s): %s", "До последней замены (%s): %s"};
        final java.util.ArrayList<String> game = new java.util.ArrayList<>(), text = new java.util.ArrayList<>();
        for (int k = 0; k < 3; k++) {
            SaveFile.Loaded l = files.loadBackup(file[k]);
            if (l != null) { game.add(l.game); text.add(L.f(label[k], stamp(files.backupTime(file[k])), Store.summary(l.game))); }
        }
        if (game.isEmpty()) { say("Копий пока нет: они появятся после следующего запуска."); return; }
        new AlertDialog.Builder(this).setTitle(L.t("Какую копию вернуть?"))
                .setItems(text.toArray(new String[0]), (d, w) -> confirmReplace(text.get(w), game.get(w)))
                .setNegativeButton(L.t("Отмена"), null).show();
    }

    private void askImport(String text) {
        String json = SaveFile.importCode(text);
        if (json == null) { say(SaveFile.codeNewer(text) ? "Это сохранение из более новой версии «Клика». Сначала обновите игру." : "Это не сохранение «Клика» или оно повреждено. Прогресс не изменён."); return; }
        confirmReplace(L.f("В файле: %s.", Store.summary(json)), json);
    }

    private void confirmReplace(String what, final String json) {
        new AlertDialog.Builder(this).setTitle(L.t("Загрузить прогресс?"))
                .setMessage(what + "\n\n" + L.f("На этом устройстве: %s.", Store.summary(Store.toJson(economy))) + "\n\n" + L.t("Прогресс здесь будет заменён. Прежний останется в «Вернуть копию»."))
                .setPositiveButton(L.t("Загрузить"), (d, w) -> { if (replaceGame(json, 0)) { touched = true; say("Прогресс загружен"); } }).setNegativeButton(L.t("Отмена"), null).show();
    }

    /** Заменяет прогресс. Прежний остаётся в отдельной копии; без неё замену не начинаем. */
    private boolean replaceGame(String json, double away) {
        saveNow();
        if (!files.keepAlt(Store.toJson(economy))) { say("Не удалось сохранить копию. Прогресс не изменён."); return false; }
        if (!Store.applyJson(economy, json)) { say("Сохранение повреждено, прогресс не изменён."); return false; }
        saveNow(); game.reloaded(away);
        return true;
    }

    // ---------------------------------------------------------------- язык и числа
    /** 0 — как в системе, 1 — русский, 2 — английский. */
    int languagePref() { return prefs.getInt("lang", 0); }

    private void applyLanguage() {
        int l = languagePref();
        String sys = Locale.getDefault().getLanguage();
        // русский — и для стран, где он понятнее английского
        boolean ru = sys.equals("ru") || sys.equals("kk") || sys.equals("be") || sys.equals("uk") || sys.equals("ky");
        L.en = l == 2 || l == 0 && !ru;
    }

    void setLanguage(int i) { prefs.edit().putInt("lang", i).apply(); applyLanguage(); game.redraw(); }
    void setScientific(boolean on) { Fmt.scientific = on; prefs.edit().putBoolean("sci", on).apply(); game.redraw(); }
    void setAnimations(boolean on) { game.animOn = on; prefs.edit().putBoolean("anim", on).apply(); game.redraw(); }
    boolean hasCloud() { return BuildConfig.CLOUD; }

    // ---------------------------------------------------------------- настройки внешнего вида
    void chooseTheme(int t) {
        game.themeId = t;
        game.th = Theme.make(t, game.accentId);
        prefs.edit().putInt("theme", t).apply();
        if (t == 1) { economy.flags |= Economy.FLAG_NIGHT; changed(); }
        game.redraw();
    }

    void setAccent(int a) {
        game.accentId = a;
        game.th = Theme.make(game.themeId, a);
        prefs.edit().putInt("accent", a).apply();
        game.redraw();
    }

    void setFontScale(float f) {
        game.fs = f;
        prefs.edit().putFloat("fs", f).apply();
        game.redraw();
    }

    void setSoundOn(boolean on) {
        game.soundOn = on;
        prefs.edit().putBoolean("sound", on).apply();
        if (on) sfx(GameView.S_SWITCH);
        game.redraw();
    }

    void setVibration(boolean on) {
        game.vibOn = on;
        prefs.edit().putBoolean("vib", on).apply();
        if (on) buzz(30);
        game.redraw();
    }

    void setVolume(int v, boolean persist) {
        game.volume = v;
        if (persist) { prefs.edit().putInt("volume", v).apply(); sfx(GameView.S_TAP); }
    }

    // ---------------------------------------------------------------- звук и вибрация
    private void buzz(long ms) {
        if (vibrator == null || !game.vibOn) return;
        try { vibrator.vibrate(ms); } catch (Exception ignored) { }
    }

    void sfx(int kind) {
        if (sfx != null && game.soundOn && game.volume > 0) sfx.play(kind, game.volume / 100f);
        if (kind == GameView.S_BUY) buzz(12);
        else if (kind == GameView.S_REWARD) buzz(25);
        else if (kind == GameView.S_PRESTIGE) buzz(60);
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
            ui(new Runnable() { public void run() {
                if (ferr == null) prefs.edit().putLong("upd_at", System.currentTimeMillis()).apply();
                if (fu != null && fu.url.startsWith("https://") && fu.versionCode > versionCode() && fu.url.length() > 0) {
                    update = fu;
                    game.updateAvailable = true;
                    game.updateText = L.f("Доступна версия %s", fu.version) + (fu.notes.isEmpty() ? "" : ": " + fu.notes);
                    if (manual) say(L.f("Нашлась новая версия %s", fu.version));
                } else {
                    game.updateAvailable = false;
                    if (manual) say(ferr != null ? ferr : "У вас последняя версия.");
                }
                game.redraw();
            } });
        } }).start();
    }

    void openUpdate() {
        if (update == null) return;
        try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(update.url))); }
        catch (Exception ex) { say(L.f("Не удалось открыть ссылку: %s", update.url)); }
    }

    // ---------------------------------------------------------------- вход и регистрация
    private static final String DEVICE = "Android";

    private void loadSession() {
        String uid = prefs.getString("fb_uid", ""), rt = prefs.getString("fb_refresh", "");
        if (uid.isEmpty() || rt.isEmpty()) return;
        session = new Cloud.Session();
        session.uid = uid; session.refreshToken = rt; session.email = prefs.getString("fb_email", "");
        sync = new CloudSync.State(prefs, uid);
    }

    private void saveSession() {
        SharedPreferences.Editor ed = prefs.edit();
        if (session == null) ed.remove("fb_uid").remove("fb_refresh").remove("fb_email");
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
        hint.setText(L.t(register ? "Новый аккаунт. Пароль — не меньше 6 символов." : "Тот же аккаунт, что на сайтах."));
        box.addView(hint);
        final EditText mail = new EditText(this);
        mail.setHint(L.t("Почта"));
        mail.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
        mail.setSingleLine(true);
        box.addView(mail, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        final EditText pass = new EditText(this);
        pass.setHint(L.t("Пароль"));
        pass.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pass.setSingleLine(true);
        box.addView(pass, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        final AlertDialog d = new AlertDialog.Builder(this)
                .setTitle(L.t(register ? "Регистрация" : "Вход"))
                .setView(box)
                .setPositiveButton(L.t(register ? "Зарегистрироваться" : "Войти"), null)
                .setNegativeButton(L.t("Отмена"), null)
                .create();
        d.show();
        d.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                String em = mail.getText().toString().trim(), pw = pass.getText().toString();
                if (em.isEmpty() || !em.contains("@")) { mail.setError(L.t("Введите почту")); return; }
                if (pw.length() < 6) { pass.setError(L.t("Не меньше 6 символов")); return; }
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
            ui(new Runnable() { public void run() {
                if (fs == null) { say(ferr); return; }
                session = fs; saveSession();
                sync = new CloudSync.State(prefs, fs.uid); cloudPaused = false;
                economy.flags |= Economy.FLAG_CLOUD; saveLater();
                say(L.f("Вы вошли как %s", fs.email));
                cloud(true);
            } });
        } }).start();
    }

    void signOut() {
        session = null; saveSession();
        game.cloudLine = "";
        say("Вы вышли из аккаунта. Прогресс остался на этом устройстве.");
    }

    // ---------------------------------------------------------------- облако
    private static String stamp(long t) { return new SimpleDateFormat("d MMM, HH:mm", L.en ? Locale.ENGLISH : new Locale("ru")).format(new Date(t)); }

    /** Раз в минуту, при сворачивании и возвращении в игру. */
    void cloudAuto() { cloud(false); }

    private boolean fresh() { return economy.bought == 0 && economy.prestige == 0; }

    /** С последнего обмена с облаком здесь ничего не решали: можно продолжить с того места, где остановились на другом устройстве. */
    private boolean clean(String json) {
        return CloudSync.clean(sync, json) || !touched && SystemClock.elapsedRealtime() - startT < 120000 && CloudSync.clean(sync, startJson);
    }

    /** Обмен с облаком: что делать с прогрессом, решает CloudSync. manual — игрок нажал кнопку, поэтому показываем и ошибки. */
    private void cloud(final boolean manual) {
        if (session == null || cloudBusy || choice || cloudPaused && !manual) return;
        final String json = Store.toJson(economy);
        final boolean clean = clean(json), fresh = fresh();
        net(manual, c -> c.sync(json, clean, fresh), r -> cloudResult(r, manual));
    }

    private interface Job { CloudSync.Result run(CloudSync c) throws Cloud.CloudException; }
    private interface Done { void run(CloudSync.Result r); }

    /** Сеть — в фоне, результат — на экране. */
    private void net(final boolean manual, final Job job, final Done done) {
        cloudBusy = true;
        final CloudSync c = new CloudSync(session, sync, DEVICE);
        new Thread(() -> {
            CloudSync.Result r = null; Cloud.CloudException err = null;
            try { r = job.run(c); } catch (Cloud.CloudException ex) { err = ex; }
            final CloudSync.Result fr = r; final Cloud.CloudException fe = err;
            ui(() -> {
                cloudBusy = false;
                if (session == null) return;
                saveSession();
                if (fe != null) {
                    if (fe.sessionExpired) signOut();
                    game.cloudLine = L.t(fe.getMessage());
                    if (manual || fe.sessionExpired) say(fe.getMessage());
                    game.redraw();
                } else done.run(fr);
            });
        }).start();
    }

    private void cloudResult(CloudSync.Result r, boolean manual) {
        if (r == null) return;
        CloudSync.Remote m = r.remote;
        switch (r.kind) {
            case SAVED: case SAME:
                cloudPaused = false;
                game.cloudLine = L.f("Сохранено в облако: %s", stamp(r.at));
                if (manual) say("Прогресс в облаке");
                break;
            case LOADED:
                if (touched && !fresh()) { askChoice(m); break; }   // пока ждали ответа, игрок успел что-то решить
                takeCloud(m); say(m.name.isEmpty() ? L.t("Прогресс загружен из облака.") : L.f("Продолжаем с того места, где вы остановились: %s", m.name));
                break;
            case CONFLICT: askChoice(m); break;
            case BROKEN: askBroken(m); break;
            case NEWER:
                cloudPaused = true; game.cloudLine = L.t("В облаке прогресс более новой версии. Обновите игру.");
                say(game.cloudLine);
        }
        game.redraw();
    }

    private void takeCloud(CloudSync.Remote m) {
        if (!replaceGame(m.json, m.awaySeconds())) return;
        startJson = Store.toJson(economy); touched = false; startT = SystemClock.elapsedRealtime();
        new CloudSync(session, sync, DEVICE).loaded(m, startJson);
        cloudPaused = false;
        game.cloudLine = L.f("Загружено из облака: %s", stamp(m.at));
    }

    /** Две разные истории игры: решает игрок. Обе версии остаются, что бы он ни выбрал. */
    private void askChoice(final CloudSync.Remote m) {
        if (choice) return;
        choice = true;
        String where = m.name.isEmpty() ? stamp(m.at) : m.name + ", " + stamp(m.at);
        String msg = L.f("В облаке (%s): %s.", where, Store.summary(m.json)) + "\n\n" + L.f("На этом устройстве: %s.", Store.summary(Store.toJson(economy)))
                + "\n\n" + L.t("Какой прогресс оставить? Второй не пропадёт: он останется в «Вернуть копию».");
        new AlertDialog.Builder(this).setTitle(L.t("Два сохранения")).setMessage(msg).setCancelable(false)
                .setPositiveButton(L.t("Из облака"), (d, w) -> {
                    choice = false;
                    final String mine = Store.toJson(economy);
                    takeCloud(m); say("Прогресс загружен из облака.");
                    net(false, c -> { c.keepAside(mine); return null; }, this::ignore);
                })
                .setNegativeButton(L.t("С этого устройства"), (d, w) -> { choice = false; keepMine(m); })
                .setNeutralButton(L.t("Позже"), (d, w) -> { choice = false; later("Два сохранения ждут выбора. Нажмите «Сохранить»."); }).show();
    }

    private void askBroken(final CloudSync.Remote m) {
        choice = true;
        new AlertDialog.Builder(this).setTitle(L.t("Сохранение в облаке повреждено")).setCancelable(false)
                .setMessage(L.t("Прогресс на этом устройстве цел. Записать его в облако? Повреждённые данные останутся рядом."))
                .setPositiveButton(L.t("Записать"), (d, w) -> { choice = false; keepMine(m); })
                .setNegativeButton(L.t("Позже"), (d, w) -> { choice = false; later("Сохранение в облаке повреждено. Нажмите «Сохранить»."); }).show();
    }

    private void ignore(CloudSync.Result r) { }
    private void later(String line) { cloudPaused = true; game.cloudLine = L.t(line); game.redraw(); }

    private void keepMine(final CloudSync.Remote m) {
        if (!m.broken) files.keepAlt(m.json);
        final String json = Store.toJson(economy);
        net(true, c -> { CloudSync.Result r = c.replace(m, json); return r != null ? r : c.sync(json, false, false); }, r -> cloudResult(r, true));
    }

    void cloudSaveManual() {
        if (cloudBusy) { say("Подождите, облако занято."); return; }
        say("Сохраняю в облако…");
        cloud(true);
    }

    void cloudLoadManual() {
        if (cloudBusy) { say("Подождите, облако занято."); return; }
        say("Читаю облако…");
        net(true, c -> { CloudSync.Remote m = c.read(); return m == null ? null : new CloudSync.Result(m.fmt > CloudSync.FMT ? CloudSync.Kind.NEWER : m.broken ? CloudSync.Kind.BROKEN : CloudSync.Kind.CONFLICT, m, m.at); },
                r -> { if (r == null) say("В облаке пока нет сохранения."); else cloudResult(r, true); });
    }

    // ---------------------------------------------------------------- престиж
    void confirmPrestige() {
        if (!economy.canPrestige()) return;
        final double next = Economy.prestigeMultAt(economy.prestige + 1);
        final int points = economy.nextPrestigePoints();
        new AlertDialog.Builder(this).setTitle(L.t("Получить престиж?"))
                .setMessage(L.f("Деньги, уровни и выбор перков обнулятся. Доход навсегда станет ×%s, и вы получите %s очков престижа и случайную реликвию. Всё остальное останется.", GameView.fmtMult(next), points))
                .setPositiveButton(L.t("Получить"), (d, w) -> {
                    if (!economy.doPrestige()) return;
                    int relic = economy.dropRelic(rnd);
                    saveNow();
                    String l2 = L.f("Доход навсегда ×%s. Очков престижа: +%s.", GameView.fmtMult(Economy.prestigeMultAt(economy.prestige)), points);
                    if (economy.prestige == Economy.DARK_OPEN_AT) l2 += " " + L.t("Открыта «Тьма».");
                    l2 += " " + (relic >= 0 ? L.f("Найдена реликвия «%s»", L.t(Content.RELIC_NAMES[relic])) + "." : L.t("Все реликвии собраны: +5 очков."));
                    game.celebratePrestige(L.f("Престиж ×%s", GameView.fmtMult(Economy.prestigeMultAt(economy.prestige))), l2);
                })
                .setNegativeButton(L.t("Отмена"), null).show();
    }
}

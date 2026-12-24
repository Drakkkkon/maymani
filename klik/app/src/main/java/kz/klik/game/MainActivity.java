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
import java.util.Locale;
import java.util.Random;

/** Окно игры: хозяйство вокруг экрана — настройки, файлы и буфер обмена, окна подтверждения, звук, проверка обновлений. Прогрессом занимается Keeper. */
public class MainActivity extends Activity implements Keeper.Host {
    private static final int REQ_EXPORT = 1, REQ_IMPORT = 2;
    private final Economy economy = new Economy();
    private GameView game;
    private View head;
    private SharedPreferences prefs;
    /** Прогресс, копии, аккаунт и облако. */
    Keeper keep;
    private Cloud.Update update;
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
        keep = new Keeper(this, economy, new SaveFile(getFilesDir()), prefs);
        String note = keep.load();
        game = new GameView(this, economy, prefs);
        keep.game = game;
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
        if (BuildConfig.CLOUD) keep.loadSession();
        if (game.themeId == 1) economy.flags |= Economy.FLAG_NIGHT;
        keep.begin();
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
        keep.pause();
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        if (sfx != null) sfx.release();
        keep.close();
    }

    @Override protected void onResume() {
        super.onResume(); fullscreen();
        game.resumeGame();
        keep.resume();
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

    public void say(String text) { game.toast(text); }

    /** Сообщение внизу экрана вслух, если включена программа чтения с экрана. */
    @SuppressWarnings("deprecation")
    void announce(String text) { if (game != null && game.listen) game.announceForAccessibility(text); }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    /** Выполнить на экране, если окно ещё живо: ответ сети может прийти, когда игру уже закрыли. */
    public void ui(Runnable r) { runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) r.run(); }); }

    // ---------------------------------------------------------------- окна и время для Keeper
    public void ask(String title, String text, String[] b, boolean canClose, GameView.IntAction then) {
        AlertDialog.Builder d = new AlertDialog.Builder(this).setTitle(title).setMessage(text).setCancelable(canClose)
                .setPositiveButton(b[0], (x, w) -> then.run(0)).setNegativeButton(b[1], (x, w) -> then.run(1));
        if (b.length > 2) d.setNeutralButton(b[2], (x, w) -> then.run(2));
        if (canClose) d.setOnCancelListener(x -> then.run(-1));
        d.show();
    }
    public void pick(String title, String[] items, GameView.IntAction then) {
        new AlertDialog.Builder(this).setTitle(title).setItems(items, (d, w) -> then.run(w)).setNegativeButton(L.t("Отмена"), null).show();
    }
    public void reloaded(double away) { game.reloaded(away); }
    public long elapsed() { return SystemClock.elapsedRealtime(); }
    public int boot() { return Settings.Global.getInt(getContentResolver(), "boot_count", -1); }
    public String device() { return Build.MODEL == null || Build.MODEL.isEmpty() ? "Android" : Build.MODEL.length() > 30 ? Build.MODEL.substring(0, 30) : Build.MODEL; }

    // ---------------------------------------------------------------- перенос прогресса
    void exportFile() {
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream")
                .putExtra(Intent.EXTRA_TITLE, Keeper.fileName());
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
                economy.flags |= Economy.FLAG_CLOUD; keep.saveLater();
                say("Прогресс сохранён в файл");
            } else if (req == REQ_IMPORT) keep.askImport(SaveFile.read(getContentResolver().openInputStream(u)));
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
        keep.askImport(t == null || t.length() > 1 << 20 ? null : t.toString());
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
        if (t == 1) { economy.flags |= Economy.FLAG_NIGHT; keep.saveLater(); }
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
                keep.signIn(em, pw, register);
            }
        });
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
                    keep.changed(); keep.saveNow();
                    String l2 = L.f("Доход навсегда ×%s. Очков престижа: +%s.", GameView.fmtMult(Economy.prestigeMultAt(economy.prestige)), points);
                    if (economy.prestige == Economy.DARK_OPEN_AT) l2 += " " + L.t("Открыта «Тьма».");
                    l2 += " " + (relic >= 0 ? L.f("Найдена реликвия «%s»", L.t(Content.RELIC_NAMES[relic])) + "." : L.t("Все реликвии собраны: +5 очков."));
                    game.celebratePrestige(L.f("Престиж ×%s", GameView.fmtMult(Economy.prestigeMultAt(economy.prestige))), l2);
                })
                .setNegativeButton(L.t("Отмена"), null).show();
    }
}

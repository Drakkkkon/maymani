package kz.klik.game;

import android.content.SharedPreferences;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/**
 * Прогресс игрока: файл на устройстве, копии, замена, вход в аккаунт и обмен с облаком. Один и тот же код в Android и Windows;
 * окна и время каждая программа даёт сама через Host.
 */
final class Keeper {
    interface Host {
        /** Выполнить на экране, если окно ещё живо: ответ сети может прийти, когда игру уже закрыли. */
        void ui(Runnable r);
        void say(String text);
        /** Окно с кнопками: главная, вторая и, если есть, третья. then получает номер кнопки; если окно можно закрыть просто так, приходит −1. */
        void ask(String title, String text, String[] buttons, boolean canClose, GameView.IntAction then);
        /** Выбор из списка. */
        void pick(String title, String[] items, GameView.IntAction then);
        /** Время с включения устройства, мс, и номер включения (−1 — неизвестен). */
        long elapsed();
        int boot();
        String device();
        /** Прогресс заменён целиком; away — сколько секунд прошло с того сохранения. */
        void reloaded(double away);
    }

    final Economy e;
    final SaveFile files;
    private final Host host;
    private final SharedPreferences prefs;
    GameView game;
    /** Записывает сохранения по очереди вне главного потока, чтобы экран не замирал. */
    private final ExecutorService writer = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "save"); t.setDaemon(false); return t; });
    private JSONObject dev = new JSONObject();
    private boolean dirty;
    private long dirtyT;
    private Cloud.Session session;
    private CloudSync.State sync;
    /** choice — открыто окно выбора; paused — игрок отложил выбор, до следующего запуска не спрашиваем и ничего не пишем. */
    private boolean busy, choice, paused;
    /** Прогресс на начало захода и решал ли игрок что-нибудь с тех пор: так отличаем «ничего нового» от своей игры. */
    private String startJson = "";
    private boolean touched;
    private long startT;

    Keeper(Host host, Economy e, SaveFile files, SharedPreferences prefs) { this.host = host; this.e = e; this.files = files; this.prefs = prefs; }

    // ---------------------------------------------------------------- файл
    private static final String NEWER = "Сохранение сделано более новой версией игры. Оно не тронуто: обновите «Клик».";

    /** Загружает прогресс: файл, его копии или сохранение версий до 2.0. Возвращает сообщение для игрока или null. */
    String load() {
        boolean[] broken = {false};
        SaveFile.Loaded l = files.load(broken);
        if (l != null) {
            Store.applyJson(e, l.game); dev = l.dev;
            files.keepCopies(System.currentTimeMillis());
            return files.newer ? NEWER : l.source > 0 ? "Сохранение было повреждено. Восстановлена последняя целая копия." : null;
        }
        if (files.newer) return NEWER;
        if (Store.hasLegacy(prefs)) {
            Store.loadLegacy(prefs, e);
            try { dev.put("wall", prefs.getLong("time", 0)); } catch (org.json.JSONException ignored) { }
            // старые ключи не трогаем: если вернуться на 0.4.2, прогресс там останется
            return broken[0] ? "Сохранение было повреждено. Восстановлен прогресс версии 0.4.2." : "Прогресс прошлой версии перенесён в «Клик» 2.0";
        }
        return broken[0] ? "Сохранение повреждено, целых копий нет. Игра началась заново." : null;
    }

    /** Прогресс загружен и настройки применены: запомнить, с чего начинаем. */
    void begin() { startJson = Store.toJson(e); touched = false; startT = host.elapsed(); }

    /** Сколько секунд игра была закрыта (см. SaveFile.awaySeconds). */
    double awaySeconds() {
        return SaveFile.awaySeconds(dev.optLong("wall", 0), dev.optLong("maxWall", 0), dev.optLong("elapsed", 0), dev.optInt("boot", -2), System.currentTimeMillis(), host.elapsed(), host.boot());
    }

    /** Игрок что-то решил: сохранить при ближайшей возможности. */
    void changed() { touched = true; saveLater(); game.redraw(); }

    void saveLater() { if (!dirty) { dirty = true; dirtyT = host.elapsed(); } }
    /** Вызывается на каждом кадре: важное записываем меньше чем через секунду, остальное — раз в десять секунд. */
    void frame() { if (dirty && host.elapsed() - dirtyT > 700) saveSoon(); }

    void saveSoon() {
        dirty = false;
        final String json = Store.toJson(e);
        final JSONObject d = new JSONObject();
        try {
            long now = System.currentTimeMillis();
            d.put("wall", now).put("maxWall", SaveFile.maxWall(dev.optLong("maxWall", 0), now)).put("elapsed", host.elapsed()).put("boot", host.boot());
        } catch (org.json.JSONException ignored) { }
        dev = d;
        if (!writer.isShutdown()) writer.execute(() -> files.save(json, d));
    }

    /** При сворачивании: система может сразу закрыть игру, поэтому дожидаемся записи. */
    void saveNow() {
        saveSoon();
        try { writer.submit(() -> { }).get(); } catch (Exception ignored) { }
    }

    /** Игра свёрнута или закрывается: запись уже сделана, отправляем в облако. */
    void pause() { cloud(false); begin(); }
    /** Игра снова на экране: вдруг тем временем играли на другом устройстве. */
    void resume() { startT = host.elapsed(); cloud(false); }
    void close() { writer.shutdown(); }   // уже поставленные записи завершатся

    // ---------------------------------------------------------------- перенос и копии
    static String stamp(long t) { return new SimpleDateFormat("d MMM, HH:mm", L.en ? Locale.ENGLISH : new Locale("ru")).format(new Date(t)); }
    static String fileName() { return "klik-" + new SimpleDateFormat("yyyy-MM-dd-HHmm", Locale.US).format(new Date()) + ".klik"; }

    void restoreBackup() {
        final String[] file = {SaveFile.BAK, SaveFile.DAY, SaveFile.ALT}, label = {"Прошлый запуск (%s): %s", "Вчера (%s): %s", "До последней замены (%s): %s"};
        final ArrayList<String> json = new ArrayList<>(), text = new ArrayList<>();
        for (int k = 0; k < 3; k++) {
            SaveFile.Loaded l = files.loadBackup(file[k]);
            if (l != null) { json.add(l.game); text.add(L.f(label[k], stamp(files.backupTime(file[k])), Store.summary(l.game))); }
        }
        if (json.isEmpty()) { host.say("Копий пока нет: они появятся после следующего запуска."); return; }
        host.pick(L.t("Какую копию вернуть?"), text.toArray(new String[0]), i -> confirmReplace(text.get(i), json.get(i)));
    }

    /** Код или содержимое файла, которые дал игрок. */
    void askImport(String text) {
        String json = SaveFile.importCode(text);
        if (json == null) { host.say(SaveFile.codeNewer(text) ? "Это сохранение из более новой версии «Клика». Сначала обновите игру." : "Это не сохранение «Клика» или оно повреждено. Прогресс не изменён."); return; }
        confirmReplace(L.f("В файле: %s.", Store.summary(json)), json);
    }

    private void confirmReplace(String what, final String json) {
        host.ask(L.t("Загрузить прогресс?"), what + "\n\n" + here() + "\n\n" + L.t("Прогресс здесь будет заменён. Прежний останется в «Вернуть копию»."),
                new String[]{L.t("Загрузить"), L.t("Отмена")}, true, i -> { if (i == 0 && replace(json, 0)) { touched = true; host.say("Прогресс загружен"); } });
    }

    private String here() { return L.f("На этом устройстве: %s.", Store.summary(Store.toJson(e))); }

    /** Заменяет прогресс. Прежний остаётся в отдельной копии; без неё замену не начинаем. */
    private boolean replace(String json, double away) {
        saveNow();
        if (!files.keepAlt(Store.toJson(e))) { host.say("Не удалось сохранить копию. Прогресс не изменён."); return false; }
        if (!Store.applyJson(e, json)) { host.say("Сохранение повреждено, прогресс не изменён."); return false; }
        saveNow(); host.reloaded(away);
        return true;
    }

    // ---------------------------------------------------------------- аккаунт
    boolean signedIn() { return session != null; }
    String email() { return session == null ? "" : session.email; }

    void loadSession() {
        String uid = prefs.getString("fb_uid", ""), rt = prefs.getString("fb_refresh", "");
        if (uid.isEmpty() || rt.isEmpty()) return;
        session = new Cloud.Session();
        session.uid = uid; session.refreshToken = rt; session.email = prefs.getString("fb_email", "");
        sync = new CloudSync.State(prefs, uid);
        e.flags |= Economy.FLAG_CLOUD;
    }

    private void saveSession() {
        SharedPreferences.Editor ed = prefs.edit();
        if (session == null) ed.remove("fb_uid").remove("fb_refresh").remove("fb_email");
        else ed.putString("fb_uid", session.uid).putString("fb_refresh", session.refreshToken).putString("fb_email", session.email);
        ed.apply();
    }

    void signIn(final String email, final String pw, final boolean register) {
        host.say(register ? "Создаю аккаунт…" : "Вхожу…");
        new Thread(() -> {
            Cloud.Session s = null; String err = null;
            try { s = register ? Cloud.signUp(email, pw) : Cloud.signIn(email, pw); } catch (Cloud.CloudException ex) { err = ex.getMessage(); }
            final Cloud.Session fs = s; final String ferr = err;
            host.ui(() -> {
                if (fs == null) { host.say(ferr); return; }
                session = fs; saveSession();
                sync = new CloudSync.State(prefs, fs.uid); paused = false;
                e.flags |= Economy.FLAG_CLOUD; saveLater();
                host.say(L.f("Вы вошли как %s", fs.email));
                cloud(true);
            });
        }).start();
    }

    void signOut() {
        session = null; saveSession();
        line("");
        host.say("Вы вышли из аккаунта. Прогресс остался на этом устройстве.");
    }

    // ---------------------------------------------------------------- облако
    private void line(String s) { game.cloudLine = L.t(s); game.redraw(); }
    private boolean fresh() { return e.bought == 0 && e.prestige == 0; }

    /** С последнего обмена с облаком здесь ничего не решали: можно продолжить с того места, где остановились на другом устройстве. */
    private boolean clean(String json) {
        return CloudSync.clean(sync, json) || !touched && host.elapsed() - startT < 120000 && CloudSync.clean(sync, startJson);
    }

    /** Обмен с облаком: что делать с прогрессом, решает CloudSync. manual — игрок нажал кнопку, поэтому показываем и ошибки. */
    void cloud(final boolean manual) {
        if (session == null || busy || choice || paused && !manual) return;
        final String json = Store.toJson(e);
        final boolean clean = clean(json), fresh = fresh();
        net(manual, c -> c.sync(json, clean, fresh), r -> result(r, manual));
    }

    /** Закрытие программы: последняя отправка, не дольше ms. Вопросы, если они есть, зададим при следующем запуске. */
    void lastCloud(long ms) {
        if (session == null || paused || choice) return;
        final String json = Store.toJson(e); final boolean clean = clean(json);
        final CloudSync c = new CloudSync(session, sync, host.device());
        Thread t = new Thread(() -> { try { if (!clean) c.sync(json, false, false); } catch (Cloud.CloudException ignored) { } });
        t.setDaemon(true); t.start();
        try { t.join(ms); } catch (InterruptedException ignored) { }
    }

    private interface Job { CloudSync.Result run(CloudSync c) throws Cloud.CloudException; }
    private interface Done { void run(CloudSync.Result r); }

    /** Сеть — в фоне, результат — на экране. */
    private void net(final boolean manual, final Job job, final Done done) {
        busy = true;
        final CloudSync c = new CloudSync(session, sync, host.device());
        new Thread(() -> {
            CloudSync.Result r = null; Cloud.CloudException err = null;
            try { r = job.run(c); } catch (Cloud.CloudException ex) { err = ex; }
            final CloudSync.Result fr = r; final Cloud.CloudException fe = err;
            host.ui(() -> {
                busy = false;
                if (session == null) return;
                saveSession();
                if (fe == null) { done.run(fr); return; }
                if (fe.sessionExpired) signOut();
                line(fe.getMessage());
                if (manual || fe.sessionExpired) host.say(fe.getMessage());
            });
        }).start();
    }

    private void result(CloudSync.Result r, boolean manual) {
        if (r == null) return;
        CloudSync.Remote m = r.remote;
        switch (r.kind) {
            case SAVED: case SAME:
                paused = false;
                line(L.f("Сохранено в облако: %s", stamp(r.at)));
                if (manual) host.say("Прогресс в облаке");
                break;
            case LOADED:
                if (touched && !fresh()) { askChoice(m); break; }   // пока ждали ответа, игрок успел что-то решить
                if (take(m)) host.say(m.name.isEmpty() ? "Прогресс загружен из облака." : L.f("Продолжаем с того места, где вы остановились: %s", m.name));
                break;
            case CONFLICT: askChoice(m); break;
            case BROKEN: askBroken(m); break;
            case NEWER: later("В облаке прогресс более новой версии. Обновите игру."); host.say(game.cloudLine);
        }
    }

    private boolean take(CloudSync.Remote m) {
        if (!replace(m.json, m.awaySeconds())) return false;
        begin();
        new CloudSync(session, sync, host.device()).loaded(m, startJson);
        paused = false;
        line(L.f("Загружено из облака: %s", stamp(m.at)));
        return true;
    }

    /** Две разные истории игры: решает игрок. Обе версии остаются, что бы он ни выбрал. */
    private void askChoice(final CloudSync.Remote m) {
        if (choice) return;
        choice = true;
        String where = m.name.isEmpty() ? stamp(m.at) : m.name + ", " + stamp(m.at);
        host.ask(L.t("Два сохранения"), L.f("В облаке (%s): %s.", where, Store.summary(m.json)) + "\n\n" + here() + "\n\n" + L.t("Какой прогресс оставить? Второй не пропадёт: он останется в «Вернуть копию»."),
                new String[]{L.t("Из облака"), L.t("С этого устройства"), L.t("Позже")}, false, i -> {
                    choice = false;
                    if (i == 0) {
                        final String mine = Store.toJson(e);
                        if (!take(m)) return;
                        host.say("Прогресс загружен из облака.");
                        net(false, c -> { c.keepAside(mine); return null; }, r -> { });
                    } else if (i == 1) keepMine(m);
                    else later("Два сохранения ждут выбора. Нажмите «Сохранить».");
                });
    }

    private void askBroken(final CloudSync.Remote m) {
        if (choice) return;
        choice = true;
        host.ask(L.t("Сохранение в облаке повреждено"), L.t("Прогресс на этом устройстве цел. Записать его в облако? Повреждённые данные останутся рядом."),
                new String[]{L.t("Записать"), L.t("Позже")}, false, i -> { choice = false; if (i == 0) keepMine(m); else later("Сохранение в облаке повреждено. Нажмите «Сохранить»."); });
    }

    private void later(String text) { paused = true; line(text); }

    private void keepMine(final CloudSync.Remote m) {
        if (!m.broken) files.keepAlt(m.json);
        final String json = Store.toJson(e);
        net(true, c -> { CloudSync.Result r = c.replace(m, json); return r != null ? r : c.sync(json, false, false); }, r -> result(r, true));
    }

    void cloudSaveManual() {
        if (busy) { host.say("Подождите, облако занято."); return; }
        host.say("Сохраняю в облако…");
        cloud(true);
    }

    void cloudLoadManual() {
        if (busy) { host.say("Подождите, облако занято."); return; }
        host.say("Читаю облако…");
        net(true, CloudSync::look, r -> { if (r == null) host.say("В облаке пока нет сохранения."); else result(r, true); });
    }
}

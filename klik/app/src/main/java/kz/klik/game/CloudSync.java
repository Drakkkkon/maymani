package kz.klik.game;

import android.content.SharedPreferences;
import java.util.UUID;
import org.json.JSONObject;

/**
 * Правила облачных сохранений 2.0, общие для Android и Windows. Без экрана: решение возвращается как Result, а окна показывает MainActivity.
 *
 * Старый формат (0.2–0.4.2) лежит в apps/klik, новый — в apps/klik2. Старые версии не знают про klik2 и испортить его не могут,
 * а 2.0 только читает klik и никогда туда не пишет.
 *   klik2/cur        — текущее сохранение: формат, ревизия, устройство, номер отправки, время сервера, контрольная сумма, прогресс
 *   klik2/orig1      — нетронутая копия сохранения старого формата; пишется один раз
 *   klik2/alt/<кто>  — версия, от которой игрок отказался при выборе
 * Каждая запись проверяет метку ETag: если другое устройство успело записать раньше, база откажет, и мы перечитаем данные.
 * Время нигде не решает, чьё сохранение важнее. Уровни и деньги двух сохранений никогда не смешиваются.
 */
final class CloudSync {
    static final int FMT = 2;
    private static final String OLD = "klik", CUR = "klik2/cur", ORIG = "klik2/orig1", ALT = "klik2/alt/";

    /** SAVED — записали; SAME — менять нечего; LOADED — на этом устройстве ничего нового, взять из облака; CONFLICT — выбирает игрок; NEWER — сохранение от более новой игры; BROKEN — в облаке повреждённые данные. */
    enum Kind { SAVED, SAME, LOADED, CONFLICT, NEWER, BROKEN }

    static final class Remote {
        /** at — когда сохранено, now — когда прочитано; оба по часам сервера, перевод часов на устройстве на них не влияет. */
        int fmt = 1; long rev, at, now; String dev = "", name = "", op = "", json = "", etag = "", raw = "";
        /** Сохранение старого формата из apps/klik. */
        boolean legacy;
        boolean broken;
        /** Сколько секунд прошло с этого сохранения: за них положен доход в отсутствие. */
        double awaySeconds() { return at <= 0 ? 0 : Math.max(0, (now - at) / 1000.0); }
    }

    static final class Result {
        final Kind kind; final Remote remote; final long at;
        Result(Kind kind, Remote remote, long at) { this.kind = kind; this.remote = remote; this.at = at; }
    }

    /** Что это устройство знает об облаке. Лежит в настройках, в резервную копию Android не попадает: у двух телефонов не будет одного номера. */
    static final class State {
        String uid = "", op = "", etag = "", pend = "", local = "";
        long rev, oldAt;
        final String dev;
        private final SharedPreferences pr;

        State(SharedPreferences pr, String uid) {
            this.pr = pr; this.uid = uid;
            String d = pr.getString("dev_id", "");
            if (d.isEmpty()) { d = UUID.randomUUID().toString().substring(0, 13); pr.edit().putString("dev_id", d).apply(); }
            dev = d;
            // cloud_ts писали версии до beta2: по нему узнаём, что старое сохранение в облаке отправило это же устройство
            oldAt = pr.getLong("cloud_ts", 0);
            if (!pr.getString("cs_uid", "").equals(uid)) return;
            rev = pr.getLong("cs_rev", 0); op = pr.getString("cs_op", ""); etag = pr.getString("cs_etag", "");
            pend = pr.getString("cs_pend", ""); local = pr.getString("cs_local", "");
        }

        void save() {
            pr.edit().putString("cs_uid", uid).putLong("cs_rev", rev).putString("cs_op", op).putString("cs_etag", etag)
                    .putString("cs_pend", pend).putString("cs_local", local).putLong("cloud_ts", oldAt).apply();
        }
    }

    private final Cloud.Session s;
    private final State st;
    private final String name;
    CloudSync(Cloud.Session s, State st, String name) { this.s = s; this.st = st; this.name = name; }

    /** Совпадает ли прогресс на устройстве с тем, что было при последнем обмене с облаком. */
    static boolean clean(State st, String localJson) { return !st.local.isEmpty() && st.local.equals(SaveFile.crc(localJson)); }

    /**
     * Один обмен с облаком.
     * clean — с последнего обмена на устройстве ничего не решали, поэтому более свежую ревизию можно взять без вопросов;
     * fresh — игра здесь только что установлена и терять нечего.
     */
    Result sync(String json, boolean clean, boolean fresh) throws Cloud.CloudException {
        // обычный случай: облако не менялось с нашей прошлой записи, хватает одного запроса
        if (st.rev > 0 && !st.etag.isEmpty() && st.pend.isEmpty() && !clean(st, json)) {
            Result r = write(json, st.rev + 1, st.etag);
            if (r != null) return r;
        }
        for (int attempt = 0; attempt < 4; attempt++) {
            Remote r = read();
            if (r == null) {
                Result m = first(json, fresh);
                if (m != null) return m;
                continue;
            }
            if (r.fmt > FMT) return new Result(Kind.NEWER, r, r.at);
            if (r.broken) return new Result(Kind.BROKEN, r, r.at);
            if (!st.pend.isEmpty() && r.op.equals(st.pend)) {   // прошлая отправка дошла, а ответ потерялся
                st.rev = r.rev; st.op = r.op; st.etag = r.etag; st.pend = ""; st.save();
            }
            boolean known = r.rev == st.rev && r.op.equals(st.op);
            if (known) {
                st.etag = r.etag;
                if (clean(st, json)) { st.save(); return new Result(Kind.SAME, r, r.at); }
                Result w = write(json, r.rev + 1, r.etag);
                if (w != null) return w;
                continue;
            }
            return new Result(clean || fresh ? Kind.LOADED : Kind.CONFLICT, r, r.at);
        }
        throw new Cloud.CloudException("Облако занято другим устройством. Попробуйте ещё раз.", false);
    }

    /** В новом месте пусто: переносим старое сохранение, если оно есть. null — место успели занять, начать сначала. */
    private Result first(String json, boolean fresh) throws Cloud.CloudException {
        Remote old = st.rev > 0 ? null : readOld();   // уже переносили — второй раз не спрашиваем
        if (old != null) {
            backup(old.raw);
            if (!old.broken && old.at != st.oldAt) return new Result(fresh ? Kind.LOADED : Kind.CONFLICT, old, old.at);
        }
        return write(json, 1, Cloud.EMPTY);
    }

    /** Прогресс из облака уже применён и сохранён на устройстве: запомнить, на чём остановились. localJson — как его записывает это устройство. */
    void loaded(Remote r, String localJson) {
        if (r.legacy) { st.rev = 0; st.op = ""; st.etag = ""; st.local = ""; st.oldAt = r.at; }   // дальше уйдёт в новое место первой ревизией
        else { st.rev = r.rev; st.op = r.op; st.etag = r.etag; st.local = SaveFile.crc(localJson); }
        st.pend = ""; st.save();
    }

    /** Выбрано облако: версию с устройства складываем рядом. */
    void keepAside(String localJson) throws Cloud.CloudException { aside(st.dev, wrap(localJson, 0, "").toString()); }

    /** Выбрано устройство: облачную версию складываем рядом и только потом заменяем. null — облако за это время снова изменилось, спросить ещё раз. */
    Result replace(Remote r, String json) throws Cloud.CloudException {
        aside(r.broken ? "broken" : r.dev.isEmpty() ? "cloud" : r.dev, r.raw);
        if (r.legacy) { st.oldAt = r.at; st.save(); return write(json, 1, Cloud.EMPTY); }
        return write(json, r.rev + 1, r.etag);
    }

    /** Игрок сам попросил показать, что лежит в облаке. null — пусто. */
    Result look() throws Cloud.CloudException {
        Remote r = read();
        if (r == null) r = readOld();
        return r == null ? null : new Result(r.fmt > FMT ? Kind.NEWER : r.broken ? Kind.BROKEN : Kind.CONFLICT, r, r.at);
    }

    // ---------------------------------------------------------------- чтение и запись
    private Result write(String json, long rev, String etag) throws Cloud.CloudException {
        String op = UUID.randomUUID().toString().substring(0, 18);
        st.pend = op; st.save();   // запоминаем до отправки: если ответ потеряется, узнаем свою запись
        Cloud.Reply r = Cloud.put(s, CUR, wrap(json, rev, op).toString(), etag);
        if (r.code == 412) { st.etag = ""; st.save(); return null; }   // pend не стираем: система сама повторяет запрос при обрыве, и отказ мог прийти на повтор уже принятой записи
        st.rev = rev; st.op = op; st.etag = r.etag; st.pend = ""; st.local = SaveFile.crc(json); st.save();
        long at = System.currentTimeMillis();
        try { at = new JSONObject(r.text).optLong("at", at); } catch (org.json.JSONException ignored) { }
        return new Result(Kind.SAVED, null, at);
    }

    private JSONObject wrap(String json, long rev, String op) {
        try {
            return new JSONObject().put("fmt", FMT).put("rev", rev).put("dev", st.dev).put("name", name).put("op", op)
                    .put("at", new JSONObject().put(".sv", "timestamp")).put("sum", SaveFile.crc(json)).put("json", json);
        } catch (org.json.JSONException ex) { throw new IllegalStateException(ex); }
    }

    Remote read() throws Cloud.CloudException {
        Cloud.Reply a = Cloud.get(s, CUR);
        if (empty(a.text)) return null;
        Remote r = new Remote(); r.raw = a.text; r.etag = a.etag; r.now = a.now;
        try {
            JSONObject o = new JSONObject(a.text);
            r.fmt = o.getInt("fmt"); r.rev = o.getLong("rev"); r.at = o.optLong("at", 0);
            r.dev = o.optString("dev", "").replaceAll("[^0-9a-zA-Z-]", ""); r.name = o.optString("name", ""); r.op = o.optString("op", ""); r.json = o.optString("json", "");
            if (r.fmt <= FMT) r.broken = !SaveFile.crc(r.json).equals(o.optString("sum", "")) || !Store.applyJson(new Economy(), r.json);
            if (Store.newer(r.json)) { r.fmt = FMT + 1; r.broken = false; }
        } catch (org.json.JSONException ex) { r.broken = true; r.fmt = FMT; }
        return r;
    }

    private Remote readOld() throws Cloud.CloudException {
        Cloud.Reply a = Cloud.get(s, OLD);
        if (empty(a.text)) return null;
        Remote r = new Remote(); r.legacy = true; r.raw = a.text; r.etag = a.etag; r.now = a.now;
        try {
            JSONObject o = new JSONObject(a.text);
            r.json = o.optString("json", ""); r.at = o.optLong("updatedAt", 0);
            r.broken = !Store.applyJson(new Economy(), r.json);
        } catch (org.json.JSONException ex) { r.broken = true; }
        return r;
    }

    /** Копия старого сохранения. Пишется, только если её ещё нет; без копии перенос не продолжаем. */
    private void backup(String raw) throws Cloud.CloudException {
        Cloud.Reply r = Cloud.get(s, ORIG);
        if (empty(r.text)) Cloud.put(s, ORIG, raw, Cloud.EMPTY);
    }

    private void aside(String who, String raw) throws Cloud.CloudException { Cloud.put(s, ALT + who, raw, null); }

    private static boolean empty(String t) { t = t.trim(); return t.isEmpty() || t.equals("null"); }
}

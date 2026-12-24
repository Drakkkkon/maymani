package kz.klik.game;

import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Состояние игры в виде JSON: этот же текст лежит в файле сохранения (SaveFile), в облаке и в коде экспорта.
 * Версии 0.1–0.4.2 хранили прогресс россыпью ключей в SharedPreferences: loadLegacy читает их и переводит на баланс 2.0.
 */
final class Store {
    private Store() {}

    /** Версия записи. У сохранений до 2.0 её нет. */
    static final int VER = 2;

    static boolean hasLegacy(SharedPreferences pr) { return pr.getLong("time", 0) != 0; }

    static void loadLegacy(SharedPreferences pr, Economy e) {
        e.money = sane(Double.longBitsToDouble(pr.getLong("money", Double.doubleToLongBits(Economy.START_MONEY))));
        for (int i = 0; i < Economy.ALL; i++) e.levels[i] = clamp(pr.getInt("l" + i, 0));
        for (int i = 0; i < Economy.COUNT; i++) {
            e.autoOwned[i] = pr.getBoolean("ao" + i, false);
            e.autoOn[i] = pr.getBoolean("af" + i, true);
        }
        e.prestige = Math.max(0, Math.min(Economy.PRESTIGE_MAX, pr.getInt("prestige", 0)));
        e.pts = Math.max(0, pr.getInt("pts", 0));
        for (int k = 0; k < 4; k++) e.shop[k] = Math.max(0, Math.min(Content.SHOP_MAX[k], pr.getInt("shop" + k, 0)));
        e.relicOwned = pr.getInt("relics", 0) & ((1 << Content.RELICS) - 1);
        for (int s = 0; s < 3; s++) e.equip[s] = pr.getInt("eq" + s, -1);
        fixEquip(e);
        e.figDone = pr.getInt("fig", 0) & 31;
        e.achClaimed = pr.getInt("ach", 0);
        e.flags = pr.getInt("flags", 0);
        e.bought = Math.max(0, Double.longBitsToDouble(pr.getLong("bought", 0)));
        e.maxMoney = Math.max(e.money, sane(Double.longBitsToDouble(pr.getLong("maxm", Double.doubleToLongBits(e.money)))));
        e.bestLevel = clamp(pr.getInt("best", 0));
        e.dayStreak = Math.max(0, Math.min(7, pr.getInt("streak", 0)));
        e.lastDay = pr.getLong("lastday", -1000);
        e.buyCount = Math.max(0, pr.getInt("bc", 0));
        e.school = Math.max(-1, Math.min(2, pr.getInt("school", -1)));
        e.world = Math.max(0, Math.min(3, pr.getInt("world", 0)));
        for (int k = 0; k < 4; k++) e.gems[k] = Math.max(0, Math.min(99, pr.getInt("gem" + k, 0)));
        for (int s = 0; s < 3; s++) {
            int t = pr.getInt("ft" + s, -1);
            e.furType[s] = t >= 0 && t < 4 ? t : -1;
            e.furLeft[s] = furnace(t, pr.getLong("fe" + s, 0));
            e.petLvl[s] = Math.max(1, Math.min(10, pr.getInt("pl" + s, 1)));
            e.petXp[s] = Math.max(0, Double.longBitsToDouble(pr.getLong("px" + s, 0)));
        }
        for (int i = 0; i < Economy.COUNT; i++) e.brk[i] = Math.max(0, Math.min(Economy.BRK_MAX, pr.getInt("bk" + i, 0)));
        e.trial = Math.max(-1, Math.min(Economy.TRIALS - 1, pr.getInt("trial", -1)));
        e.trialDone = pr.getInt("td", 0) & ((1 << Economy.TRIALS) - 1);
        for (int i = 0; i < Economy.ALL; i++) e.levels[i] = Math.min(e.levels[i], e.cap(i));
        e.chapRead = pr.getInt("chap", 0);
        e.seen = pr.getLong("seen", 1L) | 1L;
        e.skin = pr.getInt("skin", 0);
        if (!e.skinOpen(e.skin)) e.skin = 0;
        if (!e.worldOpen(e.world)) e.world = 0;
        fromOldBalance(e);
    }

    /**
     * Перевод прогресса на баланс 2.0. Уровни и всё собранное остаются; деньги пересчитываются так, чтобы их хватало
     * на столько же секунд дохода, сколько и раньше.
     */
    static void fromOldBalance(Economy e) {
        double was = 0, now = 0;
        for (int i = 0; i < Economy.ALL; i++) {
            int l = e.levels[i];
            if (l == 0) continue;
            double old = i < Economy.COUNT ? Math.pow(2.1, i) : 1e12 * Math.pow(3, i - Economy.COUNT);
            for (int m : new int[]{10, 25, 50, 100, 250, 500, 600, 700, 800}) if (l >= m) old *= 2;
            was += l * old;
            now += e.plainRate(i);
        }
        double k = was > 0 ? now / was : 1;
        e.money = sane(e.money * k);
        e.maxMoney = Math.max(e.money, sane(e.maxMoney * k));
        if (e.playSeconds == 0) e.playSeconds = Math.min(e.bought * 2, 36000);   // раньше время не считалось: осторожная оценка
        long today = System.currentTimeMillis() / 86400000L;
        if (e.lastDay > today + 1) e.lastDay = today;
    }

    static String toJson(Economy e) {
        try {
            JSONObject o = new JSONObject();
            o.put("ver", VER);
            o.put("money", sane(e.money));
            o.put("prestige", e.prestige);
            JSONArray lv = new JSONArray(), dk = new JSONArray(), ao = new JSONArray(), af = new JSONArray(), sh = new JSONArray(), eq = new JSONArray();
            for (int i = 0; i < Economy.COUNT; i++) { lv.put(e.levels[i]); ao.put(e.autoOwned[i] ? 1 : 0); af.put(e.autoOn[i] ? 1 : 0); }
            for (int j = 0; j < Economy.DARK; j++) dk.put(e.levels[Economy.COUNT + j]);
            for (int k = 0; k < e.shop.length; k++) sh.put(e.shop[k]);
            for (int s = 0; s < 3; s++) eq.put(e.equip[s]);
            o.put("levels", lv); o.put("dark", dk); o.put("autoOwned", ao); o.put("autoOn", af);
            o.put("pts", e.pts); o.put("shop", sh); o.put("relics", e.relicOwned); o.put("equip", eq);
            o.put("fig", e.figDone); o.put("ach", e.achClaimed); o.put("flags", e.flags);
            o.put("bought", e.bought); o.put("maxMoney", sane(e.maxMoney)); o.put("best", e.bestLevel);
            o.put("streak", e.dayStreak); o.put("lastDay", e.lastDay); o.put("bc", e.buyCount);
            o.put("school", e.school); o.put("world", e.world); o.put("chap", e.chapRead); o.put("seen", e.seen); o.put("skin", e.skin);
            JSONArray gm = new JSONArray(), ft = new JSONArray(), fe = new JSONArray(), pl = new JSONArray(), px = new JSONArray();
            for (int k = 0; k < 4; k++) gm.put(e.gems[k]);
            for (int s = 0; s < 3; s++) { ft.put(e.furType[s]); fe.put(Math.round(e.furLeft[s])); pl.put(e.petLvl[s]); px.put(e.petXp[s]); }
            JSONArray bk = new JSONArray();
            for (int i = 0; i < Economy.COUNT; i++) bk.put(e.brk[i]);
            o.put("brk", bk); o.put("trial", e.trial); o.put("trialDone", e.trialDone);
            o.put("gems", gm); o.put("furType", ft); o.put("furLeft", fe); o.put("gifts", Math.round(e.gifts * 1000) / 1000.0); o.put("petLvl", pl); o.put("petXp", px);
            JSONArray pk = new JSONArray(), bf = new JSONArray();
            for (int x : e.perkPick) pk.put(x);
            for (double x : e.buff) bf.put(Math.round(x * 10) / 10.0);
            JSONArray pl2 = new JSONArray(); for (int x : e.perkLast) pl2.put(x);
            o.put("perkPick", pk); o.put("perkLast", pl2); o.put("prep", e.prep); o.put("autoMode", e.autoMode);
            o.put("guest", e.guest); o.put("guestIn", Math.round(e.guestIn)); o.put("guestsMet", e.guestsMet);
            o.put("buff", bf); o.put("buffGroup", e.buffGroup); o.put("rehearsal", sane(e.rehearsal));
            o.put("play", Math.round(e.playSeconds)); o.put("run", Math.round(e.runSeconds));
            o.put("hist", history(e.history));
            return o.toString();
        } catch (Exception ex) { return "{}"; }
    }

    /** Применяет снимок (файл, облако, импорт). Возвращает false, если снимок повреждён: тогда игра не меняется. Подходят и снимки 0.2–0.4.2. */
    static boolean applyJson(Economy to, String json) {
        Economy e = new Economy();
        if (!read(e, json)) return false;
        to.copyFrom(e);
        return true;
    }

    /** Снимок сделан более новой версией игры. Такой не загружаем и не перезаписываем: часть прогресса пропала бы. */
    static boolean newer(String json) {
        try { return new JSONObject(json).optInt("ver", 1) > VER; } catch (Exception ex) { return false; }
    }

    /** До beta2 печь помнила время окончания по часам телефона. */
    private static double furnace(int type, long end) {
        return type < 0 || type >= 4 ? 0 : Math.max(0, Math.min(Economy.GEM_SEC[type], (end - System.currentTimeMillis()) / 1000.0));
    }

    private static boolean read(Economy e, String json) {
        try {
            JSONObject o = new JSONObject(json);
            if (o.optInt("ver", 1) > VER) return false;
            JSONArray lv = o.getJSONArray("levels");
            if (lv.length() != Economy.COUNT) return false;
            JSONArray ao = o.optJSONArray("autoOwned"), af = o.optJSONArray("autoOn"), dk = o.optJSONArray("dark");
            JSONArray sh = o.optJSONArray("shop"), eq = o.optJSONArray("equip");
            double money = sane(o.getDouble("money"));
            e.money = money;
            e.prestige = Math.max(0, Math.min(100000, o.optInt("prestige", 0)));
            for (int i = 0; i < Economy.COUNT; i++) {
                e.levels[i] = clamp(lv.getInt(i));
                e.autoOwned[i] = ao != null && ao.optInt(i, 0) == 1;
                e.autoOn[i] = af == null || af.optInt(i, 1) == 1;
            }
            for (int j = 0; j < Economy.DARK; j++) e.levels[Economy.COUNT + j] = dk == null ? 0 : clamp(dk.optInt(j, 0));
            e.pts = Math.max(0, o.optInt("pts", 0));
            for (int k = 0; k < e.shop.length; k++) e.shop[k] = sh == null ? 0 : Math.max(0, Math.min(Content.SHOP_MAX[k], sh.optInt(k, 0)));
            e.relicOwned = o.optInt("relics", 0) & ((1 << Content.RELICS) - 1);
            for (int s = 0; s < 3; s++) e.equip[s] = eq == null ? -1 : eq.optInt(s, -1);
            fixEquip(e);
            e.figDone = o.optInt("fig", 0) & 31;
            e.achClaimed = o.optInt("ach", 0);
            e.flags = o.optInt("flags", 0);
            e.bought = num(o.optDouble("bought", 0));
            e.maxMoney = Math.max(money, sane(o.optDouble("maxMoney", money)));
            e.bestLevel = clamp(o.optInt("best", 0));
            e.dayStreak = Math.max(0, Math.min(7, o.optInt("streak", 0)));
            e.lastDay = o.optLong("lastDay", -1000);
            e.buyCount = Math.max(0, o.optInt("bc", 0));
            e.school = Math.max(-1, Math.min(2, o.optInt("school", -1)));
            e.world = Math.max(0, Math.min(3, o.optInt("world", 0)));
            e.chapRead = o.optInt("chap", 0);
            e.seen = o.optLong("seen", 1L) | 1L;
            e.skin = o.optInt("skin", 0);
            JSONArray gm = o.optJSONArray("gems"), ft = o.optJSONArray("furType"), fe = o.optJSONArray("furEnd"), fl = o.optJSONArray("furLeft"), pl = o.optJSONArray("petLvl"), px = o.optJSONArray("petXp");
            for (int k = 0; k < 4; k++) e.gems[k] = gm == null ? 0 : Math.max(0, Math.min(99, gm.optInt(k, 0)));
            for (int s = 0; s < 3; s++) {
                int t = ft == null ? -1 : ft.optInt(s, -1);
                e.furType[s] = t >= 0 && t < 4 ? t : -1;
                e.furLeft[s] = fl != null ? Math.min(3600, num(fl.optDouble(s, 0))) : furnace(t, fe == null ? 0 : fe.optLong(s, 0));
                e.petLvl[s] = pl == null ? 1 : Math.max(1, Math.min(10, pl.optInt(s, 1)));
                e.petXp[s] = px == null ? 0 : num(px.optDouble(s, 0));
            }
            JSONArray bk = o.optJSONArray("brk");
            for (int i = 0; i < Economy.COUNT; i++) e.brk[i] = bk == null ? 0 : Math.max(0, Math.min(Economy.BRK_MAX, bk.optInt(i, 0)));
            e.trial = Math.max(-1, Math.min(Economy.TRIALS - 1, o.optInt("trial", -1)));
            e.trialDone = o.optInt("trialDone", 0) & ((1 << Economy.TRIALS) - 1);
            for (int i = 0; i < Economy.ALL; i++) e.levels[i] = Math.min(e.levels[i], e.cap(i));
            if (!e.skinOpen(e.skin)) e.skin = 0;
            if (!e.worldOpen(e.world)) e.world = 0;
            if (o.optInt("ver", 1) < 2) { fromOldBalance(e); return true; }
            JSONArray pk = o.optJSONArray("perkPick"), bf = o.optJSONArray("buff");
            JSONArray last = o.optJSONArray("perkLast");
            for (int k = 0; k < Economy.PERKS; k++) { e.perkPick[k] = pk == null ? 0 : range(pk.optInt(k, 0), 0, 2); e.perkLast[k] = last == null ? 0 : range(last.optInt(k, 0), 0, 2); }
            for (int k = 0; k < Economy.BUFFS; k++) e.buff[k] = bf == null ? 0 : Math.max(0, Math.min(3600, num(bf.optDouble(k, 0))));
            e.prep = o.optBoolean("prep", false) && e.trial < 0;
            e.autoMode = range(o.optInt("autoMode", 0), 0, 1);
            e.guest = range(o.optInt("guest", -1), -1, Content.GUESTS - 1);
            e.guestIn = Math.max(0, Math.min(3600, num(o.optDouble("guestIn", 240))));
            e.guestsMet = Math.max(0, o.optInt("guestsMet", 0));
            e.buffGroup = range(o.optInt("buffGroup", 0), 0, 4);
            e.rehearsal = num(o.optDouble("rehearsal", 0));
            e.playSeconds = Math.max(0, num(o.optDouble("play", 0)));
            e.gifts = Math.max(-1, Math.min(Economy.GIFTS_MAX, o.optDouble("gifts", Economy.GIFTS_MAX)));
            if (Double.isNaN(e.gifts)) e.gifts = 0;
            // до beta2 длительность забега не записывалась: берём время игры в нём
            e.runSeconds = Math.max(0, num(o.optDouble("run", -1) < 0 ? e.playSeconds - (o.optJSONObject("hist") == null ? 0 : o.optJSONObject("hist").optDouble("start", 0)) : o.optDouble("run", 0)));
            history(e.history, o.optJSONObject("hist"));
            return true;
        } catch (Exception ex) { return false; }
    }

    private static JSONObject history(History h) throws org.json.JSONException {
        JSONArray t = new JSONArray(), v = new JSONArray(), r = new JSONArray();
        for (int i = 0; i < h.n; i++) { t.put(Math.round(h.at[i])); v.put(Math.round(h.val[i] * 100)); }
        for (int i = 0; i < h.runs; i++) r.put(Math.round(h.run[i]));
        return new JSONObject().put("t", t).put("v", v).put("runs", r).put("log", log(h)).put("start", Math.round(h.runStart)).put("earned", num(h.totalEarned)).put("max", num(h.maxIncome));
    }

    private static JSONArray log(History h) {
        JSONArray a = new JSONArray();
        for (int i = 0; i < h.events; i++) a.put(h.evType[i]).put(h.evArg[i]).put(Math.round(h.evAt[i]));
        return a;
    }

    private static void history(History h, JSONObject o) {
        h.n = 0; h.runs = 0; h.events = 0;
        if (o == null) return;
        JSONArray t = o.optJSONArray("t"), v = o.optJSONArray("v"), r = o.optJSONArray("runs");
        if (t != null && v != null) for (int i = 0; i < Math.min(History.LIMIT, Math.min(t.length(), v.length())); i++) {
            h.at[h.n] = (float) num(t.optDouble(i, 0)); h.val[h.n] = (float) Math.min(300, num(v.optDouble(i, 0)) / 100); h.n++;
        }
        if (r != null) for (int i = 0; i < Math.min(History.RUNS, r.length()); i++) h.run[h.runs++] = (float) num(r.optDouble(i, 0));
        JSONArray l = o.optJSONArray("log");
        if (l != null) for (int i = 0; i + 2 < l.length() && h.events < History.EV_LIMIT; i += 3) {
            int type = l.optInt(i, -1), arg = l.optInt(i + 1, -1);
            if (Report.known(type, arg)) h.note(type, arg, num(l.optDouble(i + 2, 0)));
        }
        h.runStart = num(o.optDouble("start", 0)); h.totalEarned = num(o.optDouble("earned", 0)); h.maxIncome = num(o.optDouble("max", 0));
    }

    /** Надеты могут быть только свои реликвии, не повторяясь и не больше открытых слотов. */
    private static void fixEquip(Economy e) {
        for (int s = 0; s < 3; s++) {
            int r = e.equip[s];
            boolean bad = r < 0 || r >= Content.RELICS || !e.owns(r) || s >= e.slots();
            for (int t = 0; t < s && !bad; t++) if (e.equip[t] == r) bad = true;
            if (bad) e.equip[s] = -1;
        }
    }

    /** Короткое описание снимка: по нему игрок узнаёт свой прогресс в окнах выбора. */
    static String summary(String json) {
        Economy e = new Economy();
        if (!read(e, json)) return L.t("нет данных");
        return L.f("престижей %s, уровней всего %s, рекорд денег %s, время в игре %s", e.prestige, Fmt.group(e.total()), Fmt.num(e.maxMoney), Fmt.time(e.playSeconds));
    }

    private static int range(int v, int lo, int hi) { return Math.max(lo, Math.min(hi, v)); }
    private static double num(double d) { return Double.isNaN(d) || Double.isInfinite(d) || d < 0 ? 0 : Math.min(d, 1e300); }
    private static int clamp(int l) { return Math.max(0, Math.min(Economy.ABS_MAX, l)); }

    private static double sane(double d) {
        if (Double.isNaN(d) || d < 0) return Economy.START_MONEY;
        return Math.min(d, 1e300);
    }
}

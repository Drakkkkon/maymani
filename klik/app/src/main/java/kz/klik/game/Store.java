package kz.klik.game;

import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;

/** Сохранение игры: на телефоне (SharedPreferences «klik») и в виде JSON для облака. Настройки вида и звука — только на телефоне. */
final class Store {
    private Store() {}

    static void load(SharedPreferences pr, Economy e) {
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
    }

    static void save(SharedPreferences pr, Economy e) {
        SharedPreferences.Editor ed = pr.edit()
                .putLong("money", Double.doubleToLongBits(e.money))
                .putLong("time", System.currentTimeMillis())
                .putInt("prestige", e.prestige)
                .putInt("pts", e.pts)
                .putInt("relics", e.relicOwned)
                .putInt("fig", e.figDone).putInt("ach", e.achClaimed).putInt("flags", e.flags)
                .putLong("bought", Double.doubleToLongBits(e.bought))
                .putLong("maxm", Double.doubleToLongBits(e.maxMoney))
                .putInt("best", e.bestLevel).putInt("streak", e.dayStreak).putLong("lastday", e.lastDay).putInt("bc", e.buyCount);
        for (int k = 0; k < 4; k++) ed.putInt("shop" + k, e.shop[k]);
        for (int s = 0; s < 3; s++) ed.putInt("eq" + s, e.equip[s]);
        for (int i = 0; i < Economy.ALL; i++) ed.putInt("l" + i, e.levels[i]);
        for (int i = 0; i < Economy.COUNT; i++) { ed.putBoolean("ao" + i, e.autoOwned[i]); ed.putBoolean("af" + i, e.autoOn[i]); }
        ed.apply();
    }

    static String toJson(Economy e) {
        try {
            JSONObject o = new JSONObject();
            o.put("money", sane(e.money));
            o.put("prestige", e.prestige);
            JSONArray lv = new JSONArray(), dk = new JSONArray(), ao = new JSONArray(), af = new JSONArray(), sh = new JSONArray(), eq = new JSONArray();
            for (int i = 0; i < Economy.COUNT; i++) { lv.put(e.levels[i]); ao.put(e.autoOwned[i] ? 1 : 0); af.put(e.autoOn[i] ? 1 : 0); }
            for (int j = 0; j < Economy.DARK; j++) dk.put(e.levels[Economy.COUNT + j]);
            for (int k = 0; k < 4; k++) sh.put(e.shop[k]);
            for (int s = 0; s < 3; s++) eq.put(e.equip[s]);
            o.put("levels", lv); o.put("dark", dk); o.put("autoOwned", ao); o.put("autoOn", af);
            o.put("pts", e.pts); o.put("shop", sh); o.put("relics", e.relicOwned); o.put("equip", eq);
            o.put("fig", e.figDone); o.put("ach", e.achClaimed); o.put("flags", e.flags);
            o.put("bought", e.bought); o.put("maxMoney", sane(e.maxMoney)); o.put("best", e.bestLevel);
            o.put("streak", e.dayStreak); o.put("lastDay", e.lastDay); o.put("bc", e.buyCount);
            return o.toString();
        } catch (Exception ex) { return "{}"; }
    }

    /** Применяет снимок из облака. Возвращает false, если снимок повреждён (тогда игра не меняется). Снимки версии 0.2 тоже подходят. */
    static boolean applyJson(Economy e, String json) {
        try {
            JSONObject o = new JSONObject(json);
            JSONArray lv = o.getJSONArray("levels");
            if (lv.length() != Economy.COUNT) return false;
            JSONArray ao = o.optJSONArray("autoOwned"), af = o.optJSONArray("autoOn"), dk = o.optJSONArray("dark");
            JSONArray sh = o.optJSONArray("shop"), eq = o.optJSONArray("equip");
            double money = sane(o.getDouble("money"));
            e.money = money;
            e.prestige = Math.max(0, Math.min(Economy.PRESTIGE_MAX, o.optInt("prestige", 0)));
            for (int i = 0; i < Economy.COUNT; i++) {
                e.levels[i] = clamp(lv.getInt(i));
                e.autoOwned[i] = ao != null && ao.optInt(i, 0) == 1;
                e.autoOn[i] = af == null || af.optInt(i, 1) == 1;
            }
            for (int j = 0; j < Economy.DARK; j++) e.levels[Economy.COUNT + j] = dk == null ? 0 : clamp(dk.optInt(j, 0));
            e.pts = Math.max(0, o.optInt("pts", 0));
            for (int k = 0; k < 4; k++) e.shop[k] = sh == null ? 0 : Math.max(0, Math.min(Content.SHOP_MAX[k], sh.optInt(k, 0)));
            e.relicOwned = o.optInt("relics", 0) & ((1 << Content.RELICS) - 1);
            for (int s = 0; s < 3; s++) e.equip[s] = eq == null ? -1 : eq.optInt(s, -1);
            fixEquip(e);
            e.figDone = o.optInt("fig", 0) & 31;
            e.achClaimed = o.optInt("ach", 0);
            e.flags = o.optInt("flags", 0);
            e.bought = Math.max(0, o.optDouble("bought", 0));
            e.maxMoney = Math.max(money, sane(o.optDouble("maxMoney", money)));
            e.bestLevel = clamp(o.optInt("best", 0));
            e.dayStreak = Math.max(0, Math.min(7, o.optInt("streak", 0)));
            e.lastDay = o.optLong("lastDay", -1000);
            e.buyCount = Math.max(0, o.optInt("bc", 0));
            return true;
        } catch (Exception ex) { return false; }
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

    /** Короткое описание снимка для окна выбора «облако или устройство». */
    static String summary(String json) {
        try {
            JSONObject o = new JSONObject(json);
            JSONArray lv = o.getJSONArray("levels");
            int total = 0; for (int i = 0; i < lv.length(); i++) total += lv.getInt(i);
            int pr = o.optInt("prestige", 0);
            return "престиж " + pr + " из " + Economy.PRESTIGE_MAX + ", уровней всего " + total;
        } catch (Exception ex) { return "нет данных"; }
    }

    private static int clamp(int l) { return Math.max(0, Math.min(Economy.MAX_LEVEL, l)); }

    private static double sane(double d) {
        if (Double.isNaN(d) || d < 0) return Economy.START_MONEY;
        return Math.min(d, 1e300);
    }
}

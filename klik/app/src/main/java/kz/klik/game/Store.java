package kz.klik.game;

import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;

/** Сохранение игры: на телефоне (SharedPreferences «klik») и в виде JSON для облака. */
final class Store {
    private Store() {}

    static void load(SharedPreferences pr, Economy e) {
        e.money = sane(Double.longBitsToDouble(pr.getLong("money", Double.doubleToLongBits(Economy.START_MONEY))));
        for (int i = 0; i < Economy.COUNT; i++) {
            e.levels[i] = clamp(pr.getInt("l" + i, 0));
            e.autoOwned[i] = pr.getBoolean("ao" + i, false);
            e.autoOn[i] = pr.getBoolean("af" + i, true);
        }
        e.prestige = Math.max(0, Math.min(Economy.PRESTIGE_MAX, pr.getInt("prestige", 0)));
    }

    static void save(SharedPreferences pr, Economy e) {
        SharedPreferences.Editor ed = pr.edit()
                .putLong("money", Double.doubleToLongBits(e.money))
                .putLong("time", System.currentTimeMillis())
                .putInt("prestige", e.prestige);
        for (int i = 0; i < Economy.COUNT; i++) {
            ed.putInt("l" + i, e.levels[i]);
            ed.putBoolean("ao" + i, e.autoOwned[i]);
            ed.putBoolean("af" + i, e.autoOn[i]);
        }
        ed.apply();
    }

    static String toJson(Economy e) {
        try {
            JSONObject o = new JSONObject();
            o.put("money", sane(e.money));
            o.put("prestige", e.prestige);
            JSONArray lv = new JSONArray(), ao = new JSONArray(), af = new JSONArray();
            for (int i = 0; i < Economy.COUNT; i++) { lv.put(e.levels[i]); ao.put(e.autoOwned[i] ? 1 : 0); af.put(e.autoOn[i] ? 1 : 0); }
            o.put("levels", lv); o.put("autoOwned", ao); o.put("autoOn", af);
            return o.toString();
        } catch (Exception ex) { return "{}"; }
    }

    /** Применяет снимок из облака. Возвращает false, если снимок повреждён (тогда игра не меняется). */
    static boolean applyJson(Economy e, String json) {
        try {
            JSONObject o = new JSONObject(json);
            JSONArray lv = o.getJSONArray("levels");
            if (lv.length() != Economy.COUNT) return false;
            JSONArray ao = o.optJSONArray("autoOwned"), af = o.optJSONArray("autoOn");
            double money = sane(o.getDouble("money"));
            int prestige = Math.max(0, Math.min(Economy.PRESTIGE_MAX, o.optInt("prestige", 0)));
            e.money = money; e.prestige = prestige;
            for (int i = 0; i < Economy.COUNT; i++) {
                e.levels[i] = clamp(lv.getInt(i));
                e.autoOwned[i] = ao != null && ao.optInt(i, 0) == 1;
                e.autoOn[i] = af == null || af.optInt(i, 1) == 1;
            }
            return true;
        } catch (Exception ex) { return false; }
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

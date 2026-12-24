package kz.klik.game;

import java.util.HashMap;

/**
 * Перевод. Ключ — русский текст из кода, перевод лежит в En.java. Так русские тексты остаются рядом с тем местом, где они нужны.
 * L.t("Настройки") — строка; L.f("накопить %s", x) — строка с подстановками.
 */
final class L {
    private L() {}

    static boolean en = false;
    private static HashMap<String, String> map;

    static String t(String ru) {
        if (!en || ru == null || ru.isEmpty()) return ru;
        if (map == null) { map = new HashMap<>(En.TEXT.length); for (int i = 0; i + 1 < En.TEXT.length; i += 2) map.put(En.TEXT[i], En.TEXT[i + 1]); }
        String s = map.get(ru);
        return s == null ? ru : s;
    }

    static String f(String ru, Object... a) {
        String s = t(ru);
        StringBuilder b = new StringBuilder(s.length() + 16);
        int k = 0, i = 0, j;
        while ((j = s.indexOf("%s", i)) >= 0) { b.append(s, i, j).append(k < a.length ? a[k++] : ""); i = j + 2; }
        return b.append(s, i, s.length()).toString();
    }
}

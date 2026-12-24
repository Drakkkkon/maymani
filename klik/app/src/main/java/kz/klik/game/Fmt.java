package kz.klik.game;

/** Запись чисел: 12 345 · 1,23 млн · 4,56 трлн … до дециллионов, дальше 1,23e40. Без String.format: он заметно нагружал каждый кадр. */
final class Fmt {
    private Fmt() {}

    /** Научная запись (1,23e15) вместо слов — выбирается в настройках. */
    static boolean scientific = false;
    private static final String[] RU = {"млн", "млрд", "трлн", "квдрлн", "квнтлн", "скстлн", "сптлн", "октлн", "нонлн", "дцлн"};
    private static final String[] EN = {"M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc"};

    static String num(double x) {
        if (Double.isNaN(x) || x < 0) x = 0;
        if (Double.isInfinite(x)) return "∞";
        if (x < 999999.5) return group(Math.round(x));
        int e3 = (int) Math.floor(Math.log10(x) / 3);
        double q = x / Math.pow(10, 3 * e3);
        if (q >= 999.5) { q /= 1000; e3++; } else if (q < 1) { q *= 1000; e3--; }
        if (scientific || e3 - 2 >= RU.length) {
            int e = (int) Math.floor(Math.log10(x));
            double m = x / Math.pow(10, e);
            if (m >= 9.995) { m /= 10; e++; } else if (m < 1) { m *= 10; e--; }
            return dec(m, 2) + "e" + e;
        }
        return dec(q, q >= 99.95 ? 0 : q >= 9.995 ? 1 : 2) + (L.en ? "" : " ") + (L.en ? EN : RU)[e3 - 2];
    }

    static String group(long v) {
        String s = Long.toString(v);
        if (s.length() <= 3) return s;
        StringBuilder b = new StringBuilder(s.length() + 4);
        for (int i = 0; i < s.length(); i++) { if (i > 0 && (s.length() - i) % 3 == 0) b.append(L.en ? ',' : ' '); b.append(s.charAt(i)); }
        return b.toString();
    }

    /** Число с d знаками после запятой (d от 0 до 2). */
    static String dec(double v, int d) {
        int k = d == 0 ? 1 : d == 1 ? 10 : 100;
        long n = Math.round(v * k);
        if (d == 0) return Long.toString(n);
        long f = n % k;
        return n / k + (L.en ? "." : ",") + (d == 2 && f < 10 ? "0" : "") + f;
    }

    /** Множитель: 2 · 1,5 · 1,15. */
    static String mult(double m) {
        String s = dec(m, 2);
        int e = s.length();
        while (s.charAt(e - 1) == '0') e--;
        char c = s.charAt(e - 1);
        if (c == ',' || c == '.') e--;
        return s.substring(0, e);
    }

    static String time(double sec) {
        long s = (long) sec, d = s / 86400, h = (s % 86400) / 3600, m = (s % 3600) / 60;
        if (d > 0) return L.f("%s д %s ч", d, h);
        if (h > 0) return L.f("%s ч %s мин", h, m);
        return L.f("%s мин", Math.max(1, m));
    }

    static String clock(long sec) {
        sec = Math.max(0, sec);
        long h = sec / 3600, m = (sec % 3600) / 60, s = sec % 60;
        return h > 0 ? h + ":" + (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s : m + ":" + (s < 10 ? "0" : "") + s;
    }
}

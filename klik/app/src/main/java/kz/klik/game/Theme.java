package kz.klik.game;

/** Цвета оформления: три темы (Тихий свет, Ночной чертёж, Бумага и чернила) и пять цветов акцента. */
final class Theme {
    final boolean dark;
    final int bg, card, border, ink, muted, track;
    final int accent, onAccent, offBg, gold, scrim;
    int tile, soft, softText, navActive, danger, offText;
    /** Тема «Windows 95» (только для Windows-версии): плоские цвета, объёмные рамки. */
    boolean retro;
    int season, titleA, titleB, bar, desk, ball;

    private Theme(boolean dark, int bg, int card, int border, int ink, int muted, int off, int onAccent, int accent, int gold, int scrim) {
        this.dark = dark; this.bg = bg; this.card = card; this.border = border; this.ink = ink; this.muted = muted;
        this.offBg = off; this.track = off; this.offText = muted; this.onAccent = onAccent; this.accent = accent; this.gold = gold; this.scrim = scrim;
        this.tile = mix(card, ink, 0.06f);
        this.soft = mix(card, accent, 0.14f);
        this.softText = mix(ink, accent, 0.78f);
        this.navActive = this.soft;
        this.danger = 0xffE5484D;
    }

    static final int[] ACCENT_LIGHT = {0xff2F5BEA, 0xff0B7F62, 0xff6D45E0, 0xffB45309, 0xffC2255C};
    static final int[] ACCENT_DARK = {0xff7C9BFF, 0xff4FE0B0, 0xffA98BFF, 0xffFFB45C, 0xffFF8FB4};

    /** theme: 0 светлая, 1 ночная, 2 бумага; accent: 0–4. */
    static Theme make(int theme, int accent) {
        int a = Math.max(0, Math.min(4, accent));
        if (theme == 1) return new Theme(true, 0xff0B1220, 0xff131D31, 0xff24324D, 0xffE7EEFB, 0xff9DABC6, 0xff1B2842, 0xff0B1220, ACCENT_DARK[a], 0xffFFC266, 0xb3020510);
        if (theme == 3) return win95(seasonNow());
        if (theme == 2) return new Theme(false, 0xffF3EBDD, 0xffFBF6EA, 0xffDDD0B8, 0xff2A2118, 0xff65563F, 0xffE8DCC5, 0xffFFFFFF, ACCENT_LIGHT[a], 0xff7A4E00, 0x8c1E1408);
        return new Theme(false, 0xffF5F7FB, 0xffFFFFFF, 0xffE1E7F0, 0xff16213A, 0xff55637A, 0xffE5EAF3, 0xffFFFFFF, ACCENT_LIGHT[a], 0xff8A5A00, 0x8c0A1022);
    }

    // ---- сезонные схемы темы «Windows 95»: 0 классическая, 1 зима, 2 весна, 3 лето, 4 осень, 5 Хэллоуин
    static final String[] SEASON_NAMES = {"Классика", "Зима", "Весна", "Лето", "Осень", "Хэллоуин"};
    private static final int[] SEASON_SEL = {0xff000080, 0xff0B5A3A, 0xff2A7A2A, 0xff0060C0, 0xff803000, 0xff602000};
    private static final int[] SEASON_DESK = {0xff008080, 0xff0B3D2E, 0xff3C7A3C, 0xff2A8AC0, 0xff6B4A1E, 0xff150A1C};
    private static final int[] SEASON_BALL = {0xff0000F0, 0xffD02020, 0xff20A040, 0xffE0A010, 0xffD06010, 0xffE07010};
    private static final int[] SEASON_BAR = {0xff000080, 0xffB01E1E, 0xff2A7A2A, 0xff0060C0, 0xffB05000, 0xffC05000};
    private static final int[] SEASON_TA = {0xff000080, 0xff9E1414, 0xff2A7A2A, 0xff0060C0, 0xff803000, 0xff201020};
    private static final int[] SEASON_TB = {0xff1084D0, 0xff0B5A3A, 0xff80D080, 0xff40A0E0, 0xffC08020, 0xffC05000};
    /** -1 — по дате, 0..5 — выбранная схема. Задаётся Windows-версией при запуске и в настройках. */
    static int seasonPref = -1;

    /** Схема по сегодняшней дате: Хэллоуин 25–31 октября, зима с 1 декабря по 10 января, весна, лето, осень. */
    static int seasonByDate() {
        java.util.Calendar c = java.util.Calendar.getInstance();
        int m = c.get(java.util.Calendar.MONTH) + 1, d = c.get(java.util.Calendar.DAY_OF_MONTH);
        if (m == 10 && d >= 25) return 5;
        if (m == 12 || (m == 1 && d <= 10)) return 1;
        if (m >= 3 && m <= 5) return 2;
        if (m >= 6 && m <= 8) return 3;
        if (m >= 9 && m <= 11) return 4;
        return 0;
    }

    static int seasonNow() { return seasonPref >= 0 && seasonPref < SEASON_NAMES.length ? seasonPref : seasonByDate(); }

    static Theme win95(int season) {
        int sn = Math.max(0, Math.min(SEASON_NAMES.length - 1, season));
        Theme t = new Theme(false, 0xffC0C0C0, 0xffFFFFFF, 0xff808080, 0xff000000, 0xff404040, 0xffC0C0C0, 0xffFFFFFF, SEASON_SEL[sn], 0xff806000, 0x8c000000);
        t.tile = 0xffFFFFFF; t.soft = 0xffFFFFFF; t.softText = 0xff000000; t.navActive = SEASON_SEL[sn]; t.danger = 0xffD01010; t.offText = 0xff808080;
        t.retro = true; t.season = sn; t.desk = SEASON_DESK[sn]; t.ball = SEASON_BALL[sn]; t.titleA = SEASON_TA[sn]; t.titleB = SEASON_TB[sn]; t.bar = SEASON_BAR[sn];
        return t;
    }

    /** Фиолетовый «остров» страницы «Тьма». */
    static Theme darkBranch() {
        Theme t = new Theme(true, 0xff0B1220, 0xff241D42, 0xff3A2F66, 0xffEFE9FF, 0xffBDB1DE, 0xff33295C, 0xff1A1530, 0xffB99CFF, 0xffFFC266, 0xb3020510);
        return t;
    }

    static int mix(int a, int b, float t) {
        int r = Math.round(((a >> 16) & 255) * (1 - t) + ((b >> 16) & 255) * t);
        int g = Math.round(((a >> 8) & 255) * (1 - t) + ((b >> 8) & 255) * t);
        int bl = Math.round((a & 255) * (1 - t) + (b & 255) * t);
        return 0xff000000 | (r << 16) | (g << 8) | bl;
    }

    static int alpha(int c, float a) {
        int al = Math.max(0, Math.min(255, Math.round(((c >>> 24) & 255) * a)));
        return (al << 24) | (c & 0xffffff);
    }
}

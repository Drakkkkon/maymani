package kz.klik.game;

/** Цвета оформления: три темы (Тихий свет, Ночной чертёж, Бумага и чернила) и пять цветов акцента. */
final class Theme {
    final boolean dark;
    final int bg, card, border, ink, muted, tile, track;
    final int accent, onAccent, soft, softText, offBg, offText, navActive, danger, gold, scrim;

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
        if (theme == 2) return new Theme(false, 0xffF3EBDD, 0xffFBF6EA, 0xffDDD0B8, 0xff2A2118, 0xff65563F, 0xffE8DCC5, 0xffFFFFFF, ACCENT_LIGHT[a], 0xff7A4E00, 0x8c1E1408);
        return new Theme(false, 0xffF5F7FB, 0xffFFFFFF, 0xffE1E7F0, 0xff16213A, 0xff55637A, 0xffE5EAF3, 0xffFFFFFF, ACCENT_LIGHT[a], 0xff8A5A00, 0x8c0A1022);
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

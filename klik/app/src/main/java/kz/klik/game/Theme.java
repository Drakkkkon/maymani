package kz.klik.game;

/** Цвета оформления. Светлая тема — вариант A «Тихий свет», тёмная — та же палитра на тёмном фоне. */
final class Theme {
    final boolean dark;
    final int bg, card, border, ink, muted, tile, track;
    final int accent, onAccent, soft, softText, offBg, offText, navActive, danger;

    private Theme(boolean dark, int bg, int card, int border, int ink, int muted, int tile, int track,
                  int accent, int onAccent, int soft, int softText, int offBg, int offText, int navActive) {
        this.dark = dark; this.bg = bg; this.card = card; this.border = border; this.ink = ink; this.muted = muted;
        this.tile = tile; this.track = track; this.accent = accent; this.onAccent = onAccent; this.soft = soft;
        this.softText = softText; this.offBg = offBg; this.offText = offText; this.navActive = navActive;
        this.danger = 0xffE5484D;
    }

    static Theme light() {
        return new Theme(false, 0xffF5F7FB, 0xffFFFFFF, 0xffE1E7F0, 0xff16213A, 0xff55637A, 0xffEEF2F9, 0xffE5EAF3,
                0xff2F5BEA, 0xffFFFFFF, 0xffE4EBFD, 0xff1F44C0, 0xffE5EAF3, 0xff55637A, 0xffE4EBFD);
    }

    static Theme dark() {
        return new Theme(true, 0xff0E1320, 0xff172033, 0xff26324A, 0xffE8EEFB, 0xff9AA8C2, 0xff1F2A42, 0xff2A3650,
                0xff7C9BFF, 0xff0B1020, 0xff24305A, 0xffA9BEFF, 0xff222C44, 0xff8C9AB8, 0xff24305A);
    }
}

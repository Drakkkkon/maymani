package kz.klik.game;

/** Подсказка внизу экрана: ближайшая цель и сколько до неё осталось. Для новичков — первые шаги, дальше — путь к престижу. */
final class Goals {
    private Goals() {}

    static final class Goal {
        final String text, right; final double frac; final int page;
        Goal(String text, String right, double frac, int page) { this.text = text; this.right = right; this.frac = Math.max(0, Math.min(1, frac)); this.page = page; }
    }

    /** В каком порядке открываются вкладки. */
    private static final int[] ORDER = {9, 6, 7, 1, 12, 8, 2, 10, 11, 3, 4};

    static Goal next(Economy e) {
        String solo = Content.ENSEMBLE[0];
        if (e.prestige == 0) {
            if (e.levels[0] == 0) return new Goal(L.f("Купите первую способность: %s", solo), "", 0, 0);
            if (e.bestLevel < 10) return new Goal(L.f("Доведите %s до 10 уровня: доход удвоится", solo), e.levels[0] + "/10", e.levels[0] / 10.0, 0);
        }
        if (e.trial >= 0) return new Goal(L.f("Испытание «%s»", L.t(Content.TRIAL_NAMES[e.trial])), L.f("%s из 10", e.figCount(e.trial)), e.figCount(e.trial) / 10.0, e.trial);
        for (int pg : ORDER) if (!e.pageOpen(pg)) {
            double f = 0;
            if (pg >= 1 && pg <= 4) f = log(e.maxMoney / prev(e, pg), e.pageMoney(pg) / prev(e, pg));
            return new Goal(L.f("Откроется «%s»: %s", L.t(Content.TABS[pg]), e.pageHint(pg)), pg >= 1 && pg <= 4 ? eta(e, e.pageMoney(pg)) : "", f, -1);
        }
        for (int g = 0; g < 5; g++) if (!e.figDone(g) && e.figCount(g) > 0)
            return new Goal(L.f("Фигура «%s»: все способности на 100 ур.", L.t(Content.FIG_NAMES[g])), L.f("%s из 10", e.figCount(g)), e.figCount(g) / 10.0, Content.P_FIGS);
        int t = e.total();
        for (int k = 0; k < Economy.PERKS; k++) if (t < Economy.PERK_NEED[k])
            return new Goal(L.f("Перк «%s»", L.t(Content.PERKS[k])), Fmt.group(t) + "/" + Fmt.group(Economy.PERK_NEED[k]), t / (double) Economy.PERK_NEED[k], Content.P_PERKS);
        if (e.maxedCount() < Economy.PRESTIGE_NEED)
            return new Goal(L.t(e.prestige < Economy.PRESTIGE_MAX ? "До престижа: способности на 500 ур." : "До биса: способности на 500 ур."), L.f("%s из %s", e.maxedCount(), Economy.PRESTIGE_NEED), e.maxedCount() / (double) Economy.PRESTIGE_NEED, Content.P_PREST);
        if (e.brokenCount() < e.breaksNeeded())
            return new Goal(L.t("До биса: сломать предел"), L.f("%s из %s", e.brokenCount(), e.breaksNeeded()), e.brokenCount() / (double) e.breaksNeeded(), Content.P_WORLD);
        return new Goal(L.t("Престиж готов: загляните на страницу «Престиж»"), "", 1, Content.P_PREST);
    }

    /** Сколько копить, если ничего не тратить. */
    private static String eta(Economy e, double need) {
        double inc = e.income(), sec = inc > 0 ? (need - e.money) / inc : 0;
        return sec < 60 || sec > 86400 ? "" : L.f("≈ %s", Fmt.time(sec));
    }

    /** Полоска начинается с предыдущей страницы, иначе она почти всегда казалась бы полной. */
    private static double prev(Economy e, int pg) { return pg == 1 ? 1 : e.pageMoney(pg - 1); }

    private static double log(double v, double need) { return Math.log10(Math.max(1, v)) / Math.log10(need); }
}

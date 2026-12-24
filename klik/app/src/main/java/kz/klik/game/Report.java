package kz.klik.game;

/** Тексты страницы «Итоги»: из чего складывается доход и дневник развития. Рисуют их экран телефона и экран компьютера. */
final class Report {
    private Report() {}

    /** Порядок множителей в Economy.parts(). */
    static final String[] PART = {"Перки", "Престиж", "Фигуры", "Награды", "Реликвии", "Мир, главы, самоцветы, питомцы", "Испытания", "Временные эффекты"};

    /** Есть ли такое событие: в испорченном сохранении могут быть любые числа. */
    static boolean known(int type, int arg) {
        int[] max = {4, Economy.ABS_MAX, 4, Economy.PERKS * 2 - 1, Content.CHAP_NAMES.length - 1, 100000, Content.RELICS - 1, Economy.TRIALS - 1};
        return type >= 0 && type < max.length && arg >= 0 && arg <= max[type];
    }

    static String event(int type, int arg) {
        switch (type) {
            case History.EV_PAGE: return L.f("Открыта группа «%s»", L.t(Content.TABS[arg]));
            case History.EV_LEVEL: return L.f("Первая способность на %s ур.", arg);
            case History.EV_FIGURE: return L.f("Собрана фигура «%s»", L.t(Content.FIG_NAMES[arg]));
            case History.EV_PERK: return L.f("Перк «%s»: %s", L.t(Content.PERKS[arg / 2]), perk(arg / 2, arg % 2 + 1));
            case History.EV_CHAPTER: return L.f("Новая глава: «%s»", L.t(Content.CHAP_NAMES[arg]));
            case History.EV_PRESTIGE: return arg > Economy.PRESTIGE_MAX ? L.f("Бис %s", arg - Economy.PRESTIGE_MAX) : L.f("Престиж %s", arg);
            case History.EV_RELIC: return L.f("Найдена реликвия «%s»", L.t(Content.RELIC_NAMES[arg]));
            default: return L.f("Пройдено испытание «%s»", L.t(Content.TRIAL_NAMES[arg]));
        }
    }

    /** Что даёт вариант перка. */
    static String perk(int k, int variant) { return variant == 2 ? L.t(Content.PERK_B[k]) : L.f("Доход ×%s", Fmt.mult(Economy.PERK_MULT[k])); }

    /** Что вариант даёт прямо сейчас. */
    static String perkNow(Economy e, int k, int variant) {
        if (variant == 2 && k <= 3) return L.t("Доход сейчас не изменится");
        return L.f("Доход сейчас ×%s", Fmt.mult(e.perkValue(k, variant)));
    }
}

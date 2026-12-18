package kz.klik.game;

/**
 * Вся математика игры, без рисования: уровни, доход, цены, автоулучшения и престиж.
 * 50 способностей (5 групп по 10), уровень каждой до 500.
 */
public final class Economy {
    public static final int COUNT = 50;
    public static final int MAX_LEVEL = 500;
    /** Отметки уровней: на каждой доход способности удваивается. */
    public static final int[] MILESTONES = {10, 25, 50, 100, 250, 500};
    /** «Перки»: при таком общем уровне всех способностей включается бонус ко всему доходу. */
    public static final int[] PERK_NEED = {25, 100, 250, 500, 1000, 2500, 5000, 10000};
    public static final double[] PERK_MULT = {1.15, 1.2, 1.25, 1.35, 1.5, 2, 2, 2};
    /** Престиж: после первого ×2, после второго ×5, после третьего ×10 к доходу. */
    public static final double[] PRESTIGE_MULT = {1, 2, 5, 10};
    public static final int PRESTIGE_MAX = 3;
    /** Сколько способностей должны стоять на 500 уровне, чтобы дали престиж. */
    public static final int PRESTIGE_NEED = COUNT;
    public static final double START_MONEY = 10;
    private static final double MONEY_CAP = 1e300;

    private static final double[] RATE_BASE = new double[COUNT];
    private static final double[] PRICE_BASE = new double[COUNT];
    private static final double[] PRICE_GROW = new double[MAX_LEVEL + 1];
    static {
        for (int i = 0; i < COUNT; i++) { RATE_BASE[i] = Math.pow(2.1, i); PRICE_BASE[i] = 10 * Math.pow(2.4, i); }
        for (int l = 0; l <= MAX_LEVEL; l++) PRICE_GROW[l] = Math.pow(1.075, l);
    }

    public final int[] levels = new int[COUNT];
    public final boolean[] autoOwned = new boolean[COUNT];
    public final boolean[] autoOn = new boolean[COUNT];
    public double money = START_MONEY;
    public int prestige = 0;

    public int total() { int t = 0; for (int l : levels) t += l; return t; }

    /** Общий бонус от перков. */
    public double perkBonus() {
        double b = 1; int t = total();
        for (int i = 0; i < PERK_NEED.length; i++) if (t >= PERK_NEED[i]) b *= PERK_MULT[i];
        return b;
    }

    public double prestigeMult() { return PRESTIGE_MULT[Math.max(0, Math.min(PRESTIGE_MAX, prestige))]; }

    public double bonus() { return perkBonus() * prestigeMult(); }

    public double rate(int i) {
        int l = levels[i]; if (l == 0) return 0;
        int m = 1; for (int x : MILESTONES) if (l >= x) m *= 2;
        return l * RATE_BASE[i] * m * bonus();
    }

    public double income() {
        double bonus = bonus(), d = 0;
        for (int i = 0; i < COUNT; i++) {
            int l = levels[i]; if (l == 0) continue;
            int m = 1; for (int x : MILESTONES) if (l >= x) m *= 2;
            d += l * RATE_BASE[i] * m;
        }
        return d * bonus;
    }

    public double price(int i, int level) { return Math.ceil(PRICE_BASE[i] * PRICE_GROW[level]); }

    /** Сколько стоит и сколько уровней даст покупка: mode = 1, 10, 25 или 0 (MAX — на все деньги). Возвращает {цена, уровни}. */
    public double[] quote(int i, int mode) {
        double c = 0; int n = 0;
        while (levels[i] + n < MAX_LEVEL && (mode == 0 || n < mode)) {
            double p = price(i, levels[i] + n);
            if (mode == 0 && c + p > money) break;
            c += p; n++;
        }
        return new double[]{c, n};
    }

    public boolean buy(int i, int mode) {
        double[] q = quote(i, mode);
        if (q[1] == 0 || q[0] > money) return false;
        money -= q[0]; levels[i] += (int) q[1];
        return true;
    }

    /** Автоулучшение способности стоит дорого: примерно как 1000 её первых уровней. */
    public double autoPrice(int i) { return Math.ceil(1e4 * Math.pow(2.4, i)); }

    public boolean buyAuto(int i) {
        if (autoOwned[i] || money < autoPrice(i)) return false;
        money -= autoPrice(i); autoOwned[i] = true; autoOn[i] = true;
        return true;
    }

    /** Автоулучшения тратят деньги на уровни: способности по порядку, каждая на всё, что может купить. */
    public void autoBuy() {
        for (int i = 0; i < COUNT; i++) if (autoOwned[i] && autoOn[i] && levels[i] < MAX_LEVEL) buy(i, 0);
    }

    public void tick(double seconds) {
        money = Math.min(MONEY_CAP, money + income() * Math.max(0, seconds));
        autoBuy();
    }

    public int maxedCount() { int n = 0; for (int l : levels) if (l >= MAX_LEVEL) n++; return n; }

    public boolean canPrestige() { return prestige < PRESTIGE_MAX && maxedCount() >= PRESTIGE_NEED; }

    /** Сброс денег и уровней ради постоянного множителя. Автоулучшения остаются. */
    public boolean doPrestige() {
        if (!canPrestige()) return false;
        prestige++;
        for (int i = 0; i < COUNT; i++) levels[i] = 0;
        money = START_MONEY;
        return true;
    }
}

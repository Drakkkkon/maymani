package kz.klik.game;

import java.util.ArrayList;
import java.util.Random;

/**
 * Вся математика игры, без рисования.
 * 50 обычных способностей (5 групп по 10) и 10 тёмных (индексы 50–59), уровень каждой до 500.
 * Над доходом работают: перки, престиж, фигуры, награды и реликвии; в магазине престижа можно купить улучшения.
 */
public final class Economy {
    public static final int COUNT = 50, DARK = 10, ALL = COUNT + DARK;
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
    /** «Тьма» открывается после второго престижа. */
    public static final int DARK_OPEN_AT = 2;
    public static final double START_MONEY = 10;
    public static final int OFFLINE_MAX_SECONDS = 8 * 3600;
    public static final int FLAG_NIGHT = 1, FLAG_CLOUD = 2, FLAG_WEEK = 4;
    private static final double MONEY_CAP = 1e300;

    private static final double[] RATE_BASE = new double[ALL];
    private static final double[] PRICE_BASE = new double[ALL];
    private static final double[] PRICE_GROW = new double[MAX_LEVEL + 1];
    static {
        for (int i = 0; i < COUNT; i++) { RATE_BASE[i] = Math.pow(2.1, i); PRICE_BASE[i] = 10 * Math.pow(2.4, i); }
        // тёмные способности дороже, но каждая сильнее самой сильной обычной
        for (int j = 0; j < DARK; j++) { RATE_BASE[COUNT + j] = 1e12 * Math.pow(3, j); PRICE_BASE[COUNT + j] = 1e17 * Math.pow(3.3, j); }
        for (int l = 0; l <= MAX_LEVEL; l++) PRICE_GROW[l] = Math.pow(1.075, l);
    }

    public final int[] levels = new int[ALL];
    public final boolean[] autoOwned = new boolean[COUNT];
    public final boolean[] autoOn = new boolean[COUNT];
    public double money = START_MONEY;
    public int prestige = 0;
    /** Очки престижа и купленные улучшения магазина (по четыре пункта из Content.SHOP_*). */
    public int pts = 0;
    public final int[] shop = new int[4];
    public int relicOwned = 0;
    public final int[] equip = {-1, -1, -1};
    public int figDone = 0, achClaimed = 0, flags = 0;
    public double bought = 0, maxMoney = START_MONEY;
    public int bestLevel = 0;
    public int dayStreak = 0, buyCount = 0;
    public long lastDay = -1000;
    private double autoTimer = 0;
    /** Новая собранная фигура (номер) — интерфейс заберёт и покажет сообщение. -1 если нет. */
    public int newFigure = -1;

    public int total() { int t = 0; for (int i = 0; i < COUNT; i++) t += levels[i]; return t; }

    // ---------------------------------------------------------------- реликвии и бонусы
    public boolean has(int relic) { for (int r : equip) if (r == relic) return true; return false; }
    public boolean owns(int relic) { return (relicOwned & (1 << relic)) != 0; }
    public int slots() { return 2 + shop[3]; }
    public boolean darkOpen() { return prestige >= DARK_OPEN_AT; }

    public double perkBonus() {
        double b = 1; int t = total();
        for (int i = 0; i < PERK_NEED.length; i++) if (t >= PERK_NEED[i]) b *= PERK_MULT[i];
        return b;
    }

    public double prestigeMult() { return PRESTIGE_MULT[Math.max(0, Math.min(PRESTIGE_MAX, prestige))] + (has(3) ? 1 : 0); }

    public double figMult() {
        double m = 1;
        for (int g = 0; g < 5; g++) if ((figDone & (1 << g)) != 0) m *= Content.FIG_MULT[g];
        return m;
    }

    public int achPercent() {
        int s = 0;
        for (int a = 0; a < Content.ACH_COUNT; a++) if ((achClaimed & (1 << a)) != 0) s += Content.ACH_PCT[a];
        return s;
    }

    public double relicMult() { double m = 1; if (has(0)) m *= 1.1; if (has(1)) m *= 1.4; if (has(5)) m *= 1.25; return m; }

    /** Общий множитель дохода (без перков он уже включён). */
    public double bonus() { return perkBonus() * prestigeMult() * figMult() * (1 + achPercent() / 100.0) * relicMult(); }

    /** На сколько процентов тёмные способности замедляют обычные. */
    public int slowPercent() {
        if (has(6) || !darkOpen()) return 0;
        int s = 0;
        for (int j = 0; j < DARK; j++) s += Math.min(8, Math.round(levels[COUNT + j] / 12f));
        return Math.min(50, s);
    }

    /** Штраф одной тёмной способности, в процентах. */
    public int darkPenalty(int j) { return has(6) ? 0 : Math.min(8, Math.round(levels[COUNT + j] / 12f)); }

    private static int mil(int l) { int m = 1; for (int x : MILESTONES) if (l >= x) m *= 2; return m; }

    private double rawRate(int i) { int l = levels[i]; return l == 0 ? 0 : l * RATE_BASE[i] * mil(l); }

    public double rate(int i) {
        double b = bonus();
        return i < COUNT ? rawRate(i) * b * (1 - slowPercent() / 100.0) : rawRate(i) * b;
    }

    public double income() {
        double d = 0, k = 1 - slowPercent() / 100.0;
        for (int i = 0; i < COUNT; i++) d += rawRate(i) * k;
        for (int i = COUNT; i < ALL; i++) d += rawRate(i);
        return d * bonus();
    }

    // ---------------------------------------------------------------- покупки
    public double priceMult() { return (has(1) ? 1.05 : 1) * (1 - 0.02 * shop[1]); }

    public double price(int i, int level) { return Math.ceil(PRICE_BASE[i] * PRICE_GROW[level] * priceMult()); }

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
        bought += q[1]; if (levels[i] > bestLevel) bestLevel = levels[i];
        buyCount++;
        if (has(2) && buyCount % 10 == 0) money += q[0];   // «Зеркальная монета»: каждая десятая покупка бесплатна
        return true;
    }

    /** Автоулучшение способности стоит дорого: примерно как 1000 её первых уровней. */
    public double autoPrice(int i) { return Math.ceil(1e4 * Math.pow(2.4, i)); }

    public boolean buyAuto(int i) {
        if (autoOwned[i] || money < autoPrice(i)) return false;
        money -= autoPrice(i); autoOwned[i] = true; autoOn[i] = true;
        return true;
    }

    public int autoCount() { int n = 0; for (boolean b : autoOwned) if (b) n++; return n; }

    /** Как часто срабатывают автоулучшения, в секундах: магазин престижа ускоряет. */
    public double autoInterval() { return Math.max(0.25, 1.0 - 0.15 * shop[0]); }

    /** Автоулучшения тратят деньги на уровни: способности по порядку, каждая на всё, что может купить. */
    public void autoBuy() {
        for (int i = 0; i < COUNT; i++) if (autoOwned[i] && autoOn[i] && levels[i] < MAX_LEVEL) buy(i, 0);
    }

    public void tick(double seconds) {
        seconds = Math.max(0, seconds);
        money = Math.min(MONEY_CAP, money + income() * seconds);
        if (has(5)) money *= Math.pow(0.98, seconds / 60.0);   // «Дырявый кошелёк»
        autoTimer += seconds;
        if (autoTimer >= autoInterval()) { autoTimer = 0; autoBuy(); }
        if (money > maxMoney) maxMoney = money;
        updateFigures();
    }

    // ---------------------------------------------------------------- фигуры
    public int figCount(int g) { int c = 0; for (int j = 0; j < 10; j++) if (levels[g * 10 + j] >= 100) c++; return c; }

    public boolean figDone(int g) { return (figDone & (1 << g)) != 0; }

    private void updateFigures() {
        for (int g = 0; g < 5; g++) {
            if (!figDone(g) && figCount(g) == 10) { figDone |= 1 << g; newFigure = g; }
        }
    }

    // ---------------------------------------------------------------- награды
    private int count100() {
        int n = 0;
        for (int g = 0; g < 5; g++) n += figDone(g) ? 10 : figCount(g);
        return n;
    }

    public double achCur(int a) {
        switch (a) {
            case 0: return Math.min(bought, 10);
            case 1: return Math.min(maxMoney, 1000);
            case 2: return Math.min(maxMoney, 1e6);
            case 3: return Math.min(maxMoney, 1e9);
            case 4: return bestLevel >= 100 ? 1 : 0;
            case 5: return Math.min(autoCount(), 3);
            case 6: return figDone(0) ? 10 : figCount(0);
            case 7: return Math.min(count100(), 25);
            case 8: return prestige >= 1 ? 1 : 0;
            case 9: return (flags & FLAG_NIGHT) != 0 ? 1 : 0;
            case 10: return (flags & FLAG_CLOUD) != 0 ? 1 : 0;
            case 11: return darkOpen() ? 1 : 0;
            case 12: return (flags & FLAG_WEEK) != 0 ? 1 : 0;
            default: return Math.min(Integer.bitCount(relicOwned), 3);
        }
    }

    public boolean achDone(int a) { return (achClaimed & (1 << a)) != 0; }
    public boolean achReady(int a) { return !achDone(a) && achCur(a) >= Content.ACH_GOAL[a]; }
    public int achReadyCount() { int n = 0; for (int a = 0; a < Content.ACH_COUNT; a++) if (achReady(a)) n++; return n; }
    public int achDoneCount() { return Integer.bitCount(achClaimed & ((1 << Content.ACH_COUNT) - 1)); }
    public boolean claimAch(int a) { if (!achReady(a)) return false; achClaimed |= 1 << a; return true; }

    // ---------------------------------------------------------------- реликвии
    public boolean equipRelic(int r) {
        if (!owns(r) || has(r)) return false;
        for (int s = 0; s < slots(); s++) if (equip[s] < 0) { equip[s] = r; return true; }
        return false;
    }

    public void unequip(int slot) { if (slot >= 0 && slot < 3) equip[slot] = -1; }

    /** Выдаёт случайную реликвию, которой ещё нет. Возвращает её номер или -1, если все уже собраны (тогда +5 очков). */
    public int dropRelic(Random rnd) {
        ArrayList<Integer> free = new ArrayList<>();
        for (int r = 0; r < Content.RELICS; r++) if (!owns(r)) free.add(r);
        if (free.isEmpty()) { pts += 5; return -1; }
        int r = free.get(rnd.nextInt(free.size()));
        relicOwned |= 1 << r;
        return r;
    }

    // ---------------------------------------------------------------- магазин престижа
    public int shopPrice(int k) { return Content.SHOP_COST[k] * (shop[k] + 1); }
    public boolean shopMaxed(int k) { return shop[k] >= Content.SHOP_MAX[k]; }
    public boolean shopBuy(int k) {
        if (shopMaxed(k) || pts < shopPrice(k)) return false;
        pts -= shopPrice(k); shop[k]++;
        return true;
    }

    // ---------------------------------------------------------------- отсутствие и подарок дня
    public int offlineBonusPercent() { return shop[2] * 10 + (has(4) ? 20 : 0); }

    /** Сколько накопилось, пока игры не было: половина обычного дохода, не больше 8 часов. */
    public double offlineAmount(double seconds) {
        double s = Math.min(Math.max(0, seconds), OFFLINE_MAX_SECONDS);
        return income() * s * 0.5 * (1 + offlineBonusPercent() / 100.0);
    }

    /** Номер сегодняшнего дня серии (1–7) или 0, если подарок сегодня уже забран. */
    public int dailyDay(long today) {
        if (lastDay == today) return 0;
        int s = (lastDay == today - 1 && dayStreak < 7) ? dayStreak : 0;
        return s + 1;
    }

    /** Сколько дней серии уже забрано (для показа). */
    public int streakNow(long today) {
        if (lastDay == today) return dayStreak;
        return (lastDay == today - 1 && dayStreak < 7) ? dayStreak : 0;
    }

    public double dailyAmount(int day) { return Math.max(income() * Content.DAILY_SECONDS[day - 1], START_MONEY * 100 * day); }

    /** Забирает подарок. Возвращает номер выпавшей реликвии (день 7), -1 если реликвии нет или все собраны, -2 если подарок уже забран. */
    public int claimDaily(long today, Random rnd) {
        int day = dailyDay(today);
        if (day == 0) return -2;
        money = Math.min(MONEY_CAP, money + dailyAmount(day));
        dayStreak = day; lastDay = today;
        int relic = -1;
        if (day == 7) { relic = dropRelic(rnd); flags |= FLAG_WEEK; }
        if (money > maxMoney) maxMoney = money;
        return relic;
    }

    // ---------------------------------------------------------------- престиж
    public int maxedCount() { int n = 0; for (int i = 0; i < COUNT; i++) if (levels[i] >= MAX_LEVEL) n++; return n; }

    public boolean canPrestige() { return prestige < PRESTIGE_MAX && maxedCount() >= PRESTIGE_NEED; }

    /** Очки престижа за ближайший престиж. */
    public int nextPrestigePoints() { return 12 * (prestige + 1); }

    /** Сброс денег и уровней ради постоянного множителя и очков. Автоулучшения, фигуры, награды и реликвии остаются. */
    public boolean doPrestige() {
        if (!canPrestige()) return false;
        updateFigures();
        prestige++;
        pts += 12 * prestige;
        for (int i = 0; i < ALL; i++) levels[i] = 0;
        money = START_MONEY; autoTimer = 0;
        return true;
    }
}

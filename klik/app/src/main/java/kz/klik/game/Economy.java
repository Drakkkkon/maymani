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
    /** «Сломать предел»: каждый слом поднимает предел способности на 100 уровней, не больше трёх раз (до 800). */
    public static final int BRK_STEP = 100, BRK_MAX = 3, ABS_MAX = MAX_LEVEL + BRK_STEP * BRK_MAX;
    /** Дополнительные отметки после слома предела: на каждой доход способности тоже удваивается. */
    public static final int[] MIL_EXTRA = {600, 700, 800};
    /** Испытания: по одному на группу фигур; награда — бесплатные автоулучшения всей группы. */
    public static final int TRIALS = 5;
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
    public static final int FLAG_NIGHT = 1, FLAG_CLOUD = 2, FLAG_WEEK = 4, FLAG_NOFOG = 8;
    /** Школы забега: в каждой одна группа фигур ×3, другая ×0,5 (номера групп 0–4: точки, треугольники, квадраты, пятиугольники, шестиугольники). */
    public static final int[] SCHOOL_UP = {0, 1, 3}, SCHOOL_DOWN = {2, 4, 0};
    /** Самоцветы: время варки в секундах. */
    public static final int[] GEM_SEC = {300, 600, 900, 1500};
    /** Главы открываются по рекорду денег. */
    public static final double[] CHAP_AT = {0, 1e3, 1e6, 1e10, 1e18, 1e30, 1e50, 1e80};
    private static final double MONEY_CAP = 1e300;

    private static final double[] RATE_BASE = new double[ALL];
    private static final double[] PRICE_BASE = new double[ALL];
    private static final double[] PRICE_GROW = new double[ABS_MAX + 1];
    static {
        for (int i = 0; i < COUNT; i++) { RATE_BASE[i] = Math.pow(2.1, i); PRICE_BASE[i] = 10 * Math.pow(2.4, i); }
        // тёмные способности дороже, но каждая сильнее самой сильной обычной
        for (int j = 0; j < DARK; j++) { RATE_BASE[COUNT + j] = 1e12 * Math.pow(3, j); PRICE_BASE[COUNT + j] = 1e17 * Math.pow(3.3, j); }
        for (int l = 0; l <= ABS_MAX; l++) PRICE_GROW[l] = Math.pow(1.075, l);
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
    /** Школа текущего забега (−1 — без школы) и мир (0 Луг, 1 Лес, 2 Лава, 3 Лёд). Меняются, пока в забеге ничего не куплено. */
    public int school = -1, world = 0;
    public final int[] gems = new int[4];
    public final int[] furType = {-1, -1, -1};
    public final long[] furEnd = new long[3];
    public final int[] petLvl = {1, 1, 1};
    public final double[] petXp = new double[3];
    /** Прочитанные главы (по битам), показанные способности (по битам) и надетый вид шара. */
    public int chapRead = 0;
    public long seen = 1L;
    public int skin = 0;
    /** Сколько раз сломан предел у каждой способности; идущее испытание (−1 нет) и пройденные (по битам). */
    public final int[] brk = new int[COUNT];
    public int trial = -1, trialDone = 0;
    /** Только что пройденное испытание — интерфейс заберёт и покажет сообщение. −1 если нет. */
    public int newTrial = -1;
    /** Новая собранная фигура (номер) — интерфейс заберёт и покажет сообщение. -1 если нет. */
    public int newFigure = -1;

    public int cap(int i) { return i < COUNT ? MAX_LEVEL + BRK_STEP * brk[i] : MAX_LEVEL; }

    public int total() { int t = 0; for (int i = 0; i < COUNT; i++) t += levels[i]; return t; }

    // ---------------------------------------------------------------- реликвии и бонусы
    public boolean has(int relic) { for (int r : equip) if (r == relic) return true; return false; }
    public boolean owns(int relic) { return (relicOwned & (1 << relic)) != 0; }
    public int slots() { return 2 + shop[3]; }
    public boolean darkOpen() { return prestige >= DARK_OPEN_AT; }

    public double perkBonus() {
        double b = 1; int t = total();
        for (int i = 0; i < PERK_NEED.length; i++) if (t >= PERK_NEED[i]) b *= PERK_MULT[i];
        return chapterOn(6) ? b * 1.1 : b;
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
    public double bonus() {
        double b = trial == 3 ? perkBonus() * extraMult() : perkBonus() * prestigeMult() * figMult() * (1 + achPercent() / 100.0) * relicMult() * extraMult();
        if (trial == 1) b *= 0.5;
        if (trial == 4) b *= 0.6;
        return b;
    }

    /** На сколько процентов тёмные способности замедляют обычные. */
    public int slowPercent() {
        if (has(6) || !darkOpen()) return 0;
        int s = 0;
        for (int j = 0; j < DARK; j++) s += Math.min(8, Math.round(levels[COUNT + j] / 12f));
        return Math.min(50, s);
    }

    /** Штраф одной тёмной способности, в процентах. */
    public int darkPenalty(int j) { return has(6) ? 0 : Math.min(8, Math.round(levels[COUNT + j] / 12f)); }

    private static int mil(int l) { int m = 1; for (int x : MILESTONES) if (l >= x) m *= 2; for (int x : MIL_EXTRA) if (l >= x) m *= 2; return m; }

    private double rawRate(int i) { int l = levels[i]; return l == 0 ? 0 : l * RATE_BASE[i] * mil(l) * groupMult(i); }

    // ---------------------------------------------------------------- 0.4.0: школы, миры, самоцветы, питомцы, главы
    /** Школа забега и «дружба соседей» (глава 3) для одной способности. */
    public double groupMult(int i) {
        if (i >= COUNT) return 1;
        double m = 1;
        if (school >= 0) { int g = i / 10; if (g == SCHOOL_UP[school]) m *= 3; else if (g == SCHOOL_DOWN[school]) m *= 0.5; }
        if (chapterOn(2)) {
            int j = i % 10, n = 0;
            if (j > 0 && levels[i - 1] >= 25) n++;
            if (j < 9 && levels[i + 1] >= 25) n++;
            m *= 1 + 0.06 * n;
        }
        return m;
    }

    public int chapCount() { int n = 0; for (double x : CHAP_AT) if (maxMoney >= x) n++; return n; }
    public boolean chapterOn(int k) { return chapCount() > k; }
    public boolean chapterRead(int k) { return (chapRead & (1 << k)) != 0; }
    public int chapUnread() { int n = 0, c = chapCount(); for (int k = 0; k < c; k++) if (!chapterRead(k)) n++; return n; }

    public boolean petOpen(int k) { return prestige >= k; }
    public int petLevel(int k) { return petOpen(k) ? petLvl[k] : 0; }
    public static double petNeed(int level) { return 600.0 * level; }

    public boolean worldOpen(int w) { return prestige >= w; }
    /** Выбор школы и мира возможен, пока в забеге ничего не куплено. */
    public boolean canPickRun() { return total() == 0; }
    public boolean setSchool(int s) { if (!canPickRun() || s < -1 || s > 2) return false; school = s; return true; }
    public boolean setWorld(int w) { if (!canPickRun() || w < 0 || w > 3 || !worldOpen(w)) return false; world = w; return true; }

    /** Общие бонусы 0.4.0 к доходу: главы, рубины, искра-питомец, мир. */
    public double extraMult() {
        double m = 1 + 0.02 * chapCount();
        m *= 1 + 0.02 * Math.min(40, gems[0]);
        m *= 1 + 0.03 * petLevel(0);
        m *= world == 0 ? 1.05 : world == 1 ? 0.92 : world == 2 ? 1.4 : 0.9;
        return m;
    }

    // самоцветы
    public int furnaces() { return 1 + Math.min(2, prestige); }
    public double gemCost(int t) { return Math.max(START_MONEY * 100, income() * 600 * (1 + 0.15 * gems[t])); }
    public int freeFurnace() { for (int s = 0; s < furnaces(); s++) if (furType[s] < 0) return s; return -1; }
    public boolean cook(int t, long nowMs) {
        int s = freeFurnace(); double c = gemCost(t);
        if (s < 0 || money < c || gems[t] >= 99) return false;
        money -= c; furType[s] = t; furEnd[s] = nowMs + GEM_SEC[t] * 1000L;
        return true;
    }
    public boolean furReady(int s, long nowMs) { return furType[s] >= 0 && nowMs >= furEnd[s]; }
    public int furReadyCount(long nowMs) { int n = 0; for (int s = 0; s < furnaces(); s++) if (furReady(s, nowMs)) n++; return n; }
    public boolean collect(int s, long nowMs) {
        if (!furReady(s, nowMs)) return false;
        gems[furType[s]] = Math.min(99, gems[furType[s]] + 1); furType[s] = -1;
        return true;
    }

    // туман неизвестности
    public boolean fog() { return (flags & FLAG_NOFOG) == 0; }
    /** Открыта ли вкладка. Пока не было престижа, вкладки появляются по мере прогресса. */
    public boolean pageOpen(int pg) {
        if (!fog() || prestige > 0) return true;
        switch (pg) {
            case 1: return maxMoney >= 3e4;
            case 2: return maxMoney >= 2e8;
            case 3: return maxMoney >= 1e12;
            case 4: return maxMoney >= 6e15;
            case 6: return maxMoney >= 500;
            case 7: return maxMoney >= 5000;
            case 8: return bestLevel >= 50;
            case 9: return bought >= 3;
            case 10: return bestLevel >= 200;
            case 11: return relicOwned != 0 || maxMoney >= 1e9;
            case 12: return maxMoney >= 1e6;
            default: return true;
        }
    }
    public String pageHint(int pg) {
        switch (pg) {
            case 1: return "накопить 30 000"; case 2: return "накопить 200 млн"; case 3: return "накопить 1 трлн"; case 4: return "накопить 6 квадрлн";
            case 6: return "накопить 500"; case 7: return "накопить 5 000"; case 8: return "довести способность до 50 ур."; case 9: return "купить 3 уровня";
            case 10: return "довести способность до 200 ур."; case 11: return "накопить 1 млрд"; case 12: return "накопить 1 млн"; default: return "";
        }
    }
    public boolean abilityShown(int i) { return !fog() || ((seen >> i) & 1L) != 0; }
    private void updateSeen() {
        for (int i = 0; i < ALL; i++) {
            if (((seen >> i) & 1L) != 0) continue;
            if (i % 10 == 0 || levels[i - 1] > 0 || levels[i] > 0) seen |= 1L << i;
        }
    }

    // виды шара
    public boolean skinOpen(int s) { return s == 0 || (s > 0 && s < Content.SKIN_ACH.length && achDone(Content.SKIN_ACH[s])); }
    public boolean setSkin(int s) { if (!skinOpen(s)) return false; skin = s; return true; }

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
    public double priceMult() { return (has(1) ? 1.05 : 1) * (1 - 0.02 * shop[1]) * (1 - 0.01 * Math.min(30, gems[1])) * (1 - 0.01 * petLevel(2)) * (world == 1 ? 0.88 : 1) * (trial == 2 ? 2 : trial == 4 ? 1.5 : 1); }

    public double price(int i, int level) { return Math.ceil(PRICE_BASE[i] * PRICE_GROW[level] * priceMult()); }

    /** Сколько стоит и сколько уровней даст покупка: mode = 1, 10, 25 или 0 (MAX — на все деньги). Возвращает {цена, уровни}. */
    public double[] quote(int i, int mode) {
        double c = 0; int n = 0;
        while (levels[i] + n < cap(i) && (mode == 0 || n < mode)) {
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
    public double autoInterval() { return Math.max(0.25, 1.0 - 0.15 * shop[0]) * (world == 2 ? 2 : 1); }

    /** Автоулучшения тратят деньги на уровни: способности по порядку, каждая на всё, что может купить. */
    public void autoBuy() {
        if (trial == 0) return;   // испытание «Тишина»
        for (int i = 0; i < COUNT; i++) if (autoOwned[i] && autoOn[i] && levels[i] < cap(i)) buy(i, 0);
    }

    public void tick(double seconds) {
        seconds = Math.max(0, seconds);
        money = Math.min(MONEY_CAP, money + income() * seconds);
        if (has(5)) money *= Math.pow(0.98, seconds / 60.0);   // «Дырявый кошелёк»
        autoTimer += seconds;
        if (autoTimer >= autoInterval()) { autoTimer = 0; autoBuy(); }
        if (money > maxMoney) maxMoney = money;
        updateFigures();
        checkTrial();
        updateSeen();
        for (int k = 0; k < 3; k++) {
            if (!petOpen(k) || petLvl[k] >= 10) continue;
            petXp[k] += seconds;
            while (petLvl[k] < 10 && petXp[k] >= petNeed(petLvl[k])) { petXp[k] -= petNeed(petLvl[k]); petLvl[k]++; }
        }
    }

    // ---------------------------------------------------------------- 0.5.0: сломать предел и испытания
    public boolean breakOpen() { return prestige >= 1; }
    /** Цена слома: примерно как десять уровней сверху, и дороже с каждым сломом. */
    public double breakCost(int i) { return Math.ceil(price(i, Math.min(ABS_MAX, cap(i))) * 10 * (brk[i] + 1)); }
    public boolean breakReady(int i) { return breakOpen() && i < COUNT && brk[i] < BRK_MAX && levels[i] >= cap(i); }
    public boolean breakLimit(int i) {
        if (!breakReady(i) || money < breakCost(i)) return false;
        money -= breakCost(i); brk[i]++;
        return true;
    }
    public int brokenCount() { int n = 0; for (int i = 0; i < COUNT; i++) n += brk[i]; return n; }
    public int readyToBreakCount() { int n = 0; for (int i = 0; i < COUNT; i++) if (breakReady(i)) n++; return n; }

    public boolean trialOpen() { return prestige >= 1; }
    public boolean trialIsDone(int t) { return (trialDone & (1 << t)) != 0; }
    public int trialsDoneCount() { return Integer.bitCount(trialDone & ((1 << TRIALS) - 1)); }
    /** Начало испытания сбрасывает забег, как престиж, но без наград. Реликвии, самоцветы и всё остальное остаются. */
    public boolean startTrial(int t) {
        if (!trialOpen() || trial >= 0 || t < 0 || t >= TRIALS || trialIsDone(t)) return false;
        for (int i = 0; i < ALL; i++) levels[i] = 0;
        money = START_MONEY; autoTimer = 0; school = -1; trial = t;
        return true;
    }
    public boolean quitTrial() { if (trial < 0) return false; trial = -1; return true; }
    private void checkTrial() {
        if (trial < 0 || figCount(trial) < 10) return;
        trialDone |= 1 << trial;
        for (int j = 0; j < 10; j++) { autoOwned[trial * 10 + j] = true; autoOn[trial * 10 + j] = true; }
        newTrial = trial; trial = -1;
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
    public int offlineBonusPercent() { return shop[2] * 10 + (has(4) ? 20 : 0) + 4 * Math.min(25, gems[2]) + 5 * petLevel(1); }
    public int offlineMax() { return chapterOn(4) ? 12 * 3600 : OFFLINE_MAX_SECONDS; }

    /** Сколько накопилось, пока игры не было: половина обычного дохода, не больше 8 часов. */
    public double offlineAmount(double seconds) {
        double s = Math.min(Math.max(0, seconds), offlineMax());
        return income() * s * 0.5 * (1 + offlineBonusPercent() / 100.0) * (world == 3 ? 2 : 1);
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
    public int nextPrestigePoints() { return (int) Math.round(12 * (prestige + 1) * (1 + 0.03 * Math.min(30, gems[3]))); }

    /** Сброс денег и уровней ради постоянного множителя и очков. Автоулучшения, фигуры, награды и реликвии остаются. */
    public boolean doPrestige() {
        if (!canPrestige()) return false;
        updateFigures();
        pts += nextPrestigePoints();
        prestige++;
        school = -1; trial = -1;
        for (int i = 0; i < ALL; i++) levels[i] = 0;
        money = START_MONEY; autoTimer = 0;
        return true;
    }
}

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
    /** Отметки уровней: на каждой доход способности удваивается. С 2.0 после сотни отметка стоит каждые 50 уровней. */
    public static final int[] MILESTONES = {10, 25, 50, 100, 150, 200, 250, 300, 350, 400, 450, 500};
    /** «Перки»: при таком общем уровне всех способностей включается бонус ко всему доходу. */
    public static final int[] PERK_NEED = {25, 100, 250, 500, 1000, 2500, 5000, 10000};
    public static final double[] PERK_MULT = {1.15, 1.2, 1.25, 1.35, 1.5, 2, 2, 2};
    /** Перк на выбор: A — прибавка к доходу (PERK_MULT), B — особое свойство (Content.PERK_B). Пока выбор не сделан, действует A. */
    public static final int PERKS = 8;
    /** Престиж: после первого ×2, после второго ×5, после третьего ×10 к доходу. Дальше идут «бисы»: каждый прибавляет ещё 5. */
    public static final double[] PRESTIGE_MULT = {1, 2, 5, 10};
    public static final int PRESTIGE_MAX = 3;
    public static final double ENCORE_ADD = 5;
    /** Для n-го биса нужно сломать предел 10·n раз, но не больше 100 (всего сломов бывает 150). */
    public static final int ENCORE_BREAKS = 10;
    /** Сколько способностей должны стоять на 500 уровне, чтобы дали престиж. */
    public static final int PRESTIGE_NEED = COUNT;
    /** «Тьма» открывается после второго престижа. */
    public static final int DARK_OPEN_AT = 2;
    public static final double START_MONEY = 10;
    public static final int OFFLINE_MAX_SECONDS = 8 * 3600;
    public static final int FLAG_NIGHT = 1, FLAG_CLOUD = 2, FLAG_WEEK = 4, FLAG_NOFOG = 8;
    /**
     * Школы забега: множители групп (точки, треугольники, квадраты, пятиугольники, шестиугольники).
     * Круг — для тех, кто заходит редко; Угол быстрее открывает способности; Грань быстрее доводит забег до конца.
     */
    static final double[][] SCHOOL = {{3, 1, 0.5, 1, 1}, {0.5, 5, 5, 1, 1}, {1, 1, 1, 0.5, 1.25}};
    static double CIRCLE_AWAY = 25;
    /** Самоцветы: время варки в секундах. */
    public static final int[] GEM_SEC = {300, 600, 900, 1500};
    /** Сколько камней каждого вида действует: дальше бонус не растёт. */
    public static final int[] GEM_FULL = {40, 30, 25, 30};
    /** Главы открываются по рекорду денег. */
    public static final double[] CHAP_AT = {0, 1e3, 1e6, 1e10, 1e16, 1e22, 1e28, 1e33};
    private static final double MONEY_CAP = 1e300;

    /**
     * Баланс 2.0. До 2.0 последний уровень стоил в 5·10^15 раз дороже первого, и первый престиж был недостижим.
     * Теперь каждая следующая способность дороже предыдущей в 2,9 раза в начале и в 2,1 раза в конце, а цена уровня растёт всё медленнее: круто до 100 уровня, полого после 250; предел 500 достижим за несколько дней.
     * Числа подобраны симулятором (klik/sim).
     */
    static double PRICE_STEP = 2.9, PRICE_STEP_END = 2.1, RATE_STEP = 2.1, G1 = 1.075, G2 = 1.04, G3 = 1.024, G4 = 1.032, ENC = 1.8, ENC_LATE = 0.9;
    /** Баланс beta2, см. BALANCE.md. Скидки перков действуют на полосу уровней, прибавки зависят от хода забега. */
    static double PB1 = 0.60, PB4 = 0.7, PB5 = 0.11, PB6 = 0.022, PB7 = 0.08, PB7_MAX = 1.2, PB8 = 0.025;
    static int PB1_TO = 200, PB4_FROM = 200, PB4_TO = 400;
    static double TAIL = 0.25; static int TAIL_SECONDS = 72 * 3600;
    static int HEAT_LEVEL = 50; static double AUTO_CUT = 0.03, MEADOW_GUESTS = 0.8, FOREST_GROW = 3, FOREST_INCOME = 1;
    static double[] RATE_BASE, PRICE_BASE;
    /** Накопленная цена уровней: SUM[l] — первые l уровней при базовой цене 1; SUM_M — то же с «Зеркальной монетой» (каждый 10-й уровень бесплатен). */
    private static double[] GROW, SUM, SUM_M;
    static { rebuild(); }
    static void rebuild() {
        RATE_BASE = new double[ALL]; PRICE_BASE = new double[ALL]; GROW = new double[ABS_MAX + 1]; SUM = new double[ABS_MAX + 1]; SUM_M = new double[ABS_MAX + 1];
        for (int i = 0; i < COUNT; i++) { RATE_BASE[i] = Math.pow(RATE_STEP, i); PRICE_BASE[i] = i == 0 ? 10 : PRICE_BASE[i - 1] * (PRICE_STEP + (PRICE_STEP_END - PRICE_STEP) * (i - 1) / (COUNT - 2.0)); }
        // тёмные способности дороже, но каждая сильнее самой сильной обычной
        for (int j = 0; j < DARK; j++) { RATE_BASE[COUNT + j] = RATE_BASE[COUNT - 1] * 4 * Math.pow(RATE_STEP, j * 0.5); PRICE_BASE[COUNT + j] = PRICE_BASE[COUNT - 1] * 200 * Math.pow(PRICE_STEP_END, j * 0.6); }
        GROW[0] = 1;
        for (int l = 1; l <= ABS_MAX; l++) GROW[l] = GROW[l - 1] * (l <= 100 ? G1 : l <= 250 ? G2 : l <= 500 ? G3 : G4);
        for (int l = 0; l < ABS_MAX; l++) { SUM[l + 1] = SUM[l] + GROW[l]; SUM_M[l + 1] = SUM_M[l] + ((l + 1) % 10 == 0 ? 0 : GROW[l]); }
    }

    public final int[] levels = new int[ALL];
    public final boolean[] autoOwned = new boolean[COUNT];
    public final boolean[] autoOn = new boolean[COUNT];
    public double money = START_MONEY;
    public int prestige = 0;
    /** Очки престижа и купленные улучшения магазина (по четыре пункта из Content.SHOP_*). */
    public int pts = 0;
    public final int[] shop = new int[Content.SHOP_COST.length];
    public int relicOwned = 0;
    public final int[] equip = {-1, -1, -1};
    public int figDone = 0, achClaimed = 0, flags = 0;
    public double bought = 0, maxMoney = START_MONEY;
    public int bestLevel = 0;
    public int dayStreak = 0, buyCount = 0;
    public long lastDay = -1000;
    private double autoTimer = 0;
    /** Сколько глав уже записано в дневник; −1 — игра только загружена. */
    private int chapNoted = -1;
    /** Школа текущего забега (−1 — без школы) и мир (0 Луг, 1 Лес, 2 Лава, 3 Лёд). Меняются, пока в забеге ничего не куплено. */
    public int school = -1, world = 0;
    public final int[] gems = new int[4];
    public final int[] furType = {-1, -1, -1};
    /** Сколько секунд ещё варить. Считается проверенным временем (игра и отсутствие), поэтому перевод часов печь не ускоряет. */
    public final double[] furLeft = new double[3];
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
    // ---- 2.0
    /** Выбор перков в этом забеге: 0 — ещё не выбран (действует A), 1 — A, 2 — B. */
    public final int[] perkPick = new int[PERKS];
    /** Выбор прошлого забега: его можно повторить одним нажатием. */
    public final int[] perkLast = new int[PERKS];
    /** Подготовка к забегу после престижа: автоулучшения ждут, пока игрок выберет школу и мир. */
    public boolean prep = false;
    /** Как тратят деньги автоулучшения: 0 — всё сразу, 1 — бережно (покупка не дороже десятой части денег). */
    public int autoMode = 1;
    /** Гость, который ждёт ответа (−1 нет), и сколько секунд игры осталось до следующего. */
    public int guest = -1;
    public double guestIn = 240;
    public int guestsMet = 0;
    /** Временные эффекты: осталось секунд. Группа — для эффекта «Солист». */
    public final double[] buff = new double[BUFFS];
    public int buffGroup = 0;
    /** «Долгая репетиция»: сколько денег придёт, когда закончится. */
    public double rehearsal = 0;
    /** Афиша недели: группа фигур с доходом ×1,5 (−1 — нет). Ставит интерфейс по дате. */
    public int weekGroup = -1;
    public double playSeconds = 0;
    /** Сколько длится забег вместе с отсутствием. */
    public double runSeconds = 0;
    /**
     * Сколько подарков дня можно забрать по проверенному времени: за сутки прибавляется один, больше двух не копится.
     * Обычному игроку не мешает никогда, а перевод часов вперёд лишних подарков не даёт.
     */
    public static final double GIFTS_MAX = 2;
    public double gifts = GIFTS_MAX;
    /** История для страницы «Итоги». */
    public final History history = new History();
    public static final int B_INCOME = 0, B_PRICE = 1, B_GROUP = 2, B_REHEARSE = 3, B_TOUR = 4, BUFFS = 5;
    /** Новая собранная фигура (номер) — интерфейс заберёт и покажет сообщение. -1 если нет. */
    public int newFigure = -1;

    void copyFrom(Economy o) {
        System.arraycopy(o.levels, 0, levels, 0, ALL);
        System.arraycopy(o.autoOwned, 0, autoOwned, 0, COUNT); System.arraycopy(o.autoOn, 0, autoOn, 0, COUNT);
        System.arraycopy(o.shop, 0, shop, 0, shop.length); System.arraycopy(o.equip, 0, equip, 0, 3);
        System.arraycopy(o.gems, 0, gems, 0, 4); System.arraycopy(o.furType, 0, furType, 0, 3); System.arraycopy(o.furLeft, 0, furLeft, 0, 3);
        System.arraycopy(o.petLvl, 0, petLvl, 0, 3); System.arraycopy(o.petXp, 0, petXp, 0, 3); System.arraycopy(o.brk, 0, brk, 0, COUNT);
        System.arraycopy(o.perkPick, 0, perkPick, 0, PERKS); System.arraycopy(o.perkLast, 0, perkLast, 0, PERKS); System.arraycopy(o.buff, 0, buff, 0, BUFFS);
        money = o.money; prestige = o.prestige; pts = o.pts; relicOwned = o.relicOwned; figDone = o.figDone; achClaimed = o.achClaimed; flags = o.flags;
        bought = o.bought; maxMoney = o.maxMoney; bestLevel = o.bestLevel; dayStreak = o.dayStreak; buyCount = o.buyCount; lastDay = o.lastDay;
        school = o.school; world = o.world; chapRead = o.chapRead; seen = o.seen; skin = o.skin; trial = o.trial; trialDone = o.trialDone;
        prep = o.prep; autoMode = o.autoMode; guest = o.guest; guestIn = o.guestIn; guestsMet = o.guestsMet; buffGroup = o.buffGroup; rehearsal = o.rehearsal;
        playSeconds = o.playSeconds; gifts = o.gifts; runSeconds = o.runSeconds; autoTimer = 0; chapNoted = -1; newFigure = -1; newTrial = -1;
        history.copyFrom(o.history);
    }

    public int cap(int i) { return i < COUNT ? MAX_LEVEL + BRK_STEP * brk[i] : MAX_LEVEL; }

    public int total() { int t = 0; for (int i = 0; i < COUNT; i++) t += levels[i]; return t; }

    // ---------------------------------------------------------------- реликвии и бонусы
    public boolean has(int relic) { for (int r : equip) if (r == relic) return true; return false; }
    public boolean owns(int relic) { return (relicOwned & (1 << relic)) != 0; }
    public int slots() { return 2 + shop[3]; }
    public boolean darkOpen() { return prestige >= DARK_OPEN_AT; }

    public double perkBonus() {
        double b = 1; int t = total();
        for (int i = 0; i < PERKS; i++) if (t >= PERK_NEED[i]) b *= perkValue(i, perkPick[i]);
        return chapterOn(6) ? b * 1.1 : b;
    }

    /** Группы, где в этом забеге все десять способностей дошли до 100 уровня. */
    public int fullGroups() { int n = 0; for (int g = 0; g < 5; g++) if (figCount(g) == 10) n++; return n; }
    public int countAt(int level) { int n = 0; for (int i = 0; i < COUNT; i++) if (levels[i] >= level) n++; return n; }
    public boolean perkOn(int k) { return total() >= PERK_NEED[k]; }
    public boolean perkB(int k) { return perkPick[k] == 2 && perkOn(k); }
    /** Сколько активных перков ждут выбора. */
    public int perkWaiting() { int n = 0, t = total(); for (int k = 0; k < PERKS; k++) if (t >= PERK_NEED[k] && perkPick[k] == 0) n++; return n; }
    public boolean pickPerk(int k, int variant) {
        if (!perkOn(k) || perkPick[k] != 0 || variant < 1 || variant > 2) return false;
        perkPick[k] = variant;
        history.note(History.EV_PERK, k * 2 + variant - 1, playSeconds);
        return true;
    }

    /** Сколько ждущих перков можно выбрать так же, как в прошлом забеге. */
    public int perkRepeatable() { int n = 0, t = total(); for (int k = 0; k < PERKS; k++) if (t >= PERK_NEED[k] && perkPick[k] == 0 && perkLast[k] != 0) n++; return n; }
    public void repeatPerks() { for (int k = 0; k < PERKS; k++) if (perkLast[k] != 0) pickPerk(k, perkLast[k]); }

    /** Множитель за n престижей: ×1, ×2, ×5, ×10, а дальше за каждый бис +5. */
    public static double prestigeMultAt(int n) { return n <= PRESTIGE_MAX ? PRESTIGE_MULT[Math.max(0, n)] : PRESTIGE_MULT[PRESTIGE_MAX] + ENCORE_ADD * (n - PRESTIGE_MAX); }
    public double prestigeMult() { return prestigeMultAt(prestige) + (has(3) ? 1 : 0); }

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
        b *= 1 + 0.15 * trialsDoneCount();
        if (buff[B_INCOME] > 0) b *= 2;
        if (buff[B_REHEARSE] > 0) b *= 0.5;
        if (trial == 1) b *= 0.5;
        if (trial == 4) b *= 0.6;
        return b;
    }

    /** Из чего складывается доход: множители в порядке Report.PART. Их произведение на доход способностей и есть доход в секунду. */
    double[] parts() {
        boolean bare = trial == 3;
        double temp = (buff[B_INCOME] > 0 ? 2 : 1) * (buff[B_REHEARSE] > 0 ? 0.5 : 1);
        double rule = trial == 1 ? 0.5 : trial == 4 ? 0.6 : 1;
        return new double[]{perkBonus(), bare ? 1 : prestigeMult(), bare ? 1 : figMult(), bare ? 1 : 1 + achPercent() / 100.0, bare ? 1 : relicMult(), extraMult(), 1 + 0.15 * trialsDoneCount(), temp * rule};
    }
    /** Доход способностей до общих множителей, но со школой, афишей, соседями и замедлением от «Тьмы». */
    double partsBase() { double b = bonus(); return b > 0 ? income() / b : 0; }

    /** Множитель дохода от одного перка: 1 — прибавка (она же действует, пока выбор не сделан), 2 — особый вариант. */
    public double perkValue(int k, int variant) {
        if (variant != 2) return PERK_MULT[k];
        return k == 4 ? 1 + PB5 * fullGroups() : k == 5 ? 1 + PB6 * countAt(250) : k == 6 ? 1 + Math.min(PB7_MAX, PB7 * runSeconds / 3600) : k == 7 ? 1 + PB8 * countAt(500) : 1;
    }
    /** Множитель группы от школы забега. */
    public double schoolMult(int group) { return school < 0 || group > 4 ? 1 : SCHOOL[school][group]; }

    /** На сколько процентов тёмные способности замедляют обычные. */
    public int slowPercent() {
        if (has(6) || !darkOpen()) return 0;
        int s = 0;
        for (int j = 0; j < DARK; j++) s += Math.min(8, Math.round(levels[COUNT + j] / 12f));
        return Math.min(50, s);
    }

    /** Штраф одной тёмной способности, в процентах. */
    public int darkPenalty(int j) { return has(6) ? 0 : Math.min(8, Math.round(levels[COUNT + j] / 12f)); }

    /** Во сколько раз отметки подняли доход: таблица по уровню, чтобы не перебирать отметки на каждом кадре. */
    private static final int[] MIL = new int[ABS_MAX + 1];
    static { for (int l = 0; l <= ABS_MAX; l++) { int m = 1; for (int x : MILESTONES) if (l >= x) m *= 2; for (int x : MIL_EXTRA) if (l >= x) m *= 2; MIL[l] = m; } }
    private static int mil(int l) { return MIL[l]; }

    /** Доход способности без каких-либо бонусов. */
    double plainRate(int i) { int l = levels[i]; return l == 0 ? 0 : l * RATE_BASE[i] * mil(l); }

    /** Доход способности на уровне l со школой, афишей и соседями, но без общих бонусов. Нужен, чтобы сравнивать покупки. */
    double rateAt(int i, int l) { return l * RATE_BASE[i] * mil(l) * groupMult(i); }
    private double rawRate(int i) { return rawRate(i, chapterOn(2)); }
    private double rawRate(int i, boolean friends) { int l = levels[i]; return l == 0 ? 0 : l * RATE_BASE[i] * mil(l) * groupMult(i, friends); }

    // ---------------------------------------------------------------- 0.4.0: школы, миры, самоцветы, питомцы, главы
    /** Школа забега и «дружба соседей» (глава 3) для одной способности. */
    public double groupMult(int i) { return groupMult(i, chapterOn(2)); }
    private double groupMult(int i, boolean friends) {
        if (i >= COUNT) return 1;
        double m = 1;
        int g = i / 10;
        if (school >= 0) m *= SCHOOL[school][g];
        if (g == weekGroup) m *= 1.5;
        if (buff[B_GROUP] > 0 && g == buffGroup) m *= 3;
        if (friends) {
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
    /** Мир выбирают, пока в забеге ничего не куплено. Школу можно выбрать и позже, но один раз за забег. */
    public boolean canPickRun() { return prep || total() == 0; }
    public boolean canPickSchool() { return trial < 0 && (school < 0 || canPickRun()); }
    public boolean setSchool(int s) { if (!canPickSchool() || s < -1 || s > 2) return false; school = s; return true; }
    public void startRun() { prep = false; }
    public boolean setWorld(int w) { if (!canPickRun() || w < 0 || w > 3 || !worldOpen(w)) return false; world = w; return true; }

    /** Общие бонусы 0.4.0 к доходу: главы, рубины, искра-питомец, мир. */
    public double extraMult() {
        double m = 1 + 0.02 * chapCount();
        m *= 1 + 0.02 * Math.min(40, gems[0]);
        m *= 1 + 0.03 * petLevel(0);
        m *= world == 0 ? 1.05 : world == 1 ? FOREST_INCOME : world == 2 ? 1.3 : 0.9;
        return m;
    }

    // самоцветы
    public int furnaces() { return 1 + Math.min(2, prestige); }
    public double gemCost(int t) { return Math.max(START_MONEY * 100, steadyIncome() * 600 * (1 + 0.15 * gems[t])); }
    public int freeFurnace() { for (int s = 0; s < furnaces(); s++) if (furType[s] < 0) return s; return -1; }
    public boolean cook(int t) {
        int s = freeFurnace(); double c = gemCost(t);
        if (s < 0 || money < c || gems[t] >= 99) return false;
        money -= c; furType[s] = t; furLeft[s] = GEM_SEC[t];
        return true;
    }
    public boolean furReady(int s) { return furType[s] >= 0 && furLeft[s] <= 0; }
    public int furReadyCount() { int n = 0; for (int s = 0; s < furnaces(); s++) if (furReady(s)) n++; return n; }
    public boolean collect(int s) {
        if (!furReady(s)) return false;
        gems[furType[s]] = Math.min(99, gems[furType[s]] + 1); furType[s] = -1;
        return true;
    }

    // туман неизвестности
    public boolean fog() { return (flags & FLAG_NOFOG) == 0; }
    /** Открыта ли вкладка. Пока не было престижа, вкладки появляются по мере прогресса. */
    public boolean pageOpen(int pg) {
        if (!fog() || prestige > 0) return true;
        switch (pg) {
            case 1: case 2: case 3: case 4: return maxMoney >= pageMoney(pg) || levels[pg * 10] > 0 || levels[pg * 10 - 1] > 0;
            case 6: return maxMoney >= 500;
            case 7: return maxMoney >= 5000;
            case 8: return bestLevel >= 50;
            case 9: return bought >= 3;
            case 10: return bestLevel >= 200;
            case 11: return relicOwned != 0 || maxMoney >= 1e9;
            case 12: return maxMoney >= 1e5;
            case 13: return playSeconds >= 120 || bought >= 25;
            default: return true;
        }
    }
    /** Сколько денег надо накопить, чтобы открылась страница фигур: половина цены её первой способности. */
    public double pageMoney(int pg) { return PRICE_BASE[pg * 10] / 2; }
    public String pageHint(int pg) {
        switch (pg) {
            case 1: case 2: case 3: case 4: return L.f("накопить %s", Fmt.num(pageMoney(pg)));
            case 6: return L.f("накопить %s", Fmt.num(500)); case 7: return L.f("накопить %s", Fmt.num(5000));
            case 8: return L.t("довести способность до 50 ур."); case 9: return L.t("купить 3 уровня");
            case 10: return L.t("довести способность до 200 ур."); case 11: return L.f("накопить %s", Fmt.num(1e9));
            case 12: return L.f("накопить %s", Fmt.num(1e5)); case 13: return L.t("поиграть две минуты"); default: return "";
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
        boolean friends = chapterOn(2);
        for (int i = 0; i < COUNT; i++) d += rawRate(i, friends) * k;
        for (int i = COUNT; i < ALL; i++) d += rawRate(i, friends);
        return d * bonus();
    }

    /** Доход без временных эффектов. По нему считаются отсутствие, подарки, деньги гостей и цена варки: включённый на минуту эффект их не раздувает. */
    public double steadyIncome() {
        double a = buff[B_INCOME], b = buff[B_REHEARSE], c = buff[B_GROUP];
        if (a <= 0 && b <= 0 && c <= 0) return income();
        buff[B_INCOME] = buff[B_REHEARSE] = buff[B_GROUP] = 0;
        double d = income();
        buff[B_INCOME] = a; buff[B_REHEARSE] = b; buff[B_GROUP] = c;
        return d;
    }

    // ---------------------------------------------------------------- покупки
    public double priceMult() {
        double m = (has(1) ? 1.05 : 1) * (1 - 0.02 * shop[1]) * (1 - 0.01 * Math.min(30, gems[1])) * (1 - 0.01 * petLevel(2)) * (trial == 2 ? 2 : trial == 4 ? 1.5 : 1);
        if (buff[B_PRICE] > 0) m *= 0.75;
        if (prestige > PRESTIGE_MAX) {
            int n = prestige - PRESTIGE_MAX;
            m *= Math.pow(ENC, Math.min(10, n));   // первые десять бисов каждый дороже предыдущего
            // дальше цены идут почти вровень с множителем: иначе забеги сжимаются до секунд (в beta1 — 185 тысяч престижей за год)
            if (n > 10) m *= Math.pow(prestigeMultAt(prestige) / prestigeMultAt(PRESTIGE_MAX + 10), ENC_LATE);
        }
        return m;
    }

    /** Накопленная цена первых l уровней при базовой цене 1, со скидками перков на свои полосы уровней. */
    private double cum(double[] sum, int l, boolean low, boolean mid) {
        double c = sum[l];
        if (low) c -= PB1 * sum[Math.min(l, PB1_TO)];
        if (mid && l > PB4_FROM) c -= PB4 * (sum[Math.min(l, PB4_TO)] - sum[PB4_FROM]);
        return c;
    }

    public double price(int i, int level) {
        if (has(2) && (level + 1) % 10 == 0) return 0;
        double k = perkB(0) && level < PB1_TO ? 1 - PB1 : 1;
        if (level >= PB4_FROM && level < PB4_TO && perkB(3)) k *= 1 - PB4;
        return Math.ceil(PRICE_BASE[i] * GROW[level] * k * priceMult());
    }

    /** Сколько стоит и сколько уровней даст покупка: mode = 1, 10, 25 или 0 (MAX — на все деньги). Возвращает {цена, уровни}. */
    public double[] quote(int i, int mode) { return quote(i, mode, money); }

    private double[] quote(int i, int mode, double budget) { return quote(i, mode, budget, 1); }

    private double[] quote(int i, int mode, double budget, double cut) {
        double[] sum = has(2) ? SUM_M : SUM;
        boolean low = perkB(0), mid = perkB(3);
        double unit = PRICE_BASE[i] * priceMult() * cut;
        int l = levels[i], room = cap(i) - l, n;
        double from = cum(sum, l, low, mid);
        if (room <= 0) return new double[]{0, 0};
        if (mode > 0) n = Math.min(room, mode);
        else {
            int lo = 0, hi = room;   // самый большой набор уровней, на который хватает денег
            while (lo < hi) { int m = (lo + hi + 1) >>> 1; if (Math.ceil(unit * (cum(sum, l + m, low, mid) - from)) <= budget) lo = m; else hi = m - 1; }
            n = lo;
        }
        return new double[]{Math.ceil(unit * (cum(sum, l + n, low, mid) - from)), n};
    }

    public boolean buy(int i, int mode) {
        if (!pay(i, quote(i, mode))) return false;
        prep = false;
        return true;
    }

    private boolean pay(int i, double[] q) {
        if (q[1] == 0 || q[0] > money) return false;
        if (prestige == 0 && levels[i] == 0 && i % 10 == 0) history.note(History.EV_PAGE, i / 10, playSeconds);
        money -= q[0]; levels[i] += (int) q[1];
        bought += q[1]; best(levels[i]);
        buyCount++;
        return true;
    }

    private void best(int level) {
        if (level <= bestLevel) return;
        for (int m = 100; m <= ABS_MAX; m += m == 100 ? 400 : 100) if (bestLevel < m && level >= m) history.note(History.EV_LEVEL, m, playSeconds);
        bestLevel = level;
    }

    /** Автоулучшение способности стоит дорого: примерно как 1000 её первых уровней. */
    public double autoPrice(int i) { return Math.ceil(PRICE_BASE[i] * 1000); }

    public boolean buyAuto(int i) {
        if (autoOwned[i] || money < autoPrice(i)) return false;
        money -= autoPrice(i); autoOwned[i] = true; autoOn[i] = true;
        return true;
    }

    public int autoCount() { int n = 0; for (boolean b : autoOwned) if (b) n++; return n; }

    /** Как часто срабатывают автоулучшения, в секундах: магазин престижа ускоряет. */
    public double autoInterval() { return Math.max(0.25, 1.0 - 0.15 * shop[0]) * (world == 2 ? 2 : 1); }

    /** Автоулучшения тратят деньги на уровни: способности по порядку. В бережном режиме — не больше десятой части денег за раз. */
    public void autoBuy() {
        if (trial == 0 || prep) return;   // испытание «Тишина» или подготовка к забегу
        boolean careful = autoMode == 1 && total() > 0;   // самую первую покупку забега делают на все деньги, иначе бережный режим её не дождался бы
        for (int i = 0; i < COUNT; i++) if (autoOwned[i] && autoOn[i] && levels[i] < cap(i)) pay(i, quote(i, 0, careful ? money / 10 : money, 1 - AUTO_CUT * shop[0]));
    }

    public void tick(double seconds) {
        seconds = Math.max(0, seconds);
        money = Math.min(MONEY_CAP, money + income() * seconds);
        if (has(5)) money *= Math.pow(0.98, seconds / 60.0);   // «Дырявый кошелёк»
        playSeconds += seconds;
        history.tick(this, seconds);
        clock(seconds);
        tickGuests(seconds);
        autoTimer += seconds;
        if (autoTimer >= autoInterval()) { autoTimer = 0; autoBuy(); }
        if (money > maxMoney) maxMoney = money;
        noDeadEnd();
        updateFigures();
        checkTrial();
        updateSeen();
        int c = chapCount();
        if (chapNoted >= 0) for (int k = chapNoted; k < c; k++) history.note(History.EV_CHAPTER, k, playSeconds);
        chapNoted = c;
        for (int k = 0; k < 3; k++) {
            if (!petOpen(k) || petLvl[k] >= 10) continue;
            addPetXp(k, seconds * (world == 1 ? FOREST_GROW : 1));
        }
    }

    /** Проверенное время идёт и в игре, и в отсутствие: варятся самоцветы и копится право на подарок дня. */
    private void clock(double sec) {
        for (int s = 0; s < 3; s++) if (furLeft[s] > 0) furLeft[s] = Math.max(0, furLeft[s] - sec * (world == 1 ? FOREST_GROW : 1));
        gifts = Math.min(GIFTS_MAX, gifts + sec / 86400);
        if (!prep) runSeconds += sec;
    }
    /** Игра была закрыта столько секунд (по часам, которые нельзя перевести: см. SaveFile.awaySeconds). */
    public void away(double seconds) { if (seconds > 0) clock(seconds); }

    // ---------------------------------------------------------------- 2.0: гости и временные эффекты
    /** Гости приходят, пока игра открыта, и ждут ответа сколько угодно: пропустить их нельзя. */
    public double guestPause() { return 600 * (perkB(2) ? 0.65 : 1) * (1 - 0.08 * shop[5]) * (world == 0 ? MEADOW_GUESTS : 1); }

    private void tickGuests(double sec) {
        for (int b = 0; b < BUFFS; b++) {
            if (b == B_TOUR || buff[b] <= 0) continue;
            buff[b] = Math.max(0, buff[b] - sec);
            if (b == B_REHEARSE && buff[b] == 0) { gain(rehearsal); rehearsal = 0; }
        }
        if (guest >= 0 || maxMoney < 1000) return;
        guestIn -= sec;
        if (guestIn <= 0) callGuest();
    }

    /** Кто придёт: по кругу со сдвигом, чтобы гости не повторялись подряд. */
    public void callGuest() {
        if (guest >= 0) return;
        guest = (guestsMet * 5 + 2 * (guestsMet / Content.GUESTS)) % Content.GUESTS;
        guestIn = guestPause();
    }

    private void gain(double v) { money = Math.min(MONEY_CAP, money + v); if (money > maxMoney) maxMoney = money; }

    /** Деньги от гостя: несколько минут обычного дохода. */
    public double guestMoney(double minutes) { return Math.max(200, steadyIncome() * 60 * minutes); }

    /** Самая сильная группа фигур (для «Солиста»). */
    public int topGroup() {
        int best = 0; double bv = -1;
        for (int g = 0; g < 5; g++) { double v = 0; for (int j = 0; j < 10; j++) v += rawRate(g * 10 + j); if (v > bv) { bv = v; best = g; } }
        return best;
    }

    public int gemsTotal() { return gems[0] + gems[1] + gems[2] + gems[3]; }
    public boolean allRelics() { return Integer.bitCount(relicOwned & ((1 << Content.RELICS) - 1)) >= Content.RELICS; }
    public static final int TRADE_GEMS = 6;
    /** Можно ли выбрать вариант гостя. Нельзя обмен у торговца, если не хватает самоцветов или реликвии кончились, и занятие с питомцами, когда все выросли. */
    public boolean guestCan(int variant) {
        if (guest < 0) return false;
        if (guest == 3 && variant == 1) return !petsGrown();
        return !(guest == 5 && variant == 0 && (gemsTotal() < TRADE_GEMS || allRelics()));
    }
    /** Все открытые питомцы уже на высшем уровне: заниматься с ними незачем. */
    public boolean petsGrown() { for (int k = 0; k < 3; k++) if (petOpen(k) && petLvl[k] < 10) return false; return true; }

    /** Ответ гостю: variant 0 или 1. Возвращает номер найденной реликвии, самоцвета или −1. */
    public int answerGuest(int variant, Random rnd) {
        if (!guestCan(variant)) return -1;
        int g = guest, res = -1;
        guest = -1; guestsMet++;
        switch (g * 2 + variant) {
            case 0: gain(guestMoney(5)); break;                                     // скрипач: сейчас
            case 1: buff[B_INCOME] = 480; break;                                    //          или дольше
            case 2: buff[B_PRICE] = 600; break;                                     // настройщик: скидка
            case 3: { int i = lastOpened(), n = tunerLevels(i); levels[i] += n; bought += n; best(levels[i]); break; }
            case 4: gain(guestMoney(6)); break;                                     // меценат: деньги
            case 5: { int t = usefulGem(rnd); gems[t] = Math.min(99, gems[t] + 1); res = t; break; }
            case 6: buffGroup = topGroup(); buff[B_GROUP] = 360; break;             // дирижёр: солист
            case 7: for (int k = 0; k < 3; k++) if (petOpen(k)) addPetXp(k, 900); break;
            case 8: rehearsal = guestMoney(12); buff[B_REHEARSE] = 300; break;      // репетиция
            case 9: gain(guestMoney(5)); break;
            case 10: {                                                              // торговец: 6 самоцветов за реликвию
                for (int n = 0; n < TRADE_GEMS; n++) { int m = 0; for (int k = 1; k < 4; k++) if (gems[k] > gems[m]) m = k; gems[m]--; }
                res = dropRelic(rnd); break;
            }
            case 11: gain(guestMoney(5)); break;
            case 12: buff[B_TOUR] = 1; break;                                       // гастроли: следующее отсутствие ×1,5
            default: buff[B_INCOME] = 480; break;
        }
        return res;
    }

    /** Сколько уровней даст настройщик: до пяти, но не дороже четверти часа дохода. Без предела он дарил бы под конец забега целые часы. */
    public int tunerLevels() { return tunerLevels(lastOpened()); }
    private int tunerLevels(int i) {
        double budget = guestMoney(15), sum = 0; int n = 0;
        while (n < 5 && levels[i] + n < cap(i)) { sum += price(i, levels[i] + n); if (n > 0 && sum > budget) break; n++; }
        return n;
    }
    /** Подарок мецената: из тех самоцветов, которые ещё что-то прибавят. */
    private int usefulGem(Random rnd) {
        int n = 0; for (int k = 0; k < 4; k++) if (gems[k] < GEM_FULL[k]) n++;
        if (n == 0) return rnd.nextInt(4);
        int q = rnd.nextInt(n);
        for (int k = 0; ; k++) if (gems[k] < GEM_FULL[k] && q-- == 0) return k;
    }

    /** Самая дальняя из купленных способностей, у которой ещё есть запас уровней. */
    private int lastOpened() { for (int i = COUNT - 1; i >= 0; i--) if (levels[i] > 0 && levels[i] < cap(i)) return i; return 0; }

    private void addPetXp(int k, double sec) {
        if (petLvl[k] >= 10) return;
        petXp[k] += sec;
        while (petLvl[k] < 10 && petXp[k] >= petNeed(petLvl[k])) { petXp[k] -= petNeed(petLvl[k]); petLvl[k]++; }
    }

    // ---------------------------------------------------------------- 0.5.0: сломать предел и испытания
    public boolean breakOpen() { return prestige >= 1; }
    /** Цена слома: примерно как десять уровней сверху, и дороже с каждым сломом. */
    public double breakCost(int i) { return Math.ceil(PRICE_BASE[i] * GROW[Math.min(ABS_MAX, cap(i))] * priceMult() * 10 * (brk[i] + 1)); }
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
        trial = t; prep = false; resetRun();
        return true;
    }
    private void resetRun() {
        for (int i = 0; i < ALL; i++) levels[i] = 0;
        for (int k = 0; k < PERKS; k++) { if (perkPick[k] != 0) perkLast[k] = perkPick[k]; perkPick[k] = 0; }
        for (int b = 0; b < BUFFS; b++) if (b != B_TOUR) buff[b] = 0;
        rehearsal = 0; autoTimer = 0; school = -1; runSeconds = 0;
        // «Разогрев»: за каждый уровень ещё одна группа начинает забег не с нуля
        for (int i = 0; i < 10 * shop[4]; i++) levels[i] = HEAT_LEVEL;
        money = START_MONEY;
        noDeadEnd();
    }
    /** Без купленных способностей денег всегда хватает хотя бы на первую: иначе при ценах выше обычных забег не начался бы никогда. */
    private void noDeadEnd() {
        if (levels[0] > 0 || total() > 0) return;
        double need = Math.ceil(PRICE_BASE[0] * priceMult());
        if (money < need) money = need;
    }
    public boolean quitTrial() { if (trial < 0) return false; trial = -1; return true; }
    private void checkTrial() {
        if (trial < 0 || figCount(trial) < 10) return;
        trialDone |= 1 << trial;
        for (int j = 0; j < 10; j++) { autoOwned[trial * 10 + j] = true; autoOn[trial * 10 + j] = true; }
        history.note(History.EV_TRIAL, trial, playSeconds);
        newTrial = trial; trial = -1;
    }

    // ---------------------------------------------------------------- фигуры
    public int figCount(int g) { int c = 0; for (int j = 0; j < 10; j++) if (levels[g * 10 + j] >= 100) c++; return c; }

    public boolean figDone(int g) { return (figDone & (1 << g)) != 0; }

    private void updateFigures() {
        for (int g = 0; g < 5; g++) {
            if (!figDone(g) && figCount(g) == 10) { figDone |= 1 << g; newFigure = g; history.note(History.EV_FIGURE, g, playSeconds); }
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
            case 13: return Math.min(Integer.bitCount(relicOwned), 3);
            case 14: return Math.min(guestsMet, 10);
            case 15: return perksPicked();
            case 16: return Math.min(countAt(500), 1) == 1 || bestLevel >= 500 ? 1 : 0;
            case 17: return Integer.bitCount(figDone & 31);
            case 18: return Math.min(gemsTotal(), 10);
            case 19: return Math.min(gemsTotal(), 60);
            case 20: return Math.min(trialsDoneCount(), 1);
            case 21: return trialsDoneCount();
            case 22: return Math.min(prestige, 3);
            case 23: return Math.min(prestige, 8);
            case 24: return Math.min(brokenCount(), 10);
            case 25: return Math.min(brokenCount(), 100);
            case 26: { int m = 0; for (int k = 0; k < 3; k++) if (petLvl[k] >= 10) m++; return m; }
            case 27: return Integer.bitCount(relicOwned & ((1 << Content.RELICS) - 1));
            case 28: return Math.min(guestsMet, 100);
            default: { int m = 0; for (int j = 0; j < DARK; j++) if (levels[COUNT + j] >= 100) m++; return m; }
        }
    }

    public int perksPicked() { int n = 0; for (int x : perkPick) if (x != 0) n++; return Math.min(n, 5); }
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
        history.note(History.EV_RELIC, r, playSeconds);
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
    public int offlineBonusPercent() { return (perkB(1) ? 30 : 0) + (school == 0 ? (int) CIRCLE_AWAY : 0) + (buff[B_TOUR] > 0 ? 50 : 0) + shop[2] * 10 + (has(4) ? 20 : 0) + 4 * Math.min(25, gems[2]) + 5 * petLevel(1); }
    public int offlineMax() { return chapterOn(4) ? 12 * 3600 : OFFLINE_MAX_SECONDS; }

    /** Сколько накопилось, пока игры не было: половина обычного дохода, не больше 8 часов. */
    public double offlineAmount(double seconds) {
        double full = offlineMax(), s = Math.min(Math.max(0, seconds), full);
        s += TAIL * Math.max(0, Math.min(seconds, TAIL_SECONDS) - full);   // дольше полного срока копится медленнее, но не останавливается
        // временные эффекты в отсутствие не работают и не тратятся: их часы стоят, пока игра закрыта
        return steadyIncome() * s * 0.5 * (1 + offlineBonusPercent() / 100.0) * (world == 3 ? 2 : 1);
    }

    /** Забирает накопленное за отсутствие. */
    public void claimOffline(double amount) { gain(amount); history.earned(amount); buff[B_TOUR] = 0; }

    /** Номер сегодняшнего подарка (1–7) или 0, если сегодня уже забран (или часы перевели). Пропущенные дни ничего не отнимают: следующий подарок ждёт. */
    public int dailyDay(long today) {
        if (lastDay >= today || bought < 10 || gifts < 0.5) return 0;   // в самом начале подарок только мешал бы первым шагам
        return (dayStreak < 7 ? dayStreak : 0) + 1;
    }

    /** Подарок забрали, когда часы спешили на несколько дней: не заставляем ждать этой даты, следующий будет завтра. */
    public void fixDay(long today) { if (lastDay > today + 1) lastDay = today; }

    /** Сколько из семи подарков уже забрано (для показа). */
    public int streakNow(long today) { return lastDay >= today || dayStreak < 7 ? dayStreak : 0; }

    public double dailyAmount(int day) { return Math.max(steadyIncome() * Content.DAILY_SECONDS[day - 1], START_MONEY * 100 * day); }

    /** Забирает подарок. Возвращает номер выпавшей реликвии (день 7), -1 если реликвии нет или все собраны, -2 если подарок уже забран. */
    public int claimDaily(long today, Random rnd) {
        int day = dailyDay(today);
        if (day == 0) return -2;
        money = Math.min(MONEY_CAP, money + dailyAmount(day));
        dayStreak = day; lastDay = today; gifts -= 1;
        int relic = -1;
        if (day == 7) { relic = dropRelic(rnd); flags |= FLAG_WEEK; }
        if (money > maxMoney) maxMoney = money;
        return relic;
    }

    // ---------------------------------------------------------------- престиж
    public int maxedCount() { int n = 0; for (int i = 0; i < COUNT; i++) if (levels[i] >= MAX_LEVEL) n++; return n; }

    /** Сколько сломов предела нужно для следующего престижа (0 для первых трёх). */
    public int breaksNeeded() { return prestige < PRESTIGE_MAX ? 0 : Math.min(100, ENCORE_BREAKS * (prestige - PRESTIGE_MAX + 1)); }
    public boolean canPrestige() { return maxedCount() >= PRESTIGE_NEED && brokenCount() >= breaksNeeded() && trial < 0; }

    /** Очки престижа за ближайший престиж. */
    public int nextPrestigePoints() { return (int) Math.round((prestige < PRESTIGE_MAX ? 12 * (prestige + 1) : 24) * (1 + 0.03 * Math.min(30, gems[3]))); }

    /** Сброс денег и уровней ради постоянного множителя и очков. Автоулучшения, фигуры, награды и реликвии остаются. */
    public boolean doPrestige() {
        if (!canPrestige()) return false;
        updateFigures();
        history.prestige(this);
        pts += nextPrestigePoints();
        prestige++;
        history.note(History.EV_PRESTIGE, prestige, playSeconds);
        trial = -1;
        resetRun(); prep = true;
        return true;
    }
}

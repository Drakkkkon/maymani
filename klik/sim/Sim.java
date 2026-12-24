package kz.klik.game;

import java.util.*;

/**
 * Симулятор баланса. Играет настоящим Economy.java разными стратегиями и печатает, где игрок окажется через 10 минут, час, сутки, неделю и месяц.
 * Запуск: klik/sim/run.sh. Это проверка математики, а не вторая игра: своих формул здесь нет.
 */
public final class Sim {
    static final double DAY = 86400;
    enum Buy { ROI, CHEAP, NEW }

    /** Привычки игрока. */
    static final class Plan {
        String name; Buy buy = Buy.ROI; double session = 1e18, pause = 0; int perks = 1; boolean guests = true, autos = true, gems = true, prestige = true, school = true;
        int autoMode = 0, guestPick = 1; double react = 1;
        Plan(String n) { name = n; }
    }

    static final class Res {
        final List<String> log = new ArrayList<>();
        final double[] ability = new double[50];
        double first500 = -1, longestGap; String gapAt = "";
        final List<Double> prestigeAt = new ArrayList<>();
        final TreeMap<Double, String> marks = new TreeMap<>();
        Economy e;
        boolean broken; String why = "";
    }

    static final double[] MARK = {600, 3600, DAY, 7 * DAY, 30 * DAY, 90 * DAY};
    static final String[] MARK_NAME = {"10 минут", "1 час", "1 сутки", "неделя", "месяц", "3 месяца"};

    static Res play(Plan pl, double until, long seed) {
        Economy e = new Economy(); Res r = new Res(); r.e = e;
        Random rnd = new Random(seed);
        Arrays.fill(r.ability, -1);
        double t = 0, sess = 0, lastNew = 0; int mark = 0, lastTotalNew = 0;
        e.autoMode = pl.autoMode;
        long day0 = 20000;
        while (t < until) {
            // --- начало захода
            long today = day0 + (long) (t / DAY);
            e.weekGroup = (int) ((today / 7) % 5);
            double end = t + pl.session;
            while (t < end && t < until) {
                if (e.dailyDay(today) != 0) e.claimDaily(today, rnd);
                double want = decide(e, pl, t, rnd);           // сколько ждать до следующей покупки
                for (int i = 0; i < 50; i++) if (r.ability[i] < 0 && e.levels[i] > 0) r.ability[i] = t;
                double step = Math.min(Math.max(pl.react, want), 60);
                if (pl.react > step) step = pl.react;
                step = Math.min(step, Math.min(end, until) - t);
                if (step <= 0) step = 1e-3;
                while (mark < MARK.length && t + step >= MARK[mark]) { r.marks.put(MARK[mark], line(e, MARK_NAME[mark])); mark++; }
                // длинный шаг дробим: автопокупка в игре срабатывает раз в секунду
                double left = step;
                double ds = e.autoCount() > 0 && !(e.prep) ? Math.max(1, Math.min(step, e.income() > 0 ? 10 : 1)) : step;
                while (left > 1e-9) { double d = Math.min(ds, left); e.tick(d); left -= d; }
                t += step; sess += step;
                // события
                for (int i = 0; i < 50; i++) if (r.ability[i] < 0 && e.levels[i] > 0) { r.ability[i] = t; }
                int news = news(e);
                if (news != lastTotalNew) { if (t - lastNew > r.longestGap && r.prestigeAt.size() < 3) { r.longestGap = t - lastNew; r.gapAt = String.format(Locale.US, "%.2f сут", lastNew / DAY); } lastNew = t; lastTotalNew = news; }
                if (r.first500 < 0 && e.bestLevel >= 500) r.first500 = t;
                if (pl.prestige && e.canPrestige()) { if (e.doPrestige()) { r.prestigeAt.add(t); e.dropRelic(rnd); shop(e); wear(e); newRun(e, pl); } }
                if (Double.isNaN(e.money) || Double.isInfinite(e.money) || e.money < 0 || Double.isInfinite(e.income())) { r.broken = true; r.why = "число сломалось: " + e.money + " / " + e.income(); return r; }
            }
            if (pl.pause > 0 && t < until) {
                while (mark < MARK.length && t + pl.pause >= MARK[mark]) { r.marks.put(MARK[mark], line(e, MARK_NAME[mark])); mark++; }
                double off = e.offlineAmount(pl.pause); t += pl.pause; e.claimOffline(off);
                if (pl.pause >= 3600) e.callGuest();
            }
        }
        return r;
    }

    /** Новое для игрока: способности, отметки уровней, фигуры, перки, главы, награды, гости, престижи, реликвии. */
    static int news(Economy e) {
        int n = 0;
        for (int i = 0; i < Economy.ALL; i++) { if (e.levels[i] > 0) n++; for (int m : Economy.MILESTONES) if (e.levels[i] >= m) n++; }
        return n + 100 * (Integer.bitCount(e.figDone) + e.perksPicked() + e.chapCount() + e.guestsMet + Integer.bitCount(e.relicOwned) + e.trialsDoneCount() + e.brokenCount()) + 10000 * e.prestige;
    }

    static void newRun(Economy e, Plan pl) {
        if (pl.school) e.setSchool(1);
        e.setWorld(Math.min(2, e.prestige)); 
        if (e.prestige >= 1) for (int t = 0; t < 5; t++) if (e.startTrial(t)) break;
        e.startRun();
    }
    static void shop(Economy e) { boolean any = true; int[] order = {1, 4, 0, 2, 3, 5}; while (any) { any = false; for (int k : order) if (e.shopBuy(k)) any = true; } }
    static void wear(Economy e) { int[] best = {3, 1, 5, 0, 2, 6, 4}; for (int s = 0; s < 3; s++) e.unequip(s); for (int r : best) e.equipRelic(r); }

    static double decide(Economy e, Plan pl, double t, Random rnd) {
        for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) e.claimAch(a);
        for (int k = 0; k < 8; k++) if (e.perkOn(k) && e.perkPick[k] == 0) e.pickPerk(k, pl.perks == 3 ? 1 + rnd.nextInt(2) : pl.perks);
        if (e.guest >= 0 && pl.guests) { int v = pl.guestPick; if (!e.guestCan(v)) v = 1 - v; e.answerGuest(v, rnd); }
        long now = (long) (t * 1000);
        for (int s = 0; s < 3; s++) e.collect(s, now);
        if (pl.gems && e.maxMoney > 1e5) for (int g : new int[]{0, 1, 3, 2}) if (e.gems[g] < (g == 0 ? 40 : 30) && e.freeFurnace() >= 0 && e.gemCost(g) <= e.money) e.cook(g, now);
        if (e.brokenCount() < e.breaksNeeded() || e.maxedCount() >= 45) for (int i = 0; i < 50; i++) e.breakLimit(i);
        if (pl.autos) for (int i = 0; i < 50; i++) if (!e.autoOwned[i] && e.levels[i] > 0 && e.money > 4 * e.autoPrice(i)) e.buyAuto(i);
        double inc = e.income(), wait = 60;
        for (int guard = 0; guard < 400; guard++) {
            int best = -1; double bv = Double.MAX_VALUE;
            for (int i = 0; i < Economy.ALL; i++) {
                if (i >= 50 && !e.darkOpen()) break;
                if (e.levels[i] >= e.cap(i) || !(i % 10 == 0 ? e.pageOpen(i / 10) || i >= 50 : e.levels[i - 1] > 0)) continue;
                double p = e.price(i, e.levels[i]), v;
                if (pl.buy == Buy.CHEAP) v = p;
                else if (pl.buy == Buy.NEW) { if (e.levels[i] == 0) v = p <= Math.max(e.money, inc * 1200) ? -1e9 - i : 1e300; else v = p > e.money ? p : -i; }
                else { int l = e.levels[i], n = 1; double i0 = e.income(); for (int m : Economy.MILESTONES) if (m > l) { n = m - l <= 12 ? m - l : 1; break; }
                    double[] q = e.quote(i, 1); double c = 0; for (int x = 0; x < n; x++) c += e.price(i, l + x);
                    e.levels[i] = l + n; double d = e.income() - i0; e.levels[i] = l; v = c / Math.max(d, 1e-300) + (c > e.money ? (c - e.money) / Math.max(i0, 1e-9) : 0); }
                if (v < bv) { bv = v; best = i; }
            }
            if (best < 0) return 60;
            double p = e.price(best, e.levels[best]);
            if (p > e.money) { wait = inc > 0 ? (p - e.money) / inc : 1; break; }
            if (!e.buy(best, p * 30 < e.money ? 10 : 1)) { e.buy(best, 1); }
            inc = e.income();
        }
        return wait;
    }

    static String line(Economy e, String name) {
        int open = 0; for (int i = 0; i < 50; i++) if (e.levels[i] > 0) open++;
        return String.format(Locale.US, "%s|%d|%d|%d|%d|%d|%s", name, open, e.total(), e.maxedCount(), Integer.bitCount(e.figDone), e.prestige, Fmt.num(e.income()));
    }

    static List<Plan> plans() {
        List<Plan> l = new ArrayList<>(); Plan p;
        p = new Plan("Активный, выгодное"); l.add(p);
        p = new Plan("Активный, дешёвое"); p.buy = Buy.CHEAP; l.add(p);
        p = new Plan("Активный, новое"); p.buy = Buy.NEW; l.add(p);
        p = new Plan("Обычный: 6 раз по 10 мин"); p.session = 600; p.pause = DAY / 6 - 600; p.react = 2; l.add(p);
        p = new Plan("Редкий: 2 раза по 10 мин"); p.session = 600; p.pause = DAY / 2 - 600; p.react = 2; l.add(p);
        p = new Plan("Без гостей, камней, школ"); p.session = 600; p.pause = DAY / 6 - 600; p.react = 2; p.guests = p.gems = p.school = false; l.add(p);
        p = new Plan("Обычный, перки B"); p.session = 600; p.pause = DAY / 6 - 600; p.react = 2; p.perks = 2; l.add(p);
        p = new Plan("Бережная автопокупка"); p.session = 600; p.pause = DAY / 6 - 600; p.react = 2; p.autoMode = 1; l.add(p);
        p = new Plan("Всё наугад"); p.session = 600; p.pause = DAY / 6 - 600; p.react = 2; p.perks = 3; p.guestPick = 0; p.buy = Buy.NEW; l.add(p);
        return l;
    }

    public static void main(String[] a) {
        double days = a.length > 0 ? Double.parseDouble(a[0]) : 30;
        for (int k = 1; k < a.length; k++) { String[] q = a[k].split("="); double v = Double.parseDouble(q[1]);
            switch (q[0]) { case "P": Economy.PRICE_STEP = v; break; case "R": Economy.RATE_STEP = v; break; case "g1": Economy.G1 = v; break; case "g2": Economy.G2 = v; break; case "g3": Economy.G3 = v; break; case "Q": Economy.PRICE_STEP_END = v; break; case "E": Economy.ENC = v; break; case "g4": Economy.G4 = v; break; } }
        Economy.rebuild();
        System.out.println("Стратегия | время | открыто из 50 | всего уровней | на 500 | фигур | престиж | доход/с");
        int idx = 0;
        for (Plan p : plans()) {
            if (System.getenv("ONLY") != null && !System.getenv("ONLY").contains(String.valueOf(idx++))) continue;   // ONLY=134 — только эти стратегии
            long t0 = System.nanoTime(); Res r = play(p, days * DAY, 7);
            System.out.println("== " + p.name + (r.broken ? "  СЛОМАНО " + r.why : ""));
            for (String s : r.marks.values()) System.out.println("   " + s.replace("|", " | "));
            StringBuilder b = new StringBuilder("   страницы:");
            for (int g = 0; g < 5; g++) b.append(' ').append(r.ability[g * 10] < 0 ? "—" : r.ability[g * 10] < 60 ? "сразу" : Fmt.time(r.ability[g * 10]));
            b.append(" · последняя способность: ").append(r.ability[49] < 0 ? "—" : Fmt.time(r.ability[49]));
            b.append(" · первая 500: ").append(r.first500 < 0 ? "—" : Fmt.time(r.first500));
            b.append("\n   престижи (сут):"); for (double x : r.prestigeAt) b.append(String.format(Locale.US, " %.1f", x / DAY));
            b.append(" · испытаний ").append(r.e.trialsDoneCount()).append(" · сломов ").append(r.e.brokenCount()).append(" · самоцветов ").append(r.e.gemsTotal()).append(" · рекорд денег ").append(Fmt.num(r.e.maxMoney)).append(" · глав ").append(r.e.chapCount());
            b.append(" · самый долгий перерыв без нового ").append(Fmt.time(r.longestGap)).append(" (после ").append(r.gapAt).append(")");
            System.out.println(b + String.format(Locale.US, "  [%.1f c]", (System.nanoTime() - t0) / 1e9));
        }
    }
}

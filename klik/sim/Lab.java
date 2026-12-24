package kz.klik.game;

import java.util.*;
import java.util.concurrent.*;

/**
 * Лаборатория баланса. Как и Sim, играет настоящим Economy.java, но игрок здесь настраивается целиком: перки, школа, мир, реликвии,
 * самоцветы, магазин, гости, автопокупка, подарки, расписание. Запуск: klik/sim/lab.sh <опыт>.
 */
public final class Lab {
    static final double H = 3600, DAY = 86400;

    /** Игрок. Поля меняются через with("поле=значение"). */
    static final class P implements Cloneable {
        String name = "";
        /** Расписание: длительность захода и перерыв. */
        double on = 600, off = DAY / 6 - 600;
        /** Перки: биты — где выбран B; −1 — решает сам по текущей выгоде; −2 — наугад. */
        int perks = 0;
        int school = 2, world = 2;
        int[] relics = {3, 1, 5, 0, 2, 6, 4};
        /** Самоцветы: порядок варки; пусто — не варит. */
        int[] gems = {0, 1, 3, 2};
        int[] shop = {1, 4, 0, 2, 3, 5};
        /** Гости: 0 — всегда первый ответ, 1 — всегда второй, 2 — с умом, −1 — не отвечает. */
        int guests = 2;
        /** Для опыта: одному гостю всегда отвечать одинаково (номер*2 + ответ). */
        int guestFix = -1;
        /** Автопокупка: 0 — всё сразу, 1 — бережно, −1 — не покупает автоулучшения. */
        int auto = 1;
        /** Покупки: 0 — по окупаемости до ближайшего удвоения, 1 — самое дешёвое, 2 — сначала новое, 3 — ленивый: сам только открывает способности и покупает автоулучшения. */
        int buy = 0;
        boolean gifts = true, poster = true, trials = true;
        long seed = 7;
        P with(String... kv) {
            try {
                P p = (P) clone();
                for (String q : kv) { String[] a = q.split("="); java.lang.reflect.Field f = P.class.getDeclaredField(a[0]); String v = a[1];
                    if (f.getType() == int.class) f.setInt(p, Integer.parseInt(v)); else if (f.getType() == double.class) f.setDouble(p, Double.parseDouble(v)); else if (f.getType() == boolean.class) f.setBoolean(p, v.equals("1")); else if (f.getType() == long.class) f.setLong(p, Long.parseLong(v));
                    else if (f.getType() == String.class) f.set(p, v); else f.set(p, v.isEmpty() || v.equals("-") ? new int[0] : v.chars().map(c -> c - '0').toArray()); }
                return p;
            } catch (Exception ex) { throw new RuntimeException(ex); }
        }
    }

    static final double[] MARK = {H, DAY, 7 * DAY, 30 * DAY, 90 * DAY, 365 * DAY};
    static final class R {
        P p; final List<Double> prest = new ArrayList<>(); final String[] mark = new String[MARK.length]; final int[] prestAt = new int[MARK.length]; final int[] openAt = new int[MARK.length]; final double[] incAt = new double[MARK.length];
        Economy e; double open50 = -1; double active; double gap; double gapAt; String broken = ""; int actions;
        double first() { return prest.isEmpty() ? 999 : prest.get(0) / DAY; }
        double nth(int n) { return prest.size() < n ? 999 : prest.get(n - 1) / DAY; }
    }

    static R play(P p, double days) {
        Economy e = new Economy(); R r = new R(); r.p = p; r.e = e; Random rnd = new Random(p.seed); Random pick = new Random(p.seed * 31);
        double until = days * DAY, t = 0, lastNew = 0; int mark = 0, news = 0; long day0 = 20000;
        e.autoMode = Math.max(0, p.auto); e.world = 0;
        while (t < until) {
            long today = day0 + (long) (t / DAY); e.weekGroup = p.poster ? (int) (today / 7 % 5) : -1;
            double end = Math.min(until, t + p.on);
            while (t < end) {
                if (p.gifts && e.dailyDay(day0 + (long) (t / DAY)) != 0) e.claimDaily(day0 + (long) (t / DAY), rnd);
                double wait = act(e, p, rnd, pick, r);
                double coarse = t < 60 * DAY ? 60 : 300;
                double step = Math.min(Math.min(Math.max(2, wait), coarse), end - t);
                if (e.trial < 0 && e.autoCount() > 0) step = Math.min(step, e.playSeconds < DAY ? 10 : coarse);
                for (double left = step; left > 1e-9; ) { double d = Math.min(e.autoCount() > 0 && step <= 60 ? 5 : 60, left); e.tick(d); left -= d; }
                t += step; r.active += step;
                while (mark < MARK.length && t >= MARK[mark]) snap(r, mark++);
                if (r.open50 < 0 && e.levels[49] > 0) r.open50 = t;
                int n = Sim.news(e); if (n != news) { if (t - lastNew > r.gap) { r.gap = t - lastNew; r.gapAt = lastNew; } lastNew = t; news = n; }
                if (e.canPrestige() && e.doPrestige()) { r.prest.add(t); e.dropRelic(rnd); newRun(e, p); }
                if (Double.isNaN(e.money) || Double.isInfinite(e.income()) || e.money < 0) { r.broken = "число сломалось"; return r; }
            }
            if (p.off > 0 && t < until) {
                double off = e.offlineAmount(p.off); e.away(p.off); t += p.off;
                while (mark < MARK.length && t >= MARK[mark]) snap(r, mark++);
                e.claimOffline(off); if (p.off >= 3600 && e.maxMoney >= 1000) e.callGuest();
            }
        }
        return r;
    }
    static void snap(R r, int m) {
        Economy e = r.e; int open = 0; for (int i = 0; i < 50; i++) if (e.levels[i] > 0) open++;
        r.prestAt[m] = e.prestige; r.openAt[m] = open; r.incAt[m] = e.steadyIncome();
        r.mark[m] = e.prestige > 0 ? e.prestige + " прест." : e.maxedCount() > 0 ? open + " откр., " + e.maxedCount() + " на 500" : open + " откр.";
    }
    static void newRun(Economy e, P p) {
        boolean any = true; while (any) { any = false; for (int k : p.shop) if (e.shopBuy(k)) { any = true; break; } }
        for (int s = 0; s < 3; s++) e.unequip(s);
        for (int x : p.relics) e.equipRelic(x);
        if (p.school >= 0) e.setSchool(p.school);
        int w = p.world; while (w > 0 && !e.worldOpen(w)) w--;
        e.setWorld(w);
        if (p.trials) for (int t = 0; t < 5; t++) if (e.startTrial(t)) break;
        e.startRun();
    }

    /** Всё, что игрок нажимает за один взгляд на экран. Возвращает, через сколько секунд хватит на следующую покупку. */
    static double act(Economy e, P p, Random rnd, Random pick, R r) {
        for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) { e.claimAch(a); r.actions++; }
        if (e.perkWaiting() > 0) for (int k = 0; k < 8; k++) if (e.perkOn(k) && e.perkPick[k] == 0) { e.pickPerk(k, perk(e, p, k, pick)); r.actions++; }
        if (e.school < 0 && p.school >= 0 && e.trial < 0) e.setSchool(p.school);
        for (int s = 0; s < 3; s++) if (e.equip[s] < 0 && s < e.slots()) for (int x : p.relics) if (e.equipRelic(x)) break;
        if (e.guest >= 0 && p.guests >= 0) { int v = p.guestFix >= 0 && p.guestFix / 2 == e.guest ? p.guestFix % 2 : p.guests == 2 ? guest(e, p) : p.guests; if (!e.guestCan(v)) v = 1 - v; e.answerGuest(v, rnd); r.actions++; }
        for (int s = 0; s < 3; s++) if (e.collect(s)) r.actions++;
        if (p.gems.length > 0 && e.maxMoney > 1e5) for (int g : p.gems) if (e.gems[g] < GEM_CAP[g] && e.freeFurnace() >= 0 && e.gemCost(g) <= e.money) { e.cook(g); r.actions++; }
        if (e.prestige > 0 && (e.brokenCount() < e.breaksNeeded() || e.maxedCount() >= 45)) for (int i = 0; i < 50; i++) if (e.breakLimit(i)) r.actions++;
        if (p.auto >= 0) for (int i = 0; i < 50; i++) if (!e.autoOwned[i] && e.levels[i] > 0 && e.money > 4 * e.autoPrice(i)) { e.buyAuto(i); r.actions++; }
        for (int guard = 0; guard < 300; guard++) {
            int best = -1, bn = 1; double bv = Double.MAX_VALUE, inc = e.income(), raw = 0, pm = e.priceMult(); boolean any = false;
            for (int i = 0; i < 50; i++) raw += e.rateAt(i, e.levels[i]);
            for (int i = 0; i < Economy.ALL; i++) {
                if (i == 50 && !e.darkOpen()) break;
                int l = e.levels[i];
                if (p.buy == 3 && l > 0 && i < 50 && e.autoOwned[i] && e.trial != 0) continue;
                if (l >= e.cap(i) || !(i % 10 == 0 ? i >= 50 || e.pageOpen(i / 10) : e.levels[i - 1] > 0)) continue;
                int n = 1; if (p.buy == 0) for (int m : Economy.MILESTONES) if (m > l) { if (m <= e.cap(i)) n = m - l; break; }
                double v, c; int take = n;
                if (p.buy == 0) {
                    v = Double.MAX_VALUE;
                    for (int q : n > 1 ? new int[]{1, n} : new int[]{1}) { double[] z = e.quote(i, q); double gain = (e.rateAt(i, l + (int) z[1]) - e.rateAt(i, l)) / Math.max(raw, 1e-300) * inc;
                        if (raw == 0) gain = 1; double w = z[0] / Math.max(gain, 1e-300) + Math.max(0, z[0] - e.money) / Math.max(inc, 1e-9); if (w < v) { v = w; take = (int) z[1]; } }
                } else if (p.buy == 3) { v = e.price(i, l) * (l == 0 ? 0.3 : 1); take = 1; } else { c = e.price(i, l); v = p.buy == 1 ? c : l == 0 ? (c <= Math.max(e.money, inc * 1200) ? -1e9 - i : 1e300) : c > e.money ? c : -i; take = 1; }
                if (v < bv) { bv = v; best = i; bn = take; }
            }
            if (best < 0) return 60;
            double[] q = e.quote(best, bn);
            if (q[0] > e.money) { double one = e.price(best, e.levels[best]); if (one <= e.money) { e.buy(best, 0); r.actions++; inc = e.income(); return Math.min(60, (q[0] - e.money) / Math.max(inc, 1e-9)); } return inc > 0 ? (one - e.money) / inc : 1; }
            if (!e.buy(best, bn)) return 60;
            r.actions++;
        }
        return 2;
    }
    static final int[] GEM_CAP = Economy.GEM_FULL;

    static int perk(Economy e, P p, int k, Random pick) {
        if (p.perks == -2) return 1 + pick.nextInt(2);
        if (p.perks >= 0) return (p.perks >> k & 1) + 1;
        if (k == 1) return p.off > 4 * p.on && e.offlineBonusPercent() < 50 ? 2 : 1;
        if (k == 2) return p.off == 0 && p.guests >= 0 ? 2 : 1;
        // сравнить доход и цены прямо сейчас
        double[] v = new double[3]; for (int x = 1; x <= 2; x++) { e.perkPick[k] = x; v[x] = e.income() / e.priceMult(); } e.perkPick[k] = 0;
        return v[2] > v[1] ? 2 : 1;
    }
    /** Разумный ответ гостю: деньги сразу, если скоро уходить; долгое — если игра ещё открыта. */
    static int guest(Economy e, P p) {
        boolean stay = p.on > 1200;
        switch (e.guest) { case 0: return stay ? 1 : 0; case 1: return e.levels[40] == 0 ? 1 : 0; case 2: return e.gemsTotal() < 100 ? 1 : 0; case 3: return e.petLevel(0) < 10 && !stay ? 1 : 0; case 4: return 0; case 5: return e.gemsTotal() >= 20 ? 0 : 1; default: return p.off > 0 ? 0 : 1; }
    }

    // ---------------------------------------------------------------- опыты
    static List<R> all(List<P> ps, double days) {
        ExecutorService ex = Executors.newFixedThreadPool(Math.max(1, Runtime.getRuntime().availableProcessors())); List<Future<R>> f = new ArrayList<>();
        for (P p : ps) f.add(ex.submit(() -> play(p, days)));
        List<R> out = new ArrayList<>(); try { for (Future<R> x : f) out.add(x.get()); } catch (Exception e) { throw new RuntimeException(e); } ex.shutdown(); return out;
    }
    static final P[] STYLES = {
            new P().with("name=Открыта всегда", "on=1e18", "off=0"),
            new P().with("name=6 раз по 10 мин"),
            new P().with("name=2 раза по 10 мин", "off=42600"),
            new P().with("name=Раз в 3 дня на 15 мин", "on=900", "off=258300")};
    /** Проверить другое число баланса: E.PB1=0.3 или E.SCHOOL_K=5,4,2. */
    static void econ(String q) {
        try { String[] a = q.split("="); java.lang.reflect.Field f = Economy.class.getDeclaredField(a[0]); f.setAccessible(true);
            if (f.getType() == int.class) f.setInt(null, Integer.parseInt(a[1])); else if (f.getType() == double.class) f.setDouble(null, Double.parseDouble(a[1]));
            else if (f.getType() == double[][].class) { String[] v = a[1].split(","); ((double[][]) f.get(null))[Integer.parseInt(v[0])][Integer.parseInt(v[1])] = Double.parseDouble(v[2]); }
            else { String[] v = a[1].split(","); Object arr = f.get(null); for (int i = 0; i < v.length; i++) if (arr instanceof int[]) ((int[]) arr)[i] = Integer.parseInt(v[i]); else ((double[]) arr)[i] = Double.parseDouble(v[i]); }
        } catch (Exception ex) { throw new RuntimeException(q, ex); }
    }
    static String f(double x) { return x >= 999 ? "—" : String.format(Locale.US, x < 10 ? "%.2f" : "%.1f", x); }
    static String mask(int m) { StringBuilder b = new StringBuilder(); for (int k = 0; k < 8; k++) b.append((m >> k & 1) == 0 ? 'A' : 'B'); return b.toString(); }
    /** Срок первого, третьего и N-го престижа и число престижей на разных сроках. */
    static String line(R r, double days) {
        StringBuilder b = new StringBuilder(); b.append(f(r.open50 < 0 ? 999 : r.open50 / DAY)).append(" | ").append(f(r.first())).append(" | ").append(f(r.nth(3))).append(" | ").append(f(r.nth(13)));
        for (int m = 3; m < MARK.length; m++) b.append(" | ").append(MARK[m] <= days * DAY + 1 ? r.prestAt[m] : "·"); return b.toString();
    }

    public static void main(String[] a) {
        String what = a.length > 0 ? a[0] : "styles"; double days = a.length > 1 ? Double.parseDouble(a[1]) : 90;
        List<String> kv = new ArrayList<>(); int only = -1; for (int i = 2; i < a.length; i++) if (a[i].startsWith("style=")) only = Integer.parseInt(a[i].substring(6)); else if (a[i].startsWith("E.")) econ(a[i].substring(2)); else kv.add(a[i]);
        Economy.rebuild();
        String[] base = kv.toArray(new String[0]); long t0 = System.nanoTime();
        for (int s = 0; s < STYLES.length; s++) {
            if (only >= 0 && only != s) continue;
            P st = STYLES[s].with(base); List<P> ps = new ArrayList<>(); List<String> nm = new ArrayList<>();
            switch (what) {
                case "perks": for (int m = 0; m < 256; m++) { ps.add(st.with("perks=" + m)); nm.add(mask(m)); } break;
                case "flip": flip(st, days); continue;
                case "perk1": for (int m : new int[]{0, 1, 2, 4, 8, 16, 32, 64, 128, 255, -1, -2}) { ps.add(st.with("perks=" + m)); nm.add(m == -1 ? "сам решает" : m == -2 ? "наугад" : mask(m)); } break;
                case "school": for (int sc = -1; sc < 3; sc++) { ps.add(st.with("school=" + sc)); nm.add(sc < 0 ? "без школы" : Content.SCHOOL_NAMES[sc]); } break;
                case "world": for (int w = 0; w < 4; w++) { ps.add(st.with("world=" + w)); nm.add(Content.WORLD_NAMES[w]); } break;
                case "runs": for (int sc = -1; sc < 3; sc++) for (int w = 0; w < 4; w++) { ps.add(st.with("school=" + sc, "world=" + w)); nm.add((sc < 0 ? "без школы" : Content.SCHOOL_NAMES[sc]) + " + " + Content.WORLD_NAMES[w]); } break;
                case "relics": for (int x = 0; x < 7; x++) for (int y = x + 1; y < 7; y++) for (int z = y + 1; z < 7; z++) { ps.add(st.with("relics=" + x + y + z)); nm.add(Content.RELIC_NAMES[x] + ", " + Content.RELIC_NAMES[y] + ", " + Content.RELIC_NAMES[z]); } break;
                case "relic1": ps.add(st.with("relics=-")); nm.add("без реликвий"); for (int x = 0; x < 7; x++) { ps.add(st.with("relics=" + x)); nm.add(Content.RELIC_NAMES[x]); } break;
                case "gems": for (String g : new String[]{"-", "0", "1", "2", "3", "0132", "1032", "3012", "2013"}) { ps.add(st.with("gems=" + g)); nm.add(g.equals("-") ? "не варит" : g.length() == 1 ? "только " + Content.GEM_NAMES[g.charAt(0) - '0'] : "сначала " + Content.GEM_NAMES[g.charAt(0) - '0']); } break;
                case "shop": for (String g : new String[]{"-", "0", "1", "2", "3", "4", "5", "140235", "012345", "214035", "314025"}) { ps.add(st.with("shop=" + g)); nm.add(g.equals("-") ? "без магазина" : g.length() == 1 ? "только " + Content.SHOP_NAMES[g.charAt(0) - '0'] : g); } break;
                case "guest1": for (int g = 0; g < 7; g++) for (int v = 0; v < 2; v++) { ps.add(st.with("guestFix=" + (g * 2 + v))); nm.add(Content.GUEST_NAMES[g] + ": " + Content.GUEST_BTN[g][v]); } break;
                case "guests": for (int g : new int[]{-1, 0, 1, 2}) { ps.add(st.with("guests=" + g)); nm.add(new String[]{"не отвечает", "первый ответ", "второй ответ", "с умом"}[g + 1]); } break;
                case "buy": for (int b = 0; b < 3; b++) for (int u = -1; u < 2; u++) { ps.add(st.with("buy=" + b, "auto=" + u)); nm.add(new String[]{"окупаемость", "дешёвое", "новое"}[b] + ", " + new String[]{"без авто", "всё сразу", "бережно"}[u + 1]); } break;
                case "misc": for (String g : new String[]{"gifts=1", "gifts=0", "poster=0", "trials=0"}) { ps.add(st.with(g)); nm.add(g); } break;
                case "climb": climb(st, days); continue;
                default: ps.add(st); nm.add(st.name);
            }
            List<R> rs = all(ps, days); Integer[] o = new Integer[rs.size()]; for (int i = 0; i < o.length; i++) o[i] = i;
            System.out.println("## " + st.name + (kv.isEmpty() ? "" : " " + kv)); System.out.println("вариант | все 50 открыты | 1-й | 3-й | 13-й престиж, сут | за 30 | 90 | 365 сут");
            if (what.equals("perks")) { Arrays.sort(o, Comparator.comparingDouble(i -> score(rs.get(i)))); perkEffects(rs); for (int i = 0; i < 256; i++) if (i < 8 || i > 250 || o[i] == 0 || o[i] == 255) System.out.println((i + 1) + ". " + nm.get(o[i]) + " | " + line(rs.get(o[i]), days)); }
            else for (int i : o) { R r = rs.get(i); System.out.println(nm.get(i) + " | " + line(r, days) + (what.equals("styles") ? " | " + String.join(" / ", Arrays.asList(r.mark).toString()) + " | пауза без нового " + Fmt.time(r.gap) + " после " + f(r.gapAt / DAY) + " сут | действий " + r.actions + " за " + Fmt.time(r.active) : "") + (r.broken.isEmpty() ? "" : " СЛОМАНО")); }
        }
        System.out.printf(Locale.US, "[%.0f c]%n", (System.nanoTime() - t0) / 1e9);
    }
    /** Меньше — лучше: сроки первого, третьего и тринадцатого престижа в логарифмах. */
    static double score(R r) { return Math.log(r.first()) + Math.log(r.nth(3)) + Math.log(r.nth(13)); }
    /** Средний вклад каждого перка по всем 256 сочетаниям: во сколько раз B быстрее (+) или медленнее (−) A. */
    static void perkEffects(List<R> rs) {
        for (int k = 0; k < 8; k++) {
            double[] d = new double[3]; int win = 0;
            for (int m = 0; m < 256; m++) if ((m >> k & 1) == 0) { R x = rs.get(m), y = rs.get(m | 1 << k); d[0] += Math.log(x.first() / y.first()); d[1] += Math.log((x.nth(3) - x.first()) / (y.nth(3) - y.first())); d[2] += Math.log((x.nth(13) - x.nth(3)) / (y.nth(13) - y.nth(3))); if (score(y) < score(x)) win++; }
            System.out.printf(Locale.US, "перк %d: B быстрее A на %+.1f%% в первом забеге, %+.1f%% до 3-го, %+.1f%% до 13-го престижа; B лучше в %d из 128 пар%n", k + 1, 100 * (Math.exp(d[0] / 128) - 1), 100 * (Math.exp(d[1] / 128) - 1), 100 * (Math.exp(d[2] / 128) - 1), win);
        }
    }

    /** Быстрая проверка перков: 20 случайных сочетаний, в каждом по очереди меняем один перк. Плюс — B быстрее. */
    static void flip(P st, double days) {
        int only = System.getenv("PERK") == null ? -1 : Integer.parseInt(System.getenv("PERK")) - 1;
        Random r = new Random(5); List<P> ps = new ArrayList<>(); int N = 20; int[] m = new int[N];
        for (int i = 0; i < N; i++) { m[i] = i == 0 ? 0 : i == 1 ? 255 : r.nextInt(256); for (int k = 0; k < 8; k++) if (only < 0 || k == only) { ps.add(st.with("perks=" + (m[i] & ~(1 << k)))); ps.add(st.with("perks=" + (m[i] | 1 << k))); } }
        List<R> rs = all(ps, days); System.out.println("## " + st.name + " | открыть все | 1-й | до 3-го | 3-й — 13-й | B лучше");
        for (int k = 0; k < 8; k++) if (only < 0 || k == only) { double[] d = new double[4]; int win = 0; for (int i = 0; i < N; i++) { int at = only < 0 ? i * 8 + k : i; R x = rs.get(at * 2), y = rs.get(at * 2 + 1);
                d[0] += Math.log(x.open50 / y.open50); d[1] += Math.log(x.first() / y.first()); d[2] += Math.log((x.nth(3) - x.first()) / (y.nth(3) - y.first())); d[3] += x.nth(13) < 999 && y.nth(13) < 999 ? Math.log((x.nth(13) - x.nth(3)) / (y.nth(13) - y.nth(3))) : 0; if (score(y) < score(x)) win++; }
            System.out.printf(Locale.US, "перк %d | %+.1f%% | %+.1f%% | %+.1f%% | %+.1f%% | %d/%d%n", k + 1, 100 * (Math.exp(d[0] / N) - 1), 100 * (Math.exp(d[1] / N) - 1), 100 * (Math.exp(d[2] / N) - 1), 100 * (Math.exp(d[3] / N) - 1), win, N); }
    }

    /** Поиск лучшего сочетания: по одному меняем каждый выбор, оставляем лучшее, повторяем, пока есть улучшение. */
    static void climb(P start, double days) {
        String[][] dim = new String[8][];
        dim[0] = new String[256]; for (int m = 0; m < 256; m++) dim[0][m] = "perks=" + m;
        dim[1] = new String[]{"school=-1", "school=0", "school=1", "school=2"}; dim[2] = new String[]{"world=0", "world=1", "world=2", "world=3"};
        List<String> rel = new ArrayList<>(); for (int x = 0; x < 7; x++) for (int y = x + 1; y < 7; y++) for (int z = y + 1; z < 7; z++) for (String q : new String[]{"" + x + y + z, "" + y + x + z, "" + z + x + y}) rel.add("relics=" + q); dim[3] = rel.toArray(new String[0]);
        dim[4] = new String[]{"gems=0132", "gems=1032", "gems=3012", "gems=2013", "gems=01", "gems=3"}; dim[5] = new String[]{"shop=140235", "shop=012345", "shop=214035", "shop=314025", "shop=104235", "shop=234015"};
        dim[6] = new String[]{"guests=0", "guests=1", "guests=2"}; dim[7] = new String[]{"auto=0 buy=0", "auto=1 buy=0", "auto=0 buy=1", "auto=1 buy=1"};
        P cur = start; double best = score(play(cur, days)); System.out.println("## " + start.name + ": начало " + line(play(cur, days), days));
        for (int round = 0; round < 3; round++) {
            double was = best;
            for (int d : new int[]{1, 2, 3, 4, 5, 6, 7, 0}) {
                List<P> ps = new ArrayList<>(); for (String v : dim[d]) ps.add(cur.with(v.split(" ")));
                List<R> rs = all(ps, days); for (int i = 0; i < rs.size(); i++) if (score(rs.get(i)) < best - 1e-3) { best = score(rs.get(i)); cur = ps.get(i); System.out.println("   " + dim[d][i] + (d == 0 ? " " + mask(cur.perks) : "") + " → " + line(rs.get(i), days)); }
            }
            if (was - best < 0.01) break;
        }
        System.out.println("лучшее: перки " + mask(Math.max(0, cur.perks)) + ", школа " + cur.school + ", мир " + cur.world + ", реликвии " + Arrays.toString(cur.relics) + ", камни " + Arrays.toString(cur.gems) + ", магазин " + Arrays.toString(cur.shop) + ", гости " + cur.guests + ", авто " + cur.auto + ", покупки " + cur.buy);
    }
}

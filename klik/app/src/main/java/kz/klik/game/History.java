package kz.klik.game;

/**
 * История развития для страницы «Итоги»: кривая дохода, забеги и рекорды.
 * Точек не больше LIMIT: когда место кончается, остаётся каждая вторая, поэтому файл сохранения не растёт.
 */
final class History {
    static final int LIMIT = 240;
    /** Время точки в секундах игры и десятичный логарифм дохода. */
    final float[] at = new float[LIMIT], val = new float[LIMIT];
    int n = 0;
    /** Сколько секунд игры занял каждый из последних забегов и время начала текущего. */
    static final int RUNS = 12;
    final float[] run = new float[RUNS];
    int runs = 0;
    double runStart = 0, totalEarned = 0, maxIncome = 0;
    private double wait = 0;
    /** Дневник: важные события и время игры, когда они случились. Первые остаются навсегда, из остальных — последние. */
    static final int EV_LIMIT = 48, EV_FIRST = 14;
    static final int EV_PAGE = 0, EV_LEVEL = 1, EV_FIGURE = 2, EV_PERK = 3, EV_CHAPTER = 4, EV_PRESTIGE = 5, EV_RELIC = 6, EV_TRIAL = 7, EV_TYPES = 8;
    final int[] evType = new int[EV_LIMIT], evArg = new int[EV_LIMIT];
    final double[] evAt = new double[EV_LIMIT];
    int events = 0;

    void note(int type, int arg, double at) {
        if (events == EV_LIMIT) {
            System.arraycopy(evType, EV_FIRST + 1, evType, EV_FIRST, EV_LIMIT - EV_FIRST - 1); System.arraycopy(evArg, EV_FIRST + 1, evArg, EV_FIRST, EV_LIMIT - EV_FIRST - 1);
            System.arraycopy(evAt, EV_FIRST + 1, evAt, EV_FIRST, EV_LIMIT - EV_FIRST - 1); events--;
        }
        evType[events] = type; evArg[events] = arg; evAt[events++] = at;
    }

    void tick(Economy e, double sec) {
        double inc = e.income();
        if (sec > 0) totalEarned = Math.min(1e300, totalEarned + inc * sec);
        if (inc > maxIncome) maxIncome = inc;
        wait -= sec;
        if (wait > 0) return;
        // чем дольше игра, тем реже точки: кривая остаётся ровной на любом сроке
        wait = Math.max(10, e.playSeconds / 150);
        add(e.playSeconds, inc);
    }

    void earned(double v) { totalEarned = Math.min(1e300, totalEarned + v); }

    void add(double t, double inc) {
        if (n == LIMIT) thin();
        at[n] = (float) t; val[n] = (float) Math.log10(Math.max(1, inc)); n++;
    }

    private void thin() {
        int w = 0;
        for (int i = 0; i < n; i++) if (i % 2 == 0 || i == n - 1) { at[w] = at[i]; val[w] = val[i]; w++; }
        n = w;
    }

    void prestige(Economy e) {
        if (runs == RUNS) { System.arraycopy(run, 1, run, 0, RUNS - 1); runs--; }
        run[runs++] = (float) (e.playSeconds - runStart);
        runStart = e.playSeconds;
        wait = 0;
    }

    void copyFrom(History h) {
        System.arraycopy(h.at, 0, at, 0, LIMIT); System.arraycopy(h.val, 0, val, 0, LIMIT); System.arraycopy(h.run, 0, run, 0, RUNS);
        n = h.n; runs = h.runs; runStart = h.runStart; totalEarned = h.totalEarned; maxIncome = h.maxIncome; wait = 0;
        System.arraycopy(h.evType, 0, evType, 0, EV_LIMIT); System.arraycopy(h.evArg, 0, evArg, 0, EV_LIMIT); System.arraycopy(h.evAt, 0, evAt, 0, EV_LIMIT); events = h.events;
    }
}

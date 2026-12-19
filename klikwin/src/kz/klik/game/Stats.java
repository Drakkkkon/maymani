package kz.klik.game;

import android.content.SharedPreferences;
import java.util.ArrayList;

/** Статистика для Windows-версии: итоги за всё время и история по дням (хранится на этом компьютере, в файле настроек). */
final class Stats {
    static final class Day { long day; double earned, maxInc; int buys; String event = ""; }

    private static final int KEEP = 90;
    final ArrayList<Day> days = new ArrayList<>();
    double totalEarned, maxIncome;
    double playSeconds;
    int maxStreak;
    private int lastBuys = -1;
    private double sinceSave;

    private static long today() { return GameView.todayNumber(); }

    Day dayOf(long n) {
        for (int i = days.size() - 1; i >= 0; i--) if (days.get(i).day == n) return days.get(i);
        Day d = new Day(); d.day = n;
        days.add(d);
        while (days.size() > KEEP) days.remove(0);
        return d;
    }

    Day today0() { return dayOf(today()); }

    /** Вызывается раз в секунду, пока игра идёт в любом окне. */
    void tick(Economy e, double dt) {
        double inc = e.income();
        Day d = today0();
        double add = inc * dt;
        if (add > 0 && !Double.isInfinite(add)) { totalEarned += add; d.earned += add; }
        if (inc > d.maxInc) d.maxInc = inc;
        if (inc > maxIncome) maxIncome = inc;
        playSeconds += dt;
        int stk = e.streakNow(today());
        if (stk > maxStreak) maxStreak = stk;
        if (lastBuys < 0) lastBuys = e.buyCount;
        if (e.buyCount > lastBuys) d.buys += e.buyCount - lastBuys;
        lastBuys = e.buyCount;
        sinceSave += dt;
    }

    boolean dueSave() { return sinceSave >= 30; }

    void event(String text) {
        if (text == null || text.isEmpty()) return;
        String t = text.replace(';', ',').replace('|', ' ').replace(':', '·');
        if (t.length() > 40) t = t.substring(0, 39) + "…";
        Day d = today0();
        if (d.event.startsWith("Престиж") && !t.startsWith("Престиж")) return;
        d.event = t;
    }

    /** Лучший день по заработанному; null, если истории нет. */
    Day best() {
        Day b = null;
        for (Day d : days) if (b == null || d.earned > b.earned) b = d;
        return b;
    }

    void load(SharedPreferences pr) {
        days.clear();
        totalEarned = Double.longBitsToDouble(pr.getLong("st_earned", 0));
        maxIncome = Double.longBitsToDouble(pr.getLong("st_maxinc", 0));
        playSeconds = Double.longBitsToDouble(pr.getLong("st_time", 0));
        maxStreak = pr.getInt("st_streak", 0);
        if (Double.isNaN(totalEarned) || totalEarned < 0) totalEarned = 0;
        if (Double.isNaN(maxIncome) || maxIncome < 0) maxIncome = 0;
        if (Double.isNaN(playSeconds) || playSeconds < 0) playSeconds = 0;
        String s = pr.getString("st_days", "");
        for (String row : s.split(";")) {
            String[] p = row.split("\\|", -1);
            if (p.length < 4) continue;
            try {
                Day d = new Day();
                d.day = Long.parseLong(p[0]);
                d.earned = Double.parseDouble(p[1]); d.maxInc = Double.parseDouble(p[2]); d.buys = Integer.parseInt(p[3]);
                d.event = p.length > 4 ? p[4] : "";
                days.add(d);
            } catch (Exception ignored) { }
        }
    }

    void save(SharedPreferences pr) {
        StringBuilder sb = new StringBuilder();
        for (Day d : days) {
            if (sb.length() > 0) sb.append(';');
            sb.append(d.day).append('|').append(d.earned).append('|').append(d.maxInc).append('|').append(d.buys).append('|').append(d.event);
        }
        pr.edit().putLong("st_earned", Double.doubleToLongBits(totalEarned)).putLong("st_maxinc", Double.doubleToLongBits(maxIncome))
                .putLong("st_time", Double.doubleToLongBits(playSeconds)).putInt("st_streak", maxStreak).putString("st_days", sb.toString()).apply();
        sinceSave = 0;
    }
}

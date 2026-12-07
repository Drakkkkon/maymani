package kz.drakkkkon.moeoblako;

import java.util.HashMap;
import java.util.Map;

public class PinGuardTest {
    static int fail = 0;
    static void check(boolean c, String m) { if (!c) { fail++; System.out.println("НЕТ: " + m); } else System.out.println("ок: " + m); }
    public static void main(String[] a) {
        final Map<String, String> m = new HashMap<>();
        final long[] t = {1_000_000L};
        PinGuard g = new PinGuard(new PinGuard.Store() {
            public String get(String k) { return m.get(k); }
            public void put(String k, String v) { m.put(k, v); }
            public void remove(String k) { m.remove(k); }
        }, new PinGuard.Clock() { public long now() { return t[0]; } });
        check(!g.isSet(), "кода нет изначально");
        check(g.verify("1234") == PinGuard.Result.OK, "без кода вход свободный");
        check(!PinGuard.valid("123") && !PinGuard.valid("12a4") && !PinGuard.valid("12345") && !PinGuard.valid(null) && PinGuard.valid("0042"), "проверка формата (ровно 4 цифры)");
        try { g.set("12"); check(false, "короткий код отклонён"); } catch (IllegalArgumentException e) { check(true, "короткий код отклонён"); }
        g.set("4821");
        check(g.isSet(), "код задан");
        check(!m.get("pin").contains("4821"), "код не хранится открытым текстом");
        check(g.verify("4821") == PinGuard.Result.OK, "верный код пускает");
        check(g.verify("0000") == PinGuard.Result.WRONG, "неверный код не пускает");
        check(g.verify("") == PinGuard.Result.WRONG && g.verify("48211") == PinGuard.Result.WRONG && g.verify("abcd") == PinGuard.Result.WRONG, "мусорный ввод не пускает");
        check(g.verify("4821") == PinGuard.Result.OK && g.triesLeft() == 10, "верный код сбрасывает счётчик");
        for (int i = 0; i < 4; i++) g.verify("1111");
        check(g.lockedFor() == 0 && g.triesLeft() == 6, "первые 4 ошибки без задержки");
        check(g.verify("1111") == PinGuard.Result.WRONG && g.lockedFor() == 30_000, "после 5-й ошибки пауза 30 с");
        check(g.verify("4821") == PinGuard.Result.LOCKED, "во время паузы даже верный код не принимается");
        t[0] += 29_000;
        check(g.verify("4821") == PinGuard.Result.LOCKED, "через 29 с всё ещё пауза");
        t[0] += 2_000;
        check(g.verify("4821") == PinGuard.Result.OK, "после паузы верный код пускает");
        for (int i = 0; i < 5; i++) g.verify("2222");
        check(g.lockedFor() == 30_000, "счёт ошибок идёт заново после успеха");
        t[0] += 31_000; g.verify("2222"); check(g.lockedFor() == 60_000, "6-я ошибка — пауза 60 с");
        t[0] += 61_000; g.verify("2222"); check(g.lockedFor() == 120_000, "7-я — 2 мин");
        t[0] += 121_000; g.verify("2222"); check(g.lockedFor() == 300_000, "8-я — 5 мин");
        t[0] += 301_000; g.verify("2222"); check(g.lockedFor() == 900_000, "9-я — 15 мин");
        t[0] += 901_000;
        check(g.verify("2222") == PinGuard.Result.WIPE, "10-я ошибка подряд — стирание данных входа");
        g.clear();
        check(!g.isSet() && g.verify("0000") == PinGuard.Result.OK, "после стирания кода нет");
        g.set("1357");
        PinGuard g2 = new PinGuard(new PinGuard.Store() {
            public String get(String k) { return m.get(k); }
            public void put(String k, String v) { m.put(k, v); }
            public void remove(String k) { m.remove(k); }
        }, new PinGuard.Clock() { public long now() { return t[0]; } });
        g2.verify("0000"); g2.verify("0000"); g2.verify("0000"); g2.verify("0000"); g2.verify("0000");
        check(g.lockedFor() == 30_000, "счётчик ошибок хранится в хранилище: перезапуск приложения его не сбрасывает");
        String s1 = m.get("pin"); g.set("1357"); check(!s1.equals(m.get("pin")), "соль каждый раз новая");
        System.out.println(fail == 0 ? "ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ" : "ОШИБОК: " + fail);
        System.exit(fail == 0 ? 0 : 1);
    }
}

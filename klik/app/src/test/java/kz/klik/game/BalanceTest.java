package kz.klik.game;

import static org.junit.Assert.*;
import org.junit.Test;

/** Сторож баланса: симулятор играет настоящей экономикой, и сроки не должны выйти из задуманных границ. */
public class BalanceTest {
    @Test public void pacing() {
        for (Sim.Plan p : Sim.plans()) {
            Sim.Res r = Sim.play(p, 35 * Sim.DAY, 7);
            assertFalse(p.name + ": " + r.why, r.broken);
            assertTrue(p.name + ": первый престиж не получен", !r.prestigeAt.isEmpty());
            double first = r.prestigeAt.get(0) / Sim.DAY;
            assertTrue(p.name + ": первый престиж через " + first + " сут", first > 1.5 && first < 16);
            assertTrue(p.name + ": третий престиж", r.prestigeAt.size() >= 3);
            assertTrue(p.name + ": вторая страница слишком поздно", r.ability[10] < 15 * 60);
            System.out.println(String.format(java.util.Locale.US, "%s: первый престиж %.1f сут, престижей за 35 сут: %d", p.name, first, r.prestigeAt.size()));
        }
    }

    /** Год игры: престижи идут ровно, а не взрываются. В beta1 игрок с открытой игрой получал за год 185 тысяч престижей. */
    @Test public void aYearStaysSteady() {
        for (int s = 1; s < Lab.STYLES.length; s++) {
            Lab.R r = Lab.play(Lab.STYLES[s], 365);
            assertEquals("", r.broken);
            int m90 = r.prestAt[4], year = r.prestAt[5];
            assertTrue(r.p.name + ": " + m90 + " за 90 суток, " + year + " за год", year > m90 * 3 && year < m90 * 6);
        }
        Lab.R r = Lab.play(Lab.STYLES[0], 60);
        assertTrue("игра открыта всегда, престижей за 60 суток: " + r.prest.size(), r.prest.size() > 40 && r.prest.size() < 150);
    }

    /** Ни один вариант перка не обязателен: забег с любым из крайних наборов идёт сопоставимо. */
    @Test public void noPerkSetIsHopeless() {
        double a = Lab.play(Lab.STYLES[1].with("perks=0"), 30).nth(5), b = Lab.play(Lab.STYLES[1].with("perks=255"), 30).nth(5);
        assertTrue(a + " и " + b, Math.max(a, b) / Math.min(a, b) < 1.35);
    }
}

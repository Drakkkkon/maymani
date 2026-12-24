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
}

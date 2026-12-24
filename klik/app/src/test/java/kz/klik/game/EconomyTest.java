package kz.klik.game;

import static org.junit.Assert.*;
import java.util.Random;
import org.junit.Test;

public class EconomyTest {
    static Economy rich(double money) { Economy e = new Economy(); e.money = money; e.maxMoney = Math.max(10, money); return e; }

    @Test public void maxPurchaseNeverOverspendsAndCannotBuyOneMore() {
        Random r = new Random(5);
        for (int n = 0; n < 3000; n++) {
            Economy e = rich(Math.pow(10, 1 + r.nextDouble() * 35));
            int i = r.nextInt(50);
            e.levels[i] = r.nextInt(500); e.gems[1] = r.nextInt(30);
            if (r.nextBoolean()) { e.relicOwned = 4; e.equip[0] = 2; }
            double[] q = e.quote(i, 0);
            assertTrue(q[0] <= e.money);
            int lv = e.levels[i] + (int) q[1];
            if (lv < e.cap(i)) {
                e.money -= q[0]; e.levels[i] = lv;
                assertTrue("можно купить ещё уровень", e.price(i, lv) * 1.000001 >= e.money || e.price(i, lv) == 0);
            }
        }
    }

    @Test public void tenLevelsCostTheSameAsTenSinglePurchases() {
        Economy a = rich(1e12), b = rich(1e12);
        a.levels[7] = b.levels[7] = 95;
        a.buy(7, 10); for (int k = 0; k < 10; k++) b.buy(7, 1);
        assertEquals(b.levels[7], a.levels[7]);
        assertEquals(1, (1e12 - a.money) / (1e12 - b.money), 1e-3);
    }

    @Test public void pricesGrowWithEveryLevel() {
        Economy e = new Economy();
        for (int i = 0; i < Economy.ALL; i++) for (int l = 1; l < 800; l++) assertTrue(e.price(i, l) >= e.price(i, l - 1));
    }

    /** В 0.4.2 «Дороговизна», «Закалка» и «Часы-неспешник» делали первую покупку дороже стартовых денег: забег не начинался. */
    @Test public void everyRunCanStart() {
        for (int prestige = 1; prestige < 30; prestige++) for (int world = 0; world < 4; world++) for (int trial = -1; trial < 5; trial++) {
            Economy e = rich(0);
            e.prestige = prestige; e.world = Math.min(world, prestige); e.relicOwned = 2; e.equip[0] = 1;
            if (trial >= 0) assertTrue(e.startTrial(trial)); else e.startRun();
            e.tick(0.1);
            assertTrue("престиж " + prestige + " мир " + world + " испытание " + trial, e.buy(0, 1));
        }
    }

    /** В 0.4.2 каждая десятая покупка возвращала деньги целиком: девять дешёвых и одна на все деньги давали бесконечный рост. */
    @Test public void mirrorCoinIsNotAnInfiniteLoop() {
        Economy e = rich(1e12); e.relicOwned = 4; e.equip[0] = 2;
        for (int k = 0; k < 9; k++) e.buy(0, 1);
        double before = e.money; assertTrue(e.buy(20, 0));
        assertTrue(e.money < before * 0.5);
    }

    @Test public void autoUpgradesWaitUntilTheRunIsChosen() {
        Economy e = rich(10);
        for (int i = 0; i < 50; i++) { e.levels[i] = 500; e.autoOwned[i] = e.autoOn[i] = true; }
        assertTrue(e.canPrestige()); assertTrue(e.doPrestige());
        for (int k = 0; k < 100; k++) e.tick(1);
        assertEquals(0, e.total());
        assertTrue(e.setSchool(2)); assertTrue(e.setWorld(1));
        e.startRun(); for (int k = 0; k < 5; k++) e.tick(1);
        assertTrue(e.total() > 0); assertFalse(e.setWorld(0)); assertFalse(e.setSchool(0));
    }

    @Test public void prestigeKeepsCollectionsAndResetsTheRun() {
        Economy e = rich(1e20);
        for (int i = 0; i < 50; i++) e.levels[i] = 500;
        e.tick(1); e.gems[0] = 5; e.petLvl[0] = 4; e.pickPerk(0, 2); e.brk[3] = 1;
        assertTrue(e.doPrestige());
        assertEquals(31, e.figDone); assertEquals(5, e.gems[0]); assertEquals(4, e.petLvl[0]); assertEquals(1, e.brk[3]);
        assertEquals(0, e.perkPick[0]); assertEquals(2, e.prestigeMult(), 0); assertEquals(12, e.pts);
    }

    @Test public void encoresNeedBrokenLimits() {
        Economy e = rich(1); e.prestige = 3;
        for (int i = 0; i < 50; i++) e.levels[i] = 500;
        assertFalse(e.canPrestige()); assertEquals(10, e.breaksNeeded());
        for (int i = 0; i < 10; i++) e.brk[i] = 1;
        assertTrue(e.canPrestige()); assertEquals(15, Economy.prestigeMultAt(4), 0);
        e.prestige = 500; assertEquals(100, e.breaksNeeded());
    }

    @Test public void perkChoiceIsFinalUntilPrestige() {
        Economy e = rich(1); e.levels[0] = 30;
        double a = e.income(); assertEquals(1, e.perkWaiting());
        assertFalse(e.pickPerk(1, 1)); assertTrue(e.pickPerk(0, 2)); assertFalse(e.pickPerk(0, 1));
        assertTrue(e.income() < a); assertTrue(e.price(0, 30) < new Economy().price(0, 30) * 0.5);
    }

    @Test public void everyGuestAnswerWorks() {
        for (int g = 0; g < Content.GUESTS; g++) for (int v = 0; v < 2; v++) {
            Economy e = rich(1e6); e.levels[0] = 60; e.levels[3] = 20; for (int k = 0; k < 4; k++) e.gems[k] = 3;
            double inc = e.income(), m = e.money; int lv = e.levels[3], gems = e.gemsTotal(); double pr = e.priceMult(), xp = e.petXp[0] + e.petLvl[0] * 1000;
            e.guest = g; assertTrue(e.guestCan(v)); e.answerGuest(v, new Random(1));
            assertEquals(-1, e.guest); assertEquals(1, e.guestsMet);
            boolean something = e.money > m || e.levels[3] > lv || e.gemsTotal() != gems || e.income() != inc || e.priceMult() != pr || e.petXp[0] + e.petLvl[0] * 1000 > xp || e.offlineBonusPercent() > 12 || g == 1;
            assertTrue("гость " + g + " ответ " + v, something);
            for (int k = 0; k < 800; k++) e.tick(1);
            for (int b = 0; b < Economy.BUFFS; b++) if (b != Economy.B_TOUR) assertEquals(0, e.buff[b], 0);
            assertEquals(0, e.rehearsal, 0);
        }
    }

    @Test public void traderNeedsGems() { Economy e = rich(1e6); e.guest = 5; assertFalse(e.guestCan(0)); assertTrue(e.guestCan(1)); }

    @Test public void offlineIgnoresTemporaryBonusesAndIsCapped() {
        Economy e = rich(1e6); e.levels[0] = 100;
        double a = e.offlineAmount(3600);
        e.buff[Economy.B_INCOME] = 100; assertEquals(a, e.offlineAmount(3600), a * 1e-9);
        e.buff[Economy.B_GROUP] = 100; assertEquals("солист тоже не растягивается на всё отсутствие", a, e.offlineAmount(3600), a * 1e-9);
        double full = e.offlineAmount(8 * 3600);
        assertEquals("после полного срока копится вчетверо медленнее", full * (1 + 0.25 * (72 - 8) / 8), e.offlineAmount(1e9), full * 1e-9); assertEquals(0, e.offlineAmount(-50), 0);
    }

    @Test public void dailyGiftCannotBeRepeatedByMovingTheClockBack() {
        Economy e = rich(1); e.bought = 50; Random r = new Random(1);
        assertEquals(1, e.dailyDay(100)); e.claimDaily(100, r);
        assertEquals(0, e.dailyDay(100)); assertEquals(0, e.dailyDay(99)); assertEquals(0, e.dailyDay(10)); assertEquals(2, e.dailyDay(101));
        e.lastDay = 200; e.fixDay(101); assertEquals(0, e.dailyDay(101)); assertEquals(2, e.dailyDay(102));
    }

    @Test public void biggestPossibleNumbersStayFinite() {
        Economy e = rich(1e299); e.prestige = 5000; e.figDone = 31; e.achClaimed = -1; e.relicOwned = 127;
        for (int i = 0; i < 50; i++) { e.brk[i] = 3; e.levels[i] = 800; }
        for (int i = 50; i < 60; i++) e.levels[i] = 500;
        for (int k = 0; k < 4; k++) e.gems[k] = 99;
        e.shop[3] = 1; e.equip[0] = 3; e.equip[1] = 1; e.equip[2] = 5;
        for (int k = 0; k < 1000; k++) e.tick(60);
        assertFalse(Double.isNaN(e.money) || Double.isInfinite(e.money)); assertFalse(Double.isInfinite(e.income()));
        assertFalse(Fmt.num(e.money).isEmpty());
    }

    @Test public void goalsAlwaysHaveSomethingToSay() {
        Economy e = new Economy(); assertNotNull(Goals.next(e));
        e.levels[0] = 5; assertNotNull(Goals.next(e));
        for (int i = 0; i < 50; i++) e.levels[i] = 500; e.bestLevel = 500; e.maxMoney = 1e40; e.playSeconds = 1e5; e.bought = 1e4; e.tick(1);
        assertEquals(Content.P_PREST, Goals.next(e).page);
    }

    /** Скидки перков действуют на полосу уровней: покупка пачкой и по одному стоит одинаково, MAX не тратит лишнего. */
    @Test public void perkDiscountsAreTheSameForOneAndForMany() {
        Random r = new Random(3);
        for (int n = 0; n < 2000; n++) {
            Economy e = rich(1e60); e.prestige = 1;
            for (int i = 0; i < 50; i++) e.levels[i] = 1 + r.nextInt(450);
            if (r.nextBoolean()) e.perkPick[0] = 2; if (r.nextBoolean()) e.perkPick[3] = 2;
            if (r.nextInt(3) == 0) { e.relicOwned = 4; e.equip[0] = 2; }
            int i = r.nextInt(50), k = 1 + r.nextInt(40); double sum = 0;
            for (int x = 0; x < k; x++) sum += e.price(i, e.levels[i] + x);
            double[] q = e.quote(i, 25); int took = (int) q[1]; double s2 = 0; for (int x = 0; x < took; x++) s2 += e.price(i, e.levels[i] + x);
            assertEquals(s2, q[0], s2 * 1e-9 + took + 1);
            e.money = sum * (1 + 1e-9) + k; double[] max = e.quote(i, 0); assertTrue(max[0] <= e.money); assertTrue(max[1] >= k - 1);
        }
    }

    /** Перевод часов вперёд не даёт лишних подарков, а обычный игрок своего не теряет. */
    @Test public void giftsFollowRealTimeNotTheClock() {
        Random r = new Random(1);
        Economy cheat = rich(1); cheat.bought = 50; int got = 0;
        for (int day = 100; day < 200; day++) if (cheat.claimDaily(day, r) != -2) got++;           // часы крутят, время не идёт
        assertTrue("лишних подарков: " + got, got <= 2);
        Economy honest = rich(1); honest.bought = 50; got = 0;
        for (int day = 100; day < 200; day++) { if (honest.claimDaily(day, r) != -2) got++; honest.away(86400 + (day % 2 == 0 ? 1200 : -1200)); }
        assertEquals(100, got);
        Economy rare = rich(1); rare.bought = 50; rare.claimDaily(100, r); rare.away(5 * 86400);
        assertEquals("пропущенные дни ничего не отнимают", 2, rare.dailyDay(105));
    }

    @Test public void furnacesFollowRealTime() {
        Economy e = rich(1e9); e.levels[0] = 10; assertTrue(e.cook(0)); assertFalse(e.furReady(0));
        for (int k = 0; k < 100; k++) e.tick(1); e.away(150); assertFalse(e.furReady(0)); e.away(60); assertTrue(e.furReady(0)); assertTrue(e.collect(0)); assertEquals(1, e.gems[0]);
    }

    /** В beta1 после десятого биса цены не росли, а множитель рос: забеги сжимались до секунд. */
    @Test public void encoresDoNotRunAway() {
        Economy e = rich(1); double was = 0;
        for (int n : new int[]{13, 50, 200, 1000, 5000}) { e.prestige = n; double speed = e.prestigeMult() / e.priceMult(); if (was > 0) assertTrue("бис " + n, speed / was < 1.5 && speed >= was); was = speed; }
    }

    @Test public void incomePartsMultiplyToTheRealIncome() {
        Economy e = rich(1e12); for (int i = 0; i < 40; i++) e.levels[i] = 120 + i; e.prestige = 4; e.figDone = 7; e.achClaimed = 255; e.relicOwned = 9; e.equip[0] = 3; e.gems[0] = 9; e.trialDone = 3; e.school = 1; e.weekGroup = 2;
        for (int t = -1; t < 5; t++) { e.trial = t; e.buff[0] = t % 2 == 0 ? 60 : 0; double v = e.partsBase(); for (double x : e.parts()) v *= x; assertEquals(e.income(), v, v * 1e-9); }
    }

    @Test public void lastRunPerksCanBeRepeated() {
        Economy e = rich(1); for (int i = 0; i < 50; i++) e.levels[i] = 500; e.pickPerk(0, 2); e.pickPerk(1, 1); e.pickPerk(7, 2);
        assertEquals(0, e.perkRepeatable()); assertTrue(e.doPrestige()); for (int i = 0; i < 50; i++) e.levels[i] = 500;
        assertEquals(3, e.perkRepeatable()); e.repeatPerks(); assertEquals(2, e.perkPick[0]); assertEquals(1, e.perkPick[1]); assertEquals(0, e.perkPick[2]); assertEquals(2, e.perkPick[7]);
    }

    @Test public void diaryKeepsTheFirstEventsAndTheLatest() {
        Economy e = rich(1);
        for (int p = 0; p < 200; p++) { for (int i = 0; i < 50; i++) { e.levels[i] = 500; e.brk[i] = 3; } e.playSeconds += 1000; assertTrue(e.doPrestige()); }
        History h = e.history; assertEquals(History.EV_LIMIT, h.events); assertEquals(200, h.evArg[h.events - 1]);
        for (int i = 1; i < h.events; i++) assertTrue(h.evAt[i] >= h.evAt[i - 1]);
        for (int i = 0; i < h.events; i++) assertFalse(Report.event(h.evType[i], h.evArg[i]).isEmpty());
        Economy b = new Economy(); assertTrue(Store.applyJson(b, Store.toJson(e))); assertEquals(h.events, b.history.events);
    }
}

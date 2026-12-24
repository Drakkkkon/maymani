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
        assertTrue(e.income() < a); assertTrue(e.priceMult() < 1);
    }

    @Test public void everyGuestAnswerWorks() {
        for (int g = 0; g < Content.GUESTS; g++) for (int v = 0; v < 2; v++) {
            Economy e = rich(1e6); e.levels[0] = 60; e.levels[3] = 20; for (int k = 0; k < 4; k++) e.gems[k] = 3;
            double inc = e.income(), m = e.money; int lv = e.levels[3], gems = e.gemsTotal(); double pr = e.priceMult(), xp = e.petXp[0] + e.petLvl[0] * 1000;
            e.guest = g; assertTrue(e.guestCan(v)); e.answerGuest(v, new Random(1));
            assertEquals(-1, e.guest); assertEquals(1, e.guestsMet);
            boolean something = e.money > m || e.levels[3] > lv || e.gemsTotal() != gems || e.income() != inc || e.priceMult() != pr || e.petXp[0] + e.petLvl[0] * 1000 > xp || e.offlineBonusPercent() > 12;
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
        assertEquals(e.offlineAmount(8 * 3600), e.offlineAmount(1e9), 0); assertEquals(0, e.offlineAmount(-50), 0);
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
}

package kz.klik.game;

import static org.junit.Assert.*;
import android.content.SharedPreferences;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import java.util.regex.*;
import org.json.JSONObject;
import org.junit.*;
import org.junit.rules.TemporaryFolder;

public class SaveTest {
    @Rule public TemporaryFolder tmp = new TemporaryFolder();
    static final String[] OLD = {"start", "evening", "month", "prestige2"};

    static String res(String n) throws IOException { try (InputStream in = SaveTest.class.getResourceAsStream("/" + n)) { return new String(in.readAllBytes(), StandardCharsets.UTF_8); } }

    /** SharedPreferences из настоящего файла, который записала версия 0.4.2. */
    static SharedPreferences oldPrefs(String name) throws IOException {
        final Map<String, Object> m = new HashMap<>();
        Matcher q = Pattern.compile("<(long|int|boolean) name=\"(\\w+)\" value=\"([^\"]*)\"").matcher(res("klik042_" + name + ".xml"));
        while (q.find()) m.put(q.group(2), q.group(1).equals("long") ? (Object) Long.valueOf(q.group(3)) : q.group(1).equals("int") ? (Object) Integer.valueOf(q.group(3)) : Boolean.valueOf(q.group(3)));
        return (SharedPreferences) java.lang.reflect.Proxy.newProxyInstance(SaveTest.class.getClassLoader(), new Class[]{SharedPreferences.class},
                (p, me, a) -> m.containsKey(a[0]) ? m.get(a[0]) : a[1]);
    }

    static Economy sample() {
        Economy e = new Economy(); Random r = new Random(9);
        for (int i = 0; i < 50; i++) { e.levels[i] = r.nextInt(500); e.autoOwned[i] = r.nextBoolean(); }
        e.money = 1.2345e21; e.maxMoney = 1e22; e.prestige = 5; e.pts = 17; e.shop[4] = 2; e.shop[5] = 3; e.relicOwned = 9; e.equip[0] = 3; e.gems[2] = 8; e.perkPick[1] = 2;
        e.guest = 4; e.guestsMet = 33; e.buff[0] = 120.5; e.autoMode = 1; e.playSeconds = 12345; e.furType[0] = 1; e.furLeft[0] = 512; e.trialDone = 5; e.brk[2] = 2;
        for (int k = 0; k < 500; k++) e.history.tick(e, 70);
        return e;
    }

    @Test public void saveAndLoadGiveTheSameGame() {
        Economy a = sample(), b = new Economy();
        String j = Store.toJson(a);
        assertTrue(Store.applyJson(b, j));
        assertEquals(j, Store.toJson(b)); assertEquals(5, b.prestige); assertEquals(a.income(), b.income(), a.income() * 1e-9);
    }

    @Test public void progressFromVersion042IsKept() throws Exception {
        for (String n : OLD) {
            Economy fromPhone = new Economy(), fromCloud = new Economy();
            Store.loadLegacy(oldPrefs(n), fromPhone);
            JSONObject o = new JSONObject(res("klik042_" + n + ".json"));
            assertTrue(Store.applyJson(fromCloud, o.toString()));
            for (Economy e : new Economy[]{fromPhone, fromCloud}) {
                for (int i = 0; i < 50; i++) assertEquals(n + " уровень " + i, o.getJSONArray("levels").getInt(i), e.levels[i]);
                assertEquals(o.getInt("prestige"), e.prestige); assertEquals(o.getInt("relics"), e.relicOwned); assertEquals(o.getInt("fig"), e.figDone);
                assertEquals(o.getInt("ach"), e.achClaimed); assertEquals(o.getInt("pts"), e.pts);
                for (int k = 0; k < 4; k++) { assertEquals(o.getJSONArray("gems").getInt(k), e.gems[k]); assertEquals(o.getJSONArray("shop").getInt(k), e.shop[k]); }
                for (int i = 0; i < 50; i++) assertEquals(o.getJSONArray("autoOwned").getInt(i) == 1, e.autoOwned[i]);
                assertTrue(e.money >= 0 && e.maxMoney >= e.money && !Double.isInfinite(e.money));
                assertTrue(e.income() > 0); e.tick(1);
            }
            assertEquals(fromPhone.money, fromCloud.money, fromCloud.money * 1e-6 + 60 * fromCloud.income());
        }
    }

    @Test public void damagedSaveNeverChangesTheGame() {
        String good = Store.toJson(sample()); Random r = new Random(4);
        String keep = Store.toJson(new Economy());
        for (int n = 0; n < 4000; n++) {
            StringBuilder s = new StringBuilder(good);
            int kind = r.nextInt(3);
            if (kind == 0) s.setLength(r.nextInt(good.length()));
            else for (int k = 0; k <= r.nextInt(6); k++) s.setCharAt(r.nextInt(s.length()), (char) (32 + r.nextInt(90)));
            Economy e = new Economy();
            if (Store.applyJson(e, s.toString())) {   // текст остался допустимым: значения должны быть в границах
                e.tick(1); e.tick(1);
                for (int i = 0; i < 60; i++) assertTrue(e.levels[i] >= 0 && e.levels[i] <= e.cap(i));
                assertFalse(Double.isNaN(e.money) || Double.isInfinite(e.money) || e.money < 0);
            } else assertEquals(keep, Store.toJson(e));
        }
        for (String x : new String[]{"", "{}", "null", "[]", "мусор", "{\"levels\":[1,2]}"}) assertFalse(Store.applyJson(new Economy(), x));
    }

    @Test public void brokenFileFallsBackToACopy() throws Exception {
        SaveFile f = new SaveFile(tmp.getRoot()); Economy a = sample(); boolean[] broken = {false};
        assertNull(f.load(broken)); assertFalse(broken[0]);
        assertTrue(f.save(Store.toJson(a), new JSONObject().put("wall", 5))); f.keepCopies(System.currentTimeMillis());
        a.prestige = 6; f.save(Store.toJson(a), new JSONObject());
        assertEquals(0, f.load(broken).source); assertFalse(broken[0]);
        File main = new File(tmp.getRoot(), SaveFile.MAIN); byte[] b = Files.readAllBytes(main.toPath());
        Files.write(main.toPath(), Arrays.copyOf(b, b.length / 2));
        SaveFile.Loaded l = f.load(broken); assertTrue(broken[0]); assertEquals(1, l.source);
        Economy e = new Economy(); assertTrue(Store.applyJson(e, l.game)); assertEquals(5, e.prestige);
        assertTrue(new File(tmp.getRoot(), SaveFile.MAIN + ".broken").exists());
        Files.write(new File(tmp.getRoot(), SaveFile.BAK).toPath(), new byte[]{1, 2, 3});
        assertEquals(2, f.load(broken).source);
    }

    @Test public void killedInTheMiddleOfWritingKeepsTheOldFile() throws Exception {
        SaveFile f = new SaveFile(tmp.getRoot()); f.save(Store.toJson(sample()), new JSONObject());
        Files.write(new File(tmp.getRoot(), SaveFile.MAIN + ".tmp").toPath(), "KLIK2 полфай".getBytes("UTF-8"));
        assertEquals(0, f.load(new boolean[1]).source);
    }

    @Test public void exportCodeSurvivesMessengersAndRejectsDamage() {
        Economy a = sample(); String c = SaveFile.exportCode(a);
        assertEquals(Store.toJson(a), SaveFile.importCode(c));
        assertEquals(Store.toJson(a), SaveFile.importCode("  " + c.replaceAll("(.{60})", "$1\n") + " \n"));
        Random r = new Random(2);
        for (int n = 0; n < 500; n++) {
            int i = 15 + r.nextInt(c.length() - 15); char ch = c.charAt(i) == 'A' ? 'B' : 'A';
            String got = SaveFile.importCode(c.substring(0, i) + ch + c.substring(i + 1));
            assertTrue(got == null || got.equals(Store.toJson(a)));
        }
        for (String x : new String[]{null, "", "KLIK2.", "KLIK2.1", "KLIK2.a.b", "привет", c.substring(0, 100)}) assertNull(SaveFile.importCode(x));
        System.out.println("длина кода переноса: " + c.length());
    }

    @Test public void clockTricksGiveNothing() {
        long w = 1766000000000L, el = 5_000_000;
        assertEquals(3600, SaveFile.awaySeconds(w, w, el, 7, w + 3600_000, el + 3600_000, 7), 0);
        assertEquals("часы вперёд", 60, SaveFile.awaySeconds(w, w, el, 7, w + 86400_000L, el + 60_000, 7), 0);
        assertEquals("часы назад", 60, SaveFile.awaySeconds(w, w, el, 7, w - 86400_000L, el + 60_000, 7), 0);
        assertEquals("после перезагрузки", 7200, SaveFile.awaySeconds(w, w, el, 7, w + 7200_000, 1000, 8), 0);
        assertEquals("перезагрузка и часы назад", 0, SaveFile.awaySeconds(w, w, el, 7, w - 7200_000, 1000, 8), 0);
        assertEquals("первый запуск", 0, SaveFile.awaySeconds(0, 0, 0, -2, w, el, 7), 0);
        assertEquals("перенос из 0.4.2", 100, SaveFile.awaySeconds(w, 0, 0, -2, w + 100_000, el, 7), 0);
    }

    @Test public void historyStaysSmallAndOrdered() {
        Economy e = new Economy(); e.levels[0] = 1;
        for (int k = 0; k < 200000; k++) { e.playSeconds += 30; e.history.tick(e, 30); }
        History h = e.history; assertTrue(h.n <= History.LIMIT);
        for (int i = 1; i < h.n; i++) assertTrue(h.at[i] > h.at[i - 1]);
        assertTrue(h.at[0] < 60); assertTrue(Store.toJson(e).length() < 8000);
    }

    /** После «часы вперёд» и «часы назад» второй раз то же время не засчитывается, но ошибка часов не лишает дохода навсегда. */
    @Test public void movedClockIsRememberedForTwoDays() {
        long w = 1766000000000L, day = 86400_000L;
        long max = SaveFile.maxWall(w, w + 7 * day); assertEquals(w + 7 * day, max);
        max = SaveFile.maxWall(max, w); assertEquals(w + 2 * day, max);
        assertEquals("после перезагрузки снова вперёд", 0, SaveFile.awaySeconds(w, max, 0, 1, w + day, 10, 2), 0);
        assertEquals("через трое суток всё как обычно", day / 1000.0, SaveFile.awaySeconds(w, max, 0, 1, w + 3 * day, 10, 2), 0);
    }

    @Test public void saveFromANewerVersionIsPutAsideUntouched() throws Exception {
        SaveFile f = new SaveFile(tmp.getRoot()); String next = Store.toJson(sample()).replace("\"ver\":2", "\"ver\":3");
        assertTrue(Store.newer(next)); f.save(next, new JSONObject());
        boolean[] broken = {false}; assertNull(f.load(broken)); assertFalse(broken[0]); assertTrue(f.newer);
        assertTrue(new File(tmp.getRoot(), SaveFile.MAIN + ".newer").exists());
    }

    @Test public void replacedProgressCanBeReturned() {
        SaveFile f = new SaveFile(tmp.getRoot()); Economy a = sample(); assertTrue(f.keepAlt(Store.toJson(a)));
        f.save(Store.toJson(new Economy()), new JSONObject()); f.keepCopies(System.currentTimeMillis());
        assertEquals(Store.toJson(a), f.loadBackup(SaveFile.ALT).game);
    }
}

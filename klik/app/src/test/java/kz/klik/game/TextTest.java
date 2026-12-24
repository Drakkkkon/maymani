package kz.klik.game;

import static org.junit.Assert.*;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import java.util.regex.*;
import org.junit.*;

public class TextTest {
    @After public void back() { L.en = false; Fmt.scientific = false; }

    @Test public void numbers() {
        assertEquals("0", Fmt.num(0)); assertEquals("999 999", Fmt.num(999999)); assertEquals("1,00 млн", Fmt.num(999999.7));
        assertEquals("12,3 млрд", Fmt.num(1.234e10)); assertEquals("1,00 трлн", Fmt.num(9.9999e11)); assertEquals("5,00 дцлн", Fmt.num(5e33)); assertEquals("1,00e36", Fmt.num(1e36)); assertEquals("1,50e60", Fmt.num(1.5e60));
        assertEquals("0", Fmt.num(Double.NaN)); assertEquals("∞", Fmt.num(Double.POSITIVE_INFINITY));
        assertEquals("1,15", Fmt.mult(1.15)); assertEquals("10", Fmt.mult(10)); assertEquals("1,5", Fmt.mult(1.5));
        L.en = true; assertEquals("1.23T", Fmt.num(1.23e12)); assertEquals("12,345", Fmt.num(12345)); Fmt.scientific = true; assertEquals("1.23e12", Fmt.num(1.23e12));
    }

    /** Каждая русская строка из кода переведена, и подстановок в переводе столько же. */
    @Test public void everythingIsTranslated() throws Exception {
        Map<String, String> m = new HashMap<>();
        for (int i = 0; i < En.TEXT.length; i += 2) m.put(En.TEXT[i], En.TEXT[i + 1]);
        Pattern lit = Pattern.compile("//[^\\n]*|/\\*.*?\\*/|'(?:\\\\.|[^'])'|\"((?:\\\\.|[^\"\\\\])*)\"", Pattern.DOTALL);
        List<String> missing = new ArrayList<>(); int n = 0;
        for (File f : new File("src/main/java/kz/klik/game").listFiles()) {
            if (f.getName().equals("En.java")) continue;
            Matcher q = lit.matcher(new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8));
            while (q.find()) {
                String s = q.group(1);
                if (s == null || !s.matches("(?s).*[А-Яа-яЁё].*") || s.matches("(млн|млрд|трлн|квдрлн|квнтлн|скстлн|сптлн|октлн|нонлн|дцлн)")) continue;
                n++;
                String t = m.get(s);
                if (t == null || t.split("%s", -1).length != s.split("%s", -1).length) missing.add(f.getName() + ": " + s);
            }
        }
        System.out.println("строк с переводом: " + n);
        assertTrue("не переведено: " + missing, missing.isEmpty());
        for (String v : m.values()) if (!v.equals("Русский")) assertFalse(v, v.matches("(?s).*[А-Яа-яЁё].*"));
    }

    @Test public void tablesHaveMatchingLengths() {
        assertEquals(Content.ACH_COUNT, Content.ACH_NAMES.length); assertEquals(Content.ACH_COUNT, Content.ACH_DESC.length);
        assertEquals(Content.ACH_COUNT, Content.ACH_GOAL.length); assertEquals(Content.ACH_COUNT, Content.ACH_PCT.length);
        assertEquals(Content.SHOP_COST.length, Content.SHOP_NAMES.length); assertEquals(Content.SHOP_COST.length, Content.SHOP_DESC.length); assertEquals(Content.SHOP_COST.length, Content.SHOP_MAX.length);
        assertEquals(Content.GUESTS, Content.GUEST_NAMES.length); assertEquals(Content.GUESTS, Content.GUEST_TEXT.length); assertEquals(Content.GUESTS, Content.GUEST_BTN.length); assertEquals(Content.GUESTS, Content.GUEST_EFFECT.length);
        assertEquals(Content.NUM_AT.length, Content.NUM_NAME.length); assertEquals(Economy.PERKS, Content.PERK_B.length); assertEquals(14, Content.TABS.length);
        assertEquals(Economy.PERKS, Content.PERK_B_WHEN.length); assertEquals(3, Content.SCHOOL_WHEN.length); assertEquals(Economy.SCHOOL.length, Content.SCHOOL_DESC.length); assertEquals(4, Content.WORLD_WHEN.length);
        assertEquals(new Economy().parts().length, Report.PART.length);
    }
}

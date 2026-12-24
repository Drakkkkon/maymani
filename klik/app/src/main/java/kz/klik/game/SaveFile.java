package kz.klik.game;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.zip.CRC32;
import java.util.zip.DeflaterOutputStream;
import java.util.zip.InflaterInputStream;
import org.json.JSONObject;

/**
 * Файлы сохранения. Запись: сначала временный файл, потом переименование, поэтому вылет посреди записи не портит прогресс.
 * В начале файла контрольная сумма. Копии: klik.sav — текущая, klik.bak — с начала прошлого запуска, klik.day — вчерашняя,
 * klik.alt — прогресс, который был на устройстве до последней замены (облако, файл, код).
 * Чтение берёт первую целую. Без классов Android, чтобы проверять обычными тестами.
 */
final class SaveFile {
    static final String MAIN = "klik.sav", BAK = "klik.bak", DAY = "klik.day", ALT = "klik.alt";
    private static final String MAGIC = "KLIK2 ";
    private static final int MAX_SIZE = 1 << 20;

    static final class Loaded {
        String game; JSONObject dev = new JSONObject();
        /** Откуда прочитано: 0 — основной файл, 1 — копия запуска, 2 — вчерашняя. */
        int source;
    }

    /** Замена файла одним действием. На Android хватает renameTo, а в Windows он не пишет поверх, поэтому там подставляется своя замена. */
    interface Mover { boolean move(File from, File to); }
    static Mover mover = File::renameTo;

    private final File dir;
    /** Нашлось сохранение более новой версии игры: оно отложено в файл .newer, а не выброшено. */
    boolean newer = false;
    SaveFile(File dir) { this.dir = dir; }

    /** Первая целая копия или null, если сохранений нет. broken[0] — был ли повреждённый файл. */
    Loaded load(boolean[] broken) {
        String[] names = {MAIN, BAK, DAY};
        for (int k = 0; k < names.length; k++) {
            File f = new File(dir, names[k]);
            if (!f.exists()) continue;
            Loaded l = parse(readText(f));
            if (l != null) { l.source = k; return l; }
            boolean fresh = body(readText(f)) != null && Store.newer(gameOf(body(readText(f))));
            if (fresh) newer = true; else broken[0] = true;
            mover.move(f, new File(dir, names[k] + (fresh ? ".newer" : ".broken")));   // не выбрасываем: вдруг пригодится для разбора
        }
        return null;
    }

    Loaded loadBackup(String name) { File f = new File(dir, name); return f.exists() ? parse(readText(f)) : null; }
    long backupTime(String name) { File f = new File(dir, name); return f.exists() ? f.lastModified() : 0; }

    /** Перед заменой прогресса: прежний остаётся в отдельной копии, которую следующие запуски не затирают. */
    synchronized boolean keepAlt(String gameJson) {
        try { write(new File(dir, ALT), pack(new JSONObject().put("game", gameJson).toString())); return true; } catch (Exception ex) { return false; }
    }

    synchronized boolean save(String gameJson, JSONObject dev) {
        try {
            String body = new JSONObject().put("game", gameJson).put("dev", dev).toString();
            write(new File(dir, MAIN), pack(body));
            return true;
        } catch (Exception ex) { return false; }
    }

    /** Копии: при запуске и раз в сутки. Делаются только из целого файла. */
    synchronized void keepCopies(long nowMs) {
        File main = new File(dir, MAIN);
        String t = readText(main);
        if (parse(t) == null) return;
        try {
            File day = new File(dir, DAY), bak = new File(dir, BAK);
            if (!day.exists() || nowMs - day.lastModified() > 86400000L || day.lastModified() > nowMs) write(day, bak.exists() && parse(readText(bak)) != null ? readText(bak) : t);
            write(bak, t);
        } catch (IOException ignored) { }
    }

    private static void write(File f, String text) throws IOException {
        File tmp = new File(f.getPath() + ".tmp");
        FileOutputStream out = new FileOutputStream(tmp);
        try { out.write(text.getBytes("UTF-8")); out.flush(); out.getFD().sync(); } finally { out.close(); }
        if (!mover.move(tmp, f)) { f.delete(); if (!mover.move(tmp, f)) throw new IOException("rename"); }
    }

    static String pack(String body) { return MAGIC + crc(body) + "\n" + body; }

    /** Содержимое файла без первой строки, если контрольная сумма верна. */
    private static String body(String t) {
        if (t == null || !t.startsWith(MAGIC)) return null;
        int nl = t.indexOf('\n');
        if (nl < 0) return null;
        String body = t.substring(nl + 1);
        return t.substring(MAGIC.length(), nl).trim().equals(crc(body)) ? body : null;
    }
    private static String gameOf(String body) { try { return new JSONObject(body).optString("game", ""); } catch (org.json.JSONException ex) { return ""; } }

    static Loaded parse(String t) {
        try {
            String body = body(t);
            if (body == null) return null;
            JSONObject o = new JSONObject(body);
            Loaded l = new Loaded();
            l.game = o.getString("game");
            if (o.optJSONObject("dev") != null) l.dev = o.getJSONObject("dev");
            return Store.applyJson(new Economy(), l.game) ? l : null;
        } catch (Exception ex) { return null; }
    }

    static String crc(String s) {
        try { CRC32 c = new CRC32(); c.update(s.getBytes("UTF-8")); return Long.toHexString(c.getValue()); } catch (IOException ex) { return ""; }
    }

    private static String readText(File f) {
        try { return f.length() > MAX_SIZE ? null : read(new FileInputStream(f)); } catch (IOException ex) { return null; }
    }

    /** Читает поток до конца, но не больше мегабайта: импорт не должен съесть память. */
    static String read(InputStream in) throws IOException {
        try {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] buf = new byte[8192]; int n;
            while ((n = in.read(buf)) > 0) { b.write(buf, 0, n); if (b.size() > MAX_SIZE) throw new IOException("too big"); }
            return b.toString("UTF-8");
        } finally { in.close(); }
    }

    // ---------------------------------------------------------------- код для переноса
    private static final String ABC = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

    /** Прогресс одной строкой: сжатие, base64 и контрольная сумма. */
    static String exportCode(Economy e) {
        try {
            String json = Store.toJson(e);
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            DeflaterOutputStream d = new DeflaterOutputStream(b);
            d.write(json.getBytes("UTF-8")); d.close();
            byte[] a = b.toByteArray();
            StringBuilder s = new StringBuilder("KLIK2." + crc(json) + ".");
            for (int i = 0; i < a.length; i += 3) {
                int v = (a[i] & 255) << 16 | (i + 1 < a.length ? (a[i + 1] & 255) << 8 : 0) | (i + 2 < a.length ? a[i + 2] & 255 : 0);
                s.append(ABC.charAt(v >> 18)).append(ABC.charAt(v >> 12 & 63));
                if (i + 1 < a.length) s.append(ABC.charAt(v >> 6 & 63));
                if (i + 2 < a.length) s.append(ABC.charAt(v & 63));
            }
            return s.toString();
        } catch (IOException ex) { return ""; }
    }

    /** Разбирает код экспорта или файл сохранения. null — это не сохранение «Клика», оно повреждено или сделано более новой версией (см. codeNewer). */
    static String importCode(String text) {
        String json = decode(text);
        return json != null && Store.applyJson(new Economy(), json) ? json : null;
    }
    static boolean codeNewer(String text) { String json = decode(text); return json != null && Store.newer(json); }

    private static String decode(String text) {
        if (text == null) return null;
        if (body(text) != null) return gameOf(body(text));
        try {
            String t = text.replaceAll("\\s", "");
            if (!t.startsWith("KLIK2.")) return null;
            int dot = t.indexOf('.', 6);
            String sum = t.substring(6, dot), d = t.substring(dot + 1);
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            int v = 0, bits = 0;
            for (int i = 0; i < d.length(); i++) {
                int k = ABC.indexOf(d.charAt(i));
                if (k < 0) return null;
                v = (v << 6 | k) & 0xffffff; bits += 6;
                if (bits >= 8) { bits -= 8; b.write(v >> bits & 255); }
            }
            String json = read(new InflaterInputStream(new ByteArrayInputStream(b.toByteArray())));
            return sum.equals(crc(json)) ? json : null;
        } catch (Exception ex) { return null; }
    }

    // ---------------------------------------------------------------- время
    /** Насколько вперёд помним переведённые часы: не дольше двух суток, чтобы разовая ошибка часов не лишила дохода навсегда. */
    static final long AHEAD_MAX = 48 * 3600000L;
    /** Самое позднее время, которое уже видела игра. Если часы вернули назад, оно остаётся, и второй раз то же время не засчитается. */
    static long maxWall(long before, long now) { return Math.min(Math.max(before, now), now + AHEAD_MAX); }

    /**
     * Сколько секунд игры не было. Пока телефон не перезагружали, считаем по часам с момента включения: их нельзя перевести.
     * После перезагрузки остаются обычные часы; если они показывают время раньше самого позднего известного, доход не начисляется.
     */
    static double awaySeconds(long savedWall, long maxWall, long savedElapsed, int savedBoot, long nowWall, long nowElapsed, int boot) {
        if (savedWall <= 0) return 0;
        if (boot >= 0 && boot == savedBoot && nowElapsed >= savedElapsed) return (nowElapsed - savedElapsed) / 1000.0;
        return Math.max(0, (nowWall - Math.max(savedWall, maxWall)) / 1000.0);
    }
}

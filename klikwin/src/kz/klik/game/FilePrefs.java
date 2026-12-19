package kz.klik.game;

import android.content.SharedPreferences;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Сохранения на диске: обычный текстовый файл настроек (в Windows — %APPDATA%\Klik\klik.properties). */
final class FilePrefs implements SharedPreferences {
    private final Properties m = new Properties();
    private final File file;

    FilePrefs(File file) {
        this.file = file;
        for (File f : new File[]{file, new File(file.getPath() + ".bak")}) {
            if (!f.isFile()) continue;
            try (Reader r = new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8)) { m.load(r); break; }
            catch (Exception ignored) { m.clear(); }
        }
    }

    private String raw(String k) { return m.getProperty(k); }
    public synchronized long getLong(String k, long d) { try { String s = raw(k); return s == null ? d : Long.parseLong(s); } catch (Exception e) { return d; } }
    public synchronized int getInt(String k, int d) { try { String s = raw(k); return s == null ? d : Integer.parseInt(s); } catch (Exception e) { return d; } }
    public synchronized boolean getBoolean(String k, boolean d) { String s = raw(k); return s == null ? d : s.equals("true"); }
    public synchronized float getFloat(String k, float d) { try { String s = raw(k); return s == null ? d : Float.parseFloat(s); } catch (Exception e) { return d; } }
    public synchronized String getString(String k, String d) { String s = raw(k); return s == null ? d : s; }

    public Editor edit() {
        final Map<String, String> put = new LinkedHashMap<>();
        final Set<String> del = new HashSet<>();
        return new Editor() {
            private Editor set(String k, String v) { del.remove(k); put.put(k, v); return this; }
            public Editor putLong(String k, long v) { return set(k, Long.toString(v)); }
            public Editor putInt(String k, int v) { return set(k, Integer.toString(v)); }
            public Editor putBoolean(String k, boolean v) { return set(k, v ? "true" : "false"); }
            public Editor putString(String k, String v) { return set(k, v == null ? "" : v); }
            public Editor putFloat(String k, float v) { return set(k, Float.toString(v)); }
            public Editor remove(String k) { put.remove(k); del.add(k); return this; }
            public void apply() {
                synchronized (FilePrefs.this) {
                    for (String k : del) m.remove(k);
                    for (Map.Entry<String, String> e : put.entrySet()) m.setProperty(e.getKey(), e.getValue());
                    write();
                }
            }
        };
    }

    /** Пишем во временный файл и подменяем: если погаснет свет посреди записи, останется целая копия. */
    private void write() {
        try {
            File dir = file.getParentFile();
            if (dir != null) dir.mkdirs();
            File tmp = new File(file.getPath() + ".tmp");
            try (Writer w = new OutputStreamWriter(new FileOutputStream(tmp), StandardCharsets.UTF_8)) { m.store(w, "Klik"); }
            if (file.isFile()) Files.copy(file.toPath(), Paths.get(file.getPath() + ".bak"), StandardCopyOption.REPLACE_EXISTING);
            try { Files.move(tmp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE); }
            catch (Exception ex) { Files.move(tmp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING); }
        } catch (Exception ignored) { }
    }
}

package kz.drakkkkon.moesayty;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageInstaller;
import android.os.Build;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONObject;

/** Скачивание с докачкой, проверка и передача установщику Android. По одной программе за раз. */
final class Jobs {
    static final class Job {
        String text = "В очереди";
        int part = -1;
        volatile boolean stop;
        boolean live;
    }

    static final Map<String, Job> all = new LinkedHashMap<>();
    static final Map<String, String> failed = new LinkedHashMap<>();
    static Runnable changed = () -> {};

    private Jobs() {}

    static void start(Context c, String id) {
        synchronized (all) {
            if (all.containsKey(id)) return;
            failed.remove(id);
            all.put(id, new Job());
        }
        changed.run();
        next(c);
    }

    static void cancel(String id) {
        synchronized (all) {
            Job j = all.get(id);
            if (j == null) return;
            j.stop = true;
            if (!j.live) all.remove(id);
        }
        changed.run();
    }

    static void finish(Context c, String id, String problem) {
        synchronized (all) {
            if (all.remove(id) == null && problem == null) return;
            if (problem != null && !problem.isEmpty()) failed.put(id, problem);
        }
        changed.run();
        next(c);
    }

    private static void next(Context c) {
        final String id;
        final Job j;
        synchronized (all) {
            for (Job x : all.values()) if (x.live) return;
            if (all.isEmpty()) return;
            id = all.keySet().iterator().next();
            j = all.get(id);
            j.live = true;
        }
        new Thread(() -> {
            try {
                JSONObject g = Pointer.app(c, id).getJSONObject("android");
                if (!Pointer.fits(g)) throw new IOException("Эта сборка не подходит устройству");
                if (!Pointer.sameKey(c, g)) throw new IOException("У установленной программы другой ключ. Обновление поверх невозможно, данные не тронуты");
                File f = download(c, g, j);
                check(c, g, f);
                j.text = "Подтвердите установку";
                j.part = -1;
                changed.run();
                install(c, id, g.getString("pkg"), f);
                f.delete();
            } catch (InterruptedException e) {
                finish(c, id, "");
            } catch (IOException e) {
                finish(c, id, e.getMessage() == null || e.getMessage().matches("[\\x00-\\x7f]*") ? "Связь прервалась. Скачанное сохранено, нажмите ещё раз" : e.getMessage());
            } catch (Exception e) {
                finish(c, id, "Не получилось. Прежняя версия на месте");
            }
        }).start();
    }

    static boolean trusted(String url) {
        return (url.startsWith("https://raw.githubusercontent.com/Drakkkkon/") || url.startsWith("https://github.com/Drakkkkon/")) && !url.contains("..");
    }

    /** Файл остаётся с именем .part, пока размер и SHA-256 не совпали. */
    static File download(Context c, JSONObject g, Job j) throws Exception {
        String url = g.getString("url"), sha = g.getString("sha256");
        long size = g.getLong("size");
        if (!trusted(url)) throw new IOException("Чужой адрес. Установка остановлена");
        File dir = new File(c.getCacheDir(), "apk"), part = new File(dir, sha + ".part"), file = new File(dir, sha + ".apk");
        dir.mkdirs();
        if (file.length() == size && sha.equals(sha256(file))) return file;
        if (dir.getUsableSpace() < size * 2 + 50_000_000L) throw new IOException("Мало места на устройстве");
        IOException last = null;
        for (int n = 0; n < 4 && part.length() < size; n++) {
            if (n > 0) Thread.sleep(1500L * n);
            try {
                pull(url, part, size, j);
                last = null;
            } catch (IOException e) {
                last = e;
            }
        }
        if (part.length() < size && last != null) throw last;
        if (part.length() != size || !sha.equals(sha256(part))) {
            part.delete();
            throw new IOException("Файл повреждён или подменён. Установка остановлена");
        }
        if (!part.renameTo(file)) throw new IOException("Не удалось сохранить файл");
        return file;
    }

    private static void pull(String url, File part, long size, Job j) throws Exception {
        long have = part.length();
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setConnectTimeout(15000);
        h.setReadTimeout(40000);
        if (have > 0) h.setRequestProperty("Range", "bytes=" + have + "-");
        try {
            int code = h.getResponseCode();
            if (code != 200 && code != 206) throw new IOException(code == 404 ? "Файл пропал с сервера" : "HTTP " + code);
            if (code == 200) have = 0;
            try (InputStream in = h.getInputStream(); OutputStream out = new FileOutputStream(part, code == 206)) {
                byte[] buf = new byte[65536];
                long told = 0;
                for (int n; (n = in.read(buf)) > 0; ) {
                    if (j.stop) throw new InterruptedException();
                    have += n;
                    if (have > size) throw new IOException("Файл больше обещанного. Установка остановлена");
                    out.write(buf, 0, n);
                    if (System.currentTimeMillis() - told > 250) {
                        told = System.currentTimeMillis();
                        j.part = (int) (have * 100 / size);
                        j.text = "Скачивание";
                        changed.run();
                    }
                }
            }
            if (have < size) throw new IOException("cut");
        } finally {
            h.disconnect();
        }
    }

    /** Внутри файла та программа и та версия, что обещаны указателем. */
    @SuppressWarnings("deprecation")
    static void check(Context c, JSONObject g, File f) throws Exception {
        PackageInfo p = c.getPackageManager().getPackageArchiveInfo(f.getPath(), 0);
        long code = p == null ? -1 : Build.VERSION.SDK_INT >= 28 ? p.getLongVersionCode() : p.versionCode;
        if (p == null || !p.packageName.equals(g.getString("pkg")) || code != g.getLong("versionCode")) {
            f.delete();
            throw new IOException("В пакете не та программа. Установка остановлена");
        }
    }

    static String sha256(File file) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(file)) {
            byte[] buf = new byte[65536];
            for (int n; (n = in.read(buf)) > 0; ) md.update(buf, 0, n);
        }
        return Pointer.hex(md.digest());
    }

    /** Окно подтверждения показывает сам Android. */
    private static void install(Context c, String id, String pkg, File file) throws Exception {
        PackageInstaller installer = c.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(pkg);
        params.setSize(file.length());
        int n = installer.createSession(params);
        try (PackageInstaller.Session s = installer.openSession(n)) {
            try (InputStream in = new FileInputStream(file); OutputStream out = s.openWrite("app.apk", 0, file.length())) {
                byte[] buf = new byte[65536];
                for (int k; (k = in.read(buf)) > 0; ) out.write(buf, 0, k);
                s.fsync(out);
            }
            int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
            s.commit(PendingIntent.getBroadcast(c, n, new Intent(c, InstallReceiver.class).putExtra("id", id), flags).getIntentSender());
        } catch (Exception e) {
            installer.abandonSession(n);
            throw e;
        }
    }
}

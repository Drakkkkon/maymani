package kz.klik.game;

import android.graphics.Canvas;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.swing.SwingUtilities;
import javax.swing.UIManager;

/** Точка входа программы для Windows. Ключ --selftest нужен сборке: проверяет, что в урезанной Java есть всё необходимое. */
public final class WinMain {
    private WinMain() {}

    public static void main(String[] args) {
        if (args.length > 0 && args[0].equals("--selftest")) { System.exit(selfTest() ? 0 : 1); return; }
        try { UIManager.setLookAndFeel(UIManager.getSystemLookAndFeelClassName()); } catch (Exception ignored) { }
        SwingUtilities.invokeLater(() -> new MainActivity().start());
    }

    private static boolean selfTest() {
        boolean ok = true;
        try {
            SaveFile.mover = MainActivity::replaceFile;
            File dir = java.nio.file.Files.createTempDirectory("klik").toFile();
            Economy e = new Economy();
            e.money = 5000;
            SaveFile files = new SaveFile(dir);
            files.save(Store.toJson(new Economy()), new org.json.JSONObject()); files.save(Store.toJson(e), new org.json.JSONObject()); files.keepCopies(System.currentTimeMillis());
            MainActivity act = MainActivity.headless(dir);
            Economy e2 = act.economy();
            System.out.println("сохранение: " + (Math.abs(e2.money - 5000) < 1 ? "ок" : "ОШИБКА"));
            ok &= Math.abs(e2.money - 5000) < 1;
            boolean code = Store.toJson(e2).equals(SaveFile.importCode(SaveFile.exportCode(e2)));
            System.out.println("перенос кодом: " + (code ? "ок" : "ОШИБКА")); ok &= code;

            GameView v = act.view();
            v.hasVibration = false; v.vw = 360; v.vh = 680; v.th = Theme.make(0, 0);
            BufferedImage img = new BufferedImage(360, 680, BufferedImage.TYPE_INT_ARGB);
            java.awt.Graphics2D g = img.createGraphics();
            v.onDraw(new Canvas(g, 360, 680));
            g.dispose();
            int bg = img.getRGB(5, 340);
            System.out.println("рисование: " + (bg != 0 ? "ок" : "ОШИБКА"));
            ok &= bg != 0;

            DesktopView dv = act.desk();
            dv.setSize(1280, 800);
            BufferedImage im2 = new BufferedImage(1280, 800, BufferedImage.TYPE_INT_ARGB);
            java.awt.Graphics2D g2 = im2.createGraphics();
            dv.paint(g2);
            g2.dispose();
            boolean okDesk = im2.getRGB(700, 400) != 0 && im2.getRGB(100, 300) != im2.getRGB(700, 780);
            System.out.println("большое окно и значки: " + (okDesk ? "ок" : "ОШИБКА"));
            ok &= okDesk;

            Sfx s = new Sfx();
            System.out.println("звуки: загружены");
            s.release();

            Cloud.Update u = Cloud.fetchUpdate("https://drakkkkon.github.io/maymani/updates/klik.json");
            System.out.println("сеть и https: ок, версия в облаке " + u.version);
        } catch (Throwable t) {
            t.printStackTrace(System.out);
            System.out.println("ОШИБКА самопроверки");
            ok = false;
        }
        return ok;
    }
}

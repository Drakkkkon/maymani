package kz.klik.game;

import android.graphics.Canvas;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.File;

/** Снимки всех страниц Windows-версии без окна. В программу не входит. Shots <сохранение.sav> <папка> */
public final class Shots {
    static MainActivity a; static File out;
    static void desk(String name, int w, int h, int page, int sub, int ov, int perk) throws Exception {
        DesktopView d = a.desk(); d.setSize(w, h); d.show(page, sub, ov, perk);
        BufferedImage im = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB); Graphics2D g = im.createGraphics(); d.paint(g); g.dispose();
        javax.imageio.ImageIO.write(im, "png", new File(out, name + ".png"));
    }
    /** Экран телефона и планшета тем же кодом, что в Android: для быстрой проверки вёрстки. */
    static void phone(String pre, int w, int h) throws Exception {
        GameView v = a.view(); v.vw = w; v.vh = h; v.density = 2; v.animOn = false;
        for (int pg = 0; pg < 14; pg++) { v.go(pg); snap(v, pre + pg); }
        v.go(12); v.worldSub = 6; snap(v, pre + "_trial"); v.worldSub = 1; snap(v, pre + "_gems"); v.go(6); v.openPerk(0); snap(v, pre + "_perk"); v.closeTop();
        a.economy().guest = 3; v.go(0); v.openGuest(); snap(v, pre + "_guest"); v.closeTop(); v.settings = true; snap(v, pre + "_set");  v.settings = false;
    }
    static void snap(GameView v, String name) throws Exception {
        BufferedImage im = new BufferedImage(v.vw, v.vh, BufferedImage.TYPE_INT_RGB); Graphics2D g = im.createGraphics(); v.onDraw(new Canvas(g, v.vw, v.vh)); g.dispose(); javax.imageio.ImageIO.write(im, "png", new File(out, name + ".png"));
    }
    public static void main(String[] q) throws Exception {
        System.setProperty("java.awt.headless", "true");
        File dir = java.nio.file.Files.createTempDirectory("shots").toFile(); out = new File(q[1]); out.mkdirs();
        java.nio.file.Files.copy(new File(q[0]).toPath(), new File(dir, SaveFile.MAIN).toPath());
        a = MainActivity.headless(dir); Economy e = a.economy(); e.weekGroup = 4; for (int k = 0; k < 40; k++) e.tick(1);
        for (int th : new int[]{0, 3}) {
            a.view().themeId = th; a.view().th = Theme.make(th, 0); String t = th == 0 ? "light" : "w95";
            for (int pg = 0; pg <= 14; pg++) desk(t + "_" + pg, 1280, 800, pg, pg == 10 ? 0 : 0, 0, 0);
            desk(t + "_shop", 1280, 800, 10, 1, 0, 0); desk(t + "_challenge", 1280, 800, 12, 6, 0, 0);
            int g0 = e.guest; e.guest = 1; desk(t + "_guest", 1280, 800, 0, 0, 5, 0); e.guest = g0; desk(t + "_perk", 1280, 800, 6, 0, 6, 6);
        }
        a.view().themeId = 1; a.view().th = Theme.make(1, 0); desk("dark_wide", 1600, 900, 4, 0, 0, 0);
        a.view().th = Theme.make(0, 0); GameView v = a.view(); v.vw = 360; v.vh = 680;
        BufferedImage im = new BufferedImage(360, 680, BufferedImage.TYPE_INT_RGB); Graphics2D g = im.createGraphics(); v.onDraw(new Canvas(g, 360, 680)); g.dispose(); javax.imageio.ImageIO.write(im, "png", new File(out, "mini.png"));
        phone("m", 720, 1440); if (q.length > 2) phone("t", 2560, 1600);
        System.exit(0);
    }
}

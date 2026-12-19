package kz.klik.game;

import android.content.SharedPreferences;
import java.awt.*;
import java.awt.event.*;
import java.awt.font.FontRenderContext;
import java.awt.geom.*;
import java.util.ArrayList;
import java.util.Locale;
import java.util.Random;
import javax.swing.*;

/**
 * Версия «Клика» на весь экран: левое меню, карточки способностей, правая панель с доходом, целью и подарком.
 * Рисуется напрямую в Java2D. Деньги, сохранения, аккаунт и облако общие с маленьким окном и телефоном (Economy, Store, Cloud).
 */
final class DesktopView extends JPanel {
    static final int P_SETTINGS = 12, P_STATS = 13;
    private static final String[] TITLES = {"Точки", "Треугольники", "Квадраты", "Пятиугольники", "Шестиугольники", "Тьма", "Перки", "Автоулучшения", "Фигуры", "Награды", "Престиж", "Реликвии", "Настройки", "Статистика"};
    private static final String[] NAV_SHORT = {"Точки", "Треугольники", "Квадраты", "Пятиугольники", "Шестиугольники", "Тьма", "Перки", "Автоулучшения", "Фигуры", "Награды", "Престиж", "Реликвии"};
    private static final String[] NAV_ICON = {"dots", "tri", "sq", "pent", "hex", "dark", "perks", "auto", "figs", "ach", "prest", "relics"};
    private static final String[] SHAPE = {"dots", "tri", "sq", "pent", "hex", "moon"};
    private static final String[] FIG_ICON = {"f_ring", "f_pyr", "f_crys", "f_star", "f_comb"};
    private static final String[] RELIC_ICON = {"r_compass", "r_clock", "r_coin", "r_seal", "r_magnet", "r_wallet", "r_shard"};
    private static final int[] MODES = {1, 10, 25, 0};
    private static final String[] MODE_NAMES = {"×1", "×10", "×25", "MAX"};
    private static final double SB = 236, AW = 304;

    private static final Font REG, BOLD, RREG, RBOLD;
    static {
        Font r, b;
        try {
            r = Font.createFont(Font.TRUETYPE_FONT, DesktopView.class.getResourceAsStream("/fonts/Roboto-Regular.ttf"));
            b = Font.createFont(Font.TRUETYPE_FONT, DesktopView.class.getResourceAsStream("/fonts/Roboto-Bold.ttf"));
        } catch (Exception ex) { r = new Font(Font.SANS_SERIF, Font.PLAIN, 12); b = new Font(Font.SANS_SERIF, Font.BOLD, 12); }
        REG = r; BOLD = b;
        Font rr0 = r, rb0 = b;
        try {
            java.util.HashSet<String> fam = new java.util.HashSet<>(java.util.Arrays.asList(GraphicsEnvironment.getLocalGraphicsEnvironment().getAvailableFontFamilyNames()));
            for (String nm : new String[]{"Tahoma", "MS Sans Serif", "Arial", "Liberation Sans"})
                if (fam.contains(nm)) { rr0 = new Font(nm, Font.PLAIN, 12); rb0 = new Font(nm, Font.BOLD, 12); break; }
        } catch (Throwable ignored) { }
        RREG = rr0; RBOLD = rb0;
    }

    private static final class Hit { double x, y, w, h; int snd; Runnable run; boolean rep; }

    private final MainActivity act;
    private final Economy e;
    private final SharedPreferences prefs;
    private final GameView sh;            // общие настройки: тема, звук, облако, обновления
    private final Theme dk = Theme.darkBranch();
    private final Random rnd = new Random();
    private final ArrayList<Hit> hits = new ArrayList<>();
    private final ArrayList<String> log = new ArrayList<>();
    private final Timer timer;
    private Graphics2D g;
    private Theme th;

    int page = 0, mode = 1, autoGroup = 0, prestSub = 0;
    private boolean running = false;
    private long last, lastSave, lastCloud, lastSample, now;
    private double s = 1, W = 1280, H = 800, HB = 800;
    private int statsPeriod = 1;
    private boolean snowOn;
    private final double[][] flakes = new double[70][5];
    private int tableRows = 0;
    private double mx = -1, my = -1;      // мышь в единицах рисунка
    private boolean aside;
    private final double[] scroll = new double[14];
    private double maxScroll, ty, clipT, clipB;
    private boolean scrolling;
    private final double[] hist = new double[120];
    private int histN = 0;
    private int knownReady = 0;
    private final long[] flash = new long[60];

    // окна поверх
    private static final int OV_NONE = 0, OV_OFFLINE = 1, OV_DAILY = 2, OV_PRESTIGE = 3;
    private int overlay = OV_NONE;
    private long overlayT0;
    private double offAmount, offSeconds;
    private long dailyDismissedDay = -1;
    private String cel1 = "", cel2 = "";
    private String toastText = "";
    private long toastT0 = -10000;
    // ползунок громкости и удержание кнопки
    private double sliderX, sliderY, sliderW;
    private boolean sliderOn, sliding;
    private Timer holdTimer;
    private Runnable holdRun;

    DesktopView(MainActivity act, Economy e, SharedPreferences prefs, GameView shared) {
        this.act = act; this.e = e; this.prefs = prefs; this.sh = shared;
        setOpaque(true); setFocusable(true);
        snowOn = prefs.getBoolean("snow", true);
        for (double[] f : flakes) { f[0] = rnd.nextDouble(); f[1] = rnd.nextDouble(); f[2] = 18 + rnd.nextDouble() * 30; f[3] = rnd.nextDouble() * 6.28; f[4] = 1.2 + rnd.nextDouble() * 2.0; }
        timer = new Timer(33, ev -> step());
        MouseAdapter ma = new MouseAdapter() {
            @Override public void mousePressed(MouseEvent ev) {
                requestFocusInWindow();
                if (ev.isPopupTrigger() || !SwingUtilities.isLeftMouseButton(ev)) return;
                press(ev.getX() / s, ev.getY() / s);
            }
            @Override public void mouseReleased(MouseEvent ev) { release(); }
            @Override public void mouseMoved(MouseEvent ev) { mx = ev.getX() / s; my = ev.getY() / s; updateCursor(); repaint(); }
            @Override public void mouseDragged(MouseEvent ev) {
                mx = ev.getX() / s; my = ev.getY() / s;
                if (sliding) { setSlider(mx); }
                repaint();
            }
            @Override public void mouseExited(MouseEvent ev) { mx = my = -1; repaint(); }
            @Override public void mouseWheelMoved(MouseWheelEvent ev) {
                if (overlay != OV_NONE) return;
                scroll[page] = Math.max(0, Math.min(maxScroll, scroll[page] + ev.getPreciseWheelRotation() * 64));
                repaint();
            }
        };
        addMouseListener(ma); addMouseMotionListener(ma); addMouseWheelListener(ma);
        getInputMap(JComponent.WHEN_IN_FOCUSED_WINDOW).put(KeyStroke.getKeyStroke(KeyEvent.VK_ESCAPE, 0), "back");
        getActionMap().put("back", new AbstractAction() {
            public void actionPerformed(ActionEvent ev) {
                if (overlay == OV_DAILY) { dailyDismissedDay = GameView.todayNumber(); overlay = OV_NONE; }
                else if (overlay == OV_PRESTIGE) overlay = OV_NONE;
                else if (page == P_SETTINGS || page == P_STATS) page = 0;
                repaint();
            }
        });
        for (int k = 0; k < 9; k++) {
            final int pg = k;
            getInputMap(JComponent.WHEN_IN_FOCUSED_WINDOW).put(KeyStroke.getKeyStroke(KeyEvent.VK_1 + k, InputEvent.CTRL_DOWN_MASK), "pg" + k);
            getActionMap().put("pg" + k, new AbstractAction() { public void actionPerformed(ActionEvent ev) { goPage(pg); } });
        }
    }

    // ---------------------------------------------------------------- жизненный цикл
    void resume() {
        if (running) return;
        long nowMs = System.currentTimeMillis();
        long old = prefs.getLong("time", nowMs);
        double away = Math.max(0, (nowMs - old) / 1000.0);
        if (overlay != OV_OFFLINE && away >= 60) {
            offSeconds = Math.min(away, Economy.OFFLINE_MAX_SECONDS);
            offAmount = e.offlineAmount(away);
            if (offAmount > 0) openOverlay(OV_OFFLINE);
        }
        if (overlay == OV_NONE) checkDaily();
        knownReady = readyMask();
        last = System.nanoTime() / 1000000L; lastCloud = last; lastSave = last; lastSample = last;
        running = true;
        timer.start();
        repaint();
    }

    void pause() {
        if (!running) return;
        running = false; timer.stop();
        if (overlay == OV_OFFLINE) { e.money += offAmount; offAmount = 0; overlay = OV_NONE; }
        Store.save(prefs, e);
    }

    boolean isRunning() { return running; }

    private void openOverlay(int ov) { overlay = ov; overlayT0 = System.nanoTime() / 1000000L; act.sfx(GameView.S_OPEN); }

    private void checkDaily() {
        long today = GameView.todayNumber();
        if (e.dailyDay(today) != 0 && dailyDismissedDay != today) openOverlay(OV_DAILY);
    }

    void toast(String t) { toastText = t; toastT0 = System.nanoTime() / 1000000L; addLog(t); repaint(); }

    private void addLog(String t) {
        java.util.Calendar c = java.util.Calendar.getInstance();
        log.add(0, String.format("%02d:%02d  %s", c.get(java.util.Calendar.HOUR_OF_DAY), c.get(java.util.Calendar.MINUTE), t));
        while (log.size() > 12) log.remove(log.size() - 1);
    }

    void celebrate(String l1, String l2) {
        cel1 = l1; cel2 = l2; page = 10; prestSub = 0; scroll[10] = 0;
        openOverlay(OV_PRESTIGE);
        act.sfx(GameView.S_PRESTIGE);
        addLog(l1);
        repaint();
    }

    private int readyMask() { int m = 0; for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) m |= 1 << a; return m; }

    private void step() {
        now = System.nanoTime() / 1000000L;
        if (running) {
            e.tick(Math.min(60, (now - last) / 1000.0));
            last = now;
            if (now - lastSave > 5000) { Store.save(prefs, e); lastSave = now; }
            if (act.signedIn() && now - lastCloud > 60000) { lastCloud = now; act.cloudAuto(); }
            if (now - lastSample > 2000) {
                lastSample = now;
                if (histN < hist.length) hist[histN++] = e.income(); else { System.arraycopy(hist, 1, hist, 0, hist.length - 1); hist[hist.length - 1] = e.income(); }
            }
            if (e.newFigure >= 0) {
                int f = e.newFigure; e.newFigure = -1;
                toast("Фигура «" + Content.FIG_NAMES[f] + "» собрана: доход ×" + GameView.fmtMult(Content.FIG_MULT[f]));
                act.sfx(GameView.S_REWARD);
            }
            int rd = readyMask(), fresh = rd & ~knownReady;
            if (fresh != 0) {
                for (int a = 0; a < Content.ACH_COUNT; a++) if ((fresh & (1 << a)) != 0) { toast("Награда готова: «" + Content.ACH_NAMES[a] + "»"); break; }
                act.sfx(GameView.S_REWARD);
            }
            knownReady = rd;
        }
        repaint();
    }

    // ---------------------------------------------------------------- ввод
    private void goPage(int pg) {
        if (pg < 0 || pg > P_STATS) return;
        if (page != pg) { page = pg; act.sfx(GameView.S_NAV); }
        repaint();
    }

    private void updateCursor() {
        boolean over = false;
        for (int i = hits.size() - 1; i >= 0; i--) { Hit h = hits.get(i); if (mx >= h.x && mx <= h.x + h.w && my >= h.y && my <= h.y + h.h) { over = h.run != null; break; } }
        if (sliderOn && Math.abs(my - sliderY) < 14 && mx > sliderX - 10 && mx < sliderX + sliderW + 10) over = true;
        setCursor(over ? Cursor.getPredefinedCursor(Cursor.HAND_CURSOR) : Cursor.getDefaultCursor());
    }

    private void press(double x, double y) {
        if (sliderOn && overlay == OV_NONE && Math.abs(y - sliderY) < 14 && x > sliderX - 10 && x < sliderX + sliderW + 10) { sliding = true; setSlider(x); return; }
        for (int i = hits.size() - 1; i >= 0; i--) {
            final Hit h = hits.get(i);
            if (x >= h.x && x <= h.x + h.w && y >= h.y && y <= h.y + h.h) {
                if (h.run == null) return;
                if (h.snd >= 0) act.sfx(h.snd);
                h.run.run();
                repaint();
                if (h.rep) startHold(h.run);
                return;
            }
        }
    }

    private void startHold(Runnable r) {
        stopHold();
        holdRun = r;
        holdTimer = new Timer(90, ev -> { if (holdRun != null) { holdRun.run(); repaint(); } });
        holdTimer.setInitialDelay(450);
        holdTimer.start();
    }
    private void stopHold() { if (holdTimer != null) { holdTimer.stop(); holdTimer = null; } holdRun = null; }

    private void release() {
        stopHold();
        if (sliding) { sliding = false; act.setVolume(sh.volume, true); repaint(); }
    }

    private void setSlider(double x) {
        sh.volume = (int) Math.round(Math.max(0, Math.min(1, (x - sliderX) / sliderW)) * 100);
    }

    // ---------------------------------------------------------------- рисование: примитивы
    private static Color c(int argb) { return new Color(argb, true); }

    private void hit(double x, double y, double w, double h, int snd, boolean rep, Runnable r) {
        double sy = y - ty;
        if (scrolling) {
            double y0 = Math.max(sy, clipT), y1 = Math.min(sy + h, clipB);
            if (y1 <= y0) return;
            sy = y0; h = y1 - y0;
        }
        Hit k = new Hit(); k.x = x; k.y = sy; k.w = w; k.h = h; k.snd = snd; k.rep = rep; k.run = r;
        hits.add(k);
    }
    private void hit(double x, double y, double w, double h, int snd, Runnable r) { hit(x, y, w, h, snd, false, r); }

    private boolean hover(double x, double y, double w, double h) {
        if (overlay != OV_NONE) return false;
        double sy = y - ty;
        return mx >= x && mx <= x + w && my >= sy && my <= sy + h && (!scrolling || (my >= clipT && my <= clipB));
    }

    private boolean R() { return th != null && th.retro; }

    /** Прямоугольник по границам пикселей экрана, без сглаживания: так выглядят рамки Windows 95. */
    private void snap(double x, double y, double w, double h, int color) {
        double x0 = Math.round(x * s) / s, y0 = Math.round(y * s) / s;
        double x1 = Math.round((x + w) * s) / s, y1 = Math.round((y + h) * s) / s;
        Object aa = g.getRenderingHint(RenderingHints.KEY_ANTIALIASING);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_OFF);
        g.setColor(c(color)); g.fill(new Rectangle2D.Double(x0, y0, Math.max(0, x1 - x0), Math.max(0, y1 - y0)));
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, aa);
    }
    private double px() { return Math.max(1, Math.round(s)) / s; }

    private void frame2(double x, double y, double w, double h, int tlOut, int brOut, int tlIn, int brIn) {
        double u = px();
        snap(x, y, w, u, tlOut); snap(x, y, u, h, tlOut);
        snap(x, y + h - u, w, u, brOut); snap(x + w - u, y, u, h, brOut);
        snap(x + u, y + u, w - 2 * u, u, tlIn); snap(x + u, y + u, u, h - 2 * u, tlIn);
        snap(x + u, y + h - 2 * u, w - 2 * u, u, brIn); snap(x + w - 2 * u, y + u, u, h - 2 * u, brIn);
    }
    /** Выпуклая серая панель (кнопка, окно). */
    private void raised(double x, double y, double w, double h) { snap(x, y, w, h, 0xffC0C0C0); frame2(x, y, w, h, 0xffDFDFDF, 0xff0A0A0A, 0xffFFFFFF, 0xff808080); }
    /** Утопленное поле (белое, чёрное или цветное). */
    private void sunken(double x, double y, double w, double h, int fill) { snap(x, y, w, h, fill); frame2(x, y, w, h, 0xff808080, 0xffFFFFFF, 0xff0A0A0A, 0xffDFDFDF); }

    private void rr(double x, double y, double w, double h, double r, int color) {
        if (R()) { snap(x, y, w, h, color); return; }
        g.setColor(c(color)); g.fill(new RoundRectangle2D.Double(x, y, w, h, r * 2, r * 2));
    }
    private void ring(double x, double y, double w, double h, double r, double sw, int color) {
        if (R()) {
            double u = px() * Math.max(1, Math.round(sw));
            snap(x, y, w, u, color); snap(x, y + h - u, w, u, color); snap(x, y, u, h, color); snap(x + w - u, y, u, h, color);
            return;
        }
        g.setColor(c(color)); g.setStroke(new BasicStroke((float) sw));
        g.draw(new RoundRectangle2D.Double(x + sw / 2, y + sw / 2, w - sw, h - sw, r * 2, r * 2));
    }
    private void card(double x, double y, double w, double h, double r) {
        if (R()) { raised(x, y, w, h); return; }
        rr(x, y, w, h, r, th.card); ring(x, y, w, h, r, 1, th.border);
    }
    /** Кнопка-площадка: в обычных темах закрашенная скруглённая, в Windows 95 — объёмная серая. Возвращает цвет подписи. */
    private int pad(double x, double y, double w, double h, double r, int bg, int fg, boolean hv, boolean on, boolean sunk) {
        if (R()) {
            if (sunk) sunken(x, y, w, h, 0xffFFFFFF); else raised(x, y, w, h);
            return on || sunk ? 0xff000000 : 0xff808080;
        }
        rr(x, y, w, h, r, hv ? Theme.mix(bg, 0xff000000, 0.12f) : bg);
        return fg;
    }
    private Font fnt(boolean bold) { return R() ? (bold ? RBOLD : RREG) : (bold ? BOLD : REG); }
    private void disc(double cx, double cy, double r, int color) { g.setColor(c(color)); g.fill(new Ellipse2D.Double(cx - r, cy - r, 2 * r, 2 * r)); }

    private double textW(String t, double size, boolean bold) {
        return fnt(bold).deriveFont((float) size).getStringBounds(t, g.getFontRenderContext()).getWidth();
    }

    /** align: 0 слева, 1 по центру, 2 справа; maxW > 0 — обрезать с многоточием. Размеры умножаются на выбранный размер шрифта. */
    private void text(String t, double x, double y, double size, int color, boolean bold, int align, double maxW) {
        double sz = size * sh.fs;
        Font f = fnt(bold).deriveFont((float) sz);
        g.setFont(f);
        double w = f.getStringBounds(t, g.getFontRenderContext()).getWidth();
        if (maxW > 0 && w > maxW) {
            int n = t.length();
            while (n > 1 && f.getStringBounds(t.substring(0, n) + "…", g.getFontRenderContext()).getWidth() > maxW) n--;
            t = t.substring(0, n).trim() + "…";
            w = f.getStringBounds(t, g.getFontRenderContext()).getWidth();
        }
        g.setColor(c(color));
        g.drawString(t, (float) (align == 0 ? x : align == 1 ? x - w / 2 : x - w), (float) y);
    }

    /** Абзац с переносом по словам; возвращает y после последней строки. */
    private double paragraph(String t, double x, double y, double maxW, double size, int color, double lineH, int maxLines) {
        String[] words = t.split(" ");
        StringBuilder line = new StringBuilder();
        int n = 0;
        for (int i = 0; i < words.length; i++) {
            String test = line.length() == 0 ? words[i] : line + " " + words[i];
            if (textW(test, size * sh.fs, false) > maxW && line.length() > 0) {
                n++;
                boolean lastLine = n >= maxLines;
                text(lastLine ? line + "…" : line.toString(), x, y, size, color, false, 0, maxW);
                y += lineH; line.setLength(0);
                if (lastLine) return y;
                line.append(words[i]);
            } else { if (line.length() > 0) line.append(' '); line.append(words[i]); }
        }
        if (line.length() > 0) { text(line.toString(), x, y, size, color, false, 0, maxW); y += lineH; }
        return y;
    }

    /** style 0 — акцентная, 1 — спокойная, 2 — недоступная. */
    private void button(double x, double y, double w, double h, String label, int style, int snd, Runnable r) {
        boolean hv = r != null && hover(x, y, w, h);
        if (R()) {
            if (style == 0) snap(x - px(), y - px(), w + 2 * px(), h + 2 * px(), 0xff0A0A0A);
            raised(x, y, w, h);
            if (style == 2) { text(label, x + w / 2 + 1, y + h / 2 + 5.5, 12.5, 0xffFFFFFF, true, 1, w - 14); text(label, x + w / 2, y + h / 2 + 4.5, 12.5, 0xff808080, true, 1, w - 14); }
            else text(label, x + w / 2, y + h / 2 + 4.5, 12.5, 0xff000000, style == 0, 1, w - 14);
            if (hv) ring(x + 4, y + 4, w - 8, h - 8, 0, 1, 0xff808080);
            if (r != null) hit(x, y, w, h, snd, r);
            return;
        }
        int bg = style == 0 ? th.accent : style == 1 ? th.soft : th.offBg;
        int fg = style == 0 ? th.onAccent : style == 1 ? th.softText : th.offText;
        rr(x, y, w, h, 11, hv ? Theme.mix(bg, style == 0 ? 0xff000000 : th.accent, 0.12f) : bg);
        text(label, x + w / 2, y + h / 2 + 4.5, 13, fg, true, 1, w - 14);
        if (r != null) hit(x, y, w, h, snd, r);
    }

    private void seg(double x, double y, String[] labels, double itemW, int sel, java.util.function.IntConsumer action) {
        double h = 34;
        if (R()) {
            for (int i = 0; i < labels.length; i++) {
                final int ii = i;
                double ix = x + i * (itemW + 2);
                if (i == sel) { sunken(ix, y + 2, itemW, h - 4, 0xffFFFFFF); } else raised(ix, y + 2, itemW, h - 4);
                text(labels[i], ix + itemW / 2, y + h / 2 + 4.5, 12.5, 0xff000000, i == sel, 1, itemW - 6);
                hit(ix, y, itemW, h, GameView.S_SWITCH, () -> action.accept(ii));
            }
            return;
        }
        rr(x, y, itemW * labels.length + 6, h, 11, th.offBg);
        for (int i = 0; i < labels.length; i++) {
            final int ii = i;
            double ix = x + 3 + i * itemW;
            if (i == sel) { rr(ix, y + 3, itemW, h - 6, 9, th.card); ring(ix, y + 3, itemW, h - 6, 9, 1, th.border); }
            text(labels[i], ix + itemW / 2, y + h / 2 + 4.5, 12.5, i == sel ? th.ink : th.muted, true, 1, itemW - 6);
            hit(ix, y, itemW, h, GameView.S_SWITCH, () -> action.accept(ii));
        }
    }

    private void toggle(double x, double y, boolean on, Runnable r) {
        if (R()) {
            sunken(x + 2, y + 2, 20, 20, 0xffFFFFFF);
            if (on) check(x + 12, y + 12, 0xff000000);
            text(on ? "Вкл" : "Выкл", x + 28, y + 17, 12.5, 0xff000000, false, 0, 40);
            hit(x - 4, y - 4, 52, 32, GameView.S_SWITCH, r);
            return;
        }
        rr(x, y, 44, 24, 12, on ? th.accent : th.offBg);
        disc(on ? x + 32 : x + 12, y + 12, 9, on ? th.onAccent : th.card);
        hit(x - 4, y - 4, 52, 32, GameView.S_SWITCH, r);
    }

    private void check(double cx, double cy, int color) {
        g.setColor(c(color)); g.setStroke(new BasicStroke(2.2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        Path2D.Double p = new Path2D.Double();
        p.moveTo(cx - 5, cy + 0.5); p.lineTo(cx - 1.4, cy + 4.2); p.lineTo(cx + 5.4, cy - 4);
        g.draw(p);
    }

    /** Сегментный индикатор Windows 95: утопленное окошко с рядом синих блоков. */
    private void segBar(double x, double y, double w, double h, double frac, int color) {
        sunken(x, y, w, h, 0xffFFFFFF);
        double pad = 2.5, bw = 9, gp = 2, inner = w - 2 * pad;
        int n = (int) Math.floor((inner + gp) / (bw + gp)), fill = (int) Math.ceil(clamp(frac, 0, 1) * n - 1e-9);
        for (int i = 0; i < fill; i++) snap(x + pad + i * (bw + gp), y + pad, bw, h - 2 * pad, color);
    }

    private void bar(double x, double y, double w, double h, double frac, int color) {
        if (R()) { segBar(x, y, w, Math.max(h, 12), frac, th.bar); return; }
        rr(x, y, w, h, h / 2, th.track);
        if (frac > 0) rr(x, y, Math.max(h, w * Math.min(1, frac)), h, h / 2, color);
    }

    private static double clamp(double v, double lo, double hi) { return Math.max(lo, Math.min(hi, v)); }

    private void icon(String kind, double x, double y, double size) { Icons.draw(g, kind, x, y, size, th.dark); }

    /** Плитка-значок раздела: мягкий фон и линейный значок. */
    private void iconTile(String kind, double x, double y, double size, boolean dim) {
        if (R()) sunken(x, y, size, size, 0xffFFFFFF); else rr(x, y, size, size, size * 0.26, th.tile);
        Composite oc = g.getComposite();
        if (dim) g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.42f));
        icon(kind, x + size * 0.14, y + size * 0.14, size * 0.72);
        g.setComposite(oc);
    }

    // ---------------------------------------------------------------- кадр
    @Override protected void paintComponent(Graphics g0) {
        g = (Graphics2D) g0.create();
        try {
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
            g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON);
            g.setRenderingHint(RenderingHints.KEY_STROKE_CONTROL, RenderingHints.VALUE_STROKE_PURE);
            now = System.nanoTime() / 1000000L;
            th = sh.th;
            s = clamp(Math.min(getWidth() / 1280.0, getHeight() / 800.0), 0.72, 2.4);
            W = getWidth() / s; H = getHeight() / s;
            aside = W >= 1400 && page != P_SETTINGS && page != P_STATS;
            hits.clear(); sliderOn = false; scrolling = false; ty = 0;
            g.scale(s, s);
            HB = R() ? H - 34 : H;
            g.setColor(c(th.bg)); g.fillRect(0, 0, (int) Math.ceil(W) + 1, (int) Math.ceil(H) + 1);
            if (R()) drawSidebarRetro(); else drawSidebar();
            drawMain();
            if (aside) drawAside();
            if (R()) { drawSnow(); drawTaskbar(); }
            drawToast();
            if (overlay != OV_NONE) drawOverlay();
        } finally { g.dispose(); }
    }


    // ---------------------------------------------------------------- Windows 95: окно, меню-дерево, панель задач
    private int lcdColor() { return th.season == 1 ? 0xffFF4040 : 0xff3CFF3C; }

    private void titleBar(double x, double y, double w, double h, String title) {
        Object aa = g.getRenderingHint(RenderingHints.KEY_ANTIALIASING);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_OFF);
        g.setPaint(new GradientPaint((float) x, (float) y, c(th.titleA), (float) (x + w), (float) y, c(th.titleB)));
        g.fill(new Rectangle2D.Double(x, y, w, h));
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, aa);
        text(title, x + 10, y + h / 2 + 5, 13.5, 0xffFFFFFF, true, 0, w - 24);
        if (th.season == 1 && w > 300) {   // зима: гирлянда под заголовком
            int[] cols = {0xffFF3030, 0xffFFD020, 0xff30B0FF, 0xff40E060};
            g.setColor(c(0xff202020)); g.setStroke(new BasicStroke(1f));
            Path2D.Double wire = new Path2D.Double();
            double yy = y + h + 1;
            wire.moveTo(x, yy);
            for (double px = x; px <= x + w; px += 4) wire.lineTo(px, yy + 3 * Math.abs(Math.sin((px - x) / 26.0 * Math.PI / 1.0)) );
            g.draw(wire);
            int k = 0;
            for (double px = x + 13; px < x + w - 6; px += 26, k++) {
                double by = yy + 3 * Math.abs(Math.sin((px - x) / 26.0 * Math.PI)) + 4;
                boolean lit = ((now / 500) + k) % 3 != 0;
                int col = cols[k % 4];
                disc(px, by + 1, 3.6, lit ? col : Theme.mix(col, 0xff202020, 0.6f));
            }
        }
    }

    private void folder(double x, double y) {
        snap(x, y + 2, 7, 3, 0xff0A0A0A); snap(x, y + 4, 16, 11, 0xff0A0A0A); snap(x + 1, y + 5, 14, 9, 0xffFFFF40);
    }

    private void treeRow(String label, String icon, double y, int badge, boolean on, boolean dim, Runnable r) {
        double x = 12, w = SB - 24, h = 27;
        boolean hv = hover(x, y, w, h);
        if (on) snap(x, y, w, h, th.navActive); else if (hv) snap(x, y, w, h, 0xffE4E4E4);
        snap(x + 20, y + 2.5, 22, 22, 0xffFFFFFF);
        Composite oc = g.getComposite();
        if (dim) g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.45f));
        icon(icon, x + 21, y + 3.5, 20);
        g.setComposite(oc);
        text(label, x + 50, y + 18, 13, on ? 0xffFFFFFF : 0xff000000, on, 0, w - 90);
        drawDot(x + w - 14, y + h / 2, badge);
        hit(x, y, w, h, GameView.S_NAV, r);
    }

    private void drawSidebarRetro() {
        snap(0, 0, SB, H, 0xffC0C0C0);
        titleBar(0, 0, SB, 32, "Клик " + MainActivity.VERSION_NAME);
        sunken(6, 38, SB - 12, HB - 44, 0xffFFFFFF);
        double y = 46;
        for (int grp = 0; grp < 2; grp++) {
            folder(16, y + 3);
            text(grp == 0 ? "Способности" : "Развитие", 40, y + 16, 13, 0xff000000, true, 0, 170);
            y += 26;
            for (int k = 0; k < 6; k++) {
                final int pg = grp * 6 + k;
                treeRow(NAV_SHORT[pg], NAV_ICON[pg], y, badge(pg), page == pg, pg == Content.P_DARK && !e.darkOpen(), () -> goPage(pg));
                y += 29;
            }
            y += 6;
        }
        folder(16, y + 3);
        text("Программа", 40, y + 16, 13, 0xff000000, true, 0, 170);
        y += 26;
        treeRow("Статистика", "stats", y, 0, page == P_STATS, false, () -> goPage(P_STATS)); y += 29;
        treeRow("Настройки", "settings", y, 0, page == P_SETTINGS, false, () -> goPage(P_SETTINGS)); y += 29;
        treeRow("В маленькое окно", "mini", y, 0, false, false, act::toMini);
        String acc = act.signedIn() ? act.email() : "Не вошли в аккаунт";
        String sub = act.signedIn() ? (sh.cloudLine.isEmpty() ? "Облако включено" : sh.cloudLine) : "Прогресс только на этом компьютере";
        double ay = HB - 6 - 54;
        raised(12, ay, SB - 24, 46);
        text(acc, 22, ay + 20, 12, 0xff000000, true, 0, SB - 48);
        text(sub, 22, ay + 36, 10.5, 0xff404040, false, 0, SB - 48);
        hit(12, ay, SB - 24, 46, GameView.S_NAV, () -> goPage(P_SETTINGS));
    }

    private void drawTaskbar() {
        double y = HB;
        raised(0, y, W, 34);
        double sx = 4, sw = 86;
        if (page == P_SETTINGS) sunken(sx, y + 4, sw, 27, 0xffE0E0E0); else raised(sx, y + 4, sw, 27);
        snap(sx + 9, y + 10, 6, 6, 0xffE02020); snap(sx + 16, y + 10, 6, 6, 0xff20B020);
        snap(sx + 9, y + 17, 6, 6, 0xff2040E0); snap(sx + 16, y + 17, 6, 6, 0xffF0C020);
        text("Пуск", sx + 30, y + 22, 13, 0xff000000, true, 0, 50);
        hit(sx, y + 4, sw, 27, GameView.S_NAV, () -> goPage(P_SETTINGS));
        sunken(sx + sw + 8, y + 4, 250, 27, 0xffE0E0E0);
        text("Клик — " + TITLES[page], sx + sw + 18, y + 22, 12.5, 0xff000000, true, 0, 230);
        sunken(W - 96, y + 4, 90, 27, 0xffC0C0C0);
        text(new java.text.SimpleDateFormat("HH:mm").format(new java.util.Date()), W - 51, y + 22, 13, 0xff000000, false, 1, 80);
        text(Theme.SEASON_NAMES[th.season] + (Theme.seasonPref < 0 ? " · по дате" : ""), W - 106, y + 22, 12, 0xff404040, false, 2, 200);
    }

    private void drawSnow() {
        if (!snowOn || th.season != 1) return;
        double t = now / 1000.0, ww = W - SB;
        Composite oc = g.getComposite();
        g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.85f));
        for (double[] f : flakes) {
            double fx = SB + (((f[0] * ww + Math.sin(t * 0.7 + f[3]) * 16) % ww) + ww) % ww;
            double fy = ((f[1] * HB + t * f[2]) % HB + HB) % HB;
            snap(fx, fy, f[4], f[4], 0xffFFFFFF);
        }
        g.setComposite(oc);
    }

    // ---------------------------------------------------------------- статистика
    private static String dateStr(long day) {
        java.time.LocalDate d = java.time.LocalDate.ofEpochDay(day);
        return String.format("%02d.%02d", d.getDayOfMonth(), d.getMonthValue());
    }

    private double groupBox(double x, double y, double w, String title, String[][] rows) {
        double h = 46 + rows.length * 26 + 8;
        card(x, y, w, h, 16);
        text(title, x + 18, y + 29, 14.5, th.ink, true, 0, w - 36);
        for (int i = 0; i < rows.length; i++) {
            double ry = y + 56 + i * 26;
            text(rows[i][0], x + 18, ry + 6, 12.5, th.muted, false, 0, w * 0.45);
            text(rows[i][1], x + w - 18, ry + 6, 13, th.ink, true, 2, w * 0.55 - 20);
            if (i > 0) { g.setColor(c(Theme.alpha(th.border, 0.55f))); g.fill(new Rectangle2D.Double(x + 18, ry - 12, w - 36, 1)); }
        }
        return h;
    }

    private double drawStats(double x, double y, double w, double bottom) {
        Stats st = act.stats;
        long today = GameView.todayNumber();
        seg(x, y, new String[]{"7 дней", "30 дней", "Всё время"}, 104, statsPeriod, i -> statsPeriod = i);
        text("Учёт ведётся с версии 0.3.0 на этом компьютере", x + w, y + 22, 12, th.muted, false, 2, w - 360);
        y += 50;
        double gap = 16, cw = (w - gap) / 2;
        Stats.Day best = st.best();
        String[][] a = {
            {"Заработано", GameView.fmt(st.totalEarned)},
            {"Время в игре", st.playSeconds < 60 ? "меньше минуты" : GameView.fmtTime(st.playSeconds)},
            {"Престижей", String.valueOf(e.prestige)},
            {"Всего уровней", String.valueOf(e.total())},
            {"Покупок", String.valueOf(e.buyCount)}};
        String[][] b = {
            {"Лучший день", best == null || best.earned <= 0 ? "—" : dateStr(best.day) + " · " + GameView.fmt(best.earned)},
            {"Максимум дохода", GameView.fmt(Math.max(st.maxIncome, e.income())) + " /с"},
            {"Серия дней", e.streakNow(today) + " дн."},
            {"Наград получено", e.achDoneCount() + " из " + Content.ACH_COUNT},
            {"Фигур собрано", Integer.bitCount(e.figDone) + " из 5"}};
        double h1 = groupBox(x, y, cw, "За всё время", a);
        groupBox(x + cw + gap, y, cw, "Рекорды", b);
        y += h1 + gap;
        // сегодня
        Stats.Day td = st.today0();
        card(x, y, w, 84, 16);
        text("Сегодня", x + 18, y + 29, 14.5, th.ink, true, 0, 200);
        String[][] tr = {{"Заработано", GameView.fmt(td.earned)}, {"Покупок", String.valueOf(td.buys)},
            {"Подарок дня", e.dailyDay(today) != 0 ? "ждёт вас" : "получен"}};
        for (int i = 0; i < 3; i++) {
            double cx = x + 18 + (w - 36) * (i + 0.0) / 3.0 + 110;
            text(tr[i][0], cx, y + 29, 12, th.muted, false, 0, (w - 36) / 3 - 20);
            text(tr[i][1], cx, y + 56, 17, th.ink, true, 0, (w - 36) / 3 - 20);
        }
        y += 84 + gap;
        // выбор периода
        long start = statsPeriod == 0 ? today - 6 : statsPeriod == 1 ? today - 29 : today;
        java.util.ArrayList<Stats.Day> list = new java.util.ArrayList<>();
        for (Stats.Day d : st.days) { if (d.day <= today) list.add(d); }
        java.util.Collections.sort(list, (p1, p2) -> Long.compare(p1.day, p2.day));
        if (statsPeriod == 2 && !list.isEmpty()) start = list.get(0).day;
        java.util.ArrayList<Stats.Day> inRange = new java.util.ArrayList<>();
        for (Stats.Day d : list) if (d.day >= start) inRange.add(d);
        // график
        double chH = 250;
        card(x, y, w, chH, 16);
        text("Доход в секунду по дням", x + 18, y + 29, 14.5, th.ink, true, 0, w - 36);
        double gx = x + 18, gy = y + 46, gw = w - 36, gh = chH - 46 - 18;
        boolean rt = R();
        if (rt) sunken(gx, gy, gw, gh, 0xff000000); else rr(gx, gy, gw, gh, 12, th.tile);
        int lineC = rt ? lcdColor() : th.accent;
        int gridC = rt ? 0xff0A4A0A : Theme.alpha(th.border, 0.8f);
        double ix = gx + 56, iw = gw - 76, iy = gy + 14, ih = gh - 40;
        g.setStroke(new BasicStroke(1f));
        for (int k = 0; k <= 4; k++) { g.setColor(c(gridC)); g.draw(new Line2D.Double(ix, iy + ih * k / 4.0, ix + iw, iy + ih * k / 4.0)); }
        double mxv = 1;
        for (Stats.Day d : inRange) mxv = Math.max(mxv, d.maxInc);
        int txtC = rt ? 0xff30B030 : th.muted;
        text(GameView.fmt(mxv), ix - 8, iy + 4, 11, txtC, false, 2, 52);
        text("0", ix - 8, iy + ih + 4, 11, txtC, false, 2, 52);
        double span = Math.max(1, today - start);
        text(dateStr(start), ix, iy + ih + 22, 11, txtC, false, 0, 80);
        text("сегодня", ix + iw, iy + ih + 22, 11, txtC, false, 2, 80);
        if (inRange.isEmpty()) text("История начнётся с сегодняшнего дня", ix + iw / 2, iy + ih / 2, 13, txtC, false, 1, iw);
        else {
            Path2D.Double line = new Path2D.Double(), area = new Path2D.Double();
            boolean first = true; double lastX = ix, lastY = iy + ih;
            for (Stats.Day d : inRange) {
                double px = ix + iw * ((d.day - start) / span), py = iy + ih - ih * (d.maxInc / mxv);
                if (d.event.startsWith("Престиж")) {
                    g.setColor(c(0xffE03030)); g.setStroke(new BasicStroke(1f, BasicStroke.CAP_BUTT, BasicStroke.JOIN_MITER, 10f, new float[]{4f, 3f}, 0f));
                    g.draw(new Line2D.Double(px, iy, px, iy + ih));
                }
                if (first) { line.moveTo(px, py); area.moveTo(px, iy + ih); area.lineTo(px, py); first = false; } else { line.lineTo(px, py); area.lineTo(px, py); }
                lastX = px; lastY = py;
            }
            area.lineTo(lastX, iy + ih); area.closePath();
            if (!rt) { g.setColor(c(Theme.alpha(th.accent, 0.14f))); g.fill(area); }
            g.setColor(c(lineC)); g.setStroke(new BasicStroke(2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND)); g.draw(line);
            for (Stats.Day d : inRange) disc(ix + iw * ((d.day - start) / span), iy + ih - ih * (d.maxInc / mxv), 3, lineC);
        }
        y += chH + gap;
        // таблица по дням
        int rowsN = Math.min(inRange.size(), 40);
        double tH = 52 + 30 + Math.max(1, rowsN) * 26 + 6;
        card(x, y, w, tH, 16);
        text("По дням", x + 18, y + 29, 14.5, th.ink, true, 0, 200);
        double[] cx = {0, 0.14, 0.30, 0.52, 0.72};
        String[] hd = {"Дата", "Покупок", "Заработано", "Макс. доход /с", "Событие"};
        double tw = w - 36;
        for (int i = 0; i < 5; i++) text(hd[i], x + 18 + tw * cx[i], y + 64, 12, th.muted, true, 0, tw * (i == 4 ? 0.28 : 0.2));
        g.setColor(c(Theme.alpha(th.border, 0.8f))); g.fill(new Rectangle2D.Double(x + 18, y + 72, tw, 1));
        if (inRange.isEmpty()) text("Пока нет записей: игра начала вести историю", x + 18, y + 98, 12.5, th.muted, false, 0, tw);
        for (int r = 0; r < rowsN; r++) {
            Stats.Day d = inRange.get(inRange.size() - 1 - r);
            double ry = y + 98 + r * 26;
            String[] cells = {d.day == today ? dateStr(d.day) + " (сегодня)" : dateStr(d.day), String.valueOf(d.buys), GameView.fmt(d.earned), GameView.fmt(d.maxInc), d.event.isEmpty() ? "—" : d.event};
            for (int i = 0; i < 5; i++) text(cells[i], x + 18 + tw * cx[i], ry, 12.5, i == 4 && d.event.startsWith("Престиж") ? th.danger : th.ink, false, 0, tw * (i == 4 ? 0.28 : 0.2));
        }
        return y + tH + 8;
    }

    // ---------------------------------------------------------------- левое меню
    private void drawSidebar() {
        rr(0, 0, SB, H, 0, th.card);
        g.setColor(c(th.border)); g.fill(new Rectangle2D.Double(SB - 1, 0, 1, H));
        // название
        rr(22, 22, 36, 36, 11, th.accent);
        disc(40, 40, 7, th.onAccent);
        text("Клик", 68, 38, 19, th.ink, true, 0, 150);
        text("версия " + MainActivity.VERSION_NAME, 68, 54, 10.5, th.muted, false, 0, 150);
        double y = 84;
        for (int grp = 0; grp < 2; grp++) {
            text(grp == 0 ? "Способности" : "Развитие", 24, y + 14, 11.5, th.muted, true, 0, 190);
            y += 22;
            for (int k = 0; k < 6; k++) {
                int pg = grp * 6 + k;
                navItem(pg, y);
                y += 38;
            }
            y += 10;
        }
        // низ
        double by = HB - 18;
        by -= 38; navButton("Настройки", "settings", by, page == P_SETTINGS, () -> goPage(P_SETTINGS), false);
        by -= 38; navButton("Статистика", "stats", by, page == P_STATS, () -> goPage(P_STATS), false);
        by -= 38; navButton("В маленькое окно", "mini", by, false, act::toMini, false);
        // аккаунт
        String acc = act.signedIn() ? act.email() : "Не вошли в аккаунт";
        String sub = act.signedIn() ? (sh.cloudLine.isEmpty() ? "Облако включено" : sh.cloudLine) : "Прогресс только на этом компьютере";
        double ay = by - 56;
        rr(14, ay, SB - 28, 48, 12, th.tile);
        disc(36, ay + 24, 12, act.signedIn() ? th.accent : th.muted);
        text(act.signedIn() ? acc.substring(0, 1).toUpperCase() : "?", 36, ay + 29, 13, th.onAccent, true, 1, 0);
        text(acc, 56, ay + 20, 11.5, th.ink, true, 0, SB - 80);
        text(sub, 56, ay + 36, 10, th.muted, false, 0, SB - 80);
        hit(14, ay, SB - 28, 48, GameView.S_NAV, () -> goPage(P_SETTINGS));
    }

    private void navItem(int pg, double y) {
        boolean on = page == pg, locked = pg == Content.P_DARK && !e.darkOpen();
        boolean hv = hover(10, y, SB - 20, 36);
        if (on) rr(10, y, SB - 20, 36, 11, th.navActive); else if (hv) rr(10, y, SB - 20, 36, 11, th.tile);
        Composite oc = g.getComposite();
        if (locked) g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.45f));
        icon(NAV_ICON[pg], 20, y + 4, 28);
        text(NAV_SHORT[pg], 58, y + 23, 13.5, on ? th.softText : th.ink, on, 0, SB - 120);
        g.setComposite(oc);
        int b = badge(pg);
        if (b == 2) disc(SB - 28, y + 18, 4.5, th.danger);
        else if (b == 1) disc(SB - 28, y + 18, 4.5, th.accent);
        hit(10, y, SB - 20, 36, GameView.S_NAV, () -> goPage(pg));
    }


    // ---------------------------------------------------------------- точки «можно купить»
    /** Можно купить хотя бы один уровень в группе (кроме способностей, которые покупает автоулучшение). */
    private boolean canBuyIn(int group) {
        for (int j = 0; j < 10; j++) {
            int i = group * 10 + j;
            if (e.levels[i] >= Economy.MAX_LEVEL || (e.autoOwned[i] && e.autoOn[i])) continue;
            double[] q = e.quote(i, 1);
            if (q[1] > 0 && q[0] <= e.money) return true;
        }
        return false;
    }

    private boolean canBuyAuto(int group) {
        for (int j = 0; j < 10; j++) { int i = group * 10 + j; if (!e.autoOwned[i] && e.money >= e.autoPrice(i)) return true; }
        return false;
    }

    private boolean canBuyShop() {
        for (int k = 0; k < 4; k++) if (!e.shopMaxed(k) && e.pts >= e.shopPrice(k)) return true;
        return false;
    }

    private boolean canEquip() {
        boolean free = false;
        for (int s2 = 0; s2 < e.slots(); s2++) if (e.equip[s2] < 0) free = true;
        if (!free) return false;
        for (int r = 0; r < Content.RELICS; r++) if (e.owns(r) && !e.has(r)) return true;
        return false;
    }

    /** 0 — ничего, 1 — можно купить или надеть (цвет акцента), 2 — награда или престиж готовы (красная точка). */
    private int badge(int pg) {
        if (pg <= 4) return canBuyIn(pg) ? 1 : 0;
        switch (pg) {
            case Content.P_DARK: return e.darkOpen() && canBuyIn(5) ? 1 : 0;
            case Content.P_AUTO: { for (int gI = 0; gI < 5; gI++) if (canBuyAuto(gI)) return 1; return 0; }
            case Content.P_ACH: return e.achReadyCount() > 0 ? 2 : 0;
            case Content.P_PREST: return e.canPrestige() ? 2 : canBuyShop() ? 1 : 0;
            case Content.P_RELICS: return canEquip() ? 1 : 0;
            default: return 0;
        }
    }

    private void drawDot(double x, double y, int kind) {
        if (R()) { if (kind != 0) { snap(x - 5, y - 5, 10, 10, 0xff0A0A0A); snap(x - 4, y - 4, 8, 8, kind == 2 ? 0xffFF0000 : 0xff2020FF); } return; }
        if (kind == 2) disc(x, y, 4.5, th.danger); else if (kind == 1) disc(x, y, 4.5, th.accent);
    }

    private void navButton(String label, String icon, double y, boolean on, Runnable r, boolean dim) {
        boolean hv = hover(10, y, SB - 20, 36);
        if (on) rr(10, y, SB - 20, 36, 11, th.navActive); else if (hv) rr(10, y, SB - 20, 36, 11, th.tile);
        icon(icon, 20, y + 4, 28);
        text(label, 58, y + 23, 13, on ? th.softText : th.ink, on, 0, SB - 80);
        hit(10, y, SB - 20, 36, GameView.S_NAV, r);
    }

    // ---------------------------------------------------------------- главная область
    private double mainX() { return SB + 30; }
    private double mainR() { return W - 30 - (aside ? AW + 24 : 0); }

    private void drawMain() {
        double x = mainX(), r = mainR(), w = r - x;
        // шапка
        if (R()) {
            titleBar(SB, 0, W - SB, 32, TITLES[page]);
            text(subtitle(), x, 66, 12.5, 0xff000000, false, 0, w - 340);
            sunken(r - 310, 42, 310, 34, 0xff000000);
            text("Деньги", r - 302, 64, 11, th.season == 1 ? 0xffFF8080 : 0xff30A030, false, 0, 80);
            text(GameView.fmt(e.money), r - 8, 67, 21, lcdColor(), true, 2, 220);
            sunken(r - 310, 80, 310, 24, 0xff000000);
            text("Доход", r - 302, 97, 11, th.season == 1 ? 0xffFF8080 : 0xff30A030, false, 0, 80);
            text("+" + GameView.fmt(e.income()) + " /с", r - 8, 97, 14, lcdColor(), true, 2, 220);
        } else {
        text(TITLES[page], x, 58, 28, th.ink, true, 0, w - 330);
        text(subtitle(), x, 82, 12.5, th.muted, false, 0, w - 330);
        // деньги
        text("Деньги", r, 36, 11.5, th.muted, false, 2, 200);
        text(GameView.fmt(e.money), r, 66, 30, th.ink, true, 2, 330);
        String rate = "+" + GameView.fmt(e.income()) + " /с";
        double pw = textW(rate, 12.5 * sh.fs, true) + 24;
        rr(r - pw, 76, pw, 24, 12, th.soft);
        text(rate, r - pw / 2, 92, 12.5, th.softText, true, 1, pw);
        }
        double top = 116;
        if (!aside && e.dailyDay(GameView.todayNumber()) != 0)
            button(r - 330 - 150, R() ? 50 : 40, 140, 36, "Подарок дня", 1, GameView.S_OPEN, () -> openOverlay(OV_DAILY));
        // панель инструментов страницы
        boolean abil = page <= 5 && !(page == 5 && !e.darkOpen());
        if (abil) {
            seg(x, top, MODE_NAMES, 64, indexOf(MODES, mode), i -> mode = MODES[i]);
            if (page == 5) {
                int slow = e.slowPercent();
                text(slow > 0 ? "Остальные способности замедлены на " + slow + "%" : "Остальные способности без штрафа", r, top + 22, 12, th.muted, false, 2, w - 320);
            } else text("Рубежи 10 · 25 · 50 · 100 · 250 · 500 уровня удваивают доход способности", r, top + 22, 12, th.muted, false, 2, w - 320);
        } else if (page == 7) {
            for (int gI = 0; gI < 5; gI++) {
                final int gg = gI;
                double cx = x + gI * 46;
                boolean on = autoGroup == gI;
                rr(cx, top, 40, 34, 10, on ? th.soft : th.offBg);
                if (on) ring(cx, top, 40, 34, 10, 2, th.accent);
                Icons.draw(g, NAV_ICON[gI], cx + 8, top + 5, 24, th.dark);
                if (canBuyAuto(gI)) disc(cx + 35, top + 5, 4, th.accent);
                hit(cx, top, 40, 34, GameView.S_TAP, () -> autoGroup = gg);
            }
            text("Купленное автоулучшение само докупает уровни способности", r, top + 22, 12, th.muted, false, 2, w - 300);
        } else if (page == 10) {
            seg(x, top, new String[]{"Путь", "Магазин"}, 96, prestSub, i -> { prestSub = i; scroll[10] = 0; });
            if (e.canPrestige()) disc(x + 3 + 96 - 10, top + 9, 4, th.danger);
            if (canBuyShop()) disc(x + 3 + 192 - 10, top + 9, 4, th.accent);
            text("Очков престижа: " + e.pts, r, top + 22, 12.5, th.muted, true, 2, 300);
        }
        boolean tools = abil || page == 7 || page == 10;
        double cTop = tools ? top + 50 : top + 4, bottom = HB - 22;
        beginScroll(cTop, bottom);
        double end;
        switch (page) {
            case 6: end = drawPerks(x, cTop, w, bottom); break;
            case 7: end = abilityGrid(autoGroup, true, false, x, cTop, w, bottom); break;
            case 8: end = drawFigures(x, cTop, w, bottom); break;
            case 9: end = drawAchievements(x, cTop, w, bottom); break;
            case 10: end = prestSub == 1 ? drawShop(x, cTop, w, bottom) : drawPrestige(x, cTop, w, bottom); break;
            case 11: end = drawRelics(x, cTop, w, bottom); break;
            case P_SETTINGS: end = drawSettings(x, cTop, w, bottom); break;
            case P_STATS: end = drawStats(x, cTop, w, bottom); break;
            case 5: end = e.darkOpen() ? abilityGrid(5, false, true, x, cTop, w, bottom) : drawLocked(x, cTop, w); break;
            default: end = abilityGrid(page, false, false, x, cTop, w, bottom);
        }
        endScroll(end, bottom);
    }

    private static int indexOf(int[] a, int v) { for (int i = 0; i < a.length; i++) if (a[i] == v) return i; return 0; }

    private String subtitle() {
        switch (page) {
            case 6: return "Общий уровень " + e.total() + " · бонус ×" + String.format(Locale.US, "%.2f", e.perkBonus()).replace('.', ',');
            case 7: return "Куплено " + countAuto() + " из " + Economy.COUNT;
            case 8: return Integer.bitCount(e.figDone) + " из 5 собрано";
            case 9: return e.achDoneCount() + " из " + Content.ACH_COUNT + " получено · доход +" + e.achPercent() + "%";
            case 10: return "Бонус ×" + GameView.fmtMult(e.prestigeMult()) + " · получено " + e.prestige + " из " + Economy.PRESTIGE_MAX;
            case 11: { int used = 0; for (int k = 0; k < e.slots(); k++) if (e.equip[k] >= 0) used++; return used + " из " + e.slots() + " слотов занято"; }
            case P_SETTINGS: return "Вид, звук, аккаунт и обновления";
            case P_STATS: return "Заработок, рекорды и история по дням";
            case 5: return e.darkOpen() ? "Тёмные способности сильнее обычных, но замедляют остальные" : "Откроется после " + Economy.DARK_OPEN_AT + "-го престижа";
            default: return "Десять способностей · всего уровней " + e.total();
        }
    }

    private int countAuto() { int n = 0; for (int i = 0; i < Economy.COUNT; i++) if (e.autoOwned[i]) n++; return n; }

    private void beginScroll(double top, double bottom) {
        scrolling = true; clipT = top - 6; clipB = bottom + 6;
        ty = scroll[page];
        g.setClip(new Rectangle2D.Double(SB, clipT, W - SB, clipB - clipT));
        g.translate(0, -ty);
    }

    private void endScroll(double contentEnd, double bottom) {
        g.translate(0, ty);
        g.setClip(null);
        maxScroll = Math.max(0, contentEnd - bottom);
        if (scroll[page] > maxScroll) scroll[page] = maxScroll;
        if (maxScroll > 0) {
            double trackH = bottom - clipT, th2 = Math.max(30, trackH * trackH / (trackH + maxScroll));
            double ry = clipT + (trackH - th2) * (scroll[page] / maxScroll);
            double rx = (aside ? W - AW - 36 : W - 14);
            rr(rx, ry, 4, th2, 2, Theme.alpha(th.muted, 0.45f));
        }
        scrolling = false; ty = 0;
    }

    // ---------------------------------------------------------------- способности
    private double abilityGrid(int group, boolean auto, boolean darkBranch, double x, double y, double w, double bottom) {
        double gap = 14, cw = (w - gap) / 2;
        double ch = clamp((bottom - y - gap * 4) / 5, 80, 116);
        Theme base = th;
        if (darkBranch && !base.retro) th = dk;
        for (int j = 0; j < 10; j++) {
            int col = j / 5, row = j % 5;
            abilityCard(group * 10 + j, j, group, auto, darkBranch, x + col * (cw + gap), y + row * (ch + gap), cw, ch);
        }
        th = base;
        return y + 5 * ch + 4 * gap;
    }

    private void abilityCard(final int i, int j, int group, boolean auto, boolean darkBranch, double x, double y, double w, double h) {
        card(x, y, w, h, 16);
        long fl = now - flash[i];
        if (fl < 450) ring(x, y, w, h, 16, 2, Theme.alpha(th.accent, 1f - fl / 450f));
        double tsz = Math.min(64, h - 26), tx = x + 14, tyy = y + (h - tsz) / 2;
        Icons.drawCount(g, darkBranch ? "moon" : SHAPE[group], j + 1, tx, tyy, tsz, th.dark);
        double textX = tx + tsz + 16, btnW = 116, btnX = x + w - 14 - btnW, btnH = h - 30, btnY = y + 15;
        double barW = btnX - 16 - textX;
        String name = darkBranch ? Content.DARK_NAMES[j] : GameView.abilityName(group, j + 1);
        text(name, textX, y + h * 0.33, 15.5, th.ink, true, 0, barW);
        int l = e.levels[i];
        if (!auto) {
            String subT = l + " / 500 · +" + GameView.fmt(e.rate(i)) + " /с";
            if (darkBranch && e.darkPenalty(j) > 0) subT += " · −" + e.darkPenalty(j) + "%";
            text(subT, textX, y + h * 0.54, 12, th.muted, false, 0, barW);
            double by = y + h * 0.72;
            if (R()) {
                segBar(textX, by - 4, barW, 14, l / 500.0, th.bar);
                for (int m : Economy.MILESTONES) snap(textX + barW * m / 500.0 - 0.5, by + 11, 1.2, 4, l >= m ? th.bar : 0xff808080);
            } else {
            rr(textX, by, barW, 6, 3, th.track);
            rr(textX, by, Math.max(6, barW * l / 500.0), 6, 3, th.accent);
            for (int m : Economy.MILESTONES) rr(textX + barW * m / 500.0 - 1, by - 2, 2, 10, 1, l >= m ? th.accent : th.muted);
            }
            final double[] q = e.quote(i, mode);
            boolean maxed = l >= Economy.MAX_LEVEL, ok = !maxed && q[1] > 0 && q[0] <= e.money;
            if (!maxed && e.autoOwned[i] && e.autoOn[i]) {
                // автоулучшение включено: кнопки покупки нет, вместо неё спокойная плашка; уровни растут сами
                if (R()) sunken(btnX, btnY, btnW, btnH, 0xffFFFFFF);
                else { rr(btnX, btnY, btnW, btnH, 12, th.soft); ring(btnX, btnY, btnW, btnH, 12, 1, Theme.alpha(th.accent, 0.35f)); }
                double pulse = 0.5 + 0.5 * Math.sin(now / 420.0);
                disc(btnX + btnW / 2, btnY + btnH * 0.30, 3.5, Theme.alpha(th.accent, (float) (0.45 + 0.55 * pulse)));
                text("Автоулучшение", btnX + btnW / 2, btnY + btnH * 0.56, 12.5, th.softText, true, 1, btnW - 8);
                text("включено", btnX + btnW / 2, btnY + btnH * 0.78, 12, th.softText, false, 1, btnW - 8);
                return;
            }
            boolean hv = ok && hover(btnX, btnY, btnW, btnH);
            int bg = ok ? th.accent : th.offBg, fg = ok ? th.onAccent : th.offText;
            fg = pad(btnX, btnY, btnW, btnH, 12, bg, fg, hv, ok, false);
            if (maxed) text("MAX", btnX + btnW / 2, btnY + btnH / 2 + 5, 15, fg, true, 1, btnW - 8);
            else {
                text("+" + Math.max(1, (int) q[1]) + " ур.", btnX + btnW / 2, btnY + btnH * 0.42, 14.5, fg, true, 1, btnW - 10);
                text(GameView.fmt(q[1] > 0 ? q[0] : e.price(i, l)), btnX + btnW / 2, btnY + btnH * 0.74, 12, fg, false, 1, btnW - 10);
            }
            if (ok) hit(btnX, btnY, btnW, btnH, GameView.S_BUY, true, () -> { if (e.buy(i, mode)) { flash[i] = now; Store.save(prefs, e); } });
        } else {
            boolean owned = e.autoOwned[i];
            text(owned ? "Куплено · уровень " + l + " / 500" : "Сама докупает уровни", textX, y + h * 0.56, 12, th.muted, false, 0, barW);
            if (!owned) {
                double price = e.autoPrice(i);
                boolean ok = e.money >= price, hv = ok && hover(btnX, btnY, btnW, btnH);
                int bg = ok ? th.accent : th.offBg, fg = ok ? th.onAccent : th.offText;
                fg = pad(btnX, btnY, btnW, btnH, 12, bg, fg, hv, ok, false);
                text("Купить", btnX + btnW / 2, btnY + btnH * 0.42, 14.5, fg, true, 1, btnW - 10);
                text(GameView.fmt(price), btnX + btnW / 2, btnY + btnH * 0.74, 12, fg, false, 1, btnW - 10);
                if (ok) hit(btnX, btnY, btnW, btnH, GameView.S_BUY, () -> { if (e.buyAuto(i)) { flash[i] = now; Store.save(prefs, e); } });
            } else {
                boolean on = e.autoOn[i], hv = hover(btnX, btnY, btnW, btnH);
                int bg = on ? th.accent : th.offBg, fg = on ? th.onAccent : th.offText;
                if (R()) fg = pad(btnX, btnY, btnW, btnH, 0, bg, fg, hv, true, on);
                else rr(btnX, btnY, btnW, btnH, 12, hv ? Theme.mix(bg, on ? 0xff000000 : th.accent, 0.12f) : bg);
                text(on ? "ВКЛ" : "ВЫКЛ", btnX + btnW / 2, btnY + btnH * 0.42, 14.5, fg, true, 1, btnW - 10);
                text("авто", btnX + btnW / 2, btnY + btnH * 0.74, 12, fg, false, 1, btnW - 10);
                hit(btnX, btnY, btnW, btnH, GameView.S_SWITCH, () -> { e.autoOn[i] = !e.autoOn[i]; Store.save(prefs, e); });
            }
        }
    }

    private static final String[] NAMES_SINGULAR = {"Точка", "Треугольник", "Квадрат", "Пятиугольник", "Шестиугольник"};

    private double drawLocked(double x, double y, double w) {
        double cw = Math.min(520, w), cx = x + (w - cw) / 2, cy = y + 30;
        card(cx, cy, cw, 230, 18);
        Icons.drawCount(g, "moon", 3, cx + cw / 2 - 36, cy + 28, 72, th.dark);
        text("Тьма закрыта", cx + cw / 2, cy + 134, 20, th.ink, true, 1, cw - 40);
        text("Откроется после " + Economy.DARK_OPEN_AT + "-го престижа. Сейчас престижей: " + e.prestige + ".", cx + cw / 2, cy + 160, 13, th.muted, false, 1, cw - 40);
        paragraph("Тёмные способности сильнее обычных, но замедляют остальные.", cx + 40, cy + 188, cw - 80, 12.5, th.muted, 18, 2);
        return y + 280;
    }

    // ---------------------------------------------------------------- перки
    private double drawPerks(double x, double y, double w, double bottom) {
        double gap = 14, cw = (w - gap) / 2, ch = clamp((bottom - y - gap * 3) / 4, 84, 118);
        for (int i = 0; i < 8; i++) {
            int col = i / 4, row = i % 4;
            double px = x + col * (cw + gap), py = y + row * (ch + gap);
            boolean on = e.total() >= Economy.PERK_NEED[i];
            card(px, py, cw, ch, 16);
            if (on) ring(px, py, cw, ch, 16, 1.5, Theme.alpha(th.accent, 0.5f));
            iconTile("p" + (i + 1), px + 14, py + (ch - 56) / 2, 56, !on);
            double tx = px + 14 + 56 + 16, rw = cw - (tx - px) - 18;
            text(Content.PERKS[i], tx, py + ch * 0.34, 15.5, th.ink, true, 0, rw - 70);
            text("×" + GameView.fmtMult(Economy.PERK_MULT[i]), px + cw - 18, py + ch * 0.34, 16, th.accent, true, 2, 80);
            text(on ? "Активировано" : e.total() + " / " + Economy.PERK_NEED[i] + " общего уровня", tx, py + ch * 0.56, 12, on ? th.softText : th.muted, false, 0, rw);
            bar(tx, py + ch * 0.74, rw, 6, (double) e.total() / Economy.PERK_NEED[i], th.accent);
        }
        return y + 4 * ch + 3 * gap;
    }

    // ---------------------------------------------------------------- фигуры
    private double drawFigures(double x, double y, double w, double bottom) {
        double gap = 14, ch = clamp((bottom - y - gap * 4) / 5, 86, 120);
        for (int f = 0; f < 5; f++) {
            double py = y + f * (ch + gap);
            boolean ok = e.figDone(f);
            int cnt = ok ? 10 : e.figCount(f);
            card(x, py, w, ch, 16);
            if (ok) ring(x, py, w, ch, 16, 1.5, Theme.alpha(th.accent, 0.5f));
            double cx = x + 14 + ch / 2 - 6, cy = py + ch / 2, rad = ch / 2 - 14;
            decagon(cx, cy, rad, f, cnt, ok);
            double isz = rad * 1.25;
            Composite oc = g.getComposite();
            if (!ok) g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.55f));
            icon(FIG_ICON[f], cx - isz / 2, cy - isz / 2, isz);
            g.setComposite(oc);
            double tx = x + ch + 24, tw = w - (tx - x) - 20;
            text(Content.FIG_NAMES[f], tx, py + ch * 0.30, 17, th.ink, true, 0, tw);
            text(ok ? "Фигура собрана" : "Все 10 способностей группы «" + Content.TABS[f] + "» на 100 уровне: " + cnt + " из 10", tx, py + ch * 0.50, 12.5, th.muted, false, 0, tw);
            bar(tx, py + ch * 0.60, tw, 7, cnt / 10.0, th.accent);
            text((ok ? "Работает: доход навсегда ×" : "Награда: доход навсегда ×") + GameView.fmtMult(Content.FIG_MULT[f]), tx, py + ch * 0.86, 12.5, ok ? th.softText : th.muted, true, 0, tw);
        }
        return y + 5 * ch + 4 * gap;
    }

    /** Десять узлов по кругу: горят те, чья способность дошла до 100 уровня. */
    private void decagon(double cx, double cy, double rad, int group, int count, boolean ok) {
        double rot = ok ? (now % 24000) / 24000.0 * Math.PI * 2 : 0;
        Path2D.Double p = new Path2D.Double();
        double[] nx = new double[10], ny = new double[10];
        for (int j = 0; j < 10; j++) {
            double a = -Math.PI / 2 + 2 * Math.PI * j / 10 + rot;
            nx[j] = cx + Math.cos(a) * rad; ny[j] = cy + Math.sin(a) * rad;
            if (j == 0) p.moveTo(nx[j], ny[j]); else p.lineTo(nx[j], ny[j]);
        }
        p.closePath();
        if (ok) { g.setColor(c(Theme.alpha(th.accent, 0.14f))); g.fill(p); }
        g.setStroke(new BasicStroke(1.5f)); g.setColor(c(ok ? th.accent : th.border)); g.draw(p);
        for (int j = 0; j < 10; j++) {
            boolean lit = ok || e.levels[group * 10 + j] >= 100;
            if (lit) { disc(nx[j], ny[j], 6, Theme.alpha(th.accent, 0.22f)); disc(nx[j], ny[j], 4, th.accent); }
            else { disc(nx[j], ny[j], 4, th.card); g.setColor(c(th.border)); g.setStroke(new BasicStroke(1.3f)); g.draw(new Ellipse2D.Double(nx[j] - 4, ny[j] - 4, 8, 8)); }
        }
    }

    // ---------------------------------------------------------------- награды
    private double drawAchievements(double x, double y, double w, double bottom) {
        int[] order = new int[Content.ACH_COUNT]; int n = 0;
        for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) order[n++] = a;
        for (int a = 0; a < Content.ACH_COUNT; a++) if (!e.achReady(a) && !e.achDone(a)) order[n++] = a;
        for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achDone(a)) order[n++] = a;
        double gap = 12, cw = (w - gap) / 2, ch = 78;
        for (int q = 0; q < n; q++) {
            final int a = order[q];
            double px = x + (q % 2) * (cw + gap), py = y + (q / 2) * (ch + gap);
            boolean done = e.achDone(a), ready = e.achReady(a);
            card(px, py, cw, ch, 16);
            if (ready) ring(px, py, cw, ch, 16, 1.6, th.accent);
            iconTile("a" + (a + 1), px + 12, py + (ch - 54) / 2, 54, !done && !ready);
            if (done) { disc(px + 60, py + ch / 2 + 20, 9, th.accent); check(px + 60, py + ch / 2 + 20, th.onAccent); }
            double tx = px + 78, right = ready ? 124 : 70;
            double tw = cw - (tx - px) - right;
            text(Content.ACH_NAMES[a], tx, py + 30, 14.5, th.ink, true, 0, tw);
            String desc = Content.ACH_DESC[a];
            text(desc, tx, py + 49, 11.5, th.muted, false, 0, tw);
            if (!done && !ready) {
                double cur = Math.min(e.achCur(a), Content.ACH_GOAL[a]);
                bar(tx, py + 58, tw, 5, cur / Content.ACH_GOAL[a], th.accent);
            }
            if (ready) {
                double bw = 108, bh = 40, bx = px + cw - 14 - bw, by = py + (ch - bh) / 2;
                button(bx, by, bw, bh, "Забрать +" + Content.ACH_PCT[a] + "%", 0, GameView.S_REWARD, () -> {
                    if (e.claimAch(a)) { toast("Награда «" + Content.ACH_NAMES[a] + "»: доход +" + Content.ACH_PCT[a] + "%"); act.stats.event("Награда: " + Content.ACH_NAMES[a]); Store.save(prefs, e); }
                });
            } else text("+" + Content.ACH_PCT[a] + "%", px + cw - 18, py + ch / 2 + 5, 14, done ? th.softText : th.muted, true, 2, 60);
        }
        return y + ((n + 1) / 2) * (ch + gap);
    }

    // ---------------------------------------------------------------- престиж
    private double drawPrestige(double x, double y, double w, double bottom) {
        double gap = 14, lw = Math.min(w * 0.58, 640), rx = x + lw + gap, rw = w - lw - gap;
        card(x, y, lw, 100, 16);
        text("Бонус престижа", x + 20, y + 28, 12, th.muted, false, 0, 200);
        text("×" + GameView.fmtMult(e.prestigeMult()), x + 20, y + 74, 38, th.ink, true, 0, 200);
        if (e.prestige < Economy.PRESTIGE_MAX) {
            text("Следующий", x + lw - 20, y + 28, 12, th.muted, false, 2, 200);
            text("×" + GameView.fmtMult(Economy.PRESTIGE_MULT[e.prestige + 1]), x + lw - 20, y + 70, 32, th.accent, true, 2, 200);
        } else text("Максимум", x + lw - 20, y + 62, 22, th.accent, true, 2, 200);
        double yy = y + 100 + gap;
        int maxed = e.maxedCount();
        card(x, yy, lw, 104, 16);
        text("Условие", x + 20, yy + 28, 12, th.muted, false, 0, 200);
        text("Все способности на 500 уровне", x + 20, yy + 52, 15, th.ink, true, 0, lw - 40);
        bar(x + 20, yy + 64, lw - 40, 8, (double) maxed / Economy.PRESTIGE_NEED, th.accent);
        text(maxed + " из " + Economy.PRESTIGE_NEED, x + lw - 20, yy + 92, 12.5, th.muted, false, 2, 200);
        yy += 104 + gap;
        card(x, yy, lw, 124, 16);
        for (int k = 1; k <= 3; k++) {
            double ly = yy + 18 + (k - 1) * 34;
            boolean done = e.prestige >= k, next = e.prestige + 1 == k;
            if (done) { disc(x + 32, ly + 14, 9, th.accent); check(x + 32, ly + 14, th.onAccent); }
            else { g.setColor(c(next ? th.accent : th.muted)); g.setStroke(new BasicStroke(1.8f)); g.draw(new Ellipse2D.Double(x + 23, ly + 5, 18, 18)); }
            text("Престиж " + k + " — ×" + GameView.fmtMult(Economy.PRESTIGE_MULT[k]) + (k == Economy.DARK_OPEN_AT ? " · открывает «Тьму»" : ""), x + 54, ly + 19, 14, th.ink, done || next, 0, lw - 190);
            text(done ? "получен" : next ? "следующий" : "позже", x + lw - 20, ly + 19, 12, done ? th.softText : th.muted, false, 2, 100);
        }
        // справа: пояснение и кнопка
        double ph = 100 + gap + 104 + gap + 124;
        card(rx, y, rw, ph, 16);
        icon("prest", rx + rw / 2 - 36, y + 22, 72);
        double ty0 = paragraph("Престиж обнуляет деньги и уровни способностей. Остаются автоулучшения, фигуры, награды и реликвии. За каждый престиж даются очки для магазина и реликвия.", rx + 24, y + 128, rw - 48, 13, th.muted, 19, 6);
        double bh = 52, by = y + ph - bh - 20;
        if (e.canPrestige()) button(rx + 20, by, rw - 40, bh, "Получить престиж ×" + GameView.fmtMult(Economy.PRESTIGE_MULT[e.prestige + 1]) + " · +" + e.nextPrestigePoints() + " оч.", 0, GameView.S_OPEN, act::confirmPrestige);
        else if (e.prestige >= Economy.PRESTIGE_MAX) button(rx + 20, by, rw - 40, bh, "Максимальный престиж", 2, -1, null);
        else button(rx + 20, by, rw - 40, bh, "Нужно ещё " + (Economy.PRESTIGE_NEED - maxed) + " способн. на 500 ур.", 2, -1, null);
        return y + ph;
    }

    private double drawShop(double x, double y, double w, double bottom) {
        double gap = 14, cw = (w - gap) / 2, ch = 152;
        String[] shopIcons = {"auto", "tag", "r_clock", "relics"};
        for (int k = 0; k < 4; k++) {
            final int kk = k;
            double px = x + (k % 2) * (cw + gap), py = y + (k / 2) * (ch + gap);
            card(px, py, cw, ch, 16);
            iconTile(shopIcons[k], px + 16, py + 16, 56, false);
            text(Content.SHOP_NAMES[k], px + 88, py + 38, 16, th.ink, true, 0, cw - 110);
            text(Content.SHOP_DESC[k], px + 88, py + 58, 12, th.muted, false, 0, cw - 110);
            for (int sIdx = 0; sIdx < Content.SHOP_MAX[k]; sIdx++) rr(px + 88 + sIdx * 22, py + 78, 18, 6, 3, sIdx < e.shop[k] ? th.accent : th.track);
            boolean maxed = e.shopMaxed(k), ok = !maxed && e.pts >= e.shopPrice(k);
            button(px + 16, py + ch - 54, cw - 32, 38, maxed ? "MAX" : "Купить за " + e.shopPrice(k) + " оч.", ok ? 0 : 2, GameView.S_BUY, ok ? () -> { if (e.shopBuy(kk)) Store.save(prefs, e); } : null);
        }
        double yy = y + 2 * (ch + gap);
        text("Очки даются за каждый престиж. Улучшения остаются навсегда.", x, yy + 14, 12.5, th.muted, false, 0, w);
        return yy + 30;
    }

    // ---------------------------------------------------------------- реликвии
    private int rarityColor(int r) { return r == 2 ? th.gold : r == 1 ? th.accent : th.muted; }

    private double drawRelics(double x, double y, double w, double bottom) {
        double gap = 14, sw = (w - 2 * gap) / 3, sh2 = 168;
        for (int s2 = 0; s2 < 3; s2++) {
            final int slot = s2;
            double px = x + s2 * (sw + gap);
            int r = e.equip[s2];
            if (s2 >= e.slots()) {
                rr(px, y, sw, sh2, 16, th.tile);
                icon("relics", px + sw / 2 - 20, y + 36, 40);
                text("Слот закрыт", px + sw / 2, y + 108, 14, th.muted, true, 1, sw - 20);
                text("откроет магазин престижа", px + sw / 2, y + 128, 11.5, th.muted, false, 1, sw - 20);
            } else if (r < 0) {
                card(px, y, sw, sh2, 16);
                text("+", px + sw / 2, y + 74, 38, th.muted, false, 1, 0);
                text("Пусто", px + sw / 2, y + 108, 14.5, th.ink, true, 1, sw - 20);
                text("выберите реликвию ниже", px + sw / 2, y + 128, 11.5, th.muted, false, 1, sw - 20);
            } else {
                card(px, y, sw, sh2, 16);
                ring(px, y, sw, sh2, 16, 1.6, Theme.alpha(rarityColor(Content.RELIC_RARITY[r]), 0.6f));
                icon(RELIC_ICON[r], px + sw / 2 - 26, y + 14, 52);
                text(Content.RELIC_NAMES[r], px + sw / 2, y + 92, 14.5, th.ink, true, 1, sw - 20);
                text(Content.RARITY_NAMES[Content.RELIC_RARITY[r]], px + sw / 2, y + 110, 11.5, rarityColor(Content.RELIC_RARITY[r]), true, 1, sw - 20);
                text(Content.RELIC_EFFECT[r], px + sw / 2, y + 134, 11.5, th.muted, false, 1, sw - 24);
                if (hover(px, y, sw, sh2)) text("снять", px + sw - 14, y + 20, 11, th.muted, false, 2, 80);
                hit(px, y, sw, sh2, GameView.S_TAP, () -> { e.unequip(slot); Store.save(prefs, e); });
            }
        }
        double yy = y + sh2 + 22;
        text("В запасе", x, yy, 14, th.ink, true, 0, 200);
        boolean freeSlot = false; for (int s3 = 0; s3 < e.slots(); s3++) if (e.equip[s3] < 0) freeSlot = true;
        yy += 14;
        int shown = 0;
        double cw = (w - gap) / 2, ch = 78;
        for (int r = 0; r < Content.RELICS; r++) {
            if (!e.owns(r) || e.has(r)) continue;
            final int rel = r;
            double px = x + (shown % 2) * (cw + gap), py = yy + (shown / 2) * (ch + gap);
            card(px, py, cw, ch, 16);
            iconTile(RELIC_ICON[r], px + 12, py + (ch - 54) / 2, 54, false);
            text(Content.RELIC_NAMES[r], px + 78, py + 28, 14.5, th.ink, true, 0, cw - 78 - 130);
            text(Content.RARITY_NAMES[Content.RELIC_RARITY[r]], px + 78, py + 46, 11.5, rarityColor(Content.RELIC_RARITY[r]), true, 0, 120);
            text(Content.RELIC_EFFECT[r], px + 78, py + 63, 11.5, th.muted, false, 0, cw - 78 - 130);
            button(px + cw - 14 - 104, py + (ch - 40) / 2, 104, 40, "Надеть", freeSlot ? 0 : 2, GameView.S_REWARD, freeSlot ? () -> { if (e.equipRelic(rel)) Store.save(prefs, e); } : null);
            shown++;
        }
        if (shown == 0) {
            card(x, yy, w, 78, 16);
            text(Integer.bitCount(e.relicOwned) == 0 ? "Пока ни одной реликвии. Их дарят за 7-й день подарка и за каждый престиж." : "Все найденные реликвии уже надеты.", x + w / 2, yy + 44, 13.5, th.muted, false, 1, w - 40);
            return yy + 92;
        }
        return yy + ((shown + 1) / 2) * (ch + gap);
    }

    // ---------------------------------------------------------------- настройки
    private double drawSettings(double x, double y, double w, double bottom) {
        double gap = 16, cw = (w - gap) / 2;
        double lx = x, rx = x + cw + gap;
        // --- левый столбец: оформление, шрифт, звук
        double yy = y;
        boolean rtTheme = sh.themeId == 3;
        double chH = rtTheme ? 362 : 244;
        card(lx, yy, cw, chH, 16);
        text("Оформление", lx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        double tw = (cw - 40 - 12 * 3) / 4;
        String[] tnames = {Content.THEME_NAMES[0], Content.THEME_NAMES[1], Content.THEME_NAMES[2], "Windows 95"};
        for (int t = 0; t < 4; t++) {
            final int tt = t;
            double px = lx + 20 + t * (tw + 12), py = yy + 46;
            Theme p = Theme.make(t, sh.accentId);
            Theme keep = th; th = p;
            rr(px, py, tw, 74, 12, p.bg);
            if (p.retro) { rr(px + 4, py + 4, tw - 8, 14, 0, p.titleA); rr(px + 6, py + 24, tw - 12, 18, 0, p.card); rr(px + 6, py + 46, (tw - 16) / 2, 22, 0, p.card); rr(px + 10 + (tw - 16) / 2, py + 46, (tw - 16) / 2, 22, 0, p.card); }
            else {
                rr(px + 8, py + 8, tw - 16, 20, 7, p.card);
                rr(px + 14, py + 14, 28, 8, 4, p.accent);
                rr(px + 8, py + 36, (tw - 24) / 2, 30, 7, p.card);
                rr(px + 16 + (tw - 24) / 2, py + 36, (tw - 24) / 2, 30, 7, p.card);
            }
            th = keep;
            ring(px, py, tw, 74, 12, sh.themeId == t ? 2.5 : 1, sh.themeId == t ? (R() ? 0xff000000 : th.accent) : th.border);
            text(tnames[t], px + tw / 2, py + 94, 12, sh.themeId == t ? th.ink : th.muted, sh.themeId == t, 1, tw);
            hit(px, py, tw, 100, GameView.S_SWITCH, () -> act.chooseTheme(tt));
        }
        if (!rtTheme) {
            text("Цвет акцента", lx + 20, yy + 170, 12.5, th.muted, false, 0, 200);
            for (int a = 0; a < 5; a++) {
                final int aid = a;
                double cx = lx + 36 + a * 48, cy = yy + 204;
                disc(cx, cy, 15, th.dark ? Theme.ACCENT_DARK[a] : Theme.ACCENT_LIGHT[a]);
                if (sh.accentId == a) { g.setColor(c(th.ink)); g.setStroke(new BasicStroke(2f)); g.draw(new Ellipse2D.Double(cx - 19, cy - 19, 38, 38)); check(cx, cy, th.dark ? 0xff0B1220 : 0xffFFFFFF); }
                hit(cx - 20, cy - 20, 40, 40, GameView.S_TAP, () -> act.setAccent(aid));
            }
        } else {
            text("Сезонная схема", lx + 20, yy + 170, 12.5, th.muted, false, 0, 200);
            double chipW = (cw - 40 - 3 * 8) / 4;
            for (int k = 0; k < 7; k++) {
                final int kk = k;
                double bx = lx + 20 + (k % 4) * (chipW + 8), by2 = yy + 180 + (k / 4) * 36;
                boolean on = Theme.seasonPref == k - 1;
                if (on) sunken(bx, by2, chipW, 30, 0xffFFFFFF); else raised(bx, by2, chipW, 30);
                text(k == 0 ? "По дате" : Theme.SEASON_NAMES[k - 1], bx + chipW / 2, by2 + 20, 12.5, 0xff000000, on, 1, chipW - 6);
                hit(bx, by2, chipW, 30, GameView.S_SWITCH, () -> act.chooseSeason(kk - 1));
            }
            text("Сейчас: " + Theme.SEASON_NAMES[Theme.seasonNow()] + (Theme.seasonPref < 0 ? " (по дате)" : ""), lx + 20, yy + 268, 13, th.ink, true, 0, cw - 40);
            paragraph("Зима: с 1 декабря по 10 января. Весна: март–май. Лето: июнь–август. Осень: сентябрь–ноябрь. Хэллоуин: 25–31 октября.", lx + 20, yy + 288, cw - 40, 11.5, th.muted, 16, 2);
            text("Снег на фоне в зимней схеме", lx + 20, yy + 338, 13, th.ink, false, 0, cw - 120);
            toggle(lx + cw - 64, yy + 322, snowOn, () -> { snowOn = !snowOn; prefs.edit().putBoolean("snow", snowOn).apply(); });
        }
        yy += chH + gap;
        card(lx, yy, cw, 128, 16);
        text("Размер шрифта", lx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        int sel = sh.fs < 0.95f ? 0 : sh.fs > 1.05f ? 2 : 1;
        seg(lx + 20, yy + 44, new String[]{"Мелкий", "Обычный", "Крупный"}, (cw - 46) / 3, sel, i -> act.setFontScale(i == 0 ? 0.9f : i == 2 ? 1.12f : 1f));
        text("Пример: 12 345 · +678 /с", lx + 20, yy + 108, 13, th.muted, false, 0, cw - 40);
        yy += 128 + gap;
        card(lx, yy, cw, 126, 16);
        text("Звук", lx + 20, yy + 30, 15, th.ink, true, 0, 100);
        text("Звуки игры", lx + 20, yy + 62, 13, th.ink, false, 0, 200);
        toggle(lx + cw - 64, yy + 46, sh.soundOn, () -> act.setSoundOn(!sh.soundOn));
        text("Громкость", lx + 20, yy + 100, 13, th.muted, false, 0, 100);
        sliderX = lx + 110; sliderW = cw - 110 - 70; sliderY = yy + 96 - ty; sliderOn = true;
        if (R()) {
            sunken(sliderX, yy + 93, sliderW, 7, 0xffFFFFFF);
            raised(sliderX + sliderW * sh.volume / 100.0 - 6, yy + 85, 12, 23);
        } else {
        rr(sliderX, yy + 94, sliderW, 5, 2.5, th.track);
        rr(sliderX, yy + 94, sliderW * sh.volume / 100.0, 5, 2.5, sh.soundOn ? th.accent : th.muted);
        disc(sliderX + sliderW * sh.volume / 100.0, yy + 96.5, 9, sh.soundOn ? th.accent : th.muted);
        }
        text(sh.volume + "%", lx + cw - 20, yy + 101, 12.5, th.muted, true, 2, 50);
        double leftEnd = yy + 126;
        // --- правый столбец: окно, аккаунт, обновления
        yy = y;
        card(rx, yy, cw, 150, 16);
        text("Окно", rx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        text("Поверх всех окон", rx + 20, yy + 66, 13, th.ink, false, 0, cw - 120);
        toggle(rx + cw - 64, yy + 50, act.isAlwaysOnTop(), () -> act.setAlwaysOnTop(!act.isAlwaysOnTop()));
        button(rx + 20, yy + 88, cw - 40, 42, "Свернуть в маленькое окно", 1, GameView.S_TAP, act::toMini);
        yy += 150 + gap;
        double ah = act.signedIn() ? 176 : 164;
        card(rx, yy, cw, ah, 16);
        text("Аккаунт и облако", rx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        if (!act.signedIn()) {
            paragraph("Войдите, чтобы прогресс хранился в облаке и совпадал с телефоном. Аккаунт тот же, что на сайтах.", rx + 20, yy + 56, cw - 40, 12.5, th.muted, 18, 3);
            double bw = (cw - 52) / 2;
            button(rx + 20, yy + ah - 62, bw, 42, "Войти", 0, GameView.S_TAP, () -> act.showAuth(false));
            button(rx + 32 + bw, yy + ah - 62, bw, 42, "Регистрация", 1, GameView.S_TAP, () -> act.showAuth(true));
        } else {
            text(act.email(), rx + 20, yy + 58, 14, th.ink, true, 0, cw - 40);
            text(sh.cloudLine.isEmpty() ? "Прогресс сохраняется в облако раз в минуту" : sh.cloudLine, rx + 20, yy + 78, 12, th.muted, false, 0, cw - 40);
            text("Вход запоминается, повторно вводить пароль не нужно.", rx + 20, yy + 98, 12, th.muted, false, 0, cw - 40);
            double bw = (cw - 40 - 24) / 3;
            button(rx + 20, yy + ah - 62, bw, 42, "Сохранить", 0, GameView.S_TAP, act::cloudSaveManual);
            button(rx + 32 + bw, yy + ah - 62, bw, 42, "Загрузить", 1, GameView.S_TAP, act::cloudLoadManual);
            button(rx + 44 + 2 * bw, yy + ah - 62, bw, 42, "Выйти", 1, GameView.S_TAP, act::signOut);
        }
        yy += ah + gap;
        double uh = sh.updateAvailable ? 150 : 118;
        card(rx, yy, cw, uh, 16);
        text("Обновления", rx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        text("Установлена версия " + act.versionName(), rx + 20, yy + 54, 12.5, th.muted, false, 0, cw - 40);
        if (sh.updateAvailable) {
            paragraph(sh.updateText, rx + 20, yy + 76, cw - 40, 12.5, th.ink, 17, 2);
            double bw = (cw - 52) / 2;
            button(rx + 20, yy + uh - 52, bw, 38, "Скачать", 0, GameView.S_TAP, act::openUpdate);
            button(rx + 32 + bw, yy + uh - 52, bw, 38, "Проверить снова", 1, GameView.S_TAP, () -> act.checkUpdate(true));
        } else button(rx + 20, yy + 66, cw - 40, 38, "Проверить обновления", 1, GameView.S_TAP, () -> act.checkUpdate(true));
        yy += uh + 12;
        text("Звуки: Kenney.nl, лицензия CC0", rx + cw / 2, yy + 8, 11, th.muted, false, 1, cw);
        return Math.max(leftEnd, yy + 24);
    }

    // ---------------------------------------------------------------- правая панель
    private void drawAside() {
        double x = W - 24 - AW, w = AW, y = 24;
        // доход
        card(x, y, w, 168, 16);
        text("Доход", x + 18, y + 28, 12, th.muted, false, 0, 100);
        text("+" + GameView.fmt(e.income()) + " /с", x + 18, y + 60, 24, th.ink, true, 0, w - 36);
        double sx = x + 18, sw = w - 36, sy = y + 78, shh = 70;
        int n = histN;
        if (n >= 2) {
            double mn = Double.MAX_VALUE, mxv = 0;
            for (int i = 0; i < n; i++) { mn = Math.min(mn, hist[i]); mxv = Math.max(mxv, hist[i]); }
            double span = Math.max(mxv - mn, mxv * 0.02 + 1e-9);
            Path2D.Double line = new Path2D.Double(), area = new Path2D.Double();
            for (int i = 0; i < n; i++) {
                double px = sx + sw * i / (hist.length - 1.0), py = sy + shh - (hist[i] - mn) / span * (shh - 8) - 4;
                if (i == 0) { line.moveTo(px, py); area.moveTo(px, sy + shh); area.lineTo(px, py); } else { line.lineTo(px, py); area.lineTo(px, py); }
            }
            area.lineTo(sx + sw * (n - 1) / (hist.length - 1.0), sy + shh); area.closePath();
            g.setColor(c(Theme.alpha(th.accent, 0.14f))); g.fill(area);
            g.setColor(c(th.accent)); g.setStroke(new BasicStroke(2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND)); g.draw(line);
        } else text("График появится через несколько секунд", sx, sy + 36, 11.5, th.muted, false, 0, sw);
        // следующая фигура
        y += 168 + 14;
        card(x, y, w, 150, 16);
        text("Ближайшая фигура", x + 18, y + 28, 12, th.muted, false, 0, w - 36);
        int best = -1, bestC = -1;
        for (int f = 0; f < 5; f++) if (!e.figDone(f) && e.figCount(f) > bestC) { best = f; bestC = e.figCount(f); }
        if (best < 0) text("Все пять фигур собраны", x + 18, y + 80, 15, th.ink, true, 0, w - 36);
        else {
            decagon(x + 18 + 36, y + 90, 32, best, bestC, false);
            Composite oc = g.getComposite(); g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.6f));
            icon(FIG_ICON[best], x + 18 + 36 - 16, y + 90 - 16, 32); g.setComposite(oc);
            text(Content.FIG_NAMES[best], x + 108, y + 72, 16, th.ink, true, 0, w - 126);
            text(bestC + " из 10 на 100 уровне", x + 108, y + 92, 12, th.muted, false, 0, w - 126);
            text("Доход ×" + GameView.fmtMult(Content.FIG_MULT[best]), x + 108, y + 112, 12, th.softText, true, 0, w - 126);
        }
        // подарок дня
        y += 150 + 14;
        long today = GameView.todayNumber();
        int day = e.dailyDay(today), streak = e.streakNow(today);
        card(x, y, w, 150, 16);
        text("Подарок дня", x + 18, y + 28, 12, th.muted, false, 0, 120);
        text("Серия: " + streak + " дн.", x + w - 18, y + 28, 12, th.muted, false, 2, 120);
        double pw = (w - 36 - 6 * 5) / 7.0;
        for (int d = 1; d <= 7; d++) {
            double px = x + 18 + (d - 1) * (pw + 5);
            boolean done = d <= streak, cur = d == day;
            rr(px, y + 40, pw, 34, 8, done ? th.accent : th.tile);
            if (cur) ring(px, y + 40, pw, 34, 8, 2, th.accent);
            if (done) check(px + pw / 2, y + 57, th.onAccent); else text(String.valueOf(d), px + pw / 2, y + 62, 12.5, th.muted, true, 1, pw);
        }
        if (day != 0) button(x + 18, y + 90, w - 36, 42, "Забрать +" + GameView.fmt(e.dailyAmount(Math.max(1, day))), 0, GameView.S_REWARD, this::claimDaily);
        else text("Подарок на сегодня уже получен", x + w / 2, y + 116, 12.5, th.muted, false, 1, w - 36);
        // события
        y += 150 + 14;
        double lh = HB - 24 - y;
        if (lh > 60) {
            card(x, y, w, lh, 16);
            text("События", x + 18, y + 28, 12, th.muted, false, 0, 100);
            if (log.isEmpty()) text("Здесь будут награды и фигуры", x + 18, y + 54, 12, th.muted, false, 0, w - 36);
            for (int i = 0; i < log.size() && 44 + (i + 1) * 22 < lh; i++) text(log.get(i), x + 18, y + 54 + i * 22, 12, i == 0 ? th.ink : th.muted, false, 0, w - 36);
        }
    }

    // ---------------------------------------------------------------- окна поверх и уведомление
    private void drawToast() {
        long t = now - toastT0;
        if (t > 3400) return;
        float a = t < 200 ? t / 200f : t > 3000 ? 1 - (t - 3000) / 400f : 1f;
        double tw = Math.min(W - 80, textW(toastText, 13.5 * sh.fs, true) + 44);
        double x = (W + SB) / 2 - tw / 2, y = HB - 74 - (1 - a) * 12;
        Composite oc = g.getComposite();
        g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, Math.max(0, Math.min(1, a))));
        rr(x, y, tw, 42, 21, th.dark ? 0xff2A3A5C : 0xff16213A);
        text(toastText, x + tw / 2, y + 26, 13.5, 0xffFFFFFF, true, 1, tw - 30);
        g.setComposite(oc);
    }

    private double ease(double t) { t = clamp(t, 0, 1); return 1 - Math.pow(1 - t, 3); }

    private void drawOverlay() {
        double t = clamp((now - overlayT0) / 280.0, 0, 1);
        rr(0, 0, W, H, 0, Theme.alpha(th.scrim, (float) ease(t)));
        final Runnable dismiss = overlay == OV_DAILY ? () -> { dailyDismissedDay = GameView.todayNumber(); overlay = OV_NONE; } : overlay == OV_PRESTIGE ? () -> overlay = OV_NONE : () -> { };
        hit(0, 0, W, H, -1, dismiss);
        if (overlay == OV_PRESTIGE) { drawCelebrate(t); return; }
        double k = 0.94 + 0.06 * ease(t), cw = 480, ch = overlay == OV_OFFLINE ? 340 : 400;
        double cx = W / 2, cy = H / 2;
        AffineTransform old = g.getTransform();
        g.translate(cx, cy); g.scale(k, k); g.translate(-cx, -cy);
        double x = cx - cw / 2, y = cy - ch / 2;
        card(x, y, cw, ch, 22);
        hit(x, y, cw, ch, -1, () -> { });
        if (overlay == OV_OFFLINE) drawOffline(x, y, cw, ch); else drawDaily(x, y, cw, ch);
        g.setTransform(old);
    }

    private void drawOffline(double x, double y, double w, double h) {
        text("С возвращением", x + 28, y + 52, 24, th.ink, true, 0, w - 56);
        text("Вас не было " + GameView.fmtTime(offSeconds) + ". Пока вас не было, накопилось:", x + 28, y + 80, 13, th.muted, false, 0, w - 56);
        double cc = ease((now - overlayT0 - 250) / 1300.0);
        text("+" + GameView.fmt(offAmount * cc), x + 28, y + 140, 38, th.accent, true, 0, w - 56);
        int bonus = e.offlineBonusPercent();
        text("Доход " + GameView.fmt(e.income()) + " /с" + (bonus > 0 ? " · бонус отсутствия +" + bonus + "%" : " · половина обычного"), x + 28, y + 168, 12.5, th.muted, false, 0, w - 56);
        text("Накоплено " + GameView.fmtTime(offSeconds) + " из 8 ч", x + 28, y + 204, 12, th.muted, false, 0, w - 56);
        bar(x + 28, y + 214, w - 56, 8, offSeconds / Economy.OFFLINE_MAX_SECONDS * cc, th.accent);
        button(x + 28, y + h - 78, w - 56, 52, "Забрать", 0, GameView.S_REWARD, this::claimOffline);
    }

    private void claimOffline() {
        e.money += offAmount; offAmount = 0;
        if (e.money > e.maxMoney) e.maxMoney = e.money;
        Store.save(prefs, e);
        overlay = OV_NONE;
        checkDaily();
    }

    private void drawDaily(double x, double y, double w, double h) {
        long today = GameView.todayNumber();
        int day = e.dailyDay(today), streak = e.streakNow(today);
        text("Ежедневный подарок", x + 28, y + 52, 24, th.ink, true, 0, w - 56);
        text("Серия: " + streak + " дн. Сегодня — " + day + "-й день.", x + 28, y + 80, 13, th.muted, false, 0, w - 56);
        double gx = x + 28, gw = (w - 56 - 3 * 10) / 4.0, gy = y + 104, gh = 88;
        for (int d = 1; d <= 7; d++) {
            int row = d <= 4 ? 0 : 1, col = d <= 4 ? d - 1 : d - 5;
            double px = gx + col * (gw + 10), py = gy + row * (gh + 10), pw = d == 7 ? gw * 2 + 10 : gw;
            boolean done = d <= streak, cur = d == day;
            rr(px, py, pw, gh, 14, done ? th.soft : th.tile);
            if (cur) ring(px, py, pw, gh, 14, 2, th.accent);
            text(cur ? "Сегодня" : "День " + d, px + pw / 2, py + 22, 11.5, th.muted, true, 1, pw - 8);
            if (done) check(px + pw / 2, py + 46, th.accent);
            else if (d == 7) icon("relics", px + pw / 2 - 12, py + 33, 24);
            else { g.setColor(c(th.accent)); g.setStroke(new BasicStroke(1.8f)); g.draw(new Ellipse2D.Double(px + pw / 2 - 10, py + 36, 20, 20)); g.draw(new Line2D.Double(px + pw / 2 - 4.5, py + 46, px + pw / 2 + 4.5, py + 46)); g.draw(new Line2D.Double(px + pw / 2, py + 41.5, px + pw / 2, py + 50.5)); }
            text(Content.DAILY_LABEL[d - 1], px + pw / 2, py + 76, 12.5, th.ink, true, 1, pw - 8);
        }
        text("Пропустите день, и серия начнётся заново. На 7-й день выпадает реликвия.", x + 28, gy + 2 * gh + 34, 12, th.muted, false, 0, w - 56);
        button(x + 28, y + h - 78, w - 56, 52, "Забрать +" + GameView.fmt(e.dailyAmount(Math.max(1, day))), 0, -1, this::claimDaily);
    }

    private void claimDaily() {
        long today = GameView.todayNumber();
        int day = e.dailyDay(today);
        double amount = day == 0 ? 0 : e.dailyAmount(day);
        int relic = e.claimDaily(today, rnd);
        if (relic == -2) { overlay = OV_NONE; return; }
        Store.save(prefs, e);
        act.stats.event("Подарок дня");
        overlay = OV_NONE;
        String msg = "Подарок дня: +" + GameView.fmt(amount);
        if (day == 7) msg += relic >= 0 ? " и реликвия «" + Content.RELIC_NAMES[relic] + "»" : " и 5 очков престижа";
        toast(msg);
        act.sfx(GameView.S_REWARD);
    }

    private void drawCelebrate(double t) {
        rr(0, 0, W, H, 0, Theme.alpha(0xff050A18, (float) (0.9 * ease(t))));
        double cx = (W + SB) / 2, cy = H / 2 - 30, tt = (now - overlayT0) / 1000.0;
        for (int i = 0; i < 3; i++) {
            double ph = (tt * 0.6 + i / 3.0) % 1.0;
            g.setColor(c(Theme.alpha(th.accent, (float) (0.5 * (1 - ph)))));
            g.setStroke(new BasicStroke(3f));
            double r = 40 + ph * 200;
            g.draw(new Ellipse2D.Double(cx - r, cy - r, 2 * r, 2 * r));
        }
        icon("prest", cx - 44, cy - 44, 88);
        text(cel1, cx, cy + 100, 34, 0xffFFFFFF, true, 1, W - SB - 80);
        paragraph(cel2, cx - 280, cy + 140, 560, 14, 0xffC9D3EA, 20, 4);
        text("Нажмите, чтобы продолжить", cx, H - 60, 12.5, 0xff8FA0C4, false, 1, 400);
    }
}

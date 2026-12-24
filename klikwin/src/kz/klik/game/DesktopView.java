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
    static final int P_SETTINGS = 13, P_STATS = 14;
    private static final String[] TITLES = {"Точки", "Треугольники", "Квадраты", "Пятиугольники", "Шестиугольники", "Тьма", "Перки", "Автоулучшения", "Фигуры", "Награды", "Престиж", "Реликвии", "Мир", "Настройки", "Статистика"};
    private static final String[] NAV_SHORT = {"Точки", "Треугольники", "Квадраты", "Пятиугольники", "Шестиугольники", "Тьма", "Перки", "Автоулучшения", "Фигуры", "Награды", "Престиж", "Реликвии", "Мир"};
    private static final String[] NAV_ICON = {"dots", "tri", "sq", "pent", "hex", "dark", "perks", "auto", "figs", "ach", "prest", "relics", "world"};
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
    private final double[] scroll = new double[16];
    private int worldSub = 0, knownChap = -1, knownFur = 0;
    private double maxScroll, ty, clipT, clipB;
    private boolean scrolling;
    private final double[] hist = new double[120];
    private int histN = 0;
    private int knownReady = 0;
    private final long[] flash = new long[60];

    // окна поверх
    private static final int OV_NONE = 0, OV_OFFLINE = 1, OV_DAILY = 2, OV_PRESTIGE = 3, OV_REBOOT = 4, OV_GUEST = 5, OV_PERK = 6;
    private int overlay = OV_NONE;
    private int askPerk = 0, knownPerks = 0, knownGuest = -1;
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
        addKeyListener(new KeyAdapter() { @Override public void keyPressed(KeyEvent ev) { skipReboot(); } });
        getInputMap(JComponent.WHEN_IN_FOCUSED_WINDOW).put(KeyStroke.getKeyStroke(KeyEvent.VK_ESCAPE, 0), "back");
        getActionMap().put("back", new AbstractAction() {
            public void actionPerformed(ActionEvent ev) {
                if (overlay == OV_DAILY) { dailyDismissedDay = GameView.todayNumber(); overlay = OV_NONE; }
                else if (overlay == OV_PRESTIGE || overlay == OV_GUEST || overlay == OV_PERK) overlay = OV_NONE;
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
        comeBack(act.keep.awaySeconds());
        e.weekGroup = GameView.weekGroup();
        if (overlay == OV_NONE) checkDaily();
        knownReady = readyMask(); knownPerks = e.perkWaiting(); knownGuest = e.guest;
        last = System.nanoTime() / 1000000L; lastCloud = last; lastSave = last; lastSample = last;
        running = true;
        timer.start();
        repaint();
    }

    /** Игры не было away секунд: время идёт для печей и подарков, а за минуту и дольше начисляется доход. */
    private void comeBack(double away) {
        e.away(away);
        if (overlay == OV_OFFLINE || away < 60) return;
        offSeconds = Math.min(away, Economy.TAIL_SECONDS);
        offAmount = e.offlineAmount(away);
        if (offAmount > 0) openOverlay(OV_OFFLINE);
        if (away >= 3600 && e.maxMoney >= 1000) e.callGuest();
    }

    /** Прогресс заменили целиком (файл, копия, облако). */
    void reloaded(double away) {
        overlay = OV_NONE; offAmount = 0; page = 0; e.weekGroup = GameView.weekGroup();
        knownReady = readyMask(); knownChap = e.chapCount(); knownFur = 3; knownPerks = e.perkWaiting(); knownGuest = e.guest;
        comeBack(away); last = System.nanoTime() / 1000000L; repaint();
    }

    void pause() {
        if (!running) return;
        running = false; timer.stop();
        if (overlay == OV_OFFLINE) { e.claimOffline(offAmount); offAmount = 0; overlay = OV_NONE; }
        act.keep.saveNow();
    }

    /** Для снимков при сборке: страница, вкладка и окно (5 — гость, 6 — перк). */
    void show(int pg, int sub, int ov, int perk) { page = pg; worldSub = prestSub = autoGroup = Math.min(sub, pg == Content.P_PREST ? 1 : sub); overlay = ov; askPerk = perk; overlayT0 = -100000; toastT0 = -100000; }

    private void openOverlay(int ov) { overlay = ov; overlayT0 = System.nanoTime() / 1000000L; act.sfx(GameView.S_OPEN); }

    private void checkDaily() {
        long today = GameView.todayNumber();
        e.fixDay(today);
        if (e.dailyDay(today) != 0 && dailyDismissedDay != today) openOverlay(OV_DAILY);
    }

    void toast(String t) { toastText = t; toastT0 = System.nanoTime() / 1000000L; addLog(t); repaint(); }

    private void addLog(String t) {
        java.util.Calendar c = java.util.Calendar.getInstance();
        log.add(0, String.format("%02d:%02d  %s", c.get(java.util.Calendar.HOUR_OF_DAY), c.get(java.util.Calendar.MINUTE), t));
        while (log.size() > 12) log.remove(log.size() - 1);
    }

    void celebrate(String l1, String l2) {
        cel1 = l1; cel2 = l2; page = Content.P_WORLD; worldSub = 0; prestSub = 0; scroll[10] = scroll[Content.P_WORLD] = 0;
        openOverlay(R() ? OV_REBOOT : OV_PRESTIGE);
        act.sfx(GameView.S_PRESTIGE);
        addLog(l1);
        repaint();
    }

    private int readyMask() { int m = 0; for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) m |= 1 << a; return m; }

    private void step() {
        now = System.nanoTime() / 1000000L;
        if (running) {
            double dt = Math.min(60, (now - last) / 1000.0), one = Math.max(0.2, Math.min(1, e.autoInterval()));
            last = now;
            while (dt > 0) { double d = Math.min(one, dt); e.tick(d); dt -= d; }   // длинный промежуток делится, как на телефоне
            act.keep.frame();
            if (now - lastSave > 10000) { act.keep.saveSoon(); lastSave = now; e.weekGroup = GameView.weekGroup(); }
            if (act.keep.signedIn() && now - lastCloud > 60000) { lastCloud = now; act.keep.cloud(false); }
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
            int cc = e.chapCount();
            if (knownChap < 0) knownChap = cc;
            else if (cc > knownChap) { knownChap = cc; toast("Новая глава: «" + Content.CHAP_NAMES[cc - 1] + "»"); act.sfx(GameView.S_REWARD); }
            if (e.newTrial >= 0) { toast("Испытание «" + Content.TRIAL_NAMES[e.newTrial] + "» пройдено: доход навсегда +15%"); act.sfx(GameView.S_REWARD); e.newTrial = -1; act.keep.changed(); }
            int pw = e.perkWaiting();
            if (pw > knownPerks) { toast("Новый перк: выберите один из двух вариантов"); act.sfx(GameView.S_REWARD); }
            knownPerks = pw;
            if (e.guest != knownGuest) { if (e.guest >= 0) act.sfx(GameView.S_OPEN); knownGuest = e.guest; }
            int fr = e.furReadyCount();
            if (fr > knownFur) { toast("Самоцвет готов: загляните в «Мир»"); act.sfx(GameView.S_REWARD); }
            knownFur = fr;
        }
        repaint();
    }

    // ---------------------------------------------------------------- ввод
    private void goPage(int pg) {
        if (pg < 0 || pg > P_STATS) return;
        if (pg <= Content.P_WORLD && !e.pageOpen(pg)) { toast("Откроется позже: " + e.pageHint(pg)); return; }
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
        if (overlay != OV_NONE && !inOverlay) return false;
        double sy = y - ty;
        return mx >= x && mx <= x + w && my >= sy && my <= sy + h && (!scrolling || (my >= clipT && my <= clipB));
    }

    private boolean inOverlay = false;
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
        Font f = (mono ? new Font(Font.MONOSPACED, bold ? Font.BOLD : Font.PLAIN, 12) : fnt(bold)).deriveFont((float) sz);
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
            aside = !R() && W >= 1400 && page != P_SETTINGS && page != P_STATS;
            hits.clear(); sliderOn = false; scrolling = false; ty = 0;
            g.scale(s, s);
            HB = R() ? H - 34 : H;
            g.setColor(c(th.bg)); g.fillRect(0, 0, (int) Math.ceil(W) + 1, (int) Math.ceil(H) + 1);
            if (R()) drawRetro();
            else { drawSidebar(); drawMain(); if (aside) drawAside(); }
            drawToast();
            if (overlay != OV_NONE) { inOverlay = true; drawOverlay(); inOverlay = false; }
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
        String acc = act.keep.signedIn() ? act.keep.email() : "Не вошли в аккаунт";
        String sub = act.keep.signedIn() ? (sh.cloudLine.isEmpty() ? "Облако включено" : sh.cloudLine) : "Прогресс только на этом компьютере";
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
        text("График и таблица по дням: игра на этом компьютере", x + w, y + 22, 12, th.muted, false, 2, w - 360);
        y += 50;
        double gap = 16, cw = (w - gap) / 2;
        Stats.Day best = st.best();
        String[][] a = {
            {"Заработано", GameView.fmt(e.history.totalEarned)},
            {"Время в игре", e.playSeconds < 60 ? "меньше минуты" : GameView.fmtTime(e.playSeconds)},
            {"Престижей", String.valueOf(e.prestige)},
            {"Всего уровней", String.valueOf(e.total())},
            {"Покупок", String.valueOf(e.buyCount)}};
        String[][] b = {
            {"Лучший день", best == null || best.earned <= 0 ? "—" : dateStr(best.day) + " · " + GameView.fmt(best.earned)},
            {"Максимум дохода", GameView.fmt(Math.max(e.history.maxIncome, e.income())) + " /с"},
            {"Подарков из семи", e.streakNow(today) + " из 7"},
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
        y = drawReport(x, y, w, cw, gap);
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

    /** Из чего складывается доход и дневник развития: те же данные, что на телефоне. */
    private double drawReport(double x, double y, double w, double cw, double gap) {
        double[] m = e.parts(); History hs = e.history;
        int n = 1; for (double v : m) if (Math.abs(v - 1) > 1e-9) n++;
        int ev = Math.min(hs.events, 9); double h = 46 + Math.max(n, Math.max(1, ev)) * 24 + 10;
        card(x, y, cw, h, 16);
        text("Из чего складывается доход", x + 18, y + 29, 14.5, th.ink, true, 0, cw - 36);
        double yy = y + 56;
        text("Способности", x + 18, yy, 12.5, th.muted, false, 0, cw * 0.6); text(GameView.fmt(e.partsBase()) + " /с", x + cw - 18, yy, 12.5, th.ink, true, 2, cw * 0.4);
        for (int k = 0; k < m.length; k++) if (Math.abs(m[k] - 1) > 1e-9) {
            yy += 24; text(Report.PART[k], x + 18, yy, 12.5, th.muted, false, 0, cw * 0.7);
            text("×" + GameView.fmtMult(m[k]), x + cw - 18, yy, 12.5, m[k] > 1 ? th.softText : th.danger, true, 2, cw * 0.3);
        }
        double rx = x + cw + gap;
        card(rx, y, cw, h, 16);
        text("Дневник: что и когда случилось", rx + 18, y + 29, 14.5, th.ink, true, 0, cw - 36);
        if (ev == 0) text("Первые события появятся скоро", rx + 18, y + 56, 12.5, th.muted, false, 0, cw - 36);
        for (int i = 0; i < ev; i++) {
            int q = hs.events - 1 - i;
            text(Report.event(hs.evType[q], hs.evArg[q]), rx + 18, y + 56 + i * 24, 12.5, th.ink, hs.evType[q] == History.EV_PRESTIGE, 0, cw - 130);
            text(GameView.fmtTime(hs.evAt[q]), rx + cw - 18, y + 56 + i * 24, 12, th.muted, false, 2, 100);
        }
        return y + h + gap;
    }

    // ---------------------------------------------------------------- левое меню
    private void drawSidebar() {
        rr(0, 0, SB, H, 0, th.card);
        g.setColor(c(th.border)); g.fill(new Rectangle2D.Double(SB - 1, 0, 1, H));
        // название
        rr(22, 22, 36, 36, 11, th.accent);
        if (e.skin == 0) disc(40, 40, 7, th.onAccent);
        else { disc(40, 40, 11, th.onAccent); for (float[] poly : World.glyph(e.skin)) fillPoly(poly, 40, 40, 7, Content.SKIN_COLOR[e.skin]); }
        text("Клик", 68, 38, 19, th.ink, true, 0, 150);
        text("версия " + MainActivity.VERSION_NAME, 68, 54, 10.5, th.muted, false, 0, 150);
        double y = 80;
        for (int grp = 0; grp < 2; grp++) {
            text(grp == 0 ? "Способности" : "Развитие", 24, y + 14, 11.5, th.muted, true, 0, 190);
            y += 22;
            for (int k = 0; k < (grp == 0 ? 6 : 7); k++) {
                int pg = grp * 6 + k;
                navItem(pg, y);
                y += 35;
            }
            y += 6;
        }
        // низ
        double by = HB - 18;
        by -= 38; navButton("Настройки", "settings", by, page == P_SETTINGS, () -> goPage(P_SETTINGS), false);
        by -= 38; navButton("Статистика", "stats", by, page == P_STATS, () -> goPage(P_STATS), false);
        by -= 38; navButton("В маленькое окно", "mini", by, false, act::toMini, false);
        // аккаунт
        String acc = act.keep.signedIn() ? act.keep.email() : "Не вошли в аккаунт";
        String sub = act.keep.signedIn() ? (sh.cloudLine.isEmpty() ? "Облако включено" : sh.cloudLine) : "Прогресс только на этом компьютере";
        double ay = by - 56;
        rr(14, ay, SB - 28, 48, 12, th.tile);
        disc(36, ay + 24, 12, act.keep.signedIn() ? th.accent : th.muted);
        text(act.keep.signedIn() ? acc.substring(0, 1).toUpperCase() : "?", 36, ay + 29, 13, th.onAccent, true, 1, 0);
        text(acc, 56, ay + 20, 11.5, th.ink, true, 0, SB - 80);
        text(sub, 56, ay + 36, 10, th.muted, false, 0, SB - 80);
        hit(14, ay, SB - 28, 48, GameView.S_NAV, () -> goPage(P_SETTINGS));
    }

    private void navItem(int pg, double y) {
        boolean closed = !e.pageOpen(pg);
        boolean on = page == pg, locked = (pg == Content.P_DARK && !e.darkOpen()) || closed;
        boolean hv = hover(10, y, SB - 20, 36);
        if (on) rr(10, y, SB - 20, 36, 11, th.navActive); else if (hv) rr(10, y, SB - 20, 36, 11, th.tile);
        Composite oc = g.getComposite();
        if (locked) g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.45f));
        icon(NAV_ICON[pg], 20, y + 4, 28);
        text(closed ? "? ? ?" : NAV_SHORT[pg], 58, y + 23, 13.5, on ? th.softText : th.ink, on, 0, SB - 120);
        g.setComposite(oc);
        int b = badge(pg);
        if (b == 2) disc(SB - 28, y + 18, 4.5, th.danger);
        else if (b == 1) disc(SB - 28, y + 18, 4.5, th.accent);
        hit(10, y, SB - 20, 36, GameView.S_NAV, () -> goPage(pg));
    }


    // ---------------------------------------------------------------- точки «можно купить»
    /** Уровни способности покупает автоулучшение. У тёмных способностей автоулучшений нет. */
    private boolean autoRuns(int i) { return i < Economy.COUNT && e.autoOwned[i] && e.autoOn[i]; }

    /** Можно купить хотя бы один уровень в группе (кроме способностей, которые покупает автоулучшение). */
    private boolean canBuyIn(int group) {
        for (int j = 0; j < 10; j++) {
            int i = group * 10 + j;
            if (e.levels[i] >= e.cap(i) || autoRuns(i)) continue;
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
        for (int k = 0; k < Content.SHOP_COST.length; k++) if (!e.shopMaxed(k) && e.pts >= e.shopPrice(k)) return true;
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
            case Content.P_WORLD: return World.attention(e) > 0 ? 2 : 0;
            case Content.P_PERKS: return e.perkWaiting() > 0 ? 2 : 0;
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
        if (!R()) for (int k = 0; k < 3; k++) if (e.petOpen(k)) drawPetHit(k, r - 170 - 34 * (3 - k), 100);
        if (!aside && e.dailyDay(GameView.todayNumber()) != 0)
            button(r - 330 - 150, R() ? 50 : 40, 140, 36, "Подарок дня", 1, GameView.S_OPEN, () -> openOverlay(OV_DAILY));
        // панель инструментов страницы
        boolean abil = page <= 5 && !(page == 5 && !e.darkOpen());
        if (abil) {
            seg(x, top, MODE_NAMES, 64, indexOf(MODES, mode), i -> mode = MODES[i]);
            if (page == 5) {
                int slow = e.slowPercent();
                text(slow > 0 ? "Остальные способности замедлены на " + slow + "%" : "Остальные способности без штрафа", r, top + 22, 12, th.muted, false, 2, w - 320);
            } else text("Доход удваивают 10, 25, 50, 100 уровень и дальше каждые 50" + groupNote(), r, top + 22, 12, th.muted, false, 2, w - 320);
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
        else if (page == Content.P_WORLD) drawWorldTabs(x, top, w);
        boolean tools = abil || page == 7 || page == 10 || page == Content.P_WORLD;
        double cTop = tools ? top + 50 : top + 4, bottom = HB - 22;
        if (page <= Content.P_WORLD) { bottom -= 46; drawStrip(x, HB - 22 - 34, w, 34); }
        beginScroll(cTop, bottom);
        double end;
        switch (page) {
            case 6: end = drawPerks(x, cTop, w, bottom); break;
            case 7: end = abilityGrid(autoGroup, true, false, x, cTop, w, bottom); break;
            case 8: end = drawFigures(x, cTop, w, bottom); break;
            case 9: end = drawAchievements(x, cTop, w, bottom); break;
            case 10: end = prestSub == 1 ? drawShop(x, cTop, w, bottom) : drawPrestige(x, cTop, w, bottom); break;
            case 11: end = drawRelics(x, cTop, w, bottom); break;
            case Content.P_WORLD: end = drawWorld(x, cTop, w, bottom); break;
            case P_SETTINGS: end = drawSettings(x, cTop, w, bottom); break;
            case P_STATS: end = drawStats(x, cTop, w, bottom); break;
            case 5: end = e.darkOpen() ? abilityGrid(5, false, true, x, cTop, w, bottom) : drawLocked(x, cTop, w); break;
            default: end = abilityGrid(page, false, false, x, cTop, w, bottom);
        }
        endScroll(end, bottom);
    }

    /** Полоска под страницей, как на телефоне: гость, выбор, действующий эффект или ближайшая цель. */
    private void drawStrip(double x, double y, double w, double h) {
        if (page == Content.P_AUTO) {
            text("Автопокупка", x + 4, y + h / 2 + 5, 13, R() ? 0xff000000 : th.muted, true, 0, 120);
            seg(x + 124, y - (34 - h) / 2, new String[]{"Тратить всё сразу", "Тратить бережно"}, 170, e.autoMode, i -> { e.autoMode = i; act.keep.changed(); });
            return;
        }
        String left, right = "›"; int style; Runnable r; double frac = -1;
        if (e.guest >= 0) { left = L.f("%s ждёт ответа", L.t(Content.GUEST_NAMES[e.guest])); style = 0; r = () -> openOverlay(OV_GUEST); }
        else if (page == Content.P_PERKS && e.perkRepeatable() > 0) { left = "Выбрать перки как в прошлом забеге"; style = 0; r = () -> { e.repeatPerks(); knownPerks = e.perkWaiting(); act.keep.changed(); }; }
        else if (e.prep) { left = "Новый забег: выберите школу и мир"; style = 1; r = () -> { worldSub = 0; goPage(Content.P_WORLD); }; }
        else if (e.perkWaiting() > 0) { left = "Перк ждёт выбора"; style = 1; r = () -> goPage(Content.P_PERKS); }
        else {
            left = null; style = 2; r = null;
            for (int b = 0; b < Economy.BUFFS && left == null; b++) if (b != Economy.B_TOUR && e.buff[b] > 0) { left = L.t(Content.BUFF_NAMES[b]) + (b == Economy.B_GROUP ? " · " + L.t(Content.TRIAL_GROUP[e.buffGroup]) : ""); right = Fmt.clock((long) e.buff[b]); style = 1; }
            if (left == null) { Goals.Goal q = Goals.next(e); if (q == null) return; left = q.text; right = q.right; frac = q.frac; if (q.page >= 0) { final int pg = q.page; r = () -> goPage(pg); } }
        }
        boolean hv = r != null && hover(x, y, w, h);
        if (R()) { raised(x, y, w, h); if (frac > 0) snap(x + 3, y + h - 7, (w - 6) * Math.min(1, frac), 4, th.bar); }
        else {
            rr(x, y, w, h, h / 2, style == 0 ? (hv ? Theme.mix(th.accent, 0xff000000, 0.12f) : th.accent) : style == 1 ? th.soft : th.tile);
            if (frac > 0.02) { Shape old = g.getClip(); g.clip(new Rectangle2D.Double(x, y, w * Math.min(1, frac), h)); rr(x, y, w, h, h / 2, th.soft); g.setClip(old); }
        }
        int fg = R() ? 0xff000000 : style == 0 ? th.onAccent : style == 1 ? th.softText : th.ink;
        text(left, x + 18, y + h / 2 + 4.5, 13, fg, style != 2, 0, w - 160);
        text(right, x + w - 18, y + h / 2 + 4.5, 13, fg, true, 2, 130);
        if (r != null) hit(x, y, w, h, GameView.S_NAV, r);
    }

    private static int indexOf(int[] a, int v) { for (int i = 0; i < a.length; i++) if (a[i] == v) return i; return 0; }

    /** Усиление группы школой, афишей недели или солистом. */
    private String groupNote() {
        double m = e.schoolMult(page) * (page == e.weekGroup ? 1.5 : 1) * (e.buff[Economy.B_GROUP] > 0 && page == e.buffGroup ? 3 : 1);
        return m == 1 ? "" : " · сейчас группа ×" + GameView.fmtMult(m);
    }

    private String subtitle() {
        switch (page) {
            case 6: return "Общий уровень " + e.total() + " · бонус ×" + String.format(Locale.US, "%.2f", e.perkBonus()).replace('.', ',');
            case 7: return "Куплено " + countAuto() + " из " + Economy.COUNT;
            case 8: return Integer.bitCount(e.figDone) + " из 5 собрано";
            case 9: return e.achDoneCount() + " из " + Content.ACH_COUNT + " получено · доход +" + e.achPercent() + "%";
            case 10: return "Бонус ×" + GameView.fmtMult(e.prestigeMult()) + " · получено " + e.prestige;
            case 11: { int used = 0; for (int k = 0; k < e.slots(); k++) if (e.equip[k] >= 0) used++; return used + " из " + e.slots() + " слотов занято"; }
            case Content.P_WORLD: return "Школа забега, миры, самоцветы, питомцы, главы и гардероб шара";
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


    // ======================================================================== Windows 95: окно игры на рабочем столе
    private int backPage = 0, gamePage = 0, menuOpen = -1, setTab = 0, deskSel = -1;
    private boolean startOpen = false;
    private final java.util.ArrayList<Integer> nav = new java.util.ArrayList<>();
    private int navI = -1;
    private double clipL = 0, clipR = 0, sbX = -1;
    private double[] menuX = new double[6];
    private double menuY = 0;
    private boolean mono = false;
    private static final String[] MONTHS = {"янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"};
    private static final String[] MONTHS_G = {"января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"};
    private static final String[] ROMAN = {"I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"};
    private static final String[] MENU_NAMES = {"Файл", "Правка", "Вид", "Развитие", "Сервис", "Справка"};
    private static final String[] SEASON_LONG = {"Классическая бирюзовая", "Зима · Новый год", "Весна", "Лето", "Осень", "Хэллоуин"};
    private static final String[] SEASON_DATES = {"круглый год", "1 декабря — 10 января", "1 марта — 31 мая", "1 июня — 31 августа", "1 сентября — 30 ноября", "25 — 31 октября"};
    private static final String[] SEASON_TITLE = {"", " · Новый год", " · Весна", " · Лето", " · Осень", " · Хэллоуин"};
    private static final int[][] BALL_ROWS = {{1}, {2}, {1, 2}, {2, 2}, {2, 1, 2}, {3, 3}, {3, 1, 3}, {3, 2, 3}, {3, 3, 3}, {4, 2, 4}};

    private String dayLabel(long day) {
        java.time.LocalDate d = java.time.LocalDate.ofEpochDay(day);
        return d.getDayOfMonth() + " " + MONTHS[d.getMonthValue() - 1];
    }

    private void navBack() { if (nav.isEmpty()) return; if (navI > 0) { navI--; page = nav.get(navI); act.sfx(GameView.S_NAV); } }
    private void navFwd() { if (navI >= 0 && navI < nav.size() - 1) { navI++; page = nav.get(navI); act.sfx(GameView.S_NAV); } }
    private void closeSettings() { page = backPage; act.sfx(GameView.S_NAV); }

    private void line1(double x, double y, double w, int color) { snap(x, y, w, px(), color); }

    private void etchedH(double x, double y, double w) { snap(x, y, w, px(), 0xff808080); snap(x, y + px(), w, px(), 0xffFFFFFF); }
    private void etchedV(double x, double y, double h) { snap(x, y, px(), h, 0xff808080); snap(x + px(), y, px(), h, 0xffFFFFFF); }

    /** Рамка-группа с подписью: Деньги, Доход, За всё время… */
    private void groupBox95(double x, double y, double w, double h, String title) {
        double u = px();
        double ty0 = y + 7;
        snap(x + u, ty0 + u, w - u, u, 0xffFFFFFF); snap(x + u, ty0 + u, u, h - 7 - u, 0xffFFFFFF);
        snap(x + u, y + h - u, w - u, u, 0xffFFFFFF); snap(x + w - u, ty0 + u, u, h - 7 - u, 0xffFFFFFF);
        snap(x, ty0, w - u, u, 0xff808080); snap(x, ty0, u, h - 7, 0xff808080);
        snap(x, y + h - 2 * u, w - u, u, 0xff808080); snap(x + w - 2 * u, ty0, u, h - 7 - u, 0xff808080);
        double tw = textW(title, 12.5 * sh.fs, false);
        snap(x + 8, y, tw + 8, 14, 0xffC0C0C0);
        text(title, x + 12, y + 12, 12.5, 0xff000000, false, 0, w - 24);
    }

    private void gradBar(double x, double y, double w, double h) {
        Object aa = g.getRenderingHint(RenderingHints.KEY_ANTIALIASING);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_OFF);
        g.setPaint(new GradientPaint((float) x, (float) y, c(th.titleA), (float) (x + w), (float) y, c(th.titleB)));
        g.fill(new Rectangle2D.Double(x, y, w, h));
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, aa);
    }

    private void ballAt(double cx, double cy, double r, int kind, int color) {
        if (kind == 0 || kind == 5) {
            int col = kind == 5 ? 0xff6A2BD0 : color;
            disc(cx, cy, r, 0xff0A0A0A); disc(cx, cy, r - 1.1, col);
            disc(cx - r * 0.30, cy - r * 0.32, r * 0.28, 0xffFFFFFF);
            g.setColor(c(Theme.alpha(0xff000000, 0.28f)));
            g.fill(new java.awt.geom.Arc2D.Double(cx - r + 1.1, cy - r + 1.1, 2 * r - 2.2, 2 * r - 2.2, 200, 140, java.awt.geom.Arc2D.CHORD));
            return;
        }
        int n = kind + 2;   // 1 -> 3 сторон, 2 -> 4, 3 -> 5, 4 -> 6
        double rot = kind == 2 ? Math.PI / 4 : -Math.PI / 2;
        Path2D.Double p = new Path2D.Double();
        for (int i = 0; i < n; i++) {
            double a = rot + i * 2 * Math.PI / n;
            double x = cx + r * 1.08 * Math.cos(a), y = cy + r * 1.08 * Math.sin(a) + (kind == 1 ? r * 0.12 : 0);
            if (i == 0) p.moveTo(x, y); else p.lineTo(x, y);
        }
        p.closePath();
        g.setColor(c(color)); g.fill(p);
        g.setColor(c(0xff0A0A0A)); g.setStroke(new BasicStroke(1.3f)); g.draw(p);
    }

    /** Значок способности: n шаров/фигур в клетке (расклад как на макете). */
    private void ballTile(double x, double y, double size, int kind, int n) {
        sunken(x, y, size, size, 0xffFFFFFF);
        int[] rows = BALL_ROWS[Math.max(1, Math.min(10, n)) - 1];
        int m = 0; for (int v : rows) m = Math.max(m, v);
        double cell = (size - 8) / Math.max(m, rows.length) * (rows.length == 1 && m == 1 ? 0.6 : 1);
        double r = cell * 0.46;
        double y0 = y + (size - rows.length * cell) / 2;
        for (int k = 0; k < rows.length; k++) {
            for (int q = 0; q < rows[k]; q++) {
                double cx = x + size / 2 + (q - (rows[k] - 1) / 2.0) * cell;
                ballAt(cx, y0 + (k + 0.5) * cell, r, kind, th.ball);
            }
        }
        if (holidayOn) holidayMark(x + 1, y + 1);
    }

    private boolean holidayOn;

    private void holidayMark(double x, double y) {
        switch (th.season) {
            case 1: {   // колпак с помпоном
                Path2D.Double hat = new Path2D.Double(); hat.moveTo(x, y + 10); hat.lineTo(x + 12, y + 10); hat.lineTo(x + 8, y + 1); hat.closePath();
                g.setColor(c(0xffD02020)); g.fill(hat);
                snap(x - 1, y + 9, 14, 3, 0xffFFFFFF); disc(x + 8.5, y + 1, 2.4, 0xffFFFFFF); break;
            }
            case 2: for (int i = 0; i < 4; i++) disc(x + 6 + 3.2 * Math.cos(i * Math.PI / 2), y + 6 + 3.2 * Math.sin(i * Math.PI / 2), 2.6, 0xffFF70B0); disc(x + 6, y + 6, 2, 0xffFFE040); break;
            case 3: { g.setColor(c(0xffE8A000)); g.setStroke(new BasicStroke(1.2f)); for (int i = 0; i < 8; i++) g.draw(new Line2D.Double(x + 6 + 3.6 * Math.cos(i * Math.PI / 4), y + 6 + 3.6 * Math.sin(i * Math.PI / 4), x + 6 + 6 * Math.cos(i * Math.PI / 4), y + 6 + 6 * Math.sin(i * Math.PI / 4))); disc(x + 6, y + 6, 3.4, 0xffFFD020); break; }
            case 4: { Path2D.Double lf = new Path2D.Double(); lf.moveTo(x + 6, y); lf.lineTo(x + 12, y + 6); lf.lineTo(x + 6, y + 12); lf.lineTo(x, y + 6); lf.closePath(); g.setColor(c(0xffC85010)); g.fill(lf); snap(x + 5.5, y + 5, 1.3, 8, 0xff602000); break; }
            case 5: disc(x + 6, y + 7, 5.4, 0xffF07010); snap(x + 5.2, y - 1, 1.8, 3, 0xff208020); snap(x + 3.2, y + 5, 1.8, 1.8, 0xff000000); snap(x + 7.2, y + 5, 1.8, 1.8, 0xff000000); snap(x + 4, y + 8.5, 4, 1.2, 0xff000000); break;
            default: break;
        }
    }

    private int lcdCol() { return th.season == 1 ? 0xffFF4040 : th.season == 5 ? 0xffFF9020 : 0xff3CFF3C; }
    private int lcdDim() { return th.season == 1 ? 0xff8A1818 : th.season == 5 ? 0xff80480E : 0xff108A10; }

    private void monoText(String t, double x, double y, double size, int color, int align, double maxW) {
        mono = true; text(t, x, y, size, color, true, align, maxW); mono = false;
    }

    // ---------- рабочий стол
    private void deskIcon(int k, double cx, double y, String l1, String l2, Runnable r) {
        boolean sel = deskSel == k;
        double x = cx - 18;
        switch (k) {
            case 0:   // монитор
                snap(x + 2, y + 2, 32, 24, 0xff0A0A0A); snap(x + 4, y + 4, 28, 20, 0xffC0C0C0); snap(x + 6, y + 6, 24, 16, th.season == 0 ? 0xff30C0C0 : 0xffA0D0D0);
                snap(x + 14, y + 26, 8, 4, 0xff0A0A0A); snap(x + 8, y + 30, 20, 3, 0xff0A0A0A); snap(x + 9, y + 30.5, 18, 1.5, 0xffC0C0C0); break;
            case 1:   // папка
                snap(x + 1, y + 6, 14, 5, 0xff0A0A0A); snap(x + 1, y + 10, 34, 22, 0xff0A0A0A); snap(x + 2.5, y + 7.5, 11, 3, 0xffFFFF40); snap(x + 2.5, y + 11.5, 31, 19, 0xffFFFF40); break;
            default:  // корзина
                snap(x + 5, y + 8, 26, 3, 0xff0A0A0A); snap(x + 13, y + 4, 10, 4, 0xff0A0A0A);
                Path2D.Double b = new Path2D.Double(); b.moveTo(x + 7, y + 11); b.lineTo(x + 29, y + 11); b.lineTo(x + 27, y + 32); b.lineTo(x + 9, y + 32); b.closePath();
                g.setColor(c(0xff0A0A0A)); g.fill(b); g.setColor(c(0xffC0C0C0)); g.fill(new Rectangle2D.Double(x + 10, y + 12, 16, 19));
                for (int i = 0; i < 4; i++) snap(x + 12 + i * 4, y + 13, 1.2, 17, 0xff808080);
        }
        double lw = Math.max(textW(l1, 12.5 * sh.fs, false), l2 == null ? 0 : textW(l2, 12.5 * sh.fs, false)) + 8;
        if (sel) snap(cx - lw / 2, y + 38, lw, l2 == null ? 18 : 33, 0xff000080);
        text(l1, cx, y + 52, 12.5, 0xffFFFFFF, false, 1, 90);
        if (l2 != null) text(l2, cx, y + 67, 12.5, 0xffFFFFFF, false, 1, 90);
        hit(cx - 46, y - 2, 92, 74, GameView.S_TAP, () -> { deskSel = k; r.run(); });
    }

    // ---------- главный кадр
    private void drawRetro() {
        int savePage = page;
        boolean dlg = page == P_SETTINGS;
        if (dlg) page = backPage;
        if (page <= Content.P_WORLD) gamePage = page;
        holidayOn = prefs.getBoolean("holiday", false);
        snap(0, 0, W, HB, th.desk);
        if (W >= 1000) {
            deskIcon(0, 58, 18, "Мой", "компьютер", () -> goPage(P_SETTINGS));
            deskIcon(1, 58, 118, "Архив", null, () -> goPage(P_STATS));
            deskIcon(2, 58, 218, "Корзина", null, () -> toast("Корзина пуста"));
        }
        drawSnow();
        drawGameWindow();
        page = savePage;
        if (dlg) drawSettingsDialog();
        drawTaskbar95();
        if (menuOpen >= 0 && !dlg) drawMenuPopup();
        if (startOpen) drawStartMenu();
    }

    private void tbButton(double x, double y, double w, double h, String label, String glyph, boolean enabled, boolean sunk, Runnable r) {
        if (sunk) sunken(x, y, w, h, 0xffE0E0E0); else raised(x, y, w, h);
        double gx = x + 10;
        if (glyph != null) { drawGlyph(glyph, gx, y + h / 2, enabled); gx += 22; }
        int col = enabled ? 0xff000000 : 0xff808080;
        if (!enabled) text(label, gx + 1, y + h / 2 + 5.5, 12.5, 0xffFFFFFF, false, 0, w - (gx - x) - 6);
        text(label, gx, y + h / 2 + 4.5, 12.5, col, sunk, 0, w - (gx - x) - 6);
        if (enabled && r != null) hit(x, y, w, h, GameView.S_TAP, r);
    }

    private void drawGlyph(String k, double x, double cy, boolean on) {
        switch (k) {
            case "back": case "fwd": {
                boolean b = k.equals("back");
                Path2D.Double p = new Path2D.Double();
                if (b) { p.moveTo(x, cy); p.lineTo(x + 8, cy - 7); p.lineTo(x + 8, cy - 3); p.lineTo(x + 15, cy - 3); p.lineTo(x + 15, cy + 3); p.lineTo(x + 8, cy + 3); p.lineTo(x + 8, cy + 7); }
                else { p.moveTo(x + 15, cy); p.lineTo(x + 7, cy - 7); p.lineTo(x + 7, cy - 3); p.lineTo(x, cy - 3); p.lineTo(x, cy + 3); p.lineTo(x + 7, cy + 3); p.lineTo(x + 7, cy + 7); }
                p.closePath();
                g.setColor(c(on ? 0xff008000 : 0xff808080)); g.fill(p); g.setColor(c(0xff0A0A0A)); g.setStroke(new BasicStroke(1f)); g.draw(p); break;
            }
            case "gift":
                snap(x, cy - 3, 14, 10, 0xffD01010); snap(x, cy - 6, 14, 4, 0xffD01010); snap(x + 6, cy - 6, 2.5, 13, 0xffFFE040);
                snap(x, cy - 3, 14, 1, 0xff600000); break;
            case "cloud":
                g.setColor(c(0xffFFFFFF)); g.fill(new Ellipse2D.Double(x, cy - 2, 9, 8)); g.fill(new Ellipse2D.Double(x + 4, cy - 6, 9, 9)); g.fill(new Ellipse2D.Double(x + 8, cy - 2, 9, 8));
                g.setColor(c(0xff0A0A0A)); g.setStroke(new BasicStroke(1f));
                g.draw(new Ellipse2D.Double(x, cy - 2, 9, 8)); g.draw(new Ellipse2D.Double(x + 4, cy - 6, 9, 9)); g.draw(new Ellipse2D.Double(x + 8, cy - 2, 9, 8));
                g.setColor(c(0xffFFFFFF)); g.fill(new Rectangle2D.Double(x + 3, cy - 1, 11, 6)); break;
            case "copy":
                snap(x, cy - 7, 10, 12, 0xff0A0A0A); snap(x + 1, cy - 6, 8, 10, 0xffFFFFFF); snap(x + 4, cy - 3, 10, 12, 0xff0A0A0A); snap(x + 5, cy - 2, 8, 10, 0xffFFFFFF); break;
            default: break;
        }
    }

    private void drawGameWindow() {
        boolean wide = W >= 1000, stats = page == P_STATS;
        double wx = wide ? 118 : 6, wy = wide ? 24 : 6, wr = W - (wide ? 40 : 6), wb = HB - (wide ? 11 : 6);
        double ww = wr - wx, wh = wb - wy;
        raised(wx, wy, ww, wh);
        double ix = wx + 4, iw = ww - 8, t0 = wy + 4;
        // --- заголовок
        gradBar(ix, t0, iw, 28);
        if (stats) { snap(ix + 6, t0 + 13, 3, 9, 0xffFF2020); snap(ix + 10, t0 + 8, 3, 14, 0xff2020FF); snap(ix + 14, t0 + 11, 3, 11, 0xffFFE040); }
        else { snap(ix + 5, t0 + 6, 16, 16, 0xffFFFFFF); ballAt(ix + 13, t0 + 14, 6.5, 0, e.skin == 0 ? th.ball : Content.SKIN_COLOR[e.skin]); for (float[] poly : World.glyph(e.skin)) fillPoly(poly, ix + 13, t0 + 14, 4.2, 0xffFFFFFF); }
        String title = stats ? "Статистика — Клик" : "Клик — " + TITLES[page] + SEASON_TITLE[th.season];
        text(title, ix + 30, t0 + 19, 13.5, 0xffFFFFFF, true, 0, iw - 140);
        double cbx = ix + iw - 26, mbx = cbx - 24, nbx = mbx - 22, bty = t0 + 4;
        raised(nbx, bty, 22, 20); raised(mbx, bty, 22, 20); raised(cbx, bty, 22, 20);
        snap(nbx + 6, bty + 14, 8, 2.4, 0xff0A0A0A);
        snap(mbx + 5, bty + 4.5, 11, 11, 0xff0A0A0A); snap(mbx + 6.5, bty + 7.5, 8, 6.5, 0xffC0C0C0); snap(mbx + 5, bty + 4.5, 11, 2.4, 0xff0A0A0A);
        g.setColor(c(0xff0A0A0A)); g.setStroke(new BasicStroke(1.8f));
        g.draw(new Line2D.Double(cbx + 6, bty + 5, cbx + 15, bty + 14)); g.draw(new Line2D.Double(cbx + 15, bty + 5, cbx + 6, bty + 14));
        hit(nbx, bty, 22, 20, GameView.S_TAP, act::toMini); hit(cbx, bty, 22, 20, GameView.S_TAP, act::toMini);
        double yy = t0 + 28;
        if (th.season == 1) { drawGarland(ix, yy, iw); yy += 15; }
        // --- меню
        menuY = yy;
        int[] ids = stats ? new int[]{0, 1, 2, 5} : new int[]{0, 1, 2, 3, 4, 5};
        double mxp = ix + 6;
        for (int k = 0; k < ids.length; k++) {
            int id = ids[k];
            double mw = textW(MENU_NAMES[id], 13 * sh.fs, false) + 18;
            menuX[id] = mxp;
            boolean open = menuOpen == id;
            if (open) snap(mxp, yy + 2, mw, 22, 0xff000080);
            text(MENU_NAMES[id], mxp + 9, yy + 18, 13, open ? 0xffFFFFFF : 0xff000000, false, 0, mw);
            final int mid = id;
            hit(mxp, yy + 2, mw, 22, GameView.S_TAP, () -> menuOpen = menuOpen == mid ? -1 : mid);
            mxp += mw;
        }
        if (!stats) for (int k = 0; k < 3; k++) if (e.petOpen(k)) drawPetHit(k, ix + iw - 110 + k * 34, yy + 14);
        etchedH(ix, yy + 26, iw);
        // --- панель инструментов
        double tb = yy + 28, bh = 34, by1 = tb + 4;
        if (stats) drawStatsToolbar(ix, by1, bh, iw); else drawToolbar(ix, by1, bh, iw);
        etchedH(ix, tb + 42, iw);
        double body = tb + 48, sy = wy + wh - 4 - 26, bb = sy - 6;
        // --- строка состояния
        drawStatusBar(ix, sy, iw, stats);
        if (stats) { drawRetroStats(ix + 4, body, iw - 8, bb - body); return; }
        // --- дерево слева
        double tw = Math.min(248, iw * 0.22);
        drawTree(ix + 4, body, tw, bb - body);
        double pxl = ix + 4 + tw + 8, pw = ix + iw - 4 - pxl;
        // --- деньги и доход
        double gh = 82, incW = Math.min(250, pw * 0.34);
        groupBox95(pxl, body, pw - incW - 8, gh, "Деньги");
        sunken(pxl + 8, body + 20, pw - incW - 24, 54, 0xff000000);
        monoText(GameView.fmt(e.money), pxl + pw - incW - 8 - 14, body + 58, 31, lcdCol(), 2, pw - incW - 60);
        groupBox95(pxl + pw - incW, body, incW, gh, "Доход");
        sunken(pxl + pw - incW + 8, body + 20, incW - 16, 54, 0xff000000);
        monoText("+" + GameView.fmt(e.income()) + " /с", pxl + pw - 22, body + 56, 20, lcdCol(), 2, incW - 40);
        double cTop = body + gh + 8;
        retroPage(pxl, cTop, pw, bb);
    }

    private void drawGarland(double x, double y, double w) {
        int[] cols = {0xffE02020, 0xffF0D020, 0xff30B0F0, 0xff30D050};
        snap(x, y, w, 2, 0xff0A0A0A);
        int k = 0;
        for (double bx = x + 1; bx + 10 < x + w; bx += 12.4, k++) {
            boolean lit = ((now / 600) + k) % 4 != 0;
            int col = cols[k % 4];
            int shown = lit ? col : Theme.mix(col, 0xff202020, 0.55f);
            g.setColor(c(0xff0A0A0A)); g.fill(new RoundRectangle2D.Double(bx, y + 1, 11, 14, 8, 8));
            g.setColor(c(shown)); g.fill(new RoundRectangle2D.Double(bx + 1, y + 2, 9, 12, 7, 7));
            g.setColor(c(Theme.alpha(0xffFFFFFF, lit ? 0.7f : 0.25f))); g.fill(new Ellipse2D.Double(bx + 2.5, y + 4, 2.5, 3.5));
        }
    }

    private void drawToolbar(double ix, double by1, double bh, double iw) {
        double cx = ix + 6;
        tbButton(cx, by1, 96, bh, "Назад", "back", navI > 0, false, this::navBack); cx += 100;
        tbButton(cx, by1, 100, bh, "Вперёд", "fwd", navI >= 0 && navI < nav.size() - 1, false, this::navFwd); cx += 108;
        etchedV(cx, by1 - 2, bh + 4); cx += 12;
        boolean abil = page <= 5 && !(page == 5 && !e.darkOpen());
        if (abil) {
            text("Покупать:", cx, by1 + bh / 2 + 4.5, 12.5, 0xff000000, false, 0, 90); cx += 72;
            for (int k = 0; k < MODE_NAMES.length; k++) {
                final int kk = k;
                boolean on = indexOf(MODES, mode) == k;
                double bw = k == 3 ? 56 : 46;
                if (on) sunken(cx, by1, bw, bh, 0xffE0E0E0); else raised(cx, by1, bw, bh);
                text(MODE_NAMES[k], cx + bw / 2, by1 + bh / 2 + 4.5, 12.5, 0xff000000, on, 1, bw - 4);
                hit(cx, by1, bw, bh, GameView.S_SWITCH, () -> mode = MODES[kk]);
                cx += bw + 3;
            }
        }
        double rx = ix + iw - 6;
        rx -= 108; tbButton(rx, by1, 108, bh, "Облако", "cloud", true, false, () -> { if (act.keep.signedIn()) act.keep.cloudSaveManual(); else goPage(P_SETTINGS); setTab = 3; });
        rx -= 152; boolean gift = e.dailyDay(GameView.todayNumber()) != 0;
        tbButton(rx, by1, 144, bh, "Подарок дня", "gift", gift, false, () -> openOverlay(OV_DAILY));
    }

    private void drawStatsToolbar(double ix, double by1, double bh, double iw) {
        double cx = ix + 6;
        tbButton(cx, by1, 116, bh, "Обновить", "cloud", true, false, () -> { act.stats.save(prefs); toast("Статистика обновлена"); }); cx += 122;
        tbButton(cx, by1, 170, bh, "Копировать в буфер", "copy", true, false, this::copyStats); cx += 184;
        etchedV(cx - 8, by1 - 2, bh + 4);
        text("Период:", cx, by1 + bh / 2 + 4.5, 12.5, 0xff000000, false, 0, 70); cx += 58;
        String[] pl = {"7 дней", "30 дней", "Всё время"};
        double[] pwid = {78, 86, 104};
        for (int k = 0; k < 3; k++) {
            final int kk = k;
            boolean on = statsPeriod == k;
            if (on) sunken(cx, by1, pwid[k], bh, 0xffE0E0E0); else raised(cx, by1, pwid[k], bh);
            text(pl[k], cx + pwid[k] / 2, by1 + bh / 2 + 4.5, 12.5, 0xff000000, on, 1, pwid[k] - 4);
            hit(cx, by1, pwid[k], bh, GameView.S_SWITCH, () -> { statsPeriod = kk; scroll[P_STATS] = 0; });
            cx += pwid[k] + 3;
        }
    }

    private void copyStats() {
        Stats st = act.stats;
        StringBuilder sb = new StringBuilder("Клик — статистика\n");
        sb.append("Заработано: ").append(GameView.fmt(st.totalEarned)).append('\n');
        sb.append("Время в игре: ").append(GameView.fmtTime(st.playSeconds)).append('\n');
        sb.append("Престижей: ").append(e.prestige).append('\n');
        sb.append("Максимум дохода: ").append(GameView.fmt(Math.max(e.history.maxIncome, e.income()))).append(" /с\n\nДата\tПокупок\tЗаработано\tМакс. доход /с\tСобытие\n");
        java.util.ArrayList<Stats.Day> l = new java.util.ArrayList<>(st.days);
        java.util.Collections.sort(l, (a, b) -> Long.compare(b.day, a.day));
        for (Stats.Day d : l) sb.append(dayLabel(d.day)).append('\t').append(d.buys).append('\t').append(GameView.fmt(d.earned)).append('\t').append(GameView.fmt(d.maxInc)).append('\t').append(d.event).append('\n');
        try { java.awt.Toolkit.getDefaultToolkit().getSystemClipboard().setContents(new java.awt.datatransfer.StringSelection(sb.toString()), null); toast("Скопировано в буфер обмена"); }
        catch (Throwable t) { toast("Не удалось скопировать"); }
    }

    private void statusPanel(double x, double y, double w, double h, String t) {
        snap(x, y, w, h, 0xffC0C0C0);
        snap(x, y, w, px(), 0xff808080); snap(x, y, px(), h, 0xff808080);
        snap(x, y + h - px(), w, px(), 0xffFFFFFF); snap(x + w - px(), y, px(), h, 0xffFFFFFF);
        text(t, x + 8, y + h / 2 + 4.5, 12, 0xff000000, false, 0, w - 14);
    }

    private void drawStatusBar(double ix, double sy, double iw, boolean stats) {
        double x = ix + 4, w = iw - 8, h = 26;
        if (stats) {
            double w2 = Math.min(420, w * 0.4);
            statusPanel(x, sy, w - w2 - 3, h, "Данные за " + (statsPeriod == 0 ? "7 дней" : statsPeriod == 1 ? "30 дней" : "всё время") + " · обновлено в " + new java.text.SimpleDateFormat("HH:mm").format(new java.util.Date()));
            statusPanel(x + w - w2, sy, w2, h, "Данные хранятся на этом компьютере");
            return;
        }
        double w4 = 130, w3 = 200, w2 = Math.min(360, w * 0.3), w1 = w - w2 - w3 - w4 - 9;
        String cloud = act.keep.signedIn() ? (sh.cloudLine.isEmpty() ? "Облако включено" : sh.cloudLine) : "Облако не подключено";
        int nf = -1; for (int f = 0; f < 5; f++) if (!e.figDone(f)) { nf = f; break; }
        String fig = nf < 0 ? "Все фигуры собраны" : "Следующая фигура: " + Content.FIG_NAMES[nf] + ", " + e.figCount(nf) + " из 10";
        statusPanel(x, sy, w1, h, "Готово. " + cloud);
        statusPanel(x + w1 + 3, sy, w2, h, fig);
        statusPanel(x + w1 + w2 + 6, sy, w3, h, "Подарок дня: " + (e.dailyDay(GameView.todayNumber()) != 0 ? "ждёт вас" : "получен"));
        statusPanel(x + w1 + w2 + w3 + 9, sy, w4, h, "Версия " + act.versionName().split(" ")[0].replace("-alpha", ""));
    }

    // ---------- дерево разделов
    private void treeFolder(double x, double y, String name) {
        snap(x + 8, y + 7, 7, 3, 0xff0A0A0A); snap(x + 8, y + 9, 17, 12, 0xff0A0A0A); snap(x + 9, y + 10, 15, 10, 0xffFFFF80); snap(x + 12, y + 13, 14, 8, 0xffFFFF00);
        text(name, x + 34, y + 19, 13, 0xff000000, true, 0, 190);
    }

    private void treeItem(double x, double y, double w, String label, String icon, int badge, boolean on, boolean dim, Runnable r) {
        double h = 26;
        boolean hv = hover(x, y, w, h);
        if (on) snap(x + 2, y, w - 4, h, 0xff000080);
        if (on) snap(x + 26, y + 3, 20, 20, 0xffFFFFFF);
        Composite oc = g.getComposite();
        if (dim) g.setComposite(AlphaComposite.getInstance(AlphaComposite.SRC_OVER, 0.5f));
        icon(icon, x + 28, y + 5, 16);
        g.setComposite(oc);
        text(label, x + 54, y + 18, 13, on ? 0xffFFFFFF : dim ? 0xff808080 : 0xff000000, false, 0, w - 86);
        if (badge != 0) { snap(x + w - 24, y + 7, 12, 12, 0xffFFFFFF); snap(x + w - 23, y + 8, 10, 10, badge == 2 ? 0xffFF0000 : 0xff2020F0); }
        if (hv && !on) ring(x + 3, y, w - 6, h, 0, 1, 0xff808080);
        hit(x, y, w, h, GameView.S_NAV, r);
    }

    private void drawTree(double x, double y, double w, double h) {
        sunken(x, y, w, h, 0xffFFFFFF);
        double cy = y + 6;
        for (int grp = 0; grp < 2; grp++) {
            treeFolder(x, cy, grp == 0 ? "Способности" : "Развитие"); cy += 26;
            for (int k = 0; k < (grp == 0 ? 6 : 7); k++) {
                final int pg = grp * 6 + k;
                boolean lock = pg == 5 && !e.darkOpen(), closed = !e.pageOpen(pg);
                treeItem(x, cy, w, closed ? "? ? ?" : lock ? "Тьма (закрыто)" : NAV_SHORT[pg], NAV_ICON[pg], badge(pg), page == pg, lock || closed, () -> goPage(pg));
                cy += 26;
            }
            cy += 4;
        }
        treeFolder(x, cy, "Программа"); cy += 26;
        treeItem(x, cy, w, "Статистика", "stats", 0, page == P_STATS, false, () -> goPage(P_STATS)); cy += 26;
        treeItem(x, cy, w, "Настройки", "settings", 0, page == P_SETTINGS, false, () -> goPage(P_SETTINGS));
    }

    // ---------- содержимое справа
    private void retroPage(double x, double top, double w, double bottom) {
        drawStrip(x, bottom - 30, w, 30); bottom -= 38;
        clipL = x; clipR = x + w; sbX = x + w - 6;
        boolean abil = page <= 5;
        double cTop = top;
        if (page == 7) {
            for (int gI = 0; gI < 5; gI++) {
                final int gg = gI;
                double cx = x + gI * 46;
                if (autoGroup == gI) sunken(cx, top, 42, 34, 0xffE0E0E0); else raised(cx, top, 42, 34);
                Icons.draw(g, NAV_ICON[gI], cx + 9, top + 6, 22, false);
                if (canBuyAuto(gI)) drawDot(cx + 36, top + 6, 1);
                hit(cx, top, 42, 34, GameView.S_TAP, () -> autoGroup = gg);
            }
            text("Купленное автоулучшение само докупает уровни способности", x + w, top + 22, 12, 0xff000000, false, 2, w - 260);
            cTop = top + 42;
        } else if (page == 10) {
            seg(x, top, new String[]{"Путь", "Магазин"}, 96, prestSub, i -> { prestSub = i; scroll[10] = 0; });
            if (e.canPrestige()) drawDot(x + 3 + 96 - 10, top + 9, 2);
            if (canBuyShop()) drawDot(x + 3 + 192 - 10, top + 9, 1);
            text("Очков престижа: " + e.pts, x + w, top + 22, 12.5, 0xff000000, true, 2, 300);
            cTop = top + 44;
        }
        else if (page == Content.P_WORLD) {
            drawWorldTabs(x, top, w);
            cTop = top + 42;
        }
        double end;
        if (abil && !(page == 5 && !e.darkOpen())) { retroList(page, false, page == 5, x, cTop, w, bottom); return; }
        if (page == 7) { retroList(autoGroup, true, false, x, cTop, w, bottom); return; }
        beginScroll2(cTop, bottom, x, x + w, 0);
        double cx = x + 2, cw = w - 14;
        switch (page) {
            case 6: end = drawPerks(cx, cTop, cw, bottom); break;
            case 8: end = drawFigures(cx, cTop, cw, bottom); break;
            case 9: end = drawAchievements(cx, cTop, cw, bottom); break;
            case 10: end = prestSub == 1 ? drawShop(cx, cTop, cw, bottom) : drawPrestige(cx, cTop, cw, bottom); break;
            case 11: end = drawRelics(cx, cTop, cw, bottom); break;
            case Content.P_WORLD: end = drawWorld(cx, cTop, cw, bottom); break;
            default: end = drawLocked(cx, cTop, cw);
        }
        endScroll(end, bottom);
    }

    private void retroList(int group, boolean auto, boolean dark, double x, double y, double w, double bottom) {
        sunken(x, y, w, bottom - y, 0xffFFFFFF);
        double hh = 26, c1 = w * 0.22, c2 = w * 0.54, c3 = w * 0.70;
        double[] ex = {0, c1, c2, c3, w - 4};
        String[] hd = {"Способность", "Прогресс до предела", "Доход", auto ? "Автоулучшение" : "Покупка"};
        for (int k = 0; k < 4; k++) {
            double hx = x + 2 + ex[k], hw = ex[k + 1] - ex[k];
            raised(hx, y + 2, hw, hh);
            text(hd[k], k == 2 ? hx + hw - 12 : hx + 12, y + 2 + hh / 2 + 4.5, 12.5, 0xff000000, true, k == 2 ? 2 : 0, hw - 20);
        }
        double rowsTop = y + 2 + hh, avail = bottom - 2 - rowsTop;
        double rowH = clamp(avail / 10, 44, 60);
        beginScroll2(rowsTop, bottom - 2, x + 2, x + w - 2, 0);
        for (int j = 0; j < 10; j++) retroRow(group * 10 + j, j, group, auto, dark, x, rowsTop + j * rowH, w, rowH, c1, c2, c3);
        endScroll(rowsTop + 10 * rowH, bottom - 2);
    }

    private void retroRow(final int i, int j, int group, boolean auto, boolean dark, double x, double y, double w, double h, double c1, double c2, double c3) {
        long fl = now - flash[i];
        if (fl < 500) snap(x + 2, y, w - 4, h, Theme.alpha(0xffFFFF80, 1f - fl / 500f));
        snap(x + 2, y + h - 1, w - 4, 1, 0xffDFDFDF);
        double ts = Math.min(46, h - 10), tx = x + 12, tyy = y + (h - ts) / 2;
        if (!e.abilityShown(i)) {
            sunken(tx, tyy, ts, ts, 0xffFFFFFF);
            text("?", tx + ts / 2, tyy + ts / 2 + 8, 24, 0xff808080, true, 1, 0);
            text("? ? ?", tx + ts + 10, y + h * 0.45, 13.5, 0xff808080, true, 0, c1 - ts - 24);
            text("Откроется после покупки предыдущей", tx + ts + 10, y + h * 0.72, 11.5, 0xff808080, false, 0, c2 - ts - 24);
            return;
        }
        ballTile(tx, tyy, ts, dark ? 5 : group, j + 1);
        String name = dark ? Content.DARK_NAMES[j] : GameView.abilityName(group, j + 1);
        int l = e.levels[i];
        double nx = tx + ts + 10;
        text(name, nx, y + h * 0.42, 13.5, 0xff000000, true, 0, c1 - ts - 24);
        int cp = e.cap(i);
        String sub = ROMAN[j] + " · ур. " + l + " / " + cp;
        if (dark && e.darkPenalty(j) > 0) sub += " · −" + e.darkPenalty(j) + "%";
        text(sub, nx, y + h * 0.72, 11.5, 0xff404040, false, 0, c1 - ts - 24);
        double bx = x + 2 + c1 + 12, bw = c2 - c1 - 24, barH = 20;
        segBar(bx, y + (h - barH) / 2, bw, barH, l / (double) cp, th.bar);
        mono = true; text("+" + GameView.fmt(e.rate(i)) + " /с", x + 2 + c3 - 12, y + h / 2 + 4.5, 12, 0xff000000, false, 2, c3 - c2 - 16); mono = false;
        double byx = x + 2 + c3 + 10, bwid = Math.min(170, w - c3 - 28), bhh = Math.min(40, h - 10), byy = y + (h - bhh) / 2;
        if (!auto) {
            final double[] q = e.quote(i, mode);
            boolean maxed = l >= cp, ok = !maxed && q[1] > 0 && q[0] <= e.money;
            if (!maxed && autoRuns(i)) {
                raised(byx, byy, bwid, bhh); ring(byx - 1, byy - 1, bwid + 2, bhh + 2, 0, 1, 0xff0A0A0A);
                sunken(byx + 10, byy + bhh / 2 - 7, 14, 14, 0xffFFFFFF); check(byx + 17, byy + bhh / 2, 0xff000000);
                text("Автоулучшение", byx + 32, byy + bhh / 2 + 4.5, 12, 0xff000000, true, 0, bwid - 38);
                return;
            }
            boolean hv = ok && hover(byx, byy, bwid, bhh);
            raised(byx, byy, bwid, bhh);
            int fg = ok ? 0xff000000 : 0xff808080;
            if (maxed) text("MAX", byx + bwid / 2, byy + bhh / 2 + 5, 14, 0xff000000, true, 1, bwid - 8);
            else {
                text("+" + Math.max(1, (int) q[1]) + " ур.", byx + bwid / 2, byy + bhh * 0.44, 13, fg, true, 1, bwid - 10);
                text(GameView.fmt(q[1] > 0 ? q[0] : e.price(i, l)), byx + bwid / 2, byy + bhh * 0.78, 11.5, fg, false, 1, bwid - 10);
            }
            if (hv) ring(byx + 4, byy + 4, bwid - 8, bhh - 8, 0, 1, 0xff808080);
            if (ok) hit(byx, byy, bwid, bhh, GameView.S_BUY, true, () -> { if (e.buy(i, mode)) { flash[i] = now; act.keep.changed(); } });
        } else {
            boolean owned = e.autoOwned[i];
            if (!owned) {
                double price = e.autoPrice(i);
                boolean ok = e.money >= price;
                raised(byx, byy, bwid, bhh);
                int fg = ok ? 0xff000000 : 0xff808080;
                text("Купить", byx + bwid / 2, byy + bhh * 0.44, 13, fg, true, 1, bwid - 10);
                text(GameView.fmt(price), byx + bwid / 2, byy + bhh * 0.78, 11.5, fg, false, 1, bwid - 10);
                if (ok) hit(byx, byy, bwid, bhh, GameView.S_BUY, () -> { if (e.buyAuto(i)) { flash[i] = now; act.keep.changed(); } });
            } else {
                boolean on = e.autoOn[i];
                if (on) sunken(byx, byy, bwid, bhh, 0xffE0E0E0); else raised(byx, byy, bwid, bhh);
                sunken(byx + 10, byy + bhh / 2 - 7, 14, 14, 0xffFFFFFF); if (on) check(byx + 17, byy + bhh / 2, 0xff000000);
                text(on ? "Включено" : "Выключено", byx + 32, byy + bhh / 2 + 4.5, 12, 0xff000000, on, 0, bwid - 38);
                hit(byx, byy, bwid, bhh, GameView.S_SWITCH, () -> { e.autoOn[i] = !e.autoOn[i]; act.keep.changed(); });
            }
        }
    }

    // ---------- статистика (по макету)
    private void rowsBox(double x, double y, double w, String title, String[][] rows, boolean gift) {
        double h = 26 + rows.length * 25 + (gift ? 26 : 0) + 8;
        groupBox95(x, y, w, h, title);
        for (int i = 0; i < rows.length; i++) {
            double ry = y + 26 + i * 25;
            text(rows[i][0], x + 12, ry + 14, 12.5, 0xff000000, false, 0, w * 0.55);
            text(rows[i][1], x + w - 12, ry + 14, 12.5, 0xff000000, true, 2, w * 0.5);
            if (i < rows.length - 1 || gift) { g.setColor(c(0xff808080)); for (double dx = x + 12; dx < x + w - 12; dx += 2) g.fill(new Rectangle2D.Double(dx, ry + 20, 1, 1)); }
        }
        if (gift) {
            double ry = y + 26 + rows.length * 25 + 4;
            drawGlyph("gift", x + 12, ry + 10, true);
            text(e.dailyDay(GameView.todayNumber()) != 0 ? "Подарок дня ждёт вас" : "Подарок дня получен", x + 34, ry + 14, 12.5, 0xff000000, false, 0, w - 46);
        }
    }

    private double boxH(int rows, boolean gift) { return 26 + rows * 25 + (gift ? 26 : 0) + 8; }

    private void drawRetroStats(double x, double y, double w, double h) {
        Stats st = act.stats;
        long today = GameView.todayNumber();
        double lw = Math.min(332, w * 0.31);
        Stats.Day best = st.best();
        double yy = y;
        String[][] a = {{"Заработано", GameView.fmt(e.history.totalEarned)}, {"Покупок", String.valueOf(e.buyCount)},
            {"Время в игре", e.playSeconds < 60 ? "меньше минуты" : GameView.fmtTime(e.playSeconds)}, {"Престижей", String.valueOf(e.prestige)}, {"Куплено уровней", String.valueOf(e.total())}};
        rowsBox(x, yy, lw, "За всё время", a, false); yy += boxH(5, false) + 8;
        String[][] b = {{"Лучший день", best == null || best.earned <= 0 ? "—" : dayLabel(best.day)}, {"Максимум дохода /с", GameView.fmt(Math.max(e.history.maxIncome, e.income()))},
            {"Принято гостей", String.valueOf(e.guestsMet)}, {"Открыто наград", e.achDoneCount() + " из " + Content.ACH_COUNT}};
        rowsBox(x, yy, lw, "Рекорды", b, false); yy += boxH(4, false) + 8;
        Stats.Day td = st.today0();
        String[][] c3 = {{"Покупок", String.valueOf(td.buys)}, {"Заработано", GameView.fmt(td.earned)}, {"Максимум дохода /с", GameView.fmt(Math.max(td.maxInc, e.income()))}};
        rowsBox(x, yy, lw, "Сегодня", c3, true);
        // --- график
        double rx = x + lw + 8, rw = w - lw - 8;
        double ch = clamp(h * 0.44, 190, 320);
        long start = statsPeriod == 0 ? today - 6 : statsPeriod == 1 ? today - 29 : today;
        java.util.ArrayList<Stats.Day> list = new java.util.ArrayList<>();
        for (Stats.Day d : st.days) if (d.day <= today) list.add(d);
        java.util.Collections.sort(list, (p1, p2) -> Long.compare(p1.day, p2.day));
        if (statsPeriod == 2 && !list.isEmpty()) start = Math.min(list.get(0).day, today - 6);
        java.util.ArrayList<Stats.Day> in = new java.util.ArrayList<>();
        for (Stats.Day d : list) if (d.day >= start) in.add(d);
        groupBox95(rx, y, rw, ch, "Доход в секунду, " + (statsPeriod == 0 ? "последние 7 дней" : statsPeriod == 1 ? "последние 30 дней" : "за всё время"));
        double lx = rx + 12, labW = 64, px0 = lx + labW, py0 = y + 22, pw = rw - 24 - labW, ph = ch - 22 - 30;
        sunken(px0, py0, pw, ph, 0xff000000);
        double mxv = 1; for (Stats.Day d : in) mxv = Math.max(mxv, d.maxInc);
        int gridC = th.season == 1 ? 0xff4A1010 : 0xff0A4A0A;
        for (int k = 0; k <= 4; k++) {
            double gy = py0 + 3 + (ph - 6) * k / 4.0;
            snap(px0 + 2, gy, pw - 4, px(), gridC);
            text(GameView.fmt(mxv * (4 - k) / 4.0).replace("0 ", "0 "), lx + labW - 8, gy + 4, 11.5, 0xff000000, false, 2, labW - 6);
        }
        double span = Math.max(1, today - start);
        for (int k = 0; k <= 12; k++) snap(px0 + 3 + (pw - 6) * k / 12.0, py0 + 2, px(), ph - 4, gridC);
        double ix0 = px0 + 3, iw0 = pw - 6, iy0 = py0 + 3, ih0 = ph - 6;
        if (in.isEmpty()) text("История начнётся с сегодняшнего дня", px0 + pw / 2, py0 + ph / 2, 13, lcdCol(), false, 1, pw - 20);
        else {
            Path2D.Double line = new Path2D.Double(); boolean first = true;
            for (Stats.Day d : in) {
                double qx = ix0 + iw0 * ((d.day - start) / span), qy = iy0 + ih0 - ih0 * (d.maxInc / mxv);
                if (d.event.startsWith("Престиж")) {
                    g.setColor(c(0xffE02020)); g.setStroke(new BasicStroke(1f, BasicStroke.CAP_BUTT, BasicStroke.JOIN_MITER, 10f, new float[]{3f, 3f}, 0f));
                    g.draw(new Line2D.Double(qx, iy0, qx, iy0 + ih0));
                    text("Престиж", qx + 4, iy0 + 12, 11, 0xffFF4040, false, 0, 70);
                }
                if (first) { line.moveTo(qx, qy); first = false; } else line.lineTo(qx, qy);
            }
            g.setColor(c(lcdCol())); g.setStroke(new BasicStroke(2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND)); g.draw(line);
            if (in.size() == 1) { Stats.Day d = in.get(0); disc(ix0 + iw0 * ((d.day - start) / span), iy0 + ih0 - ih0 * (d.maxInc / mxv), 3, lcdCol()); }
        }
        for (int k = 0; k < 4; k++) {
            long dd = start + Math.round(span * k / 3.0);
            text(dayLabel(dd), px0 + 3 + (pw - 6) * k / 3.0, py0 + ph + 17, 11.5, 0xff000000, false, k == 0 ? 0 : k == 3 ? 2 : 1, 70);
        }
        // --- таблица
        double ty0 = y + ch + 8, th0 = h - ch - 8;
        sunken(rx, ty0, rw, th0, 0xffFFFFFF);
        double[] fr = {0, 0.128, 0.245, 0.426, 0.606, 1};
        String[] hd = {"Дата", "Покупок", "Заработано", "Макс. доход /с", "Событие"};
        for (int k = 0; k < 5; k++) {
            double hx = rx + 2 + (rw - 4) * fr[k], hw = (rw - 4) * (fr[k + 1] - fr[k]);
            raised(hx, ty0 + 2, hw, 26);
            text(hd[k], hx + 12, ty0 + 2 + 18, 12.5, 0xff000000, true, 0, hw - 16);
        }
        double rowsTop = ty0 + 28, rowH = 30;
        beginScroll2(rowsTop, ty0 + th0 - 2, rx + 2, rx + rw - 2, 0);
        for (int r = 0; r < in.size() && r < 90; r++) {
            Stats.Day d = in.get(in.size() - 1 - r);
            double ry = rowsTop + r * rowH;
            boolean sel = r == 0;
            if (sel) snap(rx + 2, ry, rw - 4, rowH, 0xff000080); else snap(rx + 2, ry + rowH - 1, rw - 4, 1, 0xffDFDFDF);
            int tc = sel ? 0xffFFFFFF : 0xff000000;
            String[] cells = {dayLabel(d.day), String.valueOf(d.buys), GameView.fmt(d.earned), GameView.fmt(d.maxInc), d.event.isEmpty() && sel && e.dailyDay(today) != 0 ? "Подарок дня ждёт" : d.event};
            for (int k = 0; k < 5; k++) text(cells[k], rx + 2 + (rw - 4) * fr[k] + 12, ry + 20, 12.5, tc, false, 0, (rw - 4) * (fr[k + 1] - fr[k]) - 16);
        }
        if (in.isEmpty()) text("Записей пока нет", rx + 14, rowsTop + 22, 12.5, 0xff404040, false, 0, rw - 28);
        sbX = rx + rw - 8; clipL = rx; clipR = rx + rw;
        endScroll(rowsTop + Math.max(1, in.size()) * rowH, ty0 + th0 - 2);
    }

    // ---------- панель задач, меню «Пуск», выпадающие меню
    private void drawTaskbar95() {
        double y = HB;
        snap(0, y, W, 34, 0xffC0C0C0); snap(0, y, W, px(), 0xffDFDFDF); snap(0, y + px(), W, px(), 0xffFFFFFF);
        double sx = 4, sw = 80;
        if (startOpen) sunken(sx, y + 4, sw, 27, 0xffD0D0D0); else raised(sx, y + 4, sw, 27);
        snap(sx + 9, y + 10, 6, 6, 0xffE02020); snap(sx + 16, y + 10, 6, 6, 0xff20B020); snap(sx + 9, y + 17, 6, 6, 0xff2040E0); snap(sx + 16, y + 17, 6, 6, 0xffF0C020);
        text("Пуск", sx + 28, y + 22, 13, 0xff000000, true, 0, 50);
        hit(sx, y + 4, sw, 27, GameView.S_TAP, () -> { startOpen = !startOpen; menuOpen = -1; });
        etchedV(sx + sw + 4, y + 5, 25);
        double bx = sx + sw + 12, bw = 190;
        boolean dlg = page == P_SETTINGS;
        boolean statsOn = page == P_STATS;
        String[][] tasks = {{"Клик — " + TITLES[gamePage], "ball"}, {"Статистика — Клик", "stats"}};
        for (int k = 0; k < 2; k++) {
            final int kk = k;
            boolean on = !dlg && (k == 0 ? !statsOn : statsOn);
            if (on) sunken(bx, y + 4, bw, 27, 0xffE0E0E0); else raised(bx, y + 4, bw, 27);
            if (k == 0) ballAt(bx + 15, y + 17.5, 6, 0, th.ball); else { snap(bx + 8, y + 18, 3, 8, 0xffFF2020); snap(bx + 12, y + 13, 3, 13, 0xff2020FF); snap(bx + 16, y + 16, 3, 10, 0xffF0C020); }
            text(tasks[k][0], bx + 28, y + 22, 12.5, 0xff000000, on, 0, bw - 34);
            hit(bx, y + 4, bw, 27, GameView.S_NAV, () -> { if (kk == 0) { if (page == P_STATS || page == P_SETTINGS) goPage(gamePage); } else goPage(P_STATS); });
            bx += bw + 4;
        }
        if (dlg) {
            sunken(bx, y + 4, bw, 27, 0xffE0E0E0);
            text("Свойства: Клик", bx + 12, y + 22, 12.5, 0xff000000, true, 0, bw - 18);
        }
        double tw = 100;
        sunken(W - tw - 4, y + 4, tw, 27, 0xffC0C0C0);
        // динамик
        double sp = W - tw + 6;
        snap(sp, y + 15, 4, 6, 0xff0A0A0A); Path2D.Double cone = new Path2D.Double(); cone.moveTo(sp + 4, y + 15); cone.lineTo(sp + 10, y + 11); cone.lineTo(sp + 10, y + 25); cone.lineTo(sp + 4, y + 21); cone.closePath();
        g.setColor(c(0xff0A0A0A)); g.fill(cone);
        if (sh.soundOn) { g.setStroke(new BasicStroke(1f)); g.draw(new java.awt.geom.Arc2D.Double(sp + 8, y + 13, 7, 9, -60, 120, java.awt.geom.Arc2D.OPEN)); }
        text(new java.text.SimpleDateFormat("HH:mm").format(new java.util.Date()), W - 12, y + 22, 12.5, 0xff000000, false, 2, 60);
        if (th.season == 1) { g.setColor(c(0xff0A0A0A)); g.setStroke(new BasicStroke(1.2f)); double fx = W - tw - 22, fy = y + 17.5; for (int i = 0; i < 3; i++) { double a = i * Math.PI / 3; g.draw(new Line2D.Double(fx + 7 * Math.cos(a), fy + 7 * Math.sin(a), fx - 7 * Math.cos(a), fy - 7 * Math.sin(a))); } }
    }

    private static class Item { String label; Runnable run; boolean check; Item(String l, Runnable r, boolean c) { label = l; run = r; check = c; } }

    private java.util.ArrayList<Item> menuItems(int id) {
        java.util.ArrayList<Item> l = new java.util.ArrayList<>();
        switch (id) {
            case 0:
                l.add(new Item("Сохранить в облако", () -> { if (act.keep.signedIn()) act.keep.cloudSaveManual(); else { setTab = 3; goPage(P_SETTINGS); } }, false));
                l.add(new Item("Загрузить из облака", () -> { if (act.keep.signedIn()) act.keep.cloudLoadManual(); else { setTab = 3; goPage(P_SETTINGS); } }, false));
                l.add(new Item("-", null, false));
                l.add(new Item("В маленькое окно", act::toMini, false));
                l.add(new Item("Свойства…", () -> { setTab = 0; goPage(P_SETTINGS); }, false));
                break;
            case 1:
                if (page == P_STATS) l.add(new Item("Копировать в буфер", this::copyStats, false));
                else for (int k = 0; k < 4; k++) { final int kk = k; l.add(new Item("Покупать " + MODE_NAMES[k], () -> mode = MODES[kk], MODES[kk] == mode)); }
                break;
            case 2:
                l.add(new Item("Статистика", () -> goPage(P_STATS), page == P_STATS));
                l.add(new Item("-", null, false));
                l.add(new Item("Схема: по дате", () -> act.chooseSeason(-1), Theme.seasonPref < 0));
                for (int k = 0; k < 6; k++) { final int kk = k; l.add(new Item(SEASON_LONG[k], () -> act.chooseSeason(kk), Theme.seasonPref == kk)); }
                break;
            case 3:
                for (int k = 6; k < 13; k++) { final int pg = k; l.add(new Item(NAV_SHORT[k], () -> goPage(pg), page == k)); }
                break;
            case 4:
                l.add(new Item("Свойства…", () -> { setTab = 0; goPage(P_SETTINGS); }, false));
                l.add(new Item("Проверить обновления", () -> act.checkUpdate(true), false));
                break;
            default:
                l.add(new Item("О программе…", () -> toast("Клик " + act.versionName() + " · оформление Windows 95"), false));
        }
        return l;
    }

    private void popup(double x, double y, java.util.ArrayList<Item> items, Runnable close) {
        double mw = 0; for (Item it : items) if (!it.label.equals("-")) mw = Math.max(mw, textW(it.label, 13 * sh.fs, false));
        mw += 52;
        double h = 6; for (Item it : items) h += it.label.equals("-") ? 8 : 24;
        hit(0, 0, W, H, -1, close);
        raised(x, y, mw, h);
        double cy = y + 3;
        for (Item it : items) {
            if (it.label.equals("-")) { etchedH(x + 4, cy + 3, mw - 8); cy += 8; continue; }
            boolean hv = hover(x + 3, cy, mw - 6, 24);
            if (hv) snap(x + 3, cy, mw - 6, 24, 0xff000080);
            if (it.check) { check(x + 15, cy + 12, hv ? 0xffFFFFFF : 0xff000000); }
            text(it.label, x + 30, cy + 17, 13, hv ? 0xffFFFFFF : 0xff000000, false, 0, mw - 38);
            final Runnable rr0 = it.run;
            hit(x + 3, cy, mw - 6, 24, GameView.S_TAP, () -> { close.run(); rr0.run(); });
            cy += 24;
        }
    }

    private void drawMenuPopup() {
        java.util.ArrayList<Item> items = menuItems(menuOpen);
        popup(menuX[menuOpen], menuY + 26, items, () -> menuOpen = -1);
    }

    private void drawStartMenu() {
        java.util.ArrayList<Item> items = new java.util.ArrayList<>();
        items.add(new Item("Способности", () -> goPage(0), false));
        items.add(new Item("Развитие", () -> goPage(6), false));
        items.add(new Item("Статистика", () -> goPage(P_STATS), false));
        items.add(new Item("-", null, false));
        items.add(new Item("Свойства…", () -> { setTab = 0; goPage(P_SETTINGS); }, false));
        items.add(new Item("В маленькое окно", act::toMini, false));
        double h = 6; for (Item it : items) h += it.label.equals("-") ? 8 : 24;
        popup(4, HB - h - 2 + 0, items, () -> startOpen = false);
    }

    // ---------- окно «Свойства»
    private void checkbox(double x, double y, String label, boolean on, Runnable r) {
        sunken(x, y, 15, 15, 0xffFFFFFF);
        if (on) check(x + 7.5, y + 7.5, 0xff000000);
        text(label, x + 24, y + 12.5, 12.5, 0xff000000, false, 0, 520);
        hit(x - 2, y - 3, textW(label, 12.5 * sh.fs, false) + 34, 21, GameView.S_SWITCH, r);
    }

    private void dlgButton(double x, double y, double w, String label, boolean def, Runnable r) {
        if (def) snap(x - px(), y - px(), w + 2 * px(), 26 + 2 * px(), 0xff0A0A0A);
        raised(x, y, w, 26);
        text(label, x + w / 2, y + 18, 12.5, 0xff000000, def, 1, w - 8);
        hit(x, y, w, 26, GameView.S_TAP, r);
    }

    private void drawSettingsDialog() {
        double dw = Math.min(720, W - 24), dh = Math.min(660, HB - 24);
        double dx = (W - dw) / 2, dy = (HB - dh) / 2;
        hit(0, 0, W, H, -1, () -> { });
        snap(0, 0, W, HB, Theme.alpha(0xff000000, 0.0f));
        raised(dx, dy, dw, dh);
        gradBar(dx + 4, dy + 4, dw - 8, 26);
        text("Свойства: Клик", dx + 14, dy + 22, 13.5, 0xffFFFFFF, true, 0, dw - 100);
        raised(dx + dw - 26, dy + 7, 20, 20); text("×", dx + dw - 16, dy + 23, 15, 0xff000000, true, 1, 18);
        hit(dx + dw - 26, dy + 7, 20, 20, GameView.S_TAP, this::closeSettings);
        String[] tabs = {"Оформление", "Сезоны", "Звуки", "Вход и копии", "Обновление"};
        double tx = dx + 12, ty0 = dy + 40, panelTop = ty0 + 26, panelH = dh - 40 - 26 - 48;
        raised(dx + 10, panelTop, dw - 20, panelH);
        for (int k = 0; k < 5; k++) {
            final int kk = k;
            double tw = textW(tabs[k], 12.5 * sh.fs, k == setTab) + 28;
            boolean on = setTab == k;
            double yy = on ? ty0 - 2 : ty0, hh = on ? 30 : 26;
            snap(tx, yy, tw, hh, 0xffC0C0C0);
            snap(tx, yy, tw, px(), 0xffFFFFFF); snap(tx, yy, px(), hh, 0xffFFFFFF);
            snap(tx + tw - 2 * px(), yy, 2 * px(), hh, 0xff808080); snap(tx + tw - px(), yy, px(), hh, 0xff0A0A0A);
            if (on) snap(tx + px(), panelTop - px() * 0 , tw - 3 * px(), 3, 0xffC0C0C0);
            text(tabs[k], tx + tw / 2, yy + 18, 12.5, 0xff000000, on, 1, tw - 6);
            hit(tx, yy, tw, hh, GameView.S_TAP, () -> setTab = kk);
            tx += tw - 1;
        }
        double cx = dx + 24, cw = dw - 48, cy = panelTop + 16;
        switch (setTab) {
            case 0: dlgTheme(cx, cy, cw); break;
            case 1: dlgSeasons(cx, cy, cw); break;
            case 2: dlgSound(cx, cy, cw); break;
            case 3: dlgAccount(cx, cy, cw); break;
            default: dlgUpdate(cx, cy, cw);
        }
        double by = dy + dh - 38, bx = dx + dw - 12 - 3 * 100 - 12;
        dlgButton(bx, by, 96, "ОК", true, this::closeSettings);
        dlgButton(bx + 104, by, 96, "Отмена", false, this::closeSettings);
        dlgButton(bx + 208, by, 96, "Применить", false, () -> { act.keep.changed(); toast("Применено"); });
    }

    private void dlgTheme(double x, double y, double w) {
        groupBox95(x, y, w, 152, "Тема");
        double tw = (w - 24 - 3 * 10) / 4;
        String[] tn = {Content.THEME_NAMES[0], Content.THEME_NAMES[1], Content.THEME_NAMES[2], "Windows 95"};
        for (int t = 0; t < 4; t++) {
            final int tt = t;
            double px0 = x + 12 + t * (tw + 10), py0 = y + 24;
            Theme p = Theme.make(t, sh.accentId);
            Theme keep = th; th = p;
            if (p.retro) {
                snap(px0, py0, tw, 76, p.desk); snap(px0 + 8, py0 + 8, tw - 16, 60, 0xffC0C0C0);
                snap(px0 + 10, py0 + 10, tw - 20, 8, p.titleA); snap(px0 + 12, py0 + 22, tw - 24, 10, 0xffFFFFFF); snap(px0 + 12, py0 + 36, (tw - 24) * 0.6, 8, p.bar);
            } else {
                rr(px0, py0, tw, 76, 12, p.bg);
                rr(px0 + 8, py0 + 8, tw - 16, 20, 7, p.card); rr(px0 + 14, py0 + 14, 28, 8, 4, p.accent);
                rr(px0 + 8, py0 + 36, (tw - 24) / 2, 30, 7, p.card); rr(px0 + 16 + (tw - 24) / 2, py0 + 36, (tw - 24) / 2, 30, 7, p.card);
            }
            th = keep;
            boolean sel = sh.themeId == t;
            ring(px0 - 2, py0 - 2, tw + 4, 80, 0, sel ? 2 : 1, sel ? 0xff000080 : 0xff808080);
            text(tn[t], px0 + tw / 2, py0 + 96, 12, 0xff000000, sel, 1, tw);
            hit(px0, py0, tw, 100, GameView.S_SWITCH, () -> act.chooseTheme(tt));
        }
        double yy = y + 152 + 12;
        groupBox95(x, yy, w, 62, "Размер шрифта");
        int sel = sh.fs < 0.95f ? 0 : sh.fs > 1.05f ? 2 : 1;
        String[] fn = {"Мелкий", "Обычный", "Крупный"};
        double bw = (w - 24 - 12) / 3;
        for (int k = 0; k < 3; k++) {
            final int kk = k; double bx = x + 12 + k * (bw + 6);
            if (k == sel) sunken(bx, yy + 22, bw, 28, 0xffE0E0E0); else raised(bx, yy + 22, bw, 28);
            text(fn[k], bx + bw / 2, yy + 41, 12.5, 0xff000000, k == sel, 1, bw - 6);
            hit(bx, yy + 22, bw, 28, GameView.S_SWITCH, () -> act.setFontScale(kk == 0 ? 0.9f : kk == 2 ? 1.12f : 1f));
        }
        yy += 62 + 12;
        groupBox95(x, yy, w, 92, "Окно");
        checkbox(x + 14, yy + 26, "Поверх всех окон", act.isAlwaysOnTop(), () -> act.setAlwaysOnTop(!act.isAlwaysOnTop()));
        dlgButton(x + 14, yy + 52, 250, "Свернуть в маленькое окно", false, act::toMini);
        yy += 92 + 12;
        groupBox95(x, yy, w, 52, "Игра");
        checkbox(x + 14, yy + 26, "Туман неизвестности: вкладки открываются по мере игры", e.fog(), () -> { e.flags ^= Economy.FLAG_NOFOG; act.keep.changed(); });
    }

    private void dlgSeasons(double x, double y, double w) {
        // предпросмотр: монитор с мини-окном
        double pw = 300, ph = 150, pxx = x + (w - pw) / 2;
        raised(pxx - 6, y - 4, pw + 12, ph + 8);
        snap(pxx, y, pw, ph, th.desk);
        double mx0 = pxx + 40, my0 = y + 16, mw0 = pw - 80, mh0 = ph - 32;
        snap(mx0, my0, mw0, mh0, 0xffC0C0C0); frame2(mx0, my0, mw0, mh0, 0xffDFDFDF, 0xff0A0A0A, 0xffFFFFFF, 0xff808080);
        gradBar(mx0 + 3, my0 + 3, mw0 - 6, 11);
        snap(mx0 + 6, my0 + 18, mw0 - 12, 10, 0xffFFFFFF); snap(mx0 + 6, my0 + 31, mw0 - 12, 10, 0xffFFFFFF);
        for (int k = 0; k < 9; k++) snap(mx0 + 8 + k * 7, my0 + 33, 5, 6, th.bar);
        if (th.season == 1) { for (int k = 0; k < 22; k++) snap(pxx + (k * 53 % 280) + 6, y + (k * 37 % 140) + 4, 2, 2, 0xffFFFFFF); }
        double ly = y + ph + 22;
        text("Сезонная схема", x, ly, 12.5, 0xff000000, false, 0, 200);
        double listY = ly + 8, rowH = 28;
        sunken(x, listY, w, rowH * 6 + 4, 0xffFFFFFF);
        int cur = Theme.seasonNow();
        int[] dd = {0xff008080, 0xff0B3D2E, 0xff3C7A3C, 0xff2A8AC0, 0xff6B4A1E, 0xff150A1C};
        int[] bb2 = {0xff000080, 0xffB01E1E, 0xff2A7A2A, 0xff0060C0, 0xffB05000, 0xffC05000};
        for (int k = 0; k < 6; k++) {
            final int kk = k;
            double ry = listY + 2 + k * rowH;
            boolean on = k == cur;
            if (on) snap(x + 2, ry, w - 4, rowH, 0xff000080);
            snap(x + 10, ry + 6, 26, 16, 0xff0A0A0A); snap(x + 11, ry + 7, 12, 14, dd[k]); snap(x + 23, ry + 7, 12, 14, bb2[k]);
            text(SEASON_LONG[k], x + 46, ry + 19, 13, on ? 0xffFFFFFF : 0xff000000, true, 0, w * 0.5);
            text(SEASON_DATES[k], x + w - 12, ry + 19, 12.5, on ? 0xffFFFFFF : 0xff404040, false, 2, w * 0.4);
            hit(x + 2, ry, w - 4, rowH, GameView.S_SWITCH, () -> act.chooseSeason(kk));
        }
        double cy = listY + rowH * 6 + 18;
        checkbox(x, cy, "Включать схему автоматически по дате", Theme.seasonPref < 0, () -> act.chooseSeason(Theme.seasonPref < 0 ? Theme.seasonByDate() : -1));
        checkbox(x, cy + 22, "Снег на фоне окна (только в зимней схеме)", snowOn, () -> { snowOn = !snowOn; prefs.edit().putBoolean("snow", snowOn).apply(); });
        checkbox(x, cy + 44, "Праздничные значки на плитках способностей", holidayOn, () -> { holidayOn = !holidayOn; prefs.edit().putBoolean("holiday", holidayOn).apply(); });
        java.time.LocalDate today = java.time.LocalDate.now();
        groupBox95(x, cy + 74, w, 46, "Сегодня");
        text(today.getDayOfMonth() + " " + MONTHS_G[today.getMonthValue() - 1] + ". Подходит схема «" + SEASON_LONG[Theme.seasonByDate()] + "».", x + 14, cy + 74 + 31, 12.5, 0xff000000, false, 0, w - 28);
    }

    private void dlgSound(double x, double y, double w) {
        groupBox95(x, y, w, 120, "Звуки игры");
        checkbox(x + 14, y + 28, "Включить звуки", sh.soundOn, () -> act.setSoundOn(!sh.soundOn));
        text("Громкость", x + 14, y + 80, 12.5, 0xff000000, false, 0, 100);
        sliderX = x + 100; sliderW = w - 100 - 70; sliderY = y + 76; sliderOn = true;
        sunken(sliderX, sliderY - 3, sliderW, 7, 0xffFFFFFF);
        raised(sliderX + sliderW * sh.volume / 100.0 - 6, sliderY - 11, 12, 23);
        text(sh.volume + "%", x + w - 14, y + 81, 12.5, 0xff000000, true, 2, 50);
        text("Звуки: Kenney.nl, лицензия CC0", x, y + 146, 11.5, 0xff404040, false, 0, w);
    }

    private void dlgAccount(double x, double y, double w) {
        groupBox95(x, y + 182, w, 110, "Сохранение: файл и код подходят и телефону, и компьютеру");
        dlgButton(x + 14, y + 208, 170, "Сохранить в файл", false, act::exportFile); dlgButton(x + 194, y + 208, 140, "Открыть файл", false, act::importFile);
        dlgButton(x + 14, y + 248, 150, "Копировать код", false, act::copyCode); dlgButton(x + 174, y + 248, 140, "Вставить код", false, act::pasteCode); dlgButton(x + 324, y + 248, 150, "Вернуть копию", false, () -> act.keep.restoreBackup());
        groupBox95(x, y, w, 170, "Аккаунт и облако");
        if (!act.keep.signedIn()) {
            paragraph("Войдите, чтобы прогресс хранился в облаке и совпадал с телефоном. Аккаунт тот же, что на сайтах.", x + 14, y + 36, w - 28, 12.5, 0xff000000, 18, 3);
            dlgButton(x + 14, y + 110, 140, "Войти", true, () -> act.showAuth(false));
            dlgButton(x + 164, y + 110, 140, "Регистрация", false, () -> act.showAuth(true));
        } else {
            text(act.keep.email(), x + 14, y + 38, 13.5, 0xff000000, true, 0, w - 28);
            text(sh.cloudLine.isEmpty() ? "Прогресс сохраняется в облако раз в минуту" : sh.cloudLine, x + 14, y + 60, 12.5, 0xff404040, false, 0, w - 28);
            text("Вход запоминается, повторно вводить пароль не нужно.", x + 14, y + 80, 12.5, 0xff404040, false, 0, w - 28);
            dlgButton(x + 14, y + 110, 120, "Сохранить", true, act.keep::cloudSaveManual);
            dlgButton(x + 144, y + 110, 120, "Загрузить", false, act.keep::cloudLoadManual);
            dlgButton(x + 274, y + 110, 120, "Выйти", false, act.keep::signOut);
        }
    }

    private void dlgUpdate(double x, double y, double w) {
        groupBox95(x, y, w, sh.updateAvailable ? 170 : 110, "Обновления");
        text("Установлена версия " + act.versionName(), x + 14, y + 38, 12.5, 0xff000000, false, 0, w - 28);
        if (sh.updateAvailable) {
            paragraph(sh.updateText, x + 14, y + 62, w - 28, 12.5, 0xff000000, 17, 3);
            dlgButton(x + 14, y + 126, 130, "Скачать", true, act::openUpdate);
            dlgButton(x + 154, y + 126, 170, "Проверить снова", false, () -> act.checkUpdate(true));
        } else dlgButton(x + 14, y + 62, 220, "Проверить обновления", false, () -> act.checkUpdate(true));
    }


    private void beginScroll2(double top, double bottom, double l, double r, double dummy) {
        scrolling = true; clipT = top - 6; clipB = bottom + 6;
        ty = scroll[page];
        g.setClip(new Rectangle2D.Double(l, top, r - l, bottom - top));
        g.translate(0, -ty);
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
        if (!e.abilityShown(i)) {
            double ts0 = Math.min(64, h - 26), ty0 = y + (h - ts0) / 2;
            rr(x + 14, ty0, ts0, ts0, 14, th.tile);
            text("?", x + 14 + ts0 / 2, ty0 + ts0 / 2 + 10, 30, th.muted, true, 1, 0);
            text("? ? ?", x + 30 + ts0, y + h * 0.46, 15.5, th.muted, true, 0, w - ts0 - 60);
            text("Откроется после покупки предыдущей", x + 30 + ts0, y + h * 0.68, 12, th.muted, false, 0, w - ts0 - 50);
            return;
        }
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
            int cp = e.cap(i);
            String subT = l + " / " + cp + " · +" + GameView.fmt(e.rate(i)) + " /с";
            if (darkBranch && e.darkPenalty(j) > 0) subT += " · −" + e.darkPenalty(j) + "%";
            text(subT, textX, y + h * 0.54, 12, th.muted, false, 0, barW);
            double by = y + h * 0.72;
            if (R()) {
                segBar(textX, by - 4, barW, 14, l / (double) cp, th.bar);
                for (int m : Economy.MILESTONES) snap(textX + barW * m / cp - 0.5, by + 11, 1.2, 4, l >= m ? th.bar : 0xff808080);
                for (int m : Economy.MIL_EXTRA) if (m <= cp) snap(textX + barW * m / cp - 0.5, by + 11, 1.2, 4, l >= m ? th.bar : 0xff808080);
            } else {
            rr(textX, by, barW, 6, 3, th.track);
            rr(textX, by, Math.max(6, barW * l / (double) cp), 6, 3, th.accent);
            for (int m : Economy.MILESTONES) rr(textX + barW * m / cp - 1, by - 2, 2, 10, 1, l >= m ? th.accent : th.muted);
            for (int m : Economy.MIL_EXTRA) if (m <= cp) rr(textX + barW * m / cp - 1, by - 2, 2, 10, 1, l >= m ? th.accent : th.muted);
            }
            final double[] q = e.quote(i, mode);
            boolean maxed = l >= cp, ok = !maxed && q[1] > 0 && q[0] <= e.money;
            if (!maxed && autoRuns(i)) {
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
            if (ok) hit(btnX, btnY, btnW, btnH, GameView.S_BUY, true, () -> { if (e.buy(i, mode)) { flash[i] = now; act.keep.changed(); } });
        } else {
            boolean owned = e.autoOwned[i];
            text(owned ? "Куплено · уровень " + l + " / " + e.cap(i) : "Сама докупает уровни", textX, y + h * 0.56, 12, th.muted, false, 0, barW);
            if (!owned) {
                double price = e.autoPrice(i);
                boolean ok = e.money >= price, hv = ok && hover(btnX, btnY, btnW, btnH);
                int bg = ok ? th.accent : th.offBg, fg = ok ? th.onAccent : th.offText;
                fg = pad(btnX, btnY, btnW, btnH, 12, bg, fg, hv, ok, false);
                text("Купить", btnX + btnW / 2, btnY + btnH * 0.42, 14.5, fg, true, 1, btnW - 10);
                text(GameView.fmt(price), btnX + btnW / 2, btnY + btnH * 0.74, 12, fg, false, 1, btnW - 10);
                if (ok) hit(btnX, btnY, btnW, btnH, GameView.S_BUY, () -> { if (e.buyAuto(i)) { flash[i] = now; act.keep.changed(); } });
            } else {
                boolean on = e.autoOn[i], hv = hover(btnX, btnY, btnW, btnH);
                int bg = on ? th.accent : th.offBg, fg = on ? th.onAccent : th.offText;
                if (R()) fg = pad(btnX, btnY, btnW, btnH, 0, bg, fg, hv, true, on);
                else rr(btnX, btnY, btnW, btnH, 12, hv ? Theme.mix(bg, on ? 0xff000000 : th.accent, 0.12f) : bg);
                text(on ? "ВКЛ" : "ВЫКЛ", btnX + btnW / 2, btnY + btnH * 0.42, 14.5, fg, true, 1, btnW - 10);
                text("авто", btnX + btnW / 2, btnY + btnH * 0.74, 12, fg, false, 1, btnW - 10);
                hit(btnX, btnY, btnW, btnH, GameView.S_SWITCH, () -> { e.autoOn[i] = !e.autoOn[i]; act.keep.changed(); });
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
        double gap = 14, cw = (w - gap) / 2, ch = clamp((bottom - y - gap * 3) / 4, 104, 128);
        for (int i = 0; i < 8; i++) {
            final int k = i; int col = i / 4, row = i % 4, pick = e.perkPick[i];
            double px = x + col * (cw + gap), py = y + row * (ch + gap);
            boolean on = e.perkOn(i), hv = hover(px, py, cw, ch);
            card(px, py, cw, ch, 16);
            if (on && pick == 0) ring(px, py, cw, ch, 16, 2, th.accent); else if (hv) ring(px, py, cw, ch, 16, 1.2, Theme.alpha(th.accent, 0.5f));
            iconTile("p" + (i + 1), px + 14, py + 12, 40, !on);
            text(Content.PERKS[i], px + 66, py + 28, 15, on ? th.ink : th.muted, true, 0, cw - 84);
            text(!on ? Fmt.group(e.total()) + " из " + Fmt.group(Economy.PERK_NEED[i]) + " ур." : pick == 0 ? "выберите вариант" : "выбран до престижа", px + 66, py + 46, 12, on && pick == 0 ? th.softText : th.muted, false, 0, cw - 84);
            double bw = (cw - 28 - 10) / 2, by = py + 60, bh = ch - 72;
            for (int v = 1; v <= 2; v++) {
                double bx = px + 14 + (v - 1) * (bw + 10);
                boolean can = on && pick == 0, sel = on && pick == v;
                if (R()) { if (sel) sunken(bx, by, bw, bh, 0xffFFFFFF); else raised(bx, by, bw, bh); } else rr(bx, by, bw, bh, 10, can ? th.accent : sel ? th.soft : th.offBg);
                int fg = R() ? (can || sel ? 0xff000000 : 0xff808080) : can ? th.onAccent : sel ? th.softText : Theme.alpha(th.offText, on ? 0.6f : 1f);
                String pt = Report.perk(i, v); double ps = Math.min(12, 12 * (bw - 12) / Math.max(1, textW(pt, 12 * sh.fs, can || sel)));
                text(pt, bx + bw / 2, by + bh / 2 + 4.5, ps, fg, can || sel, 1, 0);
            }
            hit(px, py, cw, ch, GameView.S_TAP, () -> { askPerk = k; openOverlay(OV_PERK); });
        }
        return y + 4 * ch + 3 * gap;
    }

    private void drawPerkAsk(double x, double y, double w, double h) {
        final int k = askPerk; boolean on = e.perkOn(k); int pick = e.perkPick[k];
        iconTile("p" + (k + 1), x + 24, y + 22, 52, !on);
        text(Content.PERKS[k], x + 92, y + 46, 22, th.ink, true, 0, w - 120);
        text(!on ? "Откроется, когда всех уровней будет " + Fmt.group(Economy.PERK_NEED[k]) : pick == 0 ? "Выберите один вариант. Он действует до престижа." : "Выбор сделан и действует до престижа.", x + 92, y + 68, 13, th.muted, false, 0, w - 120);
        double cw = (w - 48 - 14) / 2, cy = y + 94, ch = h - 94 - 84;
        for (int v = 1; v <= 2; v++) {
            final int vv = v; double cx = x + 24 + (v - 1) * (cw + 14);
            boolean can = on && pick == 0, sel = on && pick == v;
            card(cx, cy, cw, ch, 16);
            if (sel) ring(cx, cy, cw, ch, 16, 2, th.accent);
            paragraph(Report.perk(k, v), cx + 18, cy + 30, cw - 36, 15, th.ink, 20, 2);
            text(Report.perkNow(e, k, v), cx + 18, cy + 74, 12.5, R() ? 0xff000080 : th.softText, true, 0, cw - 36);
            paragraph(v == 1 ? Content.PERK_A_WHEN : Content.PERK_B_WHEN[k], cx + 18, cy + 98, cw - 36, 12.5, th.muted, 18, 5);
            button(cx + 16, cy + ch - 54, cw - 32, 40, sel ? "Выбрано" : pick != 0 ? "Не выбрано" : on ? "Выбрать" : "Пока закрыт", can ? 0 : sel ? 1 : 2, GameView.S_BUY, !can ? null : () -> {
                if (!e.pickPerk(k, vv)) return;
                knownPerks = e.perkWaiting(); overlay = OV_NONE; toast(L.f("Перк «%s» выбран", L.t(Content.PERKS[k]))); act.stats.event("Перк: " + Content.PERKS[k]); act.keep.changed();
            });
        }
        button(x + 24, y + h - 66, w - 48, 44, "Закрыть", 1, GameView.S_TAP, () -> overlay = OV_NONE);
    }

    // ---------------------------------------------------------------- гость
    private void drawGuest(double x, double y, double w, double h) {
        int gi = e.guest;
        if (gi < 0) { overlay = OV_NONE; return; }
        skinBall(x + w / 2, y + 54, 30, GameView.GUEST_SKIN[gi]);
        text(Content.GUEST_NAMES[gi], x + w / 2, y + 116, 22, th.ink, true, 1, w - 48);
        paragraph(Content.GUEST_TEXT[gi], x + 40, y + 142, w - 80, 13, th.muted, 19, 2);
        for (int v = 0; v < 2; v++) {
            final int vv = v; boolean can = e.guestCan(v);
            double bx = x + 28, bw = w - 56, bh = 66, by = y + 190 + v * (bh + 12);
            String eff = Content.GUEST_EFFECT[gi][v];
            if (gi == 5 && v == 0 && !can) eff = e.allRelics() ? "Все реликвии уже собраны" : L.f("Нужно 6 самоцветов, у вас %s", e.gemsTotal());
            if (gi == 3 && v == 1 && !can) eff = "Все питомцы уже выросли";
            if (gi == 1 && v == 1) eff = L.f("Уровней последней способности: +%s", e.tunerLevels());
            boolean hv = can && hover(bx, by, bw, bh);
            int bg = !can ? th.offBg : v == 0 ? th.accent : th.soft, fg = pad(bx, by, bw, bh, 14, bg, !can ? th.offText : v == 0 ? th.onAccent : th.softText, hv, can, false);
            text(Content.GUEST_BTN[gi][v], bx + bw / 2, by + 28, 16, fg, true, 1, bw - 30);
            text(eff, bx + bw / 2, by + 48, 12.5, fg, false, 1, bw - 30);
            if (can) hit(bx, by, bw, bh, -1, () -> answer(vv));
        }
        text("Гость подождёт, если вы ещё не решили", x + w / 2, y + h - 18, 12, th.muted, false, 1, w - 40);
    }

    private void answer(int v) {
        int gi = e.guest, up = gi == 1 ? e.tunerLevels() : 0, res = e.answerGuest(v, rnd);
        knownGuest = -1; overlay = OV_NONE; act.sfx(GameView.S_REWARD); act.keep.changed();
        act.stats.event("Гость: " + Content.GUEST_NAMES[gi]);
        if (gi == 5 && v == 0) toast(L.f("Найдена реликвия «%s»", res >= 0 ? Content.RELIC_NAMES[res] : "?"));
        else if (gi == 2 && v == 1) toast(L.f("Получен самоцвет: %s", Content.GEM_NAMES[Math.max(0, res)]));
        else if (gi == 1 && v == 1) toast(L.f("Уровней последней способности: +%s", up));
        else toast(Content.GUEST_EFFECT[gi][v]);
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
    /** Своих значков у новых наград нет: берём подходящие из остальных. */
    private static final String[] ACH_ICON = {"a1", "a2", "a3", "a4", "a5", "a6", "a7", "a8", "a9", "a10", "a11", "a12", "a13", "a14", "world", "perks", "p7", "figs", "relics", "r_shard", "p4", "p5", "prest", "prest", "p7", "p8", "f_comb", "r_seal", "world", "dark"};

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
            iconTile(ACH_ICON[a], px + 12, py + (ch - 54) / 2, 54, !done && !ready);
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
                    if (e.claimAch(a)) { toast("Награда «" + Content.ACH_NAMES[a] + "»: доход +" + Content.ACH_PCT[a] + "%"); act.stats.event("Награда: " + Content.ACH_NAMES[a]); act.keep.changed(); }
                });
            } else text("+" + Content.ACH_PCT[a] + "%", px + cw - 18, py + ch / 2 + 5, 14, done ? th.softText : th.muted, true, 2, 60);
        }
        return y + ((n + 1) / 2) * (ch + gap);
    }

    // ---------------------------------------------------------------- престиж
    private double drawPrestige(double x, double y, double w, double bottom) {
        double gap = 14, lw = Math.min(w * 0.58, 640), rx = x + lw + gap, rw = w - lw - gap;
        int maxed = e.maxedCount(), need = e.breaksNeeded(), broken = e.brokenCount();
        card(x, y, lw, 100, 16);
        text("Бонус престижа", x + 20, y + 28, 12, th.muted, false, 0, 200);
        text("×" + GameView.fmtMult(e.prestigeMult()), x + 20, y + 74, 38, th.ink, true, 0, 200);
        text("Следующий", x + lw - 20, y + 28, 12, th.muted, false, 2, 200);
        text("×" + GameView.fmtMult(Economy.prestigeMultAt(e.prestige + 1)), x + lw - 20, y + 70, 32, th.accent, true, 2, 200);
        double yy = y + 100 + gap, h2 = need > 0 ? 128 : 84;
        card(x, yy, lw, h2, 16);
        text("Все способности на 500 уровне", x + 20, yy + 30, 15, th.ink, true, 0, lw - 160);
        text(maxed + " из " + Economy.PRESTIGE_NEED, x + lw - 20, yy + 30, 12.5, th.muted, true, 2, 120);
        bar(x + 20, yy + 44, lw - 40, 8, (double) maxed / Economy.PRESTIGE_NEED, th.accent);
        if (need > 0) {
            text("Сломать предел: «Мир», вкладка «Вызов»", x + 20, yy + 84, 15, th.ink, true, 0, lw - 160);
            text(broken + " из " + need, x + lw - 20, yy + 84, 12.5, th.muted, true, 2, 120);
            bar(x + 20, yy + 98, lw - 40, 8, Math.min(1, (double) broken / need), th.accent);
        }
        yy += h2 + gap;
        card(x, yy, lw, 158, 16);
        int from = Math.max(1, e.prestige - 1);
        for (int q = 0; q < 4; q++) {
            int k = from + q; double ly = yy + 18 + q * 34;
            boolean done = e.prestige >= k, next = e.prestige + 1 == k;
            if (done) { disc(x + 32, ly + 14, 9, th.accent); check(x + 32, ly + 14, th.onAccent); }
            else { g.setColor(c(next ? th.accent : th.muted)); g.setStroke(new BasicStroke(1.8f)); g.draw(new Ellipse2D.Double(x + 23, ly + 5, 18, 18)); }
            String name = k > Economy.PRESTIGE_MAX ? L.f("Бис %s — ×%s", k - Economy.PRESTIGE_MAX, GameView.fmtMult(Economy.prestigeMultAt(k))) : L.f("Престиж %s — ×%s", k, GameView.fmtMult(Economy.prestigeMultAt(k)));
            text(name + (k == Economy.DARK_OPEN_AT ? " · открывает «Тьму»" : ""), x + 54, ly + 19, 14, th.ink, done || next, 0, lw - 190);
            text(done ? "получен" : next ? "следующий" : "позже", x + lw - 20, ly + 19, 12, done ? th.softText : th.muted, false, 2, 100);
        }
        // справа: пояснение и кнопка
        double ph = yy + 158 - y;
        card(rx, y, rw, ph, 16);
        icon("prest", rx + rw / 2 - 36, y + 22, 72);
        paragraph(e.prestige >= Economy.PRESTIGE_MAX ? "Бис — престиж после третьего. Каждый бис прибавляет к множителю 5, и цены растут почти вровень с ним. Бис нужен ради очков, наград и рекордов."
                : "Престиж обнуляет деньги, уровни и выбор перков. Остаются автоулучшения, фигуры, награды, самоцветы, питомцы и реликвии. За престиж дают очки для магазина.", rx + 24, y + 128, rw - 48, 13, th.muted, 19, 8);
        double bh = 52, by = y + ph - bh - 20;
        if (e.canPrestige()) button(rx + 20, by, rw - 40, bh, L.f("Получить престиж ×%s · +%s оч.", GameView.fmtMult(Economy.prestigeMultAt(e.prestige + 1)), e.nextPrestigePoints()), 0, GameView.S_OPEN, act::confirmPrestige);
        else if (maxed < Economy.PRESTIGE_NEED) button(rx + 20, by, rw - 40, bh, "Нужно ещё " + (Economy.PRESTIGE_NEED - maxed) + " способн. на 500 ур.", 2, -1, null);
        else button(rx + 20, by, rw - 40, bh, L.f("Осталось сломать предел: %s", need - broken), 2, -1, null);
        return y + ph;
    }

    private double drawShop(double x, double y, double w, double bottom) {
        double gap = 14, cw = (w - gap) / 2, ch = clamp((bottom - y - 30 - gap * 3) / 3, 128, 152);
        String[] shopIcons = {"auto", "tag", "r_clock", "relics", "figs", "ach"};
        int n = Content.SHOP_COST.length;
        for (int k = 0; k < n; k++) {
            final int kk = k;
            double px = x + (k % 2) * (cw + gap), py = y + (k / 2) * (ch + gap);
            card(px, py, cw, ch, 16);
            iconTile(shopIcons[k], px + 16, py + 14, 50, false);
            text(Content.SHOP_NAMES[k], px + 82, py + 34, 16, th.ink, true, 0, cw - 104);
            text(Content.SHOP_DESC[k], px + 82, py + 53, 12, th.muted, false, 0, cw - 104);
            for (int sIdx = 0; sIdx < Content.SHOP_MAX[k]; sIdx++) rr(px + 82 + sIdx * 22, py + 64, 18, 6, 3, sIdx < e.shop[k] ? th.accent : th.track);
            boolean maxed = e.shopMaxed(k), ok = !maxed && e.pts >= e.shopPrice(k);
            button(px + 16, py + ch - 48, cw - 32, 36, maxed ? "MAX" : "Купить за " + e.shopPrice(k) + " оч.", ok ? 0 : 2, GameView.S_BUY, ok ? () -> { if (e.shopBuy(kk)) act.keep.changed(); } : null);
        }
        double yy = y + (n + 1) / 2 * (ch + gap);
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
                hit(px, y, sw, sh2, GameView.S_TAP, () -> { e.unequip(slot); act.keep.changed(); });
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
            button(px + cw - 14 - 104, py + (ch - 40) / 2, 104, 40, "Надеть", freeSlot ? 0 : 2, GameView.S_REWARD, freeSlot ? () -> { if (e.equipRelic(rel)) act.keep.changed(); } : null);
            shown++;
        }
        if (shown == 0) {
            card(x, yy, w, 78, 16);
            text(Integer.bitCount(e.relicOwned) == 0 ? "Пока ни одной реликвии. Их дарят седьмой подарок дня и каждый престиж." : "Все найденные реликвии уже надеты.", x + w / 2, yy + 44, 13.5, th.muted, false, 1, w - 40);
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
        yy += 126 + gap;
        card(lx, yy, cw, 92, 16);
        text("Большие числа", lx + 20, yy + 30, 15, th.ink, true, 0, 180);
        seg(lx + 20, yy + 44, new String[]{"1,23 трлн", "1,23e12"}, (cw - 46) / 2, Fmt.scientific ? 1 : 0, i -> act.setScientific(i == 1));
        yy += 92 + gap;
        card(lx, yy, cw, 178, 16);
        text("Сохранение", lx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        text("Файл и код подходят и телефону, и компьютеру.", lx + 20, yy + 52, 12, th.muted, false, 0, cw - 40);
        double b2 = (cw - 40 - 12) / 2, b3 = (cw - 40 - 24) / 3;
        button(lx + 20, yy + 66, b2, 42, "Сохранить в файл", 0, GameView.S_TAP, act::exportFile);
        button(lx + 32 + b2, yy + 66, b2, 42, "Открыть файл", 1, GameView.S_TAP, act::importFile);
        button(lx + 20, yy + 118, b3, 42, "Копировать код", 1, GameView.S_TAP, act::copyCode);
        button(lx + 32 + b3, yy + 118, b3, 42, "Вставить код", 1, GameView.S_TAP, act::pasteCode);
        button(lx + 44 + 2 * b3, yy + 118, b3, 42, "Вернуть копию", 1, GameView.S_TAP, () -> act.keep.restoreBackup());
        double leftEnd = yy + 178;
        // --- правый столбец: окно, аккаунт, обновления
        yy = y;
        card(rx, yy, cw, 150, 16);
        text("Окно", rx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        text("Поверх всех окон", rx + 20, yy + 66, 13, th.ink, false, 0, cw - 120);
        toggle(rx + cw - 64, yy + 50, act.isAlwaysOnTop(), () -> act.setAlwaysOnTop(!act.isAlwaysOnTop()));
        button(rx + 20, yy + 88, cw - 40, 42, "Свернуть в маленькое окно", 1, GameView.S_TAP, act::toMini);
        yy += 150 + gap;
        card(rx, yy, cw, 92, 16);
        text("Туман неизвестности", rx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        text(e.fog() ? "Вкладки и способности открываются по мере игры" : "Всё открыто с самого начала", rx + 20, yy + 66, 13, th.muted, false, 0, cw - 120);
        toggle(rx + cw - 64, yy + 50, e.fog(), () -> { e.flags ^= Economy.FLAG_NOFOG; act.keep.changed(); });
        yy += 92 + gap;
        double ah = act.keep.signedIn() ? 176 : 164;
        card(rx, yy, cw, ah, 16);
        text("Аккаунт и облако", rx + 20, yy + 30, 15, th.ink, true, 0, cw - 40);
        if (!act.keep.signedIn()) {
            paragraph("Войдите, чтобы прогресс хранился в облаке и совпадал с телефоном. Аккаунт тот же, что на сайтах.", rx + 20, yy + 56, cw - 40, 12.5, th.muted, 18, 3);
            double bw = (cw - 52) / 2;
            button(rx + 20, yy + ah - 62, bw, 42, "Войти", 0, GameView.S_TAP, () -> act.showAuth(false));
            button(rx + 32 + bw, yy + ah - 62, bw, 42, "Регистрация", 1, GameView.S_TAP, () -> act.showAuth(true));
        } else {
            text(act.keep.email(), rx + 20, yy + 58, 14, th.ink, true, 0, cw - 40);
            text(sh.cloudLine.isEmpty() ? "Прогресс сохраняется в облако раз в минуту" : sh.cloudLine, rx + 20, yy + 78, 12, th.muted, false, 0, cw - 40);
            text("Вход запоминается, повторно вводить пароль не нужно.", rx + 20, yy + 98, 12, th.muted, false, 0, cw - 40);
            double bw = (cw - 40 - 24) / 3;
            button(rx + 20, yy + ah - 62, bw, 42, "Сохранить", 0, GameView.S_TAP, act.keep::cloudSaveManual);
            button(rx + 32 + bw, yy + ah - 62, bw, 42, "Загрузить", 1, GameView.S_TAP, act.keep::cloudLoadManual);
            button(rx + 44 + 2 * bw, yy + ah - 62, bw, 42, "Выйти", 1, GameView.S_TAP, act.keep::signOut);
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

    // ---------------------------------------------------------------- страница «Мир»
    private void fillPoly(float[] pts, double cx, double cy, double sc, int color) {
        if (pts.length < 6) return;
        Path2D.Double p = new Path2D.Double();
        for (int j = 0; j < pts.length / 2; j++) {
            double xx = cx + pts[j * 2] * sc, yy = cy + pts[j * 2 + 1] * sc;
            if (j == 0) p.moveTo(xx, yy); else p.lineTo(xx, yy);
        }
        p.closePath();
        g.setColor(c(color)); g.fill(p);
    }

    private void skinBall(double cx, double cy, double r, int skin) {
        disc(cx, cy, r, Content.SKIN_COLOR[skin]);
        disc(cx - r * 0.3, cy - r * 0.35, r * 0.28, Theme.alpha(0xffFFFFFF, 0.35f));
        for (float[] poly : World.glyph(skin)) fillPoly(poly, cx, cy, r * 0.62, 0xffFFFFFF);
    }

    private void petSprite(int k, double cx, double cy, double r) {
        int col = Content.PET_COLOR[k];
        if (k == 0) fillPoly(new float[]{-0.45f, -0.7f, 0f, -1.75f, 0.45f, -0.7f}, cx, cy, r, 0xffF2C14E);
        if (k == 1) { fillPoly(new float[]{-0.95f, -0.3f, -0.8f, -1.45f, -0.1f, -0.8f}, cx, cy, r, col); fillPoly(new float[]{0.95f, -0.3f, 0.8f, -1.45f, 0.1f, -0.8f}, cx, cy, r, col); }
        if (k == 2) fillPoly(new float[]{-0.7f, -0.75f, -0.5f, -1.5f, 0.5f, -1.5f, 0.7f, -0.75f}, cx, cy, r, 0xff2B6B50);
        disc(cx, cy, r, col);
        disc(cx - r * 0.38, cy - r * 0.15, r * 0.27, 0xffFFFFFF); disc(cx + r * 0.38, cy - r * 0.15, r * 0.27, 0xffFFFFFF);
        disc(cx - r * 0.34, cy - r * 0.1, r * 0.13, 0xff1B2340); disc(cx + r * 0.42, cy - r * 0.1, r * 0.13, 0xff1B2340);
    }

    /** Питомец в углу окна: покачивается, по нажатию говорит, что умеет. */
    private void drawPetHit(final int k, double cx, double cy) {
        double r = R() ? 7.5 : 10;
        petSprite(k, cx, cy + Math.sin(now / 260.0 + k * 1.7) * 1.6, r);
        hit(cx - 14, cy - 16, 28, 32, GameView.S_TAP, () -> toast(Content.PET_NAMES[k] + ", ур. " + e.petLvl[k] + ": " + Content.PET_EFFECT[k]));
    }

    private void regPoly(double cx, double cy, double r, int n, int color) {
        Path2D.Double p = new Path2D.Double();
        for (int i = 0; i < n; i++) {
            double a = -Math.PI / 2 + 2 * Math.PI * i / n;
            if (i == 0) p.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); else p.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r);
        }
        p.closePath();
        g.setColor(c(color)); g.setStroke(new BasicStroke(2.2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND)); g.draw(p);
    }

    private void worldIcon(World.Row r, double cx, double cy) {
        int col = r.dim ? Theme.alpha(r.color, 0.45f) : r.color;
        switch (r.icon) {
            case World.I_WORLD: disc(cx, cy, 15, col); disc(cx - 5, cy - 5.5, 5, Theme.alpha(0xffFFFFFF, 0.3f)); break;
            case World.I_GEM:
                fillPoly(new float[]{-0.85f, -0.3f, -0.5f, -0.9f, 0.5f, -0.9f, 0.85f, -0.3f, 0, 1f}, cx, cy, 15, col);
                fillPoly(new float[]{-0.5f, -0.9f, 0f, -0.3f, 0.5f, -0.9f}, cx, cy, 15, Theme.alpha(0xffFFFFFF, 0.35f)); break;
            case World.I_PET:
                if (r.dim) { disc(cx, cy, 13, col); text("?", cx, cy + 6, 18, 0xffFFFFFF, true, 1, 0); } else petSprite(r.idx, cx, cy + 3, 13);
                break;
            case World.I_BOOK:
                fillPoly(new float[]{-1f, -0.7f, 0f, -0.45f, 0f, 0.8f, -1f, 0.55f}, cx, cy, 15, col);
                fillPoly(new float[]{1f, -0.7f, 0f, -0.45f, 0f, 0.8f, 1f, 0.55f}, cx, cy, 15, Theme.alpha(col, 0.7f)); break;
            case World.I_SKIN:
                skinBall(cx, cy, 16, r.idx);
                if (r.dim) disc(cx, cy, 16.5, Theme.alpha(R() ? 0xffC0C0C0 : th.card, 0.55f));
                break;
            case World.I_SCHOOL:
                if (r.idx < 0) { g.setColor(c(col)); g.setStroke(new BasicStroke(2.4f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND)); g.draw(new Line2D.Double(cx - 9, cy, cx + 9, cy)); }
                else if (r.idx == 0) { g.setColor(c(col)); g.setStroke(new BasicStroke(2.4f)); g.draw(new Ellipse2D.Double(cx - 10, cy - 10, 20, 20)); }
                else regPoly(cx, cy + 1, 12, r.idx == 1 ? 3 : 5, col);
                break;
            case World.I_TRIAL: for (float[] poly : World.glyph(5)) fillPoly(poly, cx, cy, 15, col); break;
            case World.I_BREAK: fillPoly(new float[]{0, -1f, 0.8f, -0.05f, 0.3f, -0.05f, 0.3f, 0.9f, -0.3f, 0.9f, -0.3f, -0.05f, -0.8f, -0.05f}, cx, cy, 14, col); break;
            default: disc(cx, cy, 6, col);
        }
    }

    private void drawWorldTabs(double x, double top, double w) {
        double iw = Math.min(100, (w - 12) / 7.0);
        seg(x, top, Content.WORLD_TABS, iw, worldSub, i -> { worldSub = i; scroll[Content.P_WORLD] = 0; });
        for (int i = 0; i < 7; i++) {
            boolean dot = (i == 1 && e.furReadyCount() > 0) || (i == 3 && e.chapUnread() > 0);
            if (dot) drawDot((R() ? x + i * (iw + 2) : x + 3 + i * iw) + iw - 10, top + 9, 2);
        }
        text("Мир: " + Content.WORLD_NAMES[e.world] + " · школа: " + (e.school < 0 ? "нет" : Content.SCHOOL_NAMES[e.school]), x + w, top + 22, 12.5, R() ? 0xff000000 : th.muted, true, 2, Math.max(0, w - iw * 7 - 24));
    }

    private double drawWorld(double x, double y, double w, double bottom) {
        double yy = y;
        for (World.Row r : World.rows(e, worldSub)) yy = worldRow(r, x, yy, w);
        return yy + 8;
    }

    private void runWorldAct(World.Row r) {
        String msg = r.act.run();
        if (msg != null) toast(msg);
        act.keep.changed();
    }

    private double worldRow(final World.Row r, double x, double y, double w) {
        int ink = R() ? 0xff000000 : th.ink, muted = R() ? 0xff404040 : th.muted;
        if (r.kind == World.K_HEAD) {
            text(r.title, x, y + 22, 15, ink, true, 0, w * 0.6);
            if (!r.right.isEmpty()) text(r.right, x + w, y + 22, 12, muted, false, 2, w * 0.4);
            return y + 36;
        }
        if (r.kind == World.K_TEXT) return paragraph(r.title, x + 2, y + 16, w - 4, 12.5, muted, 18, 6) + 6;
        if (r.kind == World.K_BIG) {
            card(x, y, w, 100, 16);
            text(r.title, x + w / 2, y + 58, 40, ink, true, 1, w - 40);
            text(r.sub, x + w / 2, y + 84, 12.5, muted, false, 1, w - 40);
            return y + 112;
        }
        boolean noted = !r.note.isEmpty();
        double h = noted ? 80 : 68;
        card(x, y, w, h, 16);
        if (r.sel) ring(x, y, w, h, 16, 2, R() ? 0xff000080 : th.accent);
        worldIcon(r, x + 38, y + h / 2);
        double btnW = 132, btnX = x + w - 14 - btnW, tx = x + 74;
        boolean hasBtn = !r.btn.isEmpty();
        double tw = (hasBtn ? btnX : x + w - 130) - 12 - tx;
        text(r.title, tx, noted ? y + 27 : y + h * (r.frac >= 0 ? 0.34 : 0.42), 14.5, r.dim ? muted : ink, true, 0, tw);
        text(r.sub, tx, noted ? y + 46 : y + h * (r.frac >= 0 ? 0.56 : 0.70), 12, muted, false, 0, tw);
        if (noted) text(r.note, tx, y + 64, 12, R() ? 0xff000080 : th.softText, false, 0, tw);
        if (r.frac >= 0) bar(tx, R() ? y + h - 22 : y + h - 19, tw, 6, Math.min(1, r.frac), r.on ? th.accent : th.muted);
        if (hasBtn) {
            double bh = h - 24, by = y + 12;
            boolean hv = r.on && hover(btnX, by, btnW, bh);
            int fg = pad(btnX, by, btnW, bh, 11, r.on ? th.accent : (r.sel ? th.soft : th.offBg), r.on ? th.onAccent : (r.sel ? th.softText : th.offText), hv, r.on, r.sel && R());
            if (r.right.isEmpty()) text(r.btn, btnX + btnW / 2, by + bh / 2 + 5, 14, fg, true, 1, btnW - 10);
            else { text(r.btn, btnX + btnW / 2, by + bh * 0.42, 14, fg, true, 1, btnW - 10); text(r.right, btnX + btnW / 2, by + bh * 0.78, 11, fg, false, 1, btnW - 10); }
            if (r.on && r.act != null) hit(btnX, by, btnW, bh, GameView.S_BUY, () -> runWorldAct(r));
        } else if (!r.right.isEmpty()) text(r.right, x + w - 16, y + h / 2 + 4, 12, muted, false, 2, 120);
        return y + h + 8;
    }

    // ---------------------------------------------------------------- перезагрузка как в Windows (престиж в теме Windows 95)
    private void finishReboot() {
        if (overlay != OV_REBOOT) return;
        overlay = OV_NONE; mono = false;
        toast(cel1);
    }

    private void skipReboot() {
        if (overlay != OV_REBOOT) return;
        if ((System.nanoTime() / 1000000L - overlayT0) < 2600) overlayT0 = System.nanoTime() / 1000000L - 2700; else finishReboot();
        repaint();
    }

    private void drawReboot() {
        double t = (now - overlayT0) / 1000.0;
        if (t >= 5.0) { finishReboot(); return; }
        hit(0, 0, W, H, -1, this::skipReboot);
        mono = true;
        if (t < 2.6) {
            snap(0, 0, W, H, 0xff0000AA);
            double bx = W / 2 - 330, by = H / 2 - 150;
            snap(W / 2 - 60, by, 120, 26, 0xffAAAAAA);
            text("Клик", W / 2, by + 19, 17, 0xff0000AA, true, 1, 0);
            double ly = by + 62;
            ly = paragraph("Произошёл престиж. Все способности остановлены, деньги и уровни сброшены, и игре нужно перезапуститься.", bx, ly, 660, 15, 0xffFFFFFF, 22, 4) + 8;
            text(cel1, bx, ly, 15, 0xffFFFFFF, true, 0, 660); ly += 26;
            ly = paragraph(cel2, bx, ly, 660, 15, 0xffFFFFFF, 22, 4) + 8;
            ly = paragraph("Автоулучшения, фигуры, награды, реликвии и самоцветы останутся с вами.", bx, ly, 660, 15, 0xffFFFFFF, 22, 2) + 22;
            text("Нажмите любую клавишу, чтобы продолжить" + ((now / 500) % 2 == 0 ? " _" : ""), bx, ly, 15, 0xffFFFFFF, false, 0, 700);
        } else {
            snap(0, 0, W, H, 0xff000000);
            double f = Math.min(1, (t - 2.6) / 2.2);
            text("Запуск Клик…", W / 2, H / 2 - 36, 26, 0xffFFFFFF, true, 1, W - 80);
            double bw = 380, bx = W / 2 - bw / 2, byy = H / 2 - 8;
            snap(bx, byy, bw, 24, 0xffFFFFFF); snap(bx + 2, byy + 2, bw - 4, 20, 0xff000000);
            int n = (int) Math.floor((bw - 8) / 14);
            for (int i = 0; i < Math.round(f * n); i++) snap(bx + 5 + i * 14, byy + 5, 11, 14, 0xff0000FF);
            text("Выбран мир: " + Content.WORLD_NAMES[e.world], W / 2, byy + 56, 14, 0xff9090FF, false, 1, W - 80);
        }
        mono = false;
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
        text(streak + " из 7", x + w - 18, y + 28, 12, th.muted, false, 2, 120);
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
        if (overlay == OV_REBOOT) { drawReboot(); return; }
        final Runnable dismiss = overlay == OV_DAILY ? () -> { dailyDismissedDay = GameView.todayNumber(); overlay = OV_NONE; } : overlay == OV_PRESTIGE || overlay == OV_GUEST || overlay == OV_PERK ? () -> overlay = OV_NONE : () -> { };
        hit(0, 0, W, H, -1, dismiss);
        if (overlay == OV_PRESTIGE) { drawCelebrate(t); return; }
        double k = 0.94 + 0.06 * ease(t), cw = overlay == OV_PERK ? 680 : 480, ch = overlay == OV_OFFLINE ? 340 : overlay == OV_PERK ? 420 : 400;
        double cx = W / 2, cy = H / 2;
        AffineTransform old = g.getTransform();
        g.translate(cx, cy); g.scale(k, k); g.translate(-cx, -cy);
        double x = cx - cw / 2, y = cy - ch / 2;
        card(x, y, cw, ch, 22);
        hit(x, y, cw, ch, -1, () -> { });
        if (overlay == OV_OFFLINE) drawOffline(x, y, cw, ch);
        else if (overlay == OV_GUEST) drawGuest(x, y, cw, ch);
        else if (overlay == OV_PERK) drawPerkAsk(x, y, cw, ch);
        else drawDaily(x, y, cw, ch);
        g.setTransform(old);
    }

    private void drawOffline(double x, double y, double w, double h) {
        text("С возвращением", x + 28, y + 52, 24, th.ink, true, 0, w - 56);
        text("Вас не было " + GameView.fmtTime(offSeconds) + ". Пока вас не было, накопилось:", x + 28, y + 80, 13, th.muted, false, 0, w - 56);
        double cc = ease((now - overlayT0 - 250) / 1300.0);
        text("+" + GameView.fmt(offAmount * cc), x + 28, y + 140, 38, th.accent, true, 0, w - 56);
        int bonus = e.offlineBonusPercent();
        text("Доход " + GameView.fmt(e.income()) + " /с" + (bonus > 0 ? " · бонус отсутствия +" + bonus + "%" : " · половина обычного"), x + 28, y + 168, 12.5, th.muted, false, 0, w - 56);
        text("Первые " + (e.offlineMax() / 3600) + " ч доход полный, потом медленнее, до трёх суток", x + 28, y + 204, 12, th.muted, false, 0, w - 56);
        bar(x + 28, y + 214, w - 56, 8, Math.min(1, offSeconds / e.offlineMax()) * cc, th.accent);
        button(x + 28, y + h - 78, w - 56, 52, "Забрать", 0, GameView.S_REWARD, this::claimOffline);
    }

    private void claimOffline() {
        e.claimOffline(offAmount); offAmount = 0;
        act.keep.saveLater();
        overlay = OV_NONE;
        checkDaily();
    }

    private void drawDaily(double x, double y, double w, double h) {
        long today = GameView.todayNumber();
        int day = e.dailyDay(today), streak = e.streakNow(today);
        text("Ежедневный подарок", x + 28, y + 52, 24, th.ink, true, 0, w - 56);
        text("Забрано подарков: " + streak + " из 7", x + 28, y + 80, 13, th.muted, false, 0, w - 56);
        double gx = x + 28, gw = (w - 56 - 3 * 10) / 4.0, gy = y + 104, gh = 88;
        for (int d = 1; d <= 7; d++) {
            int row = d <= 4 ? 0 : 1, col = d <= 4 ? d - 1 : d - 5;
            double px = gx + col * (gw + 10), py = gy + row * (gh + 10), pw = d == 7 ? gw * 2 + 10 : gw;
            boolean done = d <= streak, cur = d == day;
            rr(px, py, pw, gh, 14, done ? th.soft : th.tile);
            if (cur) ring(px, py, pw, gh, 14, 2, th.accent);
            text(cur ? "Сегодня" : "Подарок " + d, px + pw / 2, py + 22, 11.5, th.muted, true, 1, pw - 8);
            if (done) check(px + pw / 2, py + 46, th.accent);
            else if (d == 7) icon("relics", px + pw / 2 - 12, py + 33, 24);
            else { g.setColor(c(th.accent)); g.setStroke(new BasicStroke(1.8f)); g.draw(new Ellipse2D.Double(px + pw / 2 - 10, py + 36, 20, 20)); g.draw(new Line2D.Double(px + pw / 2 - 4.5, py + 46, px + pw / 2 + 4.5, py + 46)); g.draw(new Line2D.Double(px + pw / 2, py + 41.5, px + pw / 2, py + 50.5)); }
            text(Content.DAILY_LABEL[d - 1], px + pw / 2, py + 76, 12.5, th.ink, true, 1, pw - 8);
        }
        text("Дни можно пропускать: следующий подарок подождёт. Седьмой приносит реликвию.", x + 28, gy + 2 * gh + 34, 12, th.muted, false, 0, w - 56);
        button(x + 28, y + h - 78, w - 56, 52, "Забрать +" + GameView.fmt(e.dailyAmount(Math.max(1, day))), 0, -1, this::claimDaily);
    }

    private void claimDaily() {
        long today = GameView.todayNumber();
        int day = e.dailyDay(today);
        double amount = day == 0 ? 0 : e.dailyAmount(day);
        int relic = e.claimDaily(today, rnd);
        if (relic == -2) { overlay = OV_NONE; return; }
        act.keep.changed();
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

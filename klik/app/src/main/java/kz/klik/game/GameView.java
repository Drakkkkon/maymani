package kz.klik.game;

import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;
import java.util.ArrayList;
import java.util.Random;
import java.util.TimeZone;

/**
 * Весь экран игры, нарисованный на Canvas. Координаты «логические»: ширина одной колонки всегда 360, высота подстраивается.
 * На телефоне колонка одна, на планшете две или три рядом: способности, развитие и (если хватает места) итоги.
 * Страницы: 0–4 способности, 5 Тьма, 6 Перки, 7 Авто, 8 Фигуры, 9 Награды, 10 Престиж (путь и магазин), 11 Реликвии, 12 Мир, 13 Итоги;
 * плюс настройки и всплывающие окна (приветствие, возвращение, подарок дня, гость, праздник престижа).
 */
final class GameView extends View {
    interface IntAction { void run(int index); }

    static final int S_NAV = 0, S_TAP = 1, S_BUY = 2, S_SWITCH = 3, S_OPEN = 4, S_REWARD = 5, S_PRESTIGE = 6, S_ERROR = 7;
    private static final int OV_NONE = 0, OV_OFFLINE = 1, OV_DAILY = 2, OV_PRESTIGE = 3, OV_GUEST = 4, OV_HELLO = 5, OV_PERK = 6;

    private static final class Hit { float x, y, w, h; int snd; Runnable run; String say; boolean mute; }

    private static final float W = 360f, LIST_TOP = 128f, PITCH = 356f, STRIP_H = 26f;
    private static final Typeface BOLD = Typeface.create("sans-serif", Typeface.BOLD);
    private static final Typeface REG = Typeface.create("sans-serif", Typeface.NORMAL);

    private final MainActivity act;
    private final Economy e;
    private final SharedPreferences prefs;
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG | 64 /* LINEAR_TEXT_FLAG: ровные промежутки между буквами при масштабе */);
    private final RectF rf = new RectF();
    private final Path path = new Path();
    private final ArrayList<Hit> hits = new ArrayList<>();
    private final Random rnd = new Random();
    private Canvas cv;

    Theme th = Theme.make(0, 0);
    private final Theme dk = Theme.darkBranch();
    float fs = 1f;
    int page = 0, mode = 1, autoGroup = 0, prestSub = 0, worldSub = 0;
    private int knownChap = -1, knownFur = 0;
    boolean settings = false, running = false;
    boolean updateAvailable = false;
    boolean soundOn = true, vibOn = true;
    int volume = 60, themeId = 0, accentId = 0;
    String cloudLine = "", updateText = "";
    private long last, lastSave, lastCloud, now;
    private float scale = 1f, H = 640f, WT = 360f, ox = 0;
    /** Сколько колонок помещается и какая рисуется сейчас. */
    private int panes = 1, pane = 0;
    private int pageL = 0, pageR = Content.P_PERKS;
    /** Отступы системных панелей и выреза в пикселях, плотность экрана — задаёт окно. */
    int padL, padT, padR, padB; float density = 1;
    /** Полные анимации; в экономном режиме экран обновляется реже и ничего не покачивается. */
    boolean animOn = true;
    /** Верх экрана рисует отдельный слой (на телефоне): число денег бежит плавно, а остальной экран перерисовывается редко. */
    boolean splitHead = false;
    private long pageT = -10000;
    private final float[] shown = new float[Economy.ALL];
    private final int[] milSeen = new int[Economy.ALL];
    private final long[] milT = new long[Economy.ALL];
    private boolean rowsReady = false;
    private int pressed = -1;
    private int askPerk = 0;
    private long knownGuest = -1;
    private int knownPerks = 0;

    // всплывающие окна
    private int overlay = OV_NONE;
    private long overlayT0;
    private double offAmount, offSeconds;
    private long dailyDismissedDay = -1;
    private String celebrateLine1 = "", celebrateLine2 = "";
    // уведомление
    private String toastText = "";
    private long toastT0 = -10000;
    private long bumpT = -10000;
    private int knownReady = 0;

    // прокрутка и ползунок
    private final float[] scrolls = new float[3], maxScrolls = new float[3];
    private int touchPane = 0;
    private boolean scrolling = false;
    private float clipT, clipB;
    /** На телефоне есть вибрация, на компьютере нет: тогда строка в настройках не рисуется. */
    boolean hasVibration = true;
    private boolean sliderOn = false, sliding = false, moved = false;
    private float sliderX, sliderY, sliderW, downX, downY, lastY;
    /** График на странице «Итоги»: границы и палец на нём (−1 — нет). */
    private float chX, chY, chW, chH, chTouch = -1;
    private boolean charting = false;

    GameView(MainActivity act, Economy e, SharedPreferences prefs) {
        super(act);
        this.act = act; this.e = e; this.prefs = prefs;
        p.setHinting(Paint.HINTING_OFF);   // иначе на Android 8 мелкие буквы слипаются
    }

    // ---------------------------------------------------------------- жизненный цикл
    static long todayNumber() {
        long t = System.currentTimeMillis();
        return (t + TimeZone.getDefault().getOffset(t)) / 86400000L;
    }

    void resumeGame() {
        if (running) return;
        comeBack(act.keep.awaySeconds());
        setWeek();
        if (overlay == OV_NONE && e.bought == 0 && e.prestige == 0) openOverlay(OV_HELLO);
        if (overlay == OV_NONE) checkDaily();
        knownReady = readyMask(); knownGuest = e.guest; knownPerks = e.perkWaiting(); knownChap = e.chapCount();
        rowsReady = false;
        last = SystemClock.elapsedRealtime();
        lastCloud = last; lastSave = last;
        running = true;
        redraw();
    }

    /** Игры не было away секунд: время идёт для печей и подарков, а за минуту и дольше начисляется доход. */
    private void comeBack(double away) {
        e.away(away);
        if (overlay != OV_OFFLINE && away >= 60) {
            offSeconds = Math.min(away, Economy.TAIL_SECONDS);
            offAmount = e.offlineAmount(away);
            if (offAmount > 0) openOverlay(OV_OFFLINE);
            if (away >= 3600 && e.maxMoney >= 1000) e.callGuest();
        }
    }

    /** Афиша недели: группа фигур меняется каждый понедельник. */
    private void setWeek() { e.weekGroup = weekGroup(); }
    static int weekGroup() { return (int) Math.floorMod(Math.floorDiv(todayNumber() + 3, 7L), 5L); }

    /** Прогресс заменили целиком (импорт, копия, облако). away — сколько секунд прошло с того сохранения, если это известно точно. */
    void reloaded(double away) {
        overlay = OV_NONE; offAmount = 0; page = pageL = 0; pageR = Content.P_PERKS; resetScroll(); rowsReady = false; setWeek();
        knownReady = readyMask(); knownChap = e.chapCount(); knownFur = 3; knownGuest = e.guest; knownPerks = e.perkWaiting();
        comeBack(away);
        last = SystemClock.elapsedRealtime();
        redraw();
    }

    /** Открывает окно гостя (кнопка полоски и проверочные снимки). */
    void openGuest() { openOverlay(OV_GUEST); }

    /** Кнопка «Назад»: закрывает окно или настройки. false — закрывать нечего. */
    boolean closeTop() {
        if (overlay == OV_OFFLINE) claimOffline();
        else if (overlay == OV_DAILY) { dailyDismissedDay = todayNumber(); closeOverlay(); }
        else if (overlay != OV_NONE) closeOverlay();
        else if (settings) settings = false;
        else if (panes == 1 && page != 0) go(0);
        else return false;
        redraw();
        return true;
    }

    /** Перерисовать всё, вместе с верхним слоем. */
    void redraw() { invalidate(); act.redrawHead(); }

    void pauseGame() {
        running = false;
        if (overlay == OV_OFFLINE) { e.claimOffline(offAmount); offAmount = 0; overlay = OV_NONE; }
        act.keep.saveNow();
    }

    private void openOverlay(int ov) { overlay = ov; overlayT0 = SystemClock.elapsedRealtime(); act.sfx(S_OPEN); }

    private void checkDaily() {
        long today = todayNumber();
        e.fixDay(today);
        if (e.dailyDay(today) != 0 && dailyDismissedDay != today) openOverlay(OV_DAILY);
    }

    void toast(String s) { toastText = L.t(s); act.announce(toastText); toastT0 = SystemClock.elapsedRealtime(); invalidate(); }

    void celebratePrestige(String l1, String l2) {
        celebrateLine1 = l1; celebrateLine2 = l2; go(Content.P_WORLD); worldSub = 0; prestSub = 0; e.newFigure = -1; rowsReady = false;
        openOverlay(OV_PRESTIGE);
        act.sfx(S_PRESTIGE);
        invalidate();
    }

    private int readyMask() { int m = 0; for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) m |= 1 << a; return m; }

    // ---------------------------------------------------------------- вспомогательное
    static String fmt(double x) { return Fmt.num(x); }
    static String fmtMult(double m) { return Fmt.mult(m); }
    static String fmtTime(double sec) { return Fmt.time(sec); }

    static String abilityName(int group, int n) { return Content.ENSEMBLE[Math.max(1, Math.min(10, n)) - 1]; }

    private void hit(float x, float y, float w, float h, int snd, Runnable r) {
        lastHit = null;
        if (scrolling) {
            y -= scrolls[pane];
            float t = Math.max(y, clipT), b = Math.min(y + h, clipB);
            if (b <= t) return;
            y = t; h = b - t;
        }
        Hit t = new Hit(); t.x = x + ox; t.y = y; t.w = w; t.h = h; t.snd = snd; t.run = r; hits.add(t); lastHit = t;
    }

    // ---------------------------------------------------------------- для программ чтения с экрана
    /** Экран нарисован на Canvas, поэтому система не видит в нём ни кнопок, ни текста. Когда включена программа чтения, при рисовании запоминаем, что и где написано. */
    boolean listen = false;
    private Hit lastHit;
    private static final class Said { float x, y; String s; }
    private final ArrayList<Said> said = new ArrayList<>();
    private final ArrayList<float[]> cards = new ArrayList<>();
    private int firstHit = 0;

    /** Кнопка или кусок текста. Границы — в точках экрана. */
    static final class Node { float l, t, r, b; String text = ""; Runnable click; }

    /** Что говорить про последнюю кнопку, если на ней значок или текст рядом. */
    private void say(String s) { if (listen && lastHit != null) lastHit.say = s; }

    /** Всё, что сейчас на экране: кнопки, а текст вне кнопок — по карточкам. */
    ArrayList<Node> nodes() {
        ArrayList<Node> out = new ArrayList<>();
        ArrayList<Said> left = new ArrayList<>(said);
        for (int i = firstHit; i < hits.size(); i++) {
            final Hit h = hits.get(i);
            if (h.mute) continue;                                            // подложка окна не забирает себе его текст и подписи кнопок
            StringBuilder b = new StringBuilder();
            for (int k = 0; k < left.size(); k++) {
                Said a = left.get(k);
                if (a.x < h.x || a.x > h.x + h.w || a.y < h.y || a.y > h.y + h.h || h.w > 350 && h.h > 300) continue;
                b.append(b.length() == 0 ? "" : ", ").append(a.s); left.remove(k--);
            }
            String s = h.say != null ? h.say : b.toString();
            if (!s.isEmpty()) out.add(node(h.x, h.y, h.w, h.h, s, () -> { if (h.snd >= 0) act.sfx(h.snd); h.run.run(); redraw(); }));
        }
        while (!left.isEmpty()) {
            Said a = left.remove(0); float[] c = null;
            for (float[] q : cards) if (a.x >= q[0] && a.x <= q[0] + q[2] && a.y >= q[1] && a.y <= q[1] + q[3] && (c == null || q[2] * q[3] < c[2] * c[3])) c = q;
            StringBuilder b = new StringBuilder(a.s);
            if (c != null) for (int k = 0; k < left.size(); k++) { Said z = left.get(k); if (z.x >= c[0] && z.x <= c[0] + c[2] && z.y >= c[1] && z.y <= c[1] + c[3]) { b.append(", ").append(z.s); left.remove(k--); } }
            out.add(c != null ? node(c[0], c[1], c[2], c[3], b.toString(), null) : node(a.x - 40, a.y - 9, 80, 18, a.s, null));
        }
        java.util.Collections.sort(out, (p1, p2) -> Math.abs(p1.t - p2.t) > 6 * scale ? Float.compare(p1.t, p2.t) : Float.compare(p1.l, p2.l));
        return out;
    }
    private Node node(float x, float y, float w, float h, String s, Runnable click) {
        Node n = new Node(); n.l = padL + x * scale; n.t = padT + y * scale; n.r = n.l + w * scale; n.b = n.t + h * scale; n.text = s; n.click = click; return n;
    }
    /** Прокрутка из программы чтения: на экран вперёд или назад. */
    boolean page(boolean forward) {
        int k = panes > 1 ? 1 : 0; if (maxScrolls[k] <= 0) k = 0;
        float to = Math.max(0, Math.min(maxScrolls[k], scrolls[k] + (forward ? 1 : -1) * (listBottom() - LIST_TOP) * 0.8f));
        if (to == scrolls[k]) return false;
        scrolls[k] = to; redraw(); return true;
    }
    boolean canPage(boolean forward) { int k = panes > 1 && maxScrolls[1] > 0 ? 1 : 0; return overlay == OV_NONE && (forward ? scrolls[k] < maxScrolls[k] - 1 : scrolls[k] > 1); }
    /** Меняется, когда на экране другая страница или окно. */
    int screenId() { return page + 100 * overlay + (settings ? 50 : 0) + 1000 * pageR + 100000 * prestSub + 1000000 * worldSub; }

    private void saidAt(String s, float x, float y) {
        if (scrolling) { y -= scrolls[pane]; if (y < clipT || y > clipB) return; }
        Said a = new Said(); a.x = x + ox; a.y = y; a.s = s; said.add(a);
    }
    private void cardAt(float x, float y, float w, float h) {
        if (scrolling) { y -= scrolls[pane]; float t = Math.max(y, clipT), b = Math.min(y + h, clipB); if (b <= t) return; y = t; h = b - t; }
        cards.add(new float[]{x + ox, y, w, h});
    }

    private void hit(float x, float y, float w, float h, Runnable r) { hit(x, y, w, h, -1, r); }

    private void rr(float x, float y, float w, float h, float r, int color) {
        p.setStyle(Paint.Style.FILL); p.setColor(color); rf.set(x, y, x + w, y + h); cv.drawRoundRect(rf, r, r, p);
    }

    private void card(float x, float y, float w, float h, float r) {
        if (listen) cardAt(x, y, w, h);
        rr(x, y, w, h, r, th.card);
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1f); p.setColor(th.border);
        rf.set(x + 0.5f, y + 0.5f, x + w - 0.5f, y + h - 0.5f); cv.drawRoundRect(rf, r, r, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void ring(float x, float y, float w, float h, float r, float sw, int color) {
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(sw); p.setColor(color);
        rf.set(x + sw / 2, y + sw / 2, x + w - sw / 2, y + h - sw / 2); cv.drawRoundRect(rf, r, r, p);
        p.setStyle(Paint.Style.FILL);
    }

    private float measure(String s, float size, boolean bold) {
        s = L.t(s);
        p.setTypeface(bold ? BOLD : REG); p.setTextSize(size * fs); return p.measureText(s);
    }

    /** Текст. maxW > 0 — при необходимости сжимается, чтобы не вылезти из места. */
    private void text(String s, float x, float y, float size, int color, boolean bold, Paint.Align al, float maxW) {
        s = L.t(s);
        p.setStyle(Paint.Style.FILL); p.setColor(color); p.setTypeface(bold ? BOLD : REG);
        float sz = size * fs; p.setTextSize(sz); p.setTextAlign(al);
        if (maxW > 0) { float w = p.measureText(s); if (w > maxW) { sz *= maxW / w; p.setTextSize(sz); } }
        cv.drawText(s, x, y, p);
        if (listen && !s.equals("›") && !s.equals("?")) { float w = p.measureText(s); saidAt(s, al == Paint.Align.LEFT ? x + w / 2 : al == Paint.Align.RIGHT ? x - w / 2 : x, y - sz * 0.35f); }
    }

    /** Текст в несколько строк по словам. Возвращает y следующей строки. */
    private float paragraph(String s, float x, float y, float maxW, float size, int color, float lineH, int maxLines) {
        p.setTypeface(REG); p.setTextSize(size * fs);
        String[] words = L.t(s).split(" ");
        StringBuilder line = new StringBuilder();
        int lines = 0;
        for (int i = 0; i < words.length; i++) {
            String tryLine = line.length() == 0 ? words[i] : line + " " + words[i];
            if (p.measureText(tryLine) > maxW && line.length() > 0) {
                text(line.toString(), x, y, size, color, false, Paint.Align.LEFT, maxW);
                y += lineH * fs; lines++; line.setLength(0); line.append(words[i]);
                if (lines >= maxLines) return y;
                p.setTypeface(REG); p.setTextSize(size * fs);
            } else { line.setLength(0); line.append(tryLine); }
        }
        if (line.length() > 0 && lines < maxLines) { text(line.toString(), x, y, size, color, false, Paint.Align.LEFT, maxW); y += lineH * fs; }
        return y;
    }

    private float paragraphCentered(String s, float cx, float y, float maxW, float size, int color, float lineH, int maxLines) {
        p.setTypeface(REG); p.setTextSize(size * fs);
        String[] words = L.t(s).split(" ");
        ArrayList<String> lines = new ArrayList<>();
        StringBuilder line = new StringBuilder();
        for (String w : words) {
            String t = line.length() == 0 ? w : line + " " + w;
            if (p.measureText(t) > maxW && line.length() > 0) { lines.add(line.toString()); line.setLength(0); line.append(w); } else { line.setLength(0); line.append(t); }
        }
        if (line.length() > 0) lines.add(line.toString());
        for (int i = 0; i < lines.size() && i < maxLines; i++) { text(lines.get(i), cx, y, size, color, false, Paint.Align.CENTER, maxW); y += lineH * fs; }
        return y;
    }

    /** Значок вкладки или фигура способности. kind: 0 точка, 1–4 многоугольники, 5 луна, 6 перки, 7 авто, 8 фигуры, 9 награды, 10 престиж, 11 реликвии, 12 звезда. */
    private void shape(int kind, float x, float y, float r, int color, float sw) {
        p.setColor(color);
        if (kind == 0) { p.setStyle(Paint.Style.FILL); cv.drawCircle(x, y, r * 0.8f, p); return; }
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(sw); p.setStrokeJoin(Paint.Join.ROUND); p.setStrokeCap(Paint.Cap.ROUND);
        path.reset();
        if (kind <= 4) {
            int sides = kind + 2;
            for (int j = 0; j < sides; j++) {
                double a = -Math.PI / 2 + 2 * Math.PI * j / sides;
                float xx = x + (float) Math.cos(a) * r, yy = y + (float) Math.sin(a) * r;
                if (j == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
            }
            path.close();
        } else if (kind == 5) {   // луна: большой круг без малого
            float cx2 = r * 0.5f, cy2 = -r * 0.3f, r2 = r * 0.78f;
            boolean first = true;
            for (int j = 0; j <= 40; j++) {
                double a = 2 * Math.PI * j / 40;
                float px = (float) Math.cos(a) * r, py = (float) Math.sin(a) * r;
                if (Math.hypot(px - cx2, py - cy2) <= r2) continue;
                if (first) { path.moveTo(x + px, y + py); first = false; } else path.lineTo(x + px, y + py);
            }
            for (int j = 40; j >= 0; j--) {
                double a = 2 * Math.PI * j / 40;
                float px = cx2 + (float) Math.cos(a) * r2, py = cy2 + (float) Math.sin(a) * r2;
                if (Math.hypot(px, py) >= r) continue;
                path.lineTo(x + px, y + py);
            }
            path.close();
        } else if (kind == 6) {
            float d = r * 0.7f;
            path.moveTo(x - r, y); path.lineTo(x + r, y); path.moveTo(x, y - r); path.lineTo(x, y + r);
            path.moveTo(x - d, y - d); path.lineTo(x + d, y + d); path.moveTo(x + d, y - d); path.lineTo(x - d, y + d);
        } else if (kind == 7) {
            path.moveTo(x + r * 0.2f, y - r); path.lineTo(x - r * 0.6f, y + r * 0.15f); path.lineTo(x - r * 0.05f, y + r * 0.15f);
            path.lineTo(x - r * 0.25f, y + r); path.lineTo(x + r * 0.6f, y - r * 0.2f); path.lineTo(x + r * 0.05f, y - r * 0.2f);
            path.close();
        } else if (kind == 8) {   // фигуры: ромб в ромбе
            path.moveTo(x, y - r); path.lineTo(x + r, y); path.lineTo(x, y + r); path.lineTo(x - r, y); path.close();
            path.moveTo(x, y - r * 0.45f); path.lineTo(x + r * 0.45f, y); path.lineTo(x, y + r * 0.45f); path.lineTo(x - r * 0.45f, y); path.close();
        } else if (kind == 9) {   // награды: кубок
            path.moveTo(x - r * 0.6f, y - r); path.lineTo(x + r * 0.6f, y - r); path.lineTo(x + r * 0.4f, y + r * 0.1f); path.lineTo(x - r * 0.4f, y + r * 0.1f); path.close();
            path.moveTo(x, y + r * 0.1f); path.lineTo(x, y + r * 0.7f);
            path.moveTo(x - r * 0.45f, y + r * 0.85f); path.lineTo(x + r * 0.45f, y + r * 0.85f);
        } else if (kind == 13) {  // мир: шар с меридианом и экватором
            for (int j = 0; j <= 24; j++) {
                double a = 2 * Math.PI * j / 24;
                float xx = x + (float) Math.cos(a) * r, yy = y + (float) Math.sin(a) * r;
                if (j == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
            }
            path.moveTo(x - r, y); path.lineTo(x + r, y);
            for (int j = 0; j <= 20; j++) {
                double a = 2 * Math.PI * j / 20;
                float xx = x + (float) Math.cos(a) * r * 0.45f, yy = y + (float) Math.sin(a) * r;
                if (j == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
            }
        } else if (kind == 11) {  // реликвии: самоцвет
            path.moveTo(x - r * 0.8f, y - r * 0.3f); path.lineTo(x - r * 0.45f, y - r * 0.85f); path.lineTo(x + r * 0.45f, y - r * 0.85f);
            path.lineTo(x + r * 0.8f, y - r * 0.3f); path.lineTo(x, y + r * 0.95f); path.close();
            path.moveTo(x - r * 0.8f, y - r * 0.3f); path.lineTo(x + r * 0.8f, y - r * 0.3f);
        } else if (kind == 14) {  // итоги: столбики
            path.moveTo(x - r, y + r * 0.9f); path.lineTo(x + r, y + r * 0.9f);
            path.moveTo(x - r * 0.65f, y + r * 0.9f); path.lineTo(x - r * 0.65f, y + r * 0.1f);
            path.moveTo(x, y + r * 0.9f); path.lineTo(x, y - r * 0.4f);
            path.moveTo(x + r * 0.65f, y + r * 0.9f); path.lineTo(x + r * 0.65f, y - r);
        } else {   // 10 — звезда, 12 — восьмиконечная звезда
            int pts = kind == 12 ? 8 : 5;
            for (int j = 0; j < pts * 2; j++) {
                double a = -Math.PI / 2 + Math.PI * j / pts;
                float rad = j % 2 == 0 ? r : r * (kind == 12 ? 0.42f : 0.45f);
                float xx = x + (float) Math.cos(a) * rad, yy = y + (float) Math.sin(a) * rad;
                if (j == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
            }
            path.close();
        }
        cv.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
    }

    /** n фигур в плитке. */
    private void cluster(int kind, int n, float tx, float ty, float tsz, int color) {
        float cx = tx + tsz / 2, cy = ty + tsz / 2;
        int cols = n <= 3 ? n : 4, rows = (n - 1) / cols + 1;
        float sp = n <= 3 ? tsz * 0.3f : tsz * 0.215f, sr = n <= 3 ? tsz * 0.15f : tsz * 0.1f;
        for (int z = 0; z < n; z++) {
            int row = z / cols, inRow = row == rows - 1 ? n - row * cols : cols;
            float xx = cx + (z % cols - (inRow - 1) / 2f) * sp;
            float yy = cy + (row - (rows - 1) / 2f) * sp;
            shape(kind, xx, yy, sr, color, 1.3f);
        }
    }

    private void button(float x, float y, float w, float h, String label, int style, int snd, Runnable r) {
        int bg = style == 0 ? th.accent : style == 1 ? th.soft : th.offBg;
        int fg = style == 0 ? th.onAccent : style == 1 ? th.softText : th.offText;
        rr(x, y, w, h, 10, bg);
        text(label, x + w / 2, y + h / 2 + 4f * fs, 12, fg, true, Paint.Align.CENTER, w - 10);
        if (style != 2 && r != null) hit(x, y, w, h, snd, r);
    }

    private void segmented(float x, float y, float w, float h, String[] labels, int sel, IntAction action) {
        rr(x, y, w, h, 11, th.tile);
        float sw = w / labels.length, size = 12;
        for (String l : labels) { float m = measure(l, 12, true); if (m > sw - 8) size = Math.min(size, 12 * (sw - 8) / m); }   // все подписи одного размера
        for (int i = 0; i < labels.length; i++) {
            final int k = i;
            if (i == sel) rr(x + i * sw + 3, y + 3, sw - 6, h - 6, 9, th.accent);
            text(labels[i], x + i * sw + sw / 2, y + h / 2 + size / 3 * fs, size, i == sel ? th.onAccent : th.ink, true, Paint.Align.CENTER, sw - 8);
            hit(x + i * sw, y, sw, h, S_TAP, () -> action.run(k));
            if (i == sel) say(L.f("%s, выбрано", L.t(labels[i])));
        }
    }

    private void toggle(float x, float y, boolean on, String name, Runnable r) {
        rr(x, y, 44, 26, 13, on ? th.accent : th.offBg);
        p.setStyle(Paint.Style.FILL); p.setColor(on ? th.onAccent : th.card);
        cv.drawCircle(on ? x + 31 : x + 13, y + 13, 9, p);
        hit(x - 6, y - 6, 56, 38, S_SWITCH, r);
        say(L.t(name) + ": " + L.t(on ? "включено" : "выключено"));
    }

    private static float ease(float t) { t = Math.max(0, Math.min(1, t)); float u = 1 - t; return 1 - u * u * u; }

    // ---------------------------------------------------------------- кадр
    private void layout() {
        float w = Math.max(1, getWidth() - padL - padR), h = Math.max(1, getHeight() - padT - padB);
        panes = 1;
        for (int n = 3; n >= 2 && panes == 1; n--) {
            float need = n * PITCH + 4, sc = Math.min(Math.min(w / need, h / (n == 3 ? 640f : 600f)), density * 1.5f);
            if (sc >= density * 0.9f) { panes = n; scale = sc; }
        }
        if (panes == 1) scale = Math.min(w / W, h / 560f);
        WT = w / scale; H = h / scale;
    }

    /** Двигает игру вперёд. Длинный промежуток делится, чтобы автоулучшения срабатывали с нужной частотой. */
    private void advance() {
        double dt = Math.min(60, (now - last) / 1000.0);
        last = now;
        double step = Math.max(0.2, Math.min(1, e.autoInterval()));
        while (dt > 0) { double d = Math.min(step, dt); e.tick(d); dt -= d; }
        act.keep.frame();
        if (now - lastSave > 10000) { act.keep.saveSoon(); lastSave = now; setWeek(); }
        if (act.keep.signedIn() && now - lastCloud > 60000) { lastCloud = now; act.keep.cloud(false); }
        if (e.newFigure >= 0) {
            int g = e.newFigure; e.newFigure = -1;
            toast(L.f("Фигура «%s» собрана: доход ×%s", L.t(Content.FIG_NAMES[g]), fmtMult(Content.FIG_MULT[g])));
            act.sfx(S_REWARD);
        }
        int rd = readyMask(), fresh = rd & ~knownReady;
        if (fresh != 0) { toast(L.f("Награда готова: «%s»", L.t(Content.ACH_NAMES[Integer.numberOfTrailingZeros(fresh)]))); act.sfx(S_REWARD); }
        knownReady = rd;
        if (e.newTrial >= 0) { toast(L.f("Испытание «%s» пройдено: доход навсегда +15%", L.t(Content.TRIAL_NAMES[e.newTrial]))); act.sfx(S_REWARD); e.newTrial = -1; act.keep.changed(); }
        int cc = e.chapCount();
        if (knownChap < 0) knownChap = cc;
        else if (cc > knownChap) { knownChap = cc; toast(L.f("Новая глава: «%s»", L.t(Content.CHAP_NAMES[cc - 1]))); act.sfx(S_REWARD); }
        int fr = e.furReadyCount();
        if (fr > knownFur) { toast("Самоцвет готов: загляните в «Мир»"); act.sfx(S_REWARD); }
        knownFur = fr;
        int pw = e.perkWaiting();
        if (pw > knownPerks) { toast("Новый перк: выберите один из двух вариантов"); act.sfx(S_REWARD); }
        knownPerks = pw;
        if (e.guest != knownGuest) { if (e.guest >= 0) act.sfx(S_OPEN); knownGuest = e.guest; }
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        now = SystemClock.elapsedRealtime();
        if (running) advance();
        cv = canvas;
        layout();
        hits.clear(); said.clear(); cards.clear(); firstHit = 0;
        sliderOn = false; scrolling = false; chW = 0; rowsMoving = false;
        canvas.drawColor(th.bg);
        canvas.save();
        canvas.translate(padL, padT);
        canvas.scale(scale, scale);
        if (settings && panes == 1) { inPane(0, (WT - W) / 2); drawSettings(); outPane(); }
        else drawMain();
        inPane(0, (WT - W) / 2);
        drawToast();
        if (overlay != OV_NONE) drawOverlay();
        outPane();
        if (pressed >= 0 && pressed < hits.size() && now - downT < 1500) {
            Hit t = hits.get(pressed);
            if (t.w < 200 && t.h < 120) rr(t.x + 2, t.y + 2, t.w - 4, t.h - 4, 11, Theme.alpha(th.ink, 0.10f));
        }
        canvas.restore();
        rowsReady = true;
        if (!running) return;
        boolean smooth = overlay != OV_NONE && now - overlayT0 < 2200 || now - toastT0 < 3200 && (now - toastT0 < 300 || now - toastT0 > 2500) || now - pageT < 220 || !splitHead && now - bumpT < 300;
        boolean spin = animOn && (overlay == OV_PRESTIGE || page == Content.P_FIGS && !settings && anyFigDone());
        long wait = smooth && animOn ? 16 : rowsMoving || spin ? 33 : splitHead ? 400 : animOn ? 100 : 400;
        act.nextFrame(wait);
    }

    private boolean rowsMoving = false;
    private long downT = -10000;

    /** Всё между inPane и outPane рисуется в своей колонке шириной 360. */
    private void inPane(int i, float x) { pane = i; ox = x; cv.save(); cv.translate(x, 0); }
    private void outPane() { cv.restore(); ox = 0; pane = 0; }

    /** Верхний слой. Возвращает, через сколько миллисекунд его перерисовать (0 — не нужно). */
    long drawHead(Canvas canvas) {
        long t = SystemClock.elapsedRealtime();
        if (settings && panes == 1 || overlay != OV_NONE) return running ? 200 : 0;
        Canvas main = cv; long was = now;
        cv = canvas; now = t;
        boolean was2 = listen; listen = false;
        canvas.save(); canvas.translate(padL, padT); canvas.scale(scale, scale); canvas.translate((WT - W) / 2, 0);
        drawHeadArt();
        listen = was2;
        canvas.restore();
        cv = main; now = was;
        return !running ? 0 : t - bumpT < 260 && animOn ? 16 : animOn ? 100 : 400;
    }

    private boolean anyFigDone() { return e.figDone != 0; }

    private String headLine() { return L.f("Деньги %s, доход %s в секунду", fmt(e.money), fmt(e.income())); }
    private int paneAt(float x) { return panes == 1 ? 0 : Math.max(0, Math.min(panes - 1, (int) ((x - paneX(0)) / PITCH))); }
    private float paneX(int i) { return (WT - (panes == 1 ? W : panes * PITCH + 4)) / 2 + i * PITCH; }

    @Override public boolean onTouchEvent(MotionEvent ev) {
        float x = (ev.getX() - padL) / scale, y = (ev.getY() - padT) / scale;
        int a = ev.getAction();
        if (a == MotionEvent.ACTION_DOWN) {
            downX = x; downY = y; lastY = y; moved = false; touchPane = paneAt(x); downT = SystemClock.elapsedRealtime();
            sliding = sliderOn && x >= sliderX - 12 && x <= sliderX + sliderW + 12 && y >= sliderY - 16 && y <= sliderY + 16;
            charting = !sliding && overlay == OV_NONE && chW > 0 && x >= chX && x <= chX + chW && y >= chY && y <= chY + chH;
            if (charting) chTouch = x;
            if (sliding) setSlider(x); else if (!charting) pressed = hitAt(x, y);
            redraw();
            return true;
        }
        if (a == MotionEvent.ACTION_MOVE) {
            if (sliding) { setSlider(x); invalidate(); return true; }
            if (charting && Math.abs(y - downY) <= 14) { chTouch = x; invalidate(); return true; }
            if (!moved && (Math.abs(y - downY) > 8 || Math.abs(x - downX) > 16)) { moved = true; pressed = -1; charting = false; chTouch = -1; }
            int k = touchPane;
            if (moved && maxScrolls[k] > 0 && overlay == OV_NONE) { scrolls[k] = Math.max(0, Math.min(maxScrolls[k], scrolls[k] - (y - lastY))); invalidate(); }
            lastY = y;
            return true;
        }
        pressed = -1;
        if (a == MotionEvent.ACTION_UP) {
            if (sliding) { sliding = false; act.setVolume(volume, true); invalidate(); return true; }
            if (!moved && !charting) tap(x, y);
            charting = false;
            redraw();
            return true;
        }
        sliding = false; charting = false;
        return true;
    }

    /** Колесо мыши (для компьютера): положительное значение листает список вниз. */
    void wheel(float dy) {
        if (maxScrolls[0] > 0 && overlay == OV_NONE) { scrolls[0] = Math.max(0, Math.min(maxScrolls[0], scrolls[0] + dy / scale)); invalidate(); }
    }

    private void setSlider(float x) {
        volume = Math.round(100 * Math.max(0, Math.min(1, (x - sliderX) / sliderW)));
        act.setVolume(volume, false);
    }

    private int hitAt(float x, float y) {
        for (int i = hits.size() - 1; i >= 0; i--) {
            Hit t = hits.get(i);
            if (x >= t.x && x <= t.x + t.w && y >= t.y && y <= t.y + t.h) return i;
        }
        return -1;
    }

    private void tap(float x, float y) {
        int i = hitAt(x, y);
        if (i < 0) return;
        Hit t = hits.get(i);
        if (t.snd >= 0) act.sfx(t.snd);
        t.run.run();
    }

    private float navH() { return panes == 1 ? 86f : 46f; }
    private float navTop() { return pane == 2 ? H : H - navH() - 8; }
    private float listBottom() { return navTop() - 8 - (pane == 0 && !settings ? STRIP_H + 2 : 0); }

    private void resetScroll() { scrolls[0] = scrolls[1] = 0; }
    /** Открывает страницу: на телефоне в единственной колонке, на планшете в своей. */
    void go(int pg) {
        if (page != pg) { pageT = SystemClock.elapsedRealtime(); resetScroll(); chTouch = -1; rowsReady = false; }
        page = pg;
        if (pg <= Content.P_DARK) pageL = pg; else pageR = pg;
        settings = false;
    }

    // ---------------------------------------------------------------- прокрутка
    private void beginScroll(float top, float bottom) {
        cv.save(); cv.clipRect(0, top, W, bottom); cv.translate(0, -scrolls[pane]);
        scrolling = true; clipT = top; clipB = bottom;
    }

    /** contentBottom — нижняя граница содержимого в тех же координатах, в каких оно нарисовано (при прокрутке 0). */
    private void endScroll(float contentBottom) {
        cv.restore();
        scrolling = false;
        float view = clipB - clipT, content = contentBottom - clipT + 8;
        float maxScroll = Math.max(0, content - view), scrollY;
        maxScrolls[pane] = maxScroll;
        if (scrolls[pane] > maxScroll) scrolls[pane] = maxScroll;
        scrollY = scrolls[pane];
        if (maxScroll > 0) {
            float th2 = Math.max(24, view * view / content);
            float ty = clipT + (view - th2) * (scrollY / maxScroll);
            rr(W - 4.5f, ty, 3, th2, 1.5f, Theme.alpha(this.th.muted, 0.5f));
        }
    }

    // ---------------------------------------------------------------- главный экран
    private void drawMain() {
        maxScrolls[0] = maxScrolls[1] = maxScrolls[2] = 0;
        inPane(0, (WT - W) / 2);
        headHits();
        if (listen) { cardAt(60, 32, 240, 58); saidAt(headLine(), 180, 60); }
        if (!splitHead || overlay != OV_NONE) { boolean l = listen; listen = false; drawHeadArt(); listen = l; }   // под окном верх рисует основной слой, чтобы он затемнялся вместе со всем
        outPane();
        if (panes == 1) {
            inPane(0, paneX(0));
            drawPage(page); drawStrip(); drawNav(0, Content.TABS.length, 7);
            outPane();
            return;
        }
        if (panes == 3 && pageR == Content.P_STATS) pageR = Content.P_PERKS;
        inPane(0, paneX(0)); drawPage(pageL); drawStrip(); drawNav(0, 6, 6); outPane();
        inPane(1, paneX(1));
        if (settings) drawSettings(); else { drawPage(pageR); drawNav(6, panes == 3 ? 13 : 14, panes == 3 ? 7 : 8); }
        outPane();
        if (panes == 3) { inPane(2, paneX(2)); drawStats(); outPane(); }
    }

    private void drawPage(int pg) {
        float t = animOn ? ease((now - pageT) / 200f) : 1;
        boolean slide = t < 1 && pg == page;
        if (slide) { cv.save(); cv.translate((1 - t) * 26, 0); }
        if (pg <= 4) drawAbilities(pg);
        else if (pg == Content.P_DARK) drawDark();
        else if (pg == Content.P_PERKS) drawPerks();
        else if (pg == Content.P_AUTO) drawAuto();
        else if (pg == Content.P_FIGS) drawFigures();
        else if (pg == Content.P_ACH) drawAchievements();
        else if (pg == Content.P_PREST) drawPrestige();
        else if (pg == Content.P_WORLD) drawWorld();
        else if (pg == Content.P_STATS) drawStats();
        else drawRelics();
        if (slide) cv.restore();
    }

    // ---------------------------------------------------------------- полоска под списком: гость, выбор или цель
    private void drawStrip() {
        float y = navTop() - 6 - STRIP_H, x = 8, w = 344, h = STRIP_H;
        if (page == Content.P_AUTO && panes == 1) {
            text("Автопокупка", 14, y + 17, 10.5f, th.muted, true, Paint.Align.LEFT, 90);
            segmented(112, y - 1, 240, h, new String[]{"Всё сразу", "Бережно"}, e.autoMode, i -> { e.autoMode = i; act.keep.changed(); toast(i == 0 ? "Автоулучшения тратят все деньги" : "Автоулучшения тратят не больше десятой части денег за раз"); });
            return;
        }
        if (e.guest >= 0) {
            rr(x, y, w, h, 13, th.accent);
            drawBallAt(x + 15, y + h / 2, 8, GUEST_SKIN[e.guest]);
            text(L.f("%s ждёт ответа", L.t(Content.GUEST_NAMES[e.guest])), x + 30, y + 17, 11.5f, th.onAccent, true, Paint.Align.LEFT, w - 60);
            text("›", x + w - 14, y + 18, 16, th.onAccent, true, Paint.Align.CENTER, 0);
            hit(x, y - 2, w, h + 4, -1, this::openGuest);
            return;
        }
        if ((panes == 1 ? page : pageR) == Content.P_PERKS && e.perkRepeatable() > 0) {
            rr(x, y, w, h, 13, th.accent);
            text("Выбрать перки как в прошлом забеге", x + w / 2, y + 17, 11.5f, th.onAccent, true, Paint.Align.CENTER, w - 20);
            hit(x, y - 2, w, h + 4, S_BUY, () -> { e.repeatPerks(); knownPerks = e.perkWaiting(); act.keep.changed(); });
            return;
        }
        String call = e.prep ? "Новый забег: выберите школу и мир" : e.perkWaiting() > 0 ? "Перк ждёт выбора" : null;
        if (call != null) {
            rr(x, y, w, h, 13, th.soft);
            text(call, x + 14, y + 17, 11.5f, th.softText, true, Paint.Align.LEFT, w - 40);
            text("›", x + w - 14, y + 18, 16, th.softText, true, Paint.Align.CENTER, 0);
            boolean prep = e.prep;
            hit(x, y - 2, w, h + 4, S_NAV, () -> { if (prep) { worldSub = 0; go(Content.P_WORLD); } else go(Content.P_PERKS); });
            return;
        }
        for (int b = 0; b < Economy.BUFFS; b++) if (b != Economy.B_TOUR && e.buff[b] > 0) {
            rr(x, y, w, h, 13, th.soft);
            String s = L.t(Content.BUFF_NAMES[b]) + (b == Economy.B_GROUP ? " · " + L.t(Content.TRIAL_GROUP[e.buffGroup]) : "");
            text(s, x + 14, y + 17, 11.5f, th.softText, true, Paint.Align.LEFT, w - 90);
            text(Fmt.clock((long) e.buff[b]), x + w - 14, y + 17, 11.5f, th.softText, true, Paint.Align.RIGHT, 60);
            return;
        }
        Goals.Goal g = Goals.next(e);
        if (g == null) return;
        rr(x, y, w, h, 13, th.tile);
        if (g.frac > 0) { cv.save(); cv.clipRect(x, y, x + w * (float) Math.min(1, g.frac), y + h); rr(x, y, w, h, 13, th.soft); cv.restore(); }
        text(g.text, x + 14, y + 17, 11, th.ink, false, Paint.Align.LEFT, w - 28 - (g.right.isEmpty() ? 0 : 76));
        if (!g.right.isEmpty()) text(g.right, x + w - 14, y + 17, 11, th.muted, true, Paint.Align.RIGHT, 72);
        int pg = g.page;
        if (pg >= 0) hit(x, y - 2, w, h + 4, S_NAV, () -> go(pg));
    }

    /** Какой значок на шаре у каждого гостя. */
    static final int[] GUEST_SKIN = {1, 5, 7, 2, 4, 6, 3};

    private void headHits() {
        for (int k = 0; k < 3; k++) if (e.petOpen(k)) {
            final int pk = k;
            hit(220 + k * 28 - 12, 4, 24, 28, S_TAP, () -> toast(L.f("%s, ур. %s: %s", L.t(Content.PET_NAMES[pk]), e.petLvl[pk], L.t(Content.PET_EFFECT[pk]))));
            say(L.f("Питомец %s, ур. %s", L.t(Content.PET_NAMES[pk]), e.petLvl[pk]));
        }
        hit(304, 0, 56, 46, S_OPEN, () -> { settings = !settings; resetScroll(); });
        say(L.t("Настройки"));
    }

    private void drawHeadArt() {
        p.setLetterSpacing(0.3f);
        float nameW = measure("КЛИК", 11, true);
        text("КЛИК", 180, 21, 11, th.muted, true, Paint.Align.CENTER, 0);
        p.setLetterSpacing(0f);
        drawBallAt(168 - nameW / 2, 17, 7, e.skin);
        for (int k = 0; k < 3; k++) if (e.petOpen(k)) drawPet(k, 220 + k * 28, 18 + (animOn ? (float) Math.sin(now / 260.0 + k * 1.7) * 1.6f : 0), 8);
        if (e.prestige > 0) {
            shape(10, 18, 17, 6, th.accent, 1.4f);
            text("×" + fmtMult(e.prestigeMult()), 28, 21, 11.5f, th.accent, true, Paint.Align.LEFT, 0);
        }
        float gx = 334, gy = 21;
        p.setStyle(Paint.Style.STROKE); p.setColor(th.ink); p.setStrokeWidth(1.8f); p.setStrokeCap(Paint.Cap.ROUND);
        cv.drawCircle(gx, gy, 5.6f, p); cv.drawCircle(gx, gy, 2f, p);
        p.setStrokeWidth(3.2f);
        for (int k = 0; k < 8; k++) {
            double a = Math.PI * k / 4;
            cv.drawLine(gx + (float) Math.cos(a) * 8.2f, gy + (float) Math.sin(a) * 8.2f, gx + (float) Math.cos(a) * 9.6f, gy + (float) Math.sin(a) * 9.6f, p);
        }
        p.setStyle(Paint.Style.FILL);
        if (updateAvailable) { p.setColor(th.danger); cv.drawCircle(gx + 8, gy - 9, 3.4f, p); }

        double inc = e.income();
        // между тактами игры число продолжает бежать
        double money = e.money + (running && !e.prep ? inc * Math.max(0, Math.min(2000, now - last)) / 1000 : 0);
        float bump = animOn ? 1 + 0.06f * (1 - Math.min(1, (now - bumpT) / 220f)) : 1;
        cv.save(); cv.translate(180, 61); cv.scale(bump, bump); cv.translate(-180, -61);
        text(fmt(money), 180, 61, 30, th.ink, true, Paint.Align.CENTER, 330);
        cv.restore();
        String is = L.f("+%s /с", fmt(inc));
        float w = Math.min(300, measure(is, 12.5f, true) + 24);
        rr(180 - w / 2, 68, w, 20, 10, th.soft);
        text(is, 180, 82.5f, 12.5f, th.softText, true, Paint.Align.CENTER, w - 12);
    }

    private void title(String s) { text(s, 12, 113, 16, th.ink, true, Paint.Align.LEFT, 150); }

    private void drawModeChips() {
        String[] labels = {"×1", "×10", "×25", "MAX"};
        final int[] modes = {1, 10, 25, 0};
        float x0 = W - 12 - (4 * 38 + 3 * 4);
        for (int k = 0; k < 4; k++) {
            final int m = modes[k];
            float x = x0 + k * 42;
            boolean on = mode == m;
            rr(x, 93, 38, 26, 8, on ? th.accent : th.offBg);
            text(labels[k], x + 19, 110, 10.5f, on ? th.onAccent : th.ink, true, Paint.Align.CENTER, 34);
            hit(x - 2, 90, 42, 32, S_TAP, () -> mode = m);
        }
    }

    private void drawAbilities(int pg) {
        title(Content.TABS[pg]);
        float tw = measure(Content.TABS[pg], 16, true);
        double gb = pg == e.weekGroup ? 1.5 : 1;
        gb *= e.schoolMult(pg);
        if (e.buff[Economy.B_GROUP] > 0 && pg == e.buffGroup) gb *= 3;
        if (gb != 1) { float bx = 12 + Math.min(150, tw) + 6; rr(bx, 100, 40, 17, 8, th.soft); text("×" + fmtMult(gb), bx + 20, 112.5f, 10, th.softText, true, Paint.Align.CENTER, 36); }
        drawModeChips();
        drawAbilityRows(pg, false, false);
    }

    private void drawDark() {
        title("Тьма");
        if (!e.darkOpen()) { drawLocked(); return; }
        drawModeChips();
        int slow = e.slowPercent();
        text(slow > 0 ? L.f("Остальным −%s%", slow) : "Остальным без штрафа", 70, 110, 10, th.muted, false, Paint.Align.LEFT, 116);
        drawAbilityRows(Economy.COUNT / 10, false, true);
    }

    private void drawLocked() {
        float y = LIST_TOP + 30;
        card(8, y, 344, 150, 16);
        shape(5, 180, y + 40, 18, th.muted, 2f);
        text("Тьма закрыта", 180, y + 84, 16, th.ink, true, Paint.Align.CENTER, 300);
        paragraphCentered(L.f("Откроется после престижа %s. Сейчас престижей: %s. Тёмные способности сильнее обычных, но замедляют остальные.", Economy.DARK_OPEN_AT, e.prestige), 180, y + 106, 300, 11, th.muted, 14, 3);
    }

    /**
     * Десять строк способностей: обычные покупки, автоулучшения (auto) или тёмная ветка (darkBranch, group = 5).
     */
    private void drawAbilityRows(int group, boolean auto, boolean darkBranch) {
        float top = LIST_TOP, rh = Math.min(64f, (listBottom() - top) / 10f), ch = rh - 4f;
        float k = Math.max(0.85f, Math.min(1f, ch / 46f));
        Theme base = th;
        if (darkBranch) th = dk;
        for (int j = 0; j < 10; j++) {
            final int i = group * 10 + j;
            float y = top + j * rh;
            card(8, y, 344, ch, 12);
            if (!e.abilityShown(i)) {
                float tz = Math.min(ch - 10, 38);
                rr(15, y + (ch - tz) / 2, tz, tz, 9, th.tile);
                text("?", 15 + tz / 2, y + ch / 2 + 5 * fs, 16, th.muted, true, Paint.Align.CENTER, 0);
                text("? ? ?", 15 + tz + 10, y + ch * 0.45f, 12.5f * k, th.muted, true, Paint.Align.LEFT, 200);
                text("Откроется после покупки предыдущей", 15 + tz + 10, y + ch * 0.74f, 9.5f * k, th.muted, false, Paint.Align.LEFT, 290);
                continue;
            }
            float tsz = Math.min(ch - 10, 38), tx = 15, ty = y + (ch - tsz) / 2;
            rr(tx, ty, tsz, tsz, 9, th.tile);
            cluster(darkBranch ? 12 : group, darkBranch ? (j % 3) + 1 : j + 1, tx, ty, tsz, th.ink);
            float textX = tx + tsz + 10, btnW = 80, btnX = 8 + 344 - 7 - btnW;
            float btnH = Math.max(24, ch - 10), btnY = y + (ch - btnH) / 2;
            float barW = btnX - 10 - textX;
            text(darkBranch ? Content.DARK_NAMES[j] : abilityName(group, j + 1), textX, y + ch * 0.38f, 12.5f * k, th.ink, true, Paint.Align.LEFT, barW);
            int l = e.levels[i];
            if (!auto) {
                int cp = e.cap(i);
                String sub = l + "/" + cp + " · " + L.f("+%s/с", fmt(e.rate(i)));
                if (darkBranch && e.darkPenalty(j) > 0) sub += " · −" + e.darkPenalty(j) + "%";
                text(sub, textX, y + ch * 0.62f, 9.5f * k, th.muted, false, Paint.Align.LEFT, barW);
                float by = y + ch * 0.8f, sl = showLevel(i);
                float glow = milestoneGlow(i);
                if (glow > 0) {
                    ring(8, y, 344, ch, 12, 2f, Theme.alpha(th.accent, glow));
                    text("×2", textX + barW - 4, y + ch * 0.38f - (1 - glow) * 6, 13, Theme.alpha(th.accent, glow), true, Paint.Align.RIGHT, 0);
                }
                rr(textX, by, barW, 3.5f, 2, th.track);
                rr(textX, by, barW * sl / cp, 3.5f, 2, th.accent);
                for (int m : Economy.MILESTONES) rr(textX + barW * m / cp - 0.75f, by - 1.5f, 1.5f, 6.5f, 1, l >= m ? th.accent : th.muted);
                for (int m : Economy.MIL_EXTRA) if (m <= cp) rr(textX + barW * m / cp - 0.75f, by - 1.5f, 1.5f, 6.5f, 1, l >= m ? th.accent : th.muted);
                double[] q = e.quote(i, mode);
                boolean maxed = l >= cp, ok = !maxed && q[1] > 0 && q[0] <= e.money;
                rr(btnX, btnY, btnW, btnH, 10, ok ? th.accent : th.offBg);
                int fg = ok ? th.onAccent : th.offText;
                if (maxed) text("MAX", btnX + btnW / 2, btnY + btnH / 2 + 4 * fs, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                else {
                    text(L.f("+%s ур.", Math.max(1, (int) q[1])), btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text(fmt(q[1] > 0 ? q[0] : e.price(i, l)), btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                }
                if (ok) hit(btnX, y, 8 + 344 - btnX, ch, S_BUY, () -> { if (e.buy(i, mode)) { bumpT = now; act.keep.changed(); } });
                if (ok) say(L.f("%s, уровень %s. Купить уровней: %s, цена %s", darkBranch ? L.t(Content.DARK_NAMES[j]) : abilityName(group, j + 1), l, (int) q[1], fmt(q[0])));
            } else {
                String sub = e.autoOwned[i] ? L.f("Куплено · ур. %s/%s", l, e.cap(i)) : "Сама покупает уровни";
                text(sub, textX, y + ch * 0.64f, 10f * k, th.muted, false, Paint.Align.LEFT, barW);
                if (!e.autoOwned[i]) {
                    boolean ok = e.money >= e.autoPrice(i);
                    rr(btnX, btnY, btnW, btnH, 10, ok ? th.accent : th.offBg);
                    int fg = ok ? th.onAccent : th.offText;
                    text("Купить", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text(fmt(e.autoPrice(i)), btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                    if (ok) hit(btnX, y, 8 + 344 - btnX, ch, S_BUY, () -> { if (e.buyAuto(i)) { bumpT = now; act.keep.changed(); } });
                    if (ok) say(L.f("%s: купить автоулучшение, цена %s", abilityName(group, j + 1), fmt(e.autoPrice(i))));
                } else {
                    boolean on = e.autoOn[i];
                    rr(btnX, btnY, btnW, btnH, 10, on ? th.accent : th.offBg);
                    int fg = on ? th.onAccent : th.offText;
                    text(on ? "ВКЛ" : "ВЫКЛ", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text("авто", btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                    hit(btnX, y, 8 + 344 - btnX, ch, S_SWITCH, () -> { e.autoOn[i] = !e.autoOn[i]; act.keep.changed(); });
                    say(L.f("%s, автоулучшение", abilityName(group, j + 1)) + ": " + L.t(on ? "включено" : "выключено"));
                }
            }
        }
        th = base;
        // на высоком экране под списком остаётся место для графика
        float free = listBottom() - (top + 10 * rh);
        if (free > 130 && panes < 3) drawChart(8, top + 10 * rh + 2, 344, Math.min(240, free - 4));
    }

    /** Уровень для полоски: догоняет настоящий плавно. */
    private float showLevel(int i) {
        float l = e.levels[i];
        if (!animOn || !rowsReady || l < shown[i]) shown[i] = l;
        else if (l - shown[i] > 0.3f) { shown[i] += (l - shown[i]) * 0.28f; rowsMoving = true; } else shown[i] = l;
        return shown[i];
    }

    /** Вспышка на строке, когда способность проходит отметку: 1 сразу после, 0 через секунду. */
    private float milestoneGlow(int i) {
        int m = 0, l = e.levels[i];
        for (int x : Economy.MILESTONES) if (l >= x) m++;
        for (int x : Economy.MIL_EXTRA) if (l >= x) m++;
        if (rowsReady && m > milSeen[i]) milT[i] = now;
        milSeen[i] = m;
        float g = 1 - (now - milT[i]) / 1000f;
        if (g <= 0 || g > 1 || !animOn || milT[i] == 0) return 0;
        rowsMoving = true;
        return g;
    }

    private void drawPerks() {
        title("Перки");
        text(L.f("Общий уровень %s · ×%s", Fmt.group(e.total()), Fmt.dec(e.perkBonus(), 2)), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 230);
        float top = LIST_TOP, ph = Math.min(84, (listBottom() - top) / 8f), ch = ph - 4f;
        for (int i = 0; i < Economy.PERKS; i++) {
            final int kk = i;
            float y = top + i * ph, hh = Math.max(18, ch * 0.44f), cy = y + ch - hh - 5, cw = 159;
            boolean on = e.perkOn(i);
            int pick = e.perkPick[i];
            card(8, y, 344, ch, 12);
            if (on && pick == 0) ring(8, y, 344, ch, 12, 1.6f, th.accent);
            text(Content.PERKS[i], 18, y + ch * 0.3f, 12.5f, on ? th.ink : th.muted, true, Paint.Align.LEFT, 200);
            text(!on ? L.f("%s из %s ур.", Fmt.group(e.total()), Fmt.group(Economy.PERK_NEED[i])) : pick == 0 ? "выберите вариант" : "выбран до престижа", 342, y + ch * 0.3f, 9.5f, on && pick == 0 ? th.softText : th.muted, false, Paint.Align.RIGHT, 130);
            for (int v = 1; v <= 2; v++) {
                float x = v == 1 ? 15 : 15 + cw + 12;
                boolean can = on && pick == 0, sel = on && pick == v;
                rr(x, cy, cw, hh, 8, can ? th.accent : sel ? th.soft : th.offBg);
                text(Report.perk(i, v), x + cw / 2, cy + hh / 2 + 3.6f * fs, 10.5f, can ? th.onAccent : sel ? th.softText : Theme.alpha(th.offText, on ? 0.6f : 1f), can || sel, Paint.Align.CENTER, cw - 10);
            }
            hit(8, y, 344, ch, S_TAP, () -> openPerk(kk));
        }
    }

    void openPerk(int k) { askPerk = k; openOverlay(OV_PERK); }

    /** Выбор перка: что даёт каждый вариант сейчас и кому он подойдёт. Поменять его до престижа нельзя, поэтому одно лишнее нажатие здесь к месту. */
    private void drawPerkAsk(float x, float y, float w, float h) {
        final int k = askPerk; boolean on = e.perkOn(k); int pick = e.perkPick[k];
        text(Content.PERKS[k], x + 18, y + 34, 19, th.ink, true, Paint.Align.LEFT, w - 36);
        String sub = !on ? L.f("Откроется, когда всех уровней будет %s", Fmt.group(Economy.PERK_NEED[k])) : pick == 0 ? L.t("Выберите один вариант. Он действует до престижа.") : L.t("Выбор сделан и действует до престижа.");
        text(sub, x + 18, y + 54, 11, th.muted, false, Paint.Align.LEFT, w - 36);
        for (int v = 1; v <= 2; v++) {
            final int vv = v; float yy = y + 68 + (v - 1) * 136, bh = 128;
            boolean can = on && pick == 0, sel = on && pick == v;
            card(x + 14, yy, w - 28, bh, 14);
            if (sel) ring(x + 14, yy, w - 28, bh, 14, 2f, th.accent);
            text(Report.perk(k, v), x + 28, yy + 22, 13.5f, th.ink, true, Paint.Align.LEFT, w - 56);
            text(Report.perkNow(e, k, v), x + 28, yy + 38, 10.5f, th.softText, true, Paint.Align.LEFT, w - 56);
            paragraph(v == 1 ? Content.PERK_A_WHEN : Content.PERK_B_WHEN[k], x + 28, yy + 54, w - 56, 10.5f, th.muted, 13, 3);
            button(x + 26, yy + bh - 38, w - 52, 30, sel ? "Выбрано" : pick != 0 ? "Не выбрано" : on ? "Выбрать" : "Пока закрыт", can ? 0 : sel ? 1 : 2, S_BUY, !can ? null : () -> {
                if (!e.pickPerk(k, vv)) return;
                knownPerks = e.perkWaiting(); closeOverlay(); toast(L.f("Перк «%s» выбран", L.t(Content.PERKS[k]))); act.keep.changed();
            });
            if (can) say(L.f("Выбрать: %s", Report.perk(k, v)));
        }
        button(x + 14, y + h - 58, w - 28, 44, "Закрыть", 1, S_TAP, this::closeOverlay);
    }

    private void drawAuto() {
        text("Автоулучшения", 12, 113, 15, th.ink, true, Paint.Align.LEFT, 160);
        float x0 = W - 12 - (5 * 30 + 4 * 4);
        for (int g = 0; g < 5; g++) {
            final int gg = g;
            float x = x0 + g * 34;
            boolean on = autoGroup == g;
            rr(x, 93, 30, 26, 8, on ? th.accent : th.offBg);
            shape(g, x + 15, 106, 6, on ? th.onAccent : th.ink, 1.4f);
            hit(x - 1, 90, 32, 32, S_TAP, () -> autoGroup = gg);
            say(L.t(Content.TABS[g]) + (on ? L.t(", выбрано") : ""));
        }
        drawAbilityRows(autoGroup, true, false);
        if (panes > 1) {   // на планшете переключатель стоит под списком: полоска занята колонкой способностей
            float y = LIST_TOP + 10 * Math.min(64f, (listBottom() - LIST_TOP) / 10f) - 1;
            if (listBottom() - y < 24) y = navTop() - 30;
            segmented(8, Math.min(y, navTop() - 30), 344, 26, new String[]{"Тратить всё сразу", "Тратить бережно"}, e.autoMode, i -> { e.autoMode = i; act.keep.changed(); });
        }
    }

    // ---------------------------------------------------------------- фигуры
    private void drawFigures() {
        title("Фигуры");
        int done = Integer.bitCount(e.figDone);
        text(L.f("%s из 5 собрано", done), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 150);
        float top = LIST_TOP, ph = Math.min(130, (listBottom() - top) / 5f), ch = ph - 6f;
        for (int g = 0; g < 5; g++) {
            float y = top + g * ph;
            boolean ok = e.figDone(g);
            int c = ok ? 10 : e.figCount(g);
            card(8, y, 344, ch, 14);
            float cx = 52, cy = y + ch / 2, rad = Math.min(25f, ch / 2 - 8);
            float rot = ok && animOn ? (now % 24000) / 24000f * (float) (2 * Math.PI) : 0;
            path.reset();
            float[] nx = new float[10], ny = new float[10];
            for (int j = 0; j < 10; j++) {
                double a = -Math.PI / 2 + 2 * Math.PI * j / 10 + rot;
                nx[j] = cx + (float) Math.cos(a) * rad; ny[j] = cy + (float) Math.sin(a) * rad;
                if (j == 0) path.moveTo(nx[j], ny[j]); else path.lineTo(nx[j], ny[j]);
            }
            path.close();
            if (ok) { p.setStyle(Paint.Style.FILL); p.setColor(Theme.alpha(th.accent, 0.18f)); cv.drawPath(path, p); }
            p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.4f); p.setColor(ok ? th.accent : th.border); cv.drawPath(path, p);
            p.setStyle(Paint.Style.FILL);
            for (int j = 0; j < 10; j++) {
                boolean lit = ok || e.levels[g * 10 + j] >= 100;
                if (lit) { p.setColor(Theme.alpha(th.accent, 0.22f)); cv.drawCircle(nx[j], ny[j], 5.2f, p); p.setColor(th.accent); cv.drawCircle(nx[j], ny[j], 3.4f, p); }
                else { p.setColor(th.card); cv.drawCircle(nx[j], ny[j], 3.4f, p); p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.2f); p.setColor(th.border); cv.drawCircle(nx[j], ny[j], 3.4f, p); p.setStyle(Paint.Style.FILL); }
            }
            float tx = 96, tw = 344 + 8 - 14 - tx;
            text(Content.FIG_NAMES[g], tx, y + ch * 0.27f, 14, th.ink, true, Paint.Align.LEFT, tw);
            text(ok ? "Фигура собрана" : L.f("Все 10 способностей на 100 уровне: %s из 10", c), tx, y + ch * 0.46f, 10f, th.muted, false, Paint.Align.LEFT, tw);
            float by = y + ch * 0.58f;
            rr(tx, by, tw, 5, 2.5f, th.track); rr(tx, by, tw * c / 10f, 5, 2.5f, th.accent);
            text(L.f(ok ? "Работает: доход навсегда ×%s" : "Награда: доход навсегда ×%s", fmtMult(Content.FIG_MULT[g])), tx, y + ch * 0.86f, 10.5f, ok ? th.softText : th.muted, true, Paint.Align.LEFT, tw);
        }
    }

    // ---------------------------------------------------------------- награды
    private void drawAchievements() {
        title("Награды");
        text(L.f("%s из %s · +%s%", e.achDoneCount(), Content.ACH_COUNT, e.achPercent()), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 150);
        // готовые — вверх
        int[] order = new int[Content.ACH_COUNT]; int n = 0;
        for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) order[n++] = a;
        for (int a = 0; a < Content.ACH_COUNT; a++) if (!e.achReady(a) && !e.achDone(a)) order[n++] = a;
        for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achDone(a)) order[n++] = a;
        float rh = 52, y = LIST_TOP;
        beginScroll(LIST_TOP - 4, listBottom());
        for (int q = 0; q < n; q++) {
            final int a = order[q];
            boolean done = e.achDone(a), ready = e.achReady(a);
            card(8, y, 344, rh - 6, 12);
            float bx = 30, by = y + (rh - 6) / 2;
            if (done) { p.setStyle(Paint.Style.FILL); p.setColor(th.accent); cv.drawCircle(bx, by, 11, p); drawCheck(bx, by, th.onAccent); }
            else {
                p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.4f); p.setColor(ready ? th.accent : th.border); cv.drawCircle(bx, by, 11, p);
                p.setStyle(Paint.Style.FILL);
                double cur = e.achCur(a);
                String num = Content.ACH_GOAL[a] <= 100 && Content.ACH_GOAL[a] > 1 ? String.valueOf((int) cur) : "";
                if (!num.isEmpty()) text(num, bx, by + 3.5f * fs, 9.5f, th.muted, true, Paint.Align.CENTER, 18);
            }
            float tx = 52, right = ready ? 96 : 52;
            String desc = L.t(Content.ACH_DESC[a]);
            if (!done && !ready) desc += " · " + fmt(Math.min(e.achCur(a), Content.ACH_GOAL[a])) + "/" + fmt(Content.ACH_GOAL[a]);
            text(Content.ACH_NAMES[a], tx, y + 19, 13, th.ink, true, Paint.Align.LEFT, 344 + 8 - right - tx);
            text(desc, tx, y + 34, 10, th.muted, false, Paint.Align.LEFT, 344 + 8 - right - tx);
            if (ready) {
                float bw = 78;
                rr(352 - 8 - bw, y + 7, bw, 32, 10, th.accent);
                text(L.f("Забрать +%s%", Content.ACH_PCT[a]), 352 - 8 - bw / 2, y + 27, 11, th.onAccent, true, Paint.Align.CENTER, bw - 8);
                hit(352 - 8 - bw, y, bw + 8, rh - 6, S_REWARD, () -> {
                    if (e.claimAch(a)) { toast(L.f("Награда «%s»: доход +%s%", L.t(Content.ACH_NAMES[a]), Content.ACH_PCT[a])); act.keep.changed(); }
                });
            } else text("+" + Content.ACH_PCT[a] + "%", 352 - 14, y + 27, 11, done ? th.softText : th.muted, true, Paint.Align.RIGHT, 40);
            y += rh;
        }
        endScroll(y);
    }

    private void drawCheck(float x, float y, int color) {
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(2f); p.setColor(color); p.setStrokeCap(Paint.Cap.ROUND); p.setStrokeJoin(Paint.Join.ROUND);
        path.reset(); path.moveTo(x - 4.5f, y + 0.5f); path.lineTo(x - 1.2f, y + 3.8f); path.lineTo(x + 4.8f, y - 3.6f);
        cv.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
    }

    // ---------------------------------------------------------------- престиж
    private void drawPrestige() {
        title("Престиж");
        segmented(W - 12 - 124, 93, 124, 26, new String[]{"Путь", "Магазин"}, prestSub, i -> { prestSub = i; resetScroll(); });
        if (prestSub == 1) drawShop(); else drawPrestigePath();
    }

    private void drawPrestigePath() {
        float x = 8, w = 344, y = LIST_TOP, bottom = listBottom();
        boolean encore = e.prestige >= Economy.PRESTIGE_MAX;
        beginScroll(LIST_TOP - 4, bottom - 52);
        card(x, y, w, 84, 14);
        text("Бонус престижа", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text("×" + fmtMult(e.prestigeMult()), x + 14, y + 56, 30, th.ink, true, Paint.Align.LEFT, 120);
        text("Следующий", x + w - 14, y + 22, 11, th.muted, false, Paint.Align.RIGHT, 150);
        text("×" + fmtMult(Economy.prestigeMultAt(e.prestige + 1)), x + w - 14, y + 54, 26, th.accent, true, Paint.Align.RIGHT, 120);
        text(L.f("Получено: %s · очков: %s", e.prestige, e.pts), x + 14, y + 75, 10.5f, th.muted, false, Paint.Align.LEFT, 300);
        y += 90;
        int maxed = e.maxedCount(), need = e.breaksNeeded(), broken = e.brokenCount();
        card(x, y, w, need > 0 ? 100 : 66, 14);
        text("Все способности на 500 уровне", x + 14, y + 24, 12.5f, th.ink, true, Paint.Align.LEFT, w - 110);
        text(L.f("%s из %s", maxed, Economy.PRESTIGE_NEED), x + w - 14, y + 24, 11, th.muted, true, Paint.Align.RIGHT, 80);
        rr(x + 14, y + 38, w - 28, 6, 3, th.track);
        rr(x + 14, y + 38, (w - 28) * maxed / Economy.PRESTIGE_NEED, 6, 3, th.accent);
        if (need > 0) {
            text("Сломать предел: «Мир», вкладка «Вызов»", x + 14, y + 64, 12.5f, th.ink, true, Paint.Align.LEFT, w - 110);
            text(L.f("%s из %s", broken, need), x + w - 14, y + 64, 11, th.muted, true, Paint.Align.RIGHT, 80);
            rr(x + 14, y + 78, w - 28, 6, 3, th.track);
            rr(x + 14, y + 78, (w - 28) * Math.min(1f, broken / (float) need), 6, 3, th.accent);
        }
        y += need > 0 ? 106 : 72;
        int from = Math.max(1, e.prestige - 1);
        card(x, y, w, 116, 14);
        for (int q = 0; q < 4; q++) {
            int k = from + q;
            float yy = y + 6 + q * 26;
            boolean done = e.prestige >= k, next = e.prestige + 1 == k;
            p.setStyle(done ? Paint.Style.FILL : Paint.Style.STROKE); p.setStrokeWidth(1.6f);
            p.setColor(done || next ? th.accent : th.muted);
            cv.drawCircle(x + 24, yy + 12, 6.5f, p);
            p.setStyle(Paint.Style.FILL);
            String name = k > Economy.PRESTIGE_MAX ? L.f("Бис %s — ×%s", k - Economy.PRESTIGE_MAX, fmtMult(Economy.prestigeMultAt(k))) : L.f("Престиж %s — ×%s", k, fmtMult(Economy.prestigeMultAt(k)));
            if (k == Economy.DARK_OPEN_AT) name += L.t(" · открывает Тьму");
            text(name, x + 42, yy + 16, 12.5f, th.ink, done || next, Paint.Align.LEFT, 200);
            text(done ? "получен" : next ? "следующий" : "позже", x + w - 14, yy + 16, 10.5f, done ? th.softText : th.muted, false, Paint.Align.RIGHT, 90);
        }
        y += 122;
        y = paragraph(encore ? "Бис — престиж после третьего. Каждый бис прибавляет к множителю 5, и цены растут почти вровень с ним. Бис нужен ради очков, наград и рекордов."
                : "Престиж обнуляет деньги, уровни и выбор перков. Остаются автоулучшения, фигуры, награды, самоцветы, питомцы и реликвии. За престиж дают очки для магазина.", x + 4, y + 8, w - 8, 10.5f, th.muted, 13.5f, 4);
        endScroll(y);
        float bh = 44, by = bottom - bh;
        if (e.canPrestige()) button(x, by, w, bh, L.f("Получить престиж ×%s · +%s оч.", fmtMult(Economy.prestigeMultAt(e.prestige + 1)), e.nextPrestigePoints()), 0, S_OPEN, () -> act.confirmPrestige());
        else if (maxed < Economy.PRESTIGE_NEED) button(x, by, w, bh, L.f("До 500 уровня осталось способностей: %s", Economy.PRESTIGE_NEED - maxed), 2, -1, null);
        else button(x, by, w, bh, L.f("Осталось сломать предел: %s", need - broken), 2, -1, null);
    }

    private void drawShop() {
        float x = 8, w = 344, y = LIST_TOP;
        card(x, y, w, 72, 14);
        text("Очки престижа", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text(String.valueOf(e.pts), x + 14, y + 56, 30, th.ink, true, Paint.Align.LEFT, 100);
        paragraph("Даются за каждый престиж. Улучшения остаются навсегда.", x + 120, y + 34, w - 134, 10.5f, th.muted, 13, 3);
        y += 80;
        float ih = Math.min(66, (listBottom() - y) / Content.SHOP_COST.length - 6);
        for (int k = 0; k < Content.SHOP_COST.length; k++) {
            final int kk = k;
            card(x, y, w, ih, 14);
            text(Content.SHOP_NAMES[k], x + 14, y + ih * 0.3f, 13, th.ink, true, Paint.Align.LEFT, w - 120);
            text(Content.SHOP_DESC[k], x + 14, y + ih * 0.52f, 10, th.muted, false, Paint.Align.LEFT, w - 120);
            float px = x + 14, py = y + ih - 12;
            for (int s = 0; s < Content.SHOP_MAX[k]; s++) { rr(px + s * 17, py, 14, 5, 2.5f, s < e.shop[k] ? th.accent : th.track); }
            boolean maxed = e.shopMaxed(k), ok = !maxed && e.pts >= e.shopPrice(k);
            float bw = 84, bh = Math.min(34, ih - 10), bx = x + w - 12 - bw, by = y + (ih - bh) / 2;
            rr(bx, by, bw, bh, 10, ok ? th.accent : th.offBg);
            text(maxed ? "MAX" : L.f("Купить %s оч.", e.shopPrice(k)), bx + bw / 2, by + bh / 2 + 4 * fs, 11, ok ? th.onAccent : th.offText, true, Paint.Align.CENTER, bw - 8);
            if (ok) hit(bx - 4, y, bw + 16, ih, S_BUY, () -> { if (e.shopBuy(kk)) act.keep.changed(); });
            y += ih + 6;
        }
    }

    // ---------------------------------------------------------------- реликвии
    private int rarityColor(int r) { return r == 2 ? th.gold : r == 1 ? th.accent : th.muted; }

    private void gem(float x, float y, float r, int rarity, boolean on) { shape(11, x, y, r, on ? rarityColor(rarity) : th.muted, 1.6f); }

    private void drawRelics() {
        title("Реликвии");
        int used = 0; for (int s = 0; s < e.slots(); s++) if (e.equip[s] >= 0) used++;
        text(L.f("Надето %s из %s", used, e.slots()), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 150);
        beginScroll(LIST_TOP - 4, listBottom());
        float y = LIST_TOP, sw = (344 - 16) / 3f, sh = 106;
        for (int s = 0; s < 3; s++) {
            final int slot = s;
            float x = 8 + s * (sw + 8);
            int r = e.equip[s];
            if (s >= e.slots()) {
                rr(x, y, sw, sh, 14, th.tile);
                shape(11, x + sw / 2, y + 36, 10, th.muted, 1.4f);
                text("Закрыт", x + sw / 2, y + 66, 11, th.muted, true, Paint.Align.CENTER, sw - 10);
                text("магазин престижа", x + sw / 2, y + 80, 8.5f, th.muted, false, Paint.Align.CENTER, sw - 10);
            } else if (r < 0) {
                card(x, y, sw, sh, 14);
                p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.4f); p.setColor(th.border);
                text("+", x + sw / 2, y + 48, 26, th.muted, false, Paint.Align.CENTER, 0);
                text("Пусто", x + sw / 2, y + 70, 11.5f, th.ink, true, Paint.Align.CENTER, sw - 10);
                text("выберите ниже", x + sw / 2, y + 85, 9, th.muted, false, Paint.Align.CENTER, sw - 10);
            } else {
                card(x, y, sw, sh, 14);
                ring(x, y, sw, sh, 14, 1.4f, Theme.alpha(rarityColor(Content.RELIC_RARITY[r]), 0.55f));
                gem(x + sw / 2, y + 17, 9, Content.RELIC_RARITY[r], true);
                text(Content.RELIC_NAMES[r], x + sw / 2, y + 40, 10.5f, th.ink, true, Paint.Align.CENTER, sw - 8);
                text(Content.RARITY_NAMES[Content.RELIC_RARITY[r]], x + sw / 2, y + 53, 9, rarityColor(Content.RELIC_RARITY[r]), true, Paint.Align.CENTER, sw - 8);
                paragraphCentered(Content.RELIC_EFFECT[r], x + sw / 2, y + 67, sw - 10, 8.5f, th.muted, 10.5f, 4);
                hit(x, y, sw, sh, S_TAP, () -> { e.unequip(slot); act.keep.changed(); });
            }
        }
        y += sh + 10;
        text("В запасе", 14, y + 12, 11, th.muted, true, Paint.Align.LEFT, 100);
        if (used > 0) text("нажмите на реликвию в слоте, чтобы снять", W - 12, y + 12, 9, th.muted, false, Paint.Align.RIGHT, 220);
        y += 22;
        int shown = 0;
        boolean freeSlot = false; for (int s = 0; s < e.slots(); s++) if (e.equip[s] < 0) freeSlot = true;
        for (int r = 0; r < Content.RELICS; r++) {
            if (!e.owns(r) || e.has(r)) continue;
            final int rel = r; shown++;
            float rh = 50;
            card(8, y, 344, rh, 12);
            gem(30, y + rh / 2, 10, Content.RELIC_RARITY[r], true);
            float tx = 52;
            text(Content.RELIC_NAMES[r], tx, y + 20, 13, th.ink, true, Paint.Align.LEFT, 190);
            text(Content.RARITY_NAMES[Content.RELIC_RARITY[r]], tx, y + 35, 9.5f, rarityColor(Content.RELIC_RARITY[r]), true, Paint.Align.LEFT, 80);
            text(Content.RELIC_EFFECT[r], tx + 62, y + 35, 9.5f, th.muted, false, Paint.Align.LEFT, 344 + 8 - 90 - tx - 62);
            float bw = 70;
            rr(352 - 8 - bw, y + 9, bw, 32, 10, freeSlot ? th.accent : th.offBg);
            text("Надеть", 352 - 8 - bw / 2, y + 29, 11.5f, freeSlot ? th.onAccent : th.offText, true, Paint.Align.CENTER, bw - 8);
            if (freeSlot) hit(352 - 8 - bw, y, bw + 8, rh, S_REWARD, () -> { if (e.equipRelic(rel)) act.keep.changed(); });
            y += rh + 6;
        }
        if (shown == 0) {
            card(8, y, 344, 72, 12);
            paragraphCentered(Integer.bitCount(e.relicOwned) == 0
                    ? "Пока ни одной реликвии. Их дарят седьмой подарок дня и каждый престиж."
                    : "Все найденные реликвии уже надеты.", 180, y + 30, 300, 11, th.muted, 14, 3);
            y += 78;
        }
        endScroll(y);
    }

    // ---------------------------------------------------------------- страница «Мир»
    private void fillPoly(float[] pts, float cx, float cy, float sc, int color) {
        if (pts.length < 6) return;
        path.reset();
        for (int j = 0; j < pts.length / 2; j++) {
            float xx = cx + pts[j * 2] * sc, yy = cy + pts[j * 2 + 1] * sc;
            if (j == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
        }
        path.close();
        p.setStyle(Paint.Style.FILL); p.setColor(color); cv.drawPath(path, p);
    }

    /** Шар в виде skin: цветной круг с белым значком. */
    private void drawBallAt(float cx, float cy, float r, int skin) {
        p.setStyle(Paint.Style.FILL); p.setColor(Content.SKIN_COLOR[skin]); cv.drawCircle(cx, cy, r, p);
        p.setColor(Theme.alpha(0xffFFFFFF, 0.35f)); cv.drawCircle(cx - r * 0.3f, cy - r * 0.35f, r * 0.28f, p);
        for (float[] poly : World.glyph(skin)) fillPoly(poly, cx, cy, r * 0.62f, 0xffFFFFFF);
    }

    /** Питомец: круглое тельце с глазами; у каждого своя деталь. */
    private void drawPet(int k, float cx, float cy, float r) {
        int col = Content.PET_COLOR[k];
        p.setStyle(Paint.Style.FILL);
        if (k == 0) fillPoly(new float[]{-0.45f, -0.7f, 0f, -1.75f, 0.45f, -0.7f}, cx, cy, r, 0xffF2C14E);
        if (k == 1) { fillPoly(new float[]{-0.95f, -0.3f, -0.8f, -1.45f, -0.1f, -0.8f}, cx, cy, r, col); fillPoly(new float[]{0.95f, -0.3f, 0.8f, -1.45f, 0.1f, -0.8f}, cx, cy, r, col); }
        if (k == 2) fillPoly(new float[]{-0.7f, -0.75f, -0.5f, -1.5f, 0.5f, -1.5f, 0.7f, -0.75f}, cx, cy, r, 0xff2B6B50);
        p.setColor(col); cv.drawCircle(cx, cy, r, p);
        p.setColor(0xffFFFFFF); cv.drawCircle(cx - r * 0.38f, cy - r * 0.15f, r * 0.27f, p); cv.drawCircle(cx + r * 0.38f, cy - r * 0.15f, r * 0.27f, p);
        p.setColor(0xff1B2340); cv.drawCircle(cx - r * 0.34f, cy - r * 0.1f, r * 0.13f, p); cv.drawCircle(cx + r * 0.42f, cy - r * 0.1f, r * 0.13f, p);
    }

    private void drawWorldIcon(World.Row r, float cx, float cy, boolean dim) {
        int col = dim ? Theme.alpha(r.color, 0.45f) : r.color;
        p.setStyle(Paint.Style.FILL);
        switch (r.icon) {
            case World.I_WORLD: p.setColor(col); cv.drawCircle(cx, cy, 11, p); p.setColor(Theme.alpha(0xffFFFFFF, 0.3f)); cv.drawCircle(cx - 3.5f, cy - 4, 4, p); break;
            case World.I_GEM: fillPoly(new float[]{-0.85f, -0.3f, -0.5f, -0.9f, 0.5f, -0.9f, 0.85f, -0.3f, 0, 1f}, cx, cy, 11, col); fillPoly(new float[]{-0.5f, -0.9f, 0f, -0.3f, 0.5f, -0.9f}, cx, cy, 11, Theme.alpha(0xffFFFFFF, 0.35f)); break;
            case World.I_PET: if (r.dim) { p.setColor(col); cv.drawCircle(cx, cy, 10, p); text("?", cx, cy + 5, 14, 0xffFFFFFF, true, Paint.Align.CENTER, 0); } else drawPet(r.idx, cx, cy + 2, 10); break;
            case World.I_BOOK: fillPoly(new float[]{-1f, -0.7f, 0f, -0.45f, 0f, 0.8f, -1f, 0.55f}, cx, cy, 11, col); fillPoly(new float[]{1f, -0.7f, 0f, -0.45f, 0f, 0.8f, 1f, 0.55f}, cx, cy, 11, Theme.alpha(col, 0.7f)); break;
            case World.I_SKIN: drawBallAt(cx, cy, 12, r.idx); if (r.dim) { p.setColor(Theme.alpha(th.card, 0.55f)); cv.drawCircle(cx, cy, 12.5f, p); } break;
            case World.I_SCHOOL: shape(r.idx < 0 ? 6 : r.idx == 0 ? 0 : r.idx == 1 ? 1 : 3, cx, cy, 11, col, 2f); break;
            case World.I_TRIAL: for (float[] poly : World.glyph(5)) fillPoly(poly, cx, cy, 12, col); break;
            case World.I_BREAK: fillPoly(new float[]{0, -1f, 0.8f, -0.05f, 0.3f, -0.05f, 0.3f, 0.9f, -0.3f, 0.9f, -0.3f, -0.05f, -0.8f, -0.05f}, cx, cy, 11, col); break;
            default: p.setColor(col); cv.drawCircle(cx, cy, 5, p);
        }
    }

    private float worldRow(World.Row r, float y) {
        if (r.kind == World.K_HEAD) {
            text(r.title, 14, y + 16, 11.5f, th.ink, true, Paint.Align.LEFT, 190);
            if (!r.right.isEmpty()) text(r.right, W - 14, y + 16, 9.5f, th.muted, false, Paint.Align.RIGHT, 150);
            return y + 24;
        }
        if (r.kind == World.K_TEXT) return paragraph(r.title, 14, y + 12, 332, 10.5f, th.muted, 13.5f, 8) + 4;
        if (r.kind == World.K_BIG) {
            card(8, y, 344, 66, 14);
            text(r.title, 180, y + 38, 28, th.ink, true, Paint.Align.CENTER, 320);
            text(r.sub, 180, y + 56, 10.5f, th.muted, false, Paint.Align.CENTER, 320);
            return y + 74;
        }
        boolean noted = !r.note.isEmpty();
        float h = noted ? 66 : 54;
        card(8, y, 344, h, 12);
        if (r.sel) ring(8, y, 344, h, 12, 2f, th.accent);
        drawWorldIcon(r, 31, y + h / 2, r.dim);
        float btnW = 84, btnX = 8 + 344 - 7 - btnW, tx = 54;
        boolean hasBtn = !r.btn.isEmpty();
        float tw = (hasBtn ? btnX : 8 + 344 - 70) - 8 - tx;
        text(r.title, tx, y + (noted ? 20 : h * 0.36f), 12.5f, r.dim ? th.muted : th.ink, true, Paint.Align.LEFT, tw);
        text(r.sub, tx, y + (noted ? 36 : h * 0.6f), 9.5f, th.muted, false, Paint.Align.LEFT, tw);
        if (noted) text(r.note, tx, y + 51, 9.5f, th.softText, false, Paint.Align.LEFT, tw);
        if (r.frac >= 0) { rr(tx, y + h * 0.76f, tw, 4, 2, th.track); rr(tx, y + h * 0.76f, tw * (float) Math.min(1, r.frac), 4, 2, r.on ? th.accent : th.muted); }
        if (hasBtn) {
            float bh = h - 14, by = y + 7;
            rr(btnX, by, btnW, bh, 10, r.on ? th.accent : (r.sel ? th.soft : th.offBg));
            int fg = r.on ? th.onAccent : (r.sel ? th.softText : th.offText);
            if (r.right.isEmpty()) text(r.btn, btnX + btnW / 2, by + bh / 2 + 4 * fs, 11.5f, fg, true, Paint.Align.CENTER, btnW - 6);
            else { text(r.btn, btnX + btnW / 2, by + bh * 0.44f, 11.5f, fg, true, Paint.Align.CENTER, btnW - 6); text(r.right, btnX + btnW / 2, by + bh * 0.8f, 9f, fg, false, Paint.Align.CENTER, btnW - 6); }
            if (r.on && r.act != null) { hit(btnX, y, 8 + 344 - btnX, h, S_BUY, () -> runWorldAct(r)); say(L.t(r.btn) + ": " + L.t(r.title) + (r.right.isEmpty() ? "" : ", " + L.t(r.right))); }
        } else if (!r.right.isEmpty()) text(r.right, 8 + 344 - 12, y + h * 0.5f, 9.5f, th.muted, false, Paint.Align.RIGHT, 80);
        return y + h + 6;
    }

    private void runWorldAct(World.Row r) {
        String msg = r.act.run();
        if (msg != null) toast(msg);
        act.keep.changed();
        bumpT = now;
    }

    private void drawWorld() {
        title("Мир");
        segmented(58, 93, 290, 26, Content.WORLD_TABS, worldSub, i -> { worldSub = i; resetScroll(); });
        java.util.ArrayList<World.Row> rows = World.rows(e, worldSub);
        beginScroll(LIST_TOP - 4, listBottom());
        float y = LIST_TOP;
        for (World.Row r : rows) y = worldRow(r, y);
        endScroll(y);
    }

    // ---------------------------------------------------------------- нижнее меню
    private void drawNav(int from, int to, int cols) {
        float top = navTop();
        card(8, top, 344, navH(), 18);
        float cw = (344 - 8) / (float) cols;
        for (int i = from; i < to; i++) {
            final int pg = i;
            int q = i - from;
            float x = 12 + (q % cols) * cw, y = top + 3 + (q / cols) * 40;
            boolean on = !settings && (panes == 1 ? page == i : i == pageL || i == pageR);
            if (panes > 1 && i <= Content.P_DARK) on = i == pageL;
            boolean closed = !e.pageOpen(i);
            if (on) rr(x + 1, y + 1, cw - 2, 38, 12, th.navActive);
            int c = on ? th.softText : th.ink;
            if ((i == Content.P_DARK && !e.darkOpen()) || closed) c = Theme.alpha(th.ink, 0.38f);
            shape(i == Content.P_STATS ? 14 : i, x + cw / 2, y + 14, 6.2f, c, 1.5f);
            text(closed ? "???" : Content.TABS[i], x + cw / 2, y + 33, 8.8f, c, true, Paint.Align.CENTER, cw - 3);
            boolean dot = (i == Content.P_ACH && e.achReadyCount() > 0) || (i == Content.P_PREST && e.canPrestige()) || (i == Content.P_WORLD && !closed && World.attention(e) > 0) || (i == Content.P_PERKS && e.perkWaiting() > 0);
            if (dot) { p.setStyle(Paint.Style.FILL); p.setColor(th.danger); cv.drawCircle(x + cw - 8, y + 8, 3f, p); }
            hit(x, y, cw, 40, S_NAV, () -> { if (e.pageOpen(pg)) go(pg); else toast(L.f("Откроется позже: %s", e.pageHint(pg))); });
            say(closed ? L.f("Закрытая вкладка: %s", e.pageHint(pg)) : L.t(Content.TABS[i]) + (on ? L.t(", выбрано") : "") + (dot ? L.t(", есть новое") : ""));
        }
    }

    // ---------------------------------------------------------------- уведомление
    private void drawToast() {
        long age = now - toastT0;
        if (age > 3000 || toastText.isEmpty()) return;
        float a = !animOn ? 1 : age < 200 ? age / 200f : age > 2600 ? (3000 - age) / 400f : 1f;
        p.setTypeface(BOLD); p.setTextSize(11.5f * fs);
        float w = Math.min(320, p.measureText(toastText) + 28);
        boolean two = p.measureText(toastText) + 28 > 320;
        float h = two ? 46 : 32, y = (settings && panes == 1 ? H - 70 : navTop() - STRIP_H - h - 14) + (1 - ease(Math.min(1, age / 200f))) * 10;
        rr(180 - w / 2, y, w, h, 14, Theme.alpha(th.dark ? th.ink : 0xff16213A, 0.95f * a));
        int fg = th.dark ? th.bg : 0xffFFFFFF;
        if (two) paragraphCentered(toastText, 180, y + 19, w - 20, 11.5f, Theme.alpha(fg, a), 14, 2);
        else text(toastText, 180, y + h / 2 + 4 * fs, 11.5f, Theme.alpha(fg, a), true, Paint.Align.CENTER, w - 20);
    }

    // ---------------------------------------------------------------- всплывающие окна
    private void closeOverlay() { overlay = OV_NONE; }

    private void claimOffline() {
        e.claimOffline(offAmount); offAmount = 0;
        act.keep.saveLater();
        overlay = OV_NONE;
        checkDaily();
    }

    private void claimDaily() {
        long today = todayNumber();
        int day = e.dailyDay(today);
        double amount = day == 0 ? 0 : e.dailyAmount(day);
        int relic = e.claimDaily(today, rnd);
        if (relic == -2) { closeOverlay(); return; }
        act.keep.changed();
        closeOverlay();
        String msg = L.f("Подарок дня: +%s", fmt(amount));
        if (day == 7) msg += relic >= 0 ? L.f(" и реликвия «%s»", L.t(Content.RELIC_NAMES[relic])) : L.t(" и 5 очков престижа");
        toast(msg);
        act.sfx(S_REWARD);
    }

    private void drawOverlay() {
        float t = Math.min(1, (now - overlayT0) / 280f), k = 0.92f + 0.08f * ease(t);
        if (!animOn) k = 1;
        rr(-ox - padL / scale - 2, -padT / scale - 2, WT + (padL + padR) / scale + 4, H + (padT + padB) / scale + 4, 0, Theme.alpha(th.scrim, animOn ? ease(t) : 1));
        Runnable dismiss = overlay == OV_DAILY ? () -> { dailyDismissedDay = todayNumber(); closeOverlay(); } : overlay == OV_PRESTIGE || overlay == OV_GUEST || overlay == OV_PERK ? this::closeOverlay : () -> { };
        firstHit = hits.size(); said.clear(); cards.clear();
        hit(-ox, 0, WT, H, dismiss);
        if (lastHit != null) lastHit.mute = true;
        if (overlay == OV_PRESTIGE) { drawCelebrate(t); return; }
        float sh = overlay == OV_OFFLINE ? 330 : overlay == OV_GUEST ? 330 : overlay == OV_HELLO ? 392 : overlay == OV_PERK ? 404 : 364, sx = 22, sw = W - 44, sy = Math.max(30, (H - sh) / 2 - 20);
        cv.save(); cv.translate(180, sy + sh / 2); cv.scale(k, k); cv.translate(-180, -(sy + sh / 2));
        card(sx, sy, sw, sh, 24);
        hit(sx, sy, sw, sh, () -> { });
        if (lastHit != null) lastHit.mute = true;
        if (overlay == OV_OFFLINE) drawOffline(sx, sy, sw, sh);
        else if (overlay == OV_GUEST) drawGuest(sx, sy, sw, sh);
        else if (overlay == OV_HELLO) drawHello(sx, sy, sw, sh);
        else if (overlay == OV_PERK) drawPerkAsk(sx, sy, sw, sh);
        else drawDaily(sx, sy, sw, sh);
        cv.restore();
    }

    private void drawOffline(float x, float y, float w, float h) {
        text("С возвращением", x + 18, y + 40, 21, th.ink, true, Paint.Align.LEFT, w - 36);
        paragraph(L.f("Вас не было %s. За это время накопилось:", fmtTime(offSeconds)), x + 18, y + 64, w - 36, 12, th.muted, 16, 2);
        float c = animOn ? ease((now - overlayT0 - 250) / 1300f) : 1;
        text("+" + fmt(offAmount * c), x + 18, y + 126, 32, th.accent, true, Paint.Align.LEFT, w - 36);
        int bonus = e.offlineBonusPercent();
        text(L.f("Доход %s /с", fmt(e.income())) + (bonus > 0 ? L.f(" · бонус отсутствия +%s%", bonus) : L.t(" · половина обычного")), x + 18, y + 146, 10.5f, th.muted, false, Paint.Align.LEFT, w - 36);
        float by = y + 172;
        text("Накоплено", x + 18, by, 10.5f, th.muted, false, Paint.Align.LEFT, 100);
        text(fmtTime(offSeconds), x + w - 18, by, 10.5f, th.muted, false, Paint.Align.RIGHT, 140);
        rr(x + 18, by + 8, w - 36, 8, 4, th.track);
        rr(x + 18, by + 8, (w - 36) * (float) Math.min(1, offSeconds / e.offlineMax()) * c, 8, 4, th.accent);
        paragraph(L.f("Без вас набегает половина обычного дохода. После %s ч — медленнее, до трёх суток. Бонус дают магазин престижа, изумруды и питомец Соня.", e.offlineMax() / 3600), x + 18, y + 218, w - 36, 10.5f, th.muted, 14, 3);
        button(x + 18, y + h - 66, w - 36, 48, "Забрать", 0, S_REWARD, this::claimOffline);
    }

    private void drawDaily(float x, float y, float w, float h) {
        long today = todayNumber();
        int day = e.dailyDay(today), streak = e.streakNow(today);
        text("Ежедневный подарок", x + 18, y + 40, 21, th.ink, true, Paint.Align.LEFT, w - 36);
        text(L.f("Забрано подарков: %s из 7", streak), x + 18, y + 62, 12, th.muted, false, Paint.Align.LEFT, w - 36);
        float gx = x + 18, gw = (w - 36 - 3 * 8) / 4f, gy = y + 80, gh = 70;
        for (int d = 1; d <= 7; d++) {
            int row = d <= 4 ? 0 : 1, col = d <= 4 ? d - 1 : d - 5;
            float tx = gx + col * (gw + 8), ty = gy + row * (gh + 8), tw = d == 7 ? gw * 2 + 8 : gw;
            boolean done = d <= streak, cur = d == day;
            rr(tx, ty, tw, gh, 12, done ? th.soft : th.tile);
            if (cur) ring(tx, ty, tw, gh, 12, 2f, th.accent);
            text(cur ? "Сегодня" : L.f("Подарок %s", d), tx + tw / 2, ty + 16, 10, th.muted, true, Paint.Align.CENTER, tw - 6);
            float ix = tx + tw / 2, iy = ty + 36;
            if (done) drawCheck(ix, iy, th.accent);
            else if (d == 7) gem(ix, iy, 9, 2, true);
            else { p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.6f); p.setColor(th.accent); cv.drawCircle(ix, iy, 8.5f, p); p.setStyle(Paint.Style.FILL);
                p.setStrokeWidth(1.6f); p.setStyle(Paint.Style.STROKE); cv.drawLine(ix - 4, iy, ix + 4, iy, p); cv.drawLine(ix, iy - 4, ix, iy + 4, p); p.setStyle(Paint.Style.FILL); }
            text(Content.DAILY_LABEL[d - 1], tx + tw / 2, ty + 60, 11, th.ink, true, Paint.Align.CENTER, tw - 6);
        }
        paragraph("Дни можно пропускать: следующий подарок подождёт. Седьмой приносит реликвию.", x + 18, gy + 2 * gh + 30, w - 36, 10.5f, th.muted, 14, 2);
        button(x + 18, y + h - 66, w - 36, 48, L.f("Забрать +%s", fmt(e.dailyAmount(Math.max(1, day)))), 0, -1, this::claimDaily);
    }

    private void drawGuest(float x, float y, float w, float h) {
        int g = e.guest;
        if (g < 0) { closeOverlay(); return; }
        drawBallAt(x + w / 2, y + 44, 26, GUEST_SKIN[g]);
        text(Content.GUEST_NAMES[g], x + w / 2, y + 96, 19, th.ink, true, Paint.Align.CENTER, w - 36);
        paragraphCentered(Content.GUEST_TEXT[g], x + w / 2, y + 116, w - 40, 11.5f, th.muted, 15, 3);
        float by = y + 164;
        for (int v = 0; v < 2; v++) {
            final int vv = v;
            boolean can = e.guestCan(v);
            float bh = 58, yy = by + v * (bh + 8);
            rr(x + 16, yy, w - 32, bh, 14, can ? (v == 0 ? th.accent : th.soft) : th.offBg);
            int fg = can ? (v == 0 ? th.onAccent : th.softText) : th.offText;
            text(Content.GUEST_BTN[g][v], x + w / 2, yy + 23, 14, fg, true, Paint.Align.CENTER, w - 50);
            String eff = L.t(Content.GUEST_EFFECT[g][v]);
            if (g == 5 && v == 0 && !can) eff = e.allRelics() ? L.t("Все реликвии уже собраны") : L.f("Нужно 6 самоцветов, у вас %s", e.gemsTotal());
            if (g == 3 && v == 1 && !can) eff = L.t("Все питомцы уже выросли");
            if (g == 1 && v == 1) eff = L.f("Уровней последней способности: +%s", e.tunerLevels());
            text(eff, x + w / 2, yy + 41, 10.5f, fg, false, Paint.Align.CENTER, w - 44);
            if (can) hit(x + 16, yy, w - 32, bh, -1, () -> answer(vv));
        }
        text("Гость подождёт, если вы ещё не решили", x + w / 2, y + h - 14, 10, th.muted, false, Paint.Align.CENTER, w - 36);
    }

    private void answer(int v) {
        int g = e.guest, up = g == 1 ? e.tunerLevels() : 0, res = e.answerGuest(v, rnd);
        knownGuest = -1;
        closeOverlay();
        act.sfx(S_REWARD); act.keep.changed(); bumpT = now;
        if (g == 5 && v == 0) toast(L.f("Найдена реликвия «%s»", res >= 0 ? L.t(Content.RELIC_NAMES[res]) : "?"));
        else if (g == 2 && v == 1) toast(L.f("Получен самоцвет: %s", L.t(Content.GEM_NAMES[Math.max(0, res)])));
        else if (g == 1 && v == 1) toast(L.f("Уровней последней способности: +%s", up));
        else toast(Content.GUEST_EFFECT[g][v]);
    }

    private void drawHello(float x, float y, float w, float h) {
        drawBallAt(x + w / 2, y + 42, 22, 0);
        text("Добро пожаловать в «Клик»", x + w / 2, y + 90, 18, th.ink, true, Paint.Align.CENTER, w - 32);
        String[] head = {"Нажимать всё время не нужно", "Отметки удваивают доход", "Решения важнее скорости"};
        String[] body = {"Способности играют сами. Ваше дело — выбирать, что улучшить.", "Черточки на полоске способности: на каждой её доход растёт вдвое.", "Перки, школы, миры и гости предлагают выбор. Подсказка внизу покажет ближайшую цель."};
        float yy = y + 112;
        for (int k = 0; k < 3; k++) {
            shape(k + 1, x + 30, yy + 18, 9, th.accent, 2f);
            text(head[k], x + 52, yy + 10, 12.5f, th.ink, true, Paint.Align.LEFT, w - 68);
            paragraph(body[k], x + 52, yy + 26, w - 68, 10.5f, th.muted, 13.5f, 3);
            yy += 70;
        }
        button(x + 18, y + h - 62, w - 36, 46, "Играть", 0, S_REWARD, () -> { closeOverlay(); checkDaily(); });
    }

    // ---------------------------------------------------------------- итоги: числа, график дохода, забеги
    private void drawStats() {
        title("Итоги");
        text(L.f("Время в игре: %s", fmtTime(e.playSeconds)), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 200);
        beginScroll(LIST_TOP - 4, listBottom());
        float y = LIST_TOP, tw = (344 - 8) / 2f;
        String[] nm = {"Заработано за всё время", "Рекорд дохода", "Куплено уровней", "Принято гостей", "Престижей", "Способностей на 500 ур."};
        String[] vl = {fmt(e.history.totalEarned), L.f("%s /с", fmt(e.history.maxIncome)), fmt(e.bought), String.valueOf(e.guestsMet), String.valueOf(e.prestige), L.f("%s из %s", e.maxedCount(), Economy.COUNT)};
        for (int k = 0; k < 6; k++) {
            float x = 8 + (k % 2) * (tw + 8), yy = y + (k / 2) * 54;
            card(x, yy, tw, 48, 12);
            text(vl[k], x + 12, yy + 23, 16, th.ink, true, Paint.Align.LEFT, tw - 24);
            text(nm[k], x + 12, yy + 38, 9.5f, th.muted, false, Paint.Align.LEFT, tw - 24);
        }
        y += 3 * 54;
        drawChart(8, y, 344, 210);
        y += 218;
        y = drawParts(y);
        History hs = e.history;
        float rows = hs.runs + 1, mx = (float) Math.max(60, e.playSeconds - hs.runStart);
        for (int k = 0; k < hs.runs; k++) mx = Math.max(mx, hs.run[k]);
        card(8, y, 344, 34 + rows * 22, 14);
        text("Забеги: сколько игры до престижа", 20, y + 21, 12, th.ink, true, Paint.Align.LEFT, 300);
        float ry = y + 34;
        for (int k = hs.runs; k >= 0; k--) {
            boolean cur = k == hs.runs;
            double sec = cur ? e.playSeconds - hs.runStart : hs.run[k];
            text(L.f("Забег %s", e.prestige - hs.runs + k + 1), 20, ry + 11, 10.5f, th.ink, cur, Paint.Align.LEFT, 70);
            rr(92, ry + 3, 160, 9, 4, th.track);
            rr(92, ry + 3, Math.max(4, 160 * (float) (sec / mx)), 9, 4, cur ? Theme.alpha(th.accent, 0.45f) : th.accent);
            text(cur ? L.f("идёт %s", fmtTime(sec)) : fmtTime(sec), 342, ry + 11, 10.5f, th.muted, false, Paint.Align.RIGHT, 84);
            ry += 22;
        }
        endScroll(drawDiary(ry + 8));
    }

    /** Из чего складывается доход: способности и все множители по порядку. */
    private float drawParts(float y) {
        double[] m = e.parts(); int n = 0;
        for (double v : m) if (Math.abs(v - 1) > 1e-9) n++;
        card(8, y, 344, 62 + n * 20, 14);
        text("Из чего складывается доход", 20, y + 21, 12, th.ink, true, Paint.Align.LEFT, 300);
        text("Способности", 20, y + 41, 10.5f, th.muted, false, Paint.Align.LEFT, 200);
        text(L.f("%s /с", fmt(e.partsBase())), 340, y + 41, 10.5f, th.ink, true, Paint.Align.RIGHT, 130);
        float yy = y + 61;
        for (int k = 0; k < m.length; k++) {
            if (Math.abs(m[k] - 1) <= 1e-9) continue;
            text(Report.PART[k], 20, yy, 10.5f, th.muted, false, Paint.Align.LEFT, 230);
            text("×" + fmtMult(m[k]), 340, yy, 10.5f, m[k] > 1 ? th.softText : th.danger, true, Paint.Align.RIGHT, 90);
            yy += 20;
        }
        return y + 62 + n * 20 + 8;
    }

    /** Дневник развития: сначала свежее. */
    private float drawDiary(float y) {
        History h = e.history;
        if (h.events == 0) return y;
        card(8, y, 344, 34 + h.events * 20, 14);
        text("Дневник: что и когда случилось", 20, y + 21, 12, th.ink, true, Paint.Align.LEFT, 300);
        float yy = y + 42;
        for (int i = h.events - 1; i >= 0; i--) {
            text(Report.event(h.evType[i], h.evArg[i]), 20, yy, 10.5f, th.ink, h.evType[i] == History.EV_PRESTIGE, Paint.Align.LEFT, 230);
            text(fmtTime(h.evAt[i]), 340, yy, 10.5f, th.muted, false, Paint.Align.RIGHT, 84);
            yy += 20;
        }
        return y + 34 + h.events * 20 + 6;
    }

    /** Доход по времени игры. Шкала логарифмическая: каждый шаг сетки — во много раз больше. Палец на графике показывает значение. */
    private void drawChart(float x, float y, float w, float h) {
        History hs = e.history;
        card(x, y, w, h, 14);
        text("Доход в секунду", x + 12, y + 21, 12, th.ink, true, Paint.Align.LEFT, 170);
        float px = x + 58, py = y + 34, pw = w - 72, ph = h - 58;
        if (hs.n < 3) { text("График появится через минуту игры", x + w / 2, y + h / 2 + 6, 11, th.muted, false, Paint.Align.CENTER, w - 40); return; }
        float t1 = Math.max(60, hs.at[hs.n - 1]), t0 = Math.min(hs.at[0], t1 - 60), top = 1;
        for (int i = 0; i < hs.n; i++) top = Math.max(top, hs.val[i]);
        int step = Math.max(1, (int) Math.ceil(top / 4)), max = step * (int) Math.ceil(top / step);
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(0.8f); p.setColor(th.border);
        for (int g = 0; g <= max; g += step) cv.drawLine(px, py + ph - ph * g / max, px + pw, py + ph - ph * g / max, p);
        for (int g = 0; g <= max; g += step) text(fmt(Math.pow(10, g)), px - 6, py + ph - ph * g / max + 3.5f, 9, th.muted, false, Paint.Align.RIGHT, 48);
        text(fmtTime(t0), px, y + h - 9, 9, th.muted, false, Paint.Align.LEFT, 90);
        text(fmtTime(t1), px + pw, y + h - 9, 9, th.muted, false, Paint.Align.RIGHT, 90);
        cv.save(); cv.clipRect(px - 2, py - 3, px + pw + 4, py + ph + 2);
        path.reset();
        for (int i = 0; i < hs.n; i++) {
            float xx = px + pw * (hs.at[i] - t0) / (t1 - t0), yy = py + ph - ph * hs.val[i] / max;
            if (i == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
        }
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(2f); p.setStrokeJoin(Paint.Join.ROUND); p.setStrokeCap(Paint.Cap.ROUND); p.setColor(th.accent);
        cv.drawPath(path, p);
        cv.restore();
        p.setStyle(Paint.Style.FILL);
        chX = px + ox - 8; chW = pw + 16; chY = py - (scrolling ? scrolls[pane] : 0); chH = ph;
        if (chTouch < 0) return;
        int best = 0; float bd = 1e9f;
        for (int i = 0; i < hs.n; i++) { float d = Math.abs(px + ox + pw * (hs.at[i] - t0) / (t1 - t0) - chTouch); if (d < bd) { bd = d; best = i; } }
        float cx = px + pw * (hs.at[best] - t0) / (t1 - t0), cy = py + ph - ph * hs.val[best] / max;
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1f); p.setColor(th.muted); cv.drawLine(cx, py, cx, py + ph, p);
        p.setStyle(Paint.Style.FILL); p.setColor(th.card); cv.drawCircle(cx, cy, 6, p); p.setColor(th.accent); cv.drawCircle(cx, cy, 4, p);
        text(L.f("%s: %s /с", fmtTime(hs.at[best]), fmt(Math.pow(10, hs.val[best]))), x + w - 12, y + 21, 11, th.ink, true, Paint.Align.RIGHT, 160);
    }

    private void drawCelebrate(float t) {
        rr(-ox - padL / scale - 2, -padT / scale - 2, WT + (padL + padR) / scale + 4, H + (padT + padB) / scale + 4, 0, Theme.alpha(0xff050A18, 0.88f * ease(t)));
        float cx = 180, cy = H * 0.32f;
        float rot = animOn ? (now - overlayT0) / 4000f : 0;
        for (int i = 0; i < 16; i++) {
            double a = 2 * Math.PI * i / 16 + rot;
            float r0 = 50, r1 = 92 + (i % 2 == 0 ? 36 : 0);
            p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(i % 2 == 0 ? 3f : 1.6f); p.setStrokeCap(Paint.Cap.ROUND);
            p.setColor(Theme.alpha(th.dark ? th.accent : 0xffBFD0FF, 0.6f * ease(t)));
            cv.drawLine(cx + (float) Math.cos(a) * r0, cy + (float) Math.sin(a) * r0, cx + (float) Math.cos(a) * r1 * ease(t), cy + (float) Math.sin(a) * r1 * ease(t), p);
        }
        p.setStyle(Paint.Style.FILL); p.setColor(th.card); cv.drawCircle(cx, cy, 44 * (0.85f + 0.15f * ease(t)), p);
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(2f); p.setColor(th.accent); cv.drawCircle(cx, cy, 44 * (0.85f + 0.15f * ease(t)), p);
        shape(10, cx, cy, 24, th.accent, 2.4f);
        float ty = cy + 96;
        text(celebrateLine1, cx, ty, 24, 0xffFFFFFF, true, Paint.Align.CENTER, W - 40);
        paragraphCentered(celebrateLine2, cx, ty + 26, W - 60, 12.5f, 0xd9FFFFFF, 17, 4);
        button(50, H - 110, W - 100, 48, "Продолжить", 0, S_TAP, this::closeOverlay);
    }

    // ---------------------------------------------------------------- настройки
    private float section(float y, float h, String title) {
        card(12, y, 336, h, 14);
        text(title, 26, y + 23, 12.5f, th.ink, true, Paint.Align.LEFT, 300);
        return y;
    }

    private void drawSettings() {
        float st = panes == 1 ? 54 : LIST_TOP + 2, sy0 = st - 54;
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(2.2f); p.setColor(th.ink); p.setStrokeCap(Paint.Cap.ROUND); p.setStrokeJoin(Paint.Join.ROUND);
        path.reset(); path.moveTo(32, sy0 + 20); path.lineTo(24, sy0 + 30); path.lineTo(32, sy0 + 40); cv.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
        text("Настройки", 48, sy0 + 37, 19, th.ink, true, Paint.Align.LEFT, 250);
        hit(4, st - 48, 80, 48, S_TAP, () -> { settings = false; resetScroll(); });
        say(L.t("Закрыть настройки"));
        beginScroll(st, H);
        float y = st + 6;

        // тема
        section(y, 126, "Тема");
        float cw = (312 - 16) / 3f;
        for (int t = 0; t < 3; t++) {
            final int tid = t;
            Theme pv = Theme.make(t, accentId);
            float x = 24 + t * (cw + 8), yy = y + 36;
            rr(x, yy, cw, 54, 10, pv.bg);
            rr(x + 7, yy + 9, cw - 14, 8, 4, pv.accent);
            rr(x + 7, yy + 23, cw - 14, 6, 3, pv.card);
            rr(x + 7, yy + 34, (cw - 14) * 0.6f, 6, 3, pv.border);
            ring(x, yy, cw, 54, 10, themeId == t ? 2.4f : 1f, themeId == t ? th.accent : th.border);
            text(Content.THEME_NAMES[t], x + cw / 2, yy + 70, 10.5f, th.ink, themeId == t, Paint.Align.CENTER, cw);
            hit(x, yy, cw, 76, S_SWITCH, () -> act.chooseTheme(tid));
        }
        y += 134;

        // акцент
        section(y, 78, "Цвет акцента");
        for (int a = 0; a < 5; a++) {
            final int aid = a;
            float cx = 24 + 16 + a * ((312 - 32) / 4f), cy = y + 54;
            p.setStyle(Paint.Style.FILL); p.setColor(th.dark ? Theme.ACCENT_DARK[a] : Theme.ACCENT_LIGHT[a]); cv.drawCircle(cx, cy, 13, p);
            if (accentId == a) { ring(cx - 18, cy - 18, 36, 36, 18, 2f, th.accent); drawCheck(cx, cy, th.dark ? 0xff0B1220 : 0xffFFFFFF); }
            hit(cx - 20, cy - 20, 40, 40, S_TAP, () -> act.setAccent(aid));
            say(L.f("Цвет: %s", L.t(Content.ACCENT_NAMES[a])) + (accentId == a ? L.t(", выбрано") : ""));
        }
        y += 86;

        // размер шрифта
        section(y, 110, "Размер шрифта");
        int sel = fs < 0.95f ? 0 : fs > 1.05f ? 2 : 1;
        segmented(24, y + 36, 312, 36, new String[]{"Мелкий", "Обычный", "Крупный"}, sel, i -> act.setFontScale(i == 0 ? 0.9f : i == 2 ? 1.12f : 1f));
        text(L.f("Пример: %s · +%s /с", fmt(12345), fmt(6.78e9)), 26, y + 96, 12, th.muted, false, Paint.Align.LEFT, 300);
        y += 118;

        // язык, числа, анимации
        section(y, 168, "Вид и числа");
        text("Язык", 26, y + 53, 12.5f, th.ink, true, Paint.Align.LEFT, 90);
        segmented(130, y + 34, 206, 30, new String[]{"Авто", "Русский", "English"}, act.languagePref(), i -> act.setLanguage(i));
        text("Большие числа", 26, y + 93, 12.5f, th.ink, true, Paint.Align.LEFT, 100);
        segmented(130, y + 74, 206, 30, new String[]{L.en ? "1.23T" : "1,23 трлн", L.en ? "1.23e12" : "1,23e12"}, Fmt.scientific ? 1 : 0, i -> act.setScientific(i == 1));
        text("Анимации", 26, y + 129, 12.5f, th.ink, true, Paint.Align.LEFT, 200);
        text(animOn ? "Плавные" : "Экономный режим: батарея держится дольше", 26, y + 145, 10, th.muted, false, Paint.Align.LEFT, 250);
        toggle(336 - 44, y + 118, animOn, "Анимации", () -> act.setAnimations(!animOn));
        y += 176;

        // туман неизвестности
        section(y, 78, "Туман неизвестности");
        text(e.fog() ? "Вкладки и способности открываются по мере игры" : "Всё открыто с самого начала", 26, y + 56, 10.5f, th.muted, false, Paint.Align.LEFT, 250);
        toggle(336 - 44, y + 36, e.fog(), "Туман неизвестности", () -> { e.flags ^= Economy.FLAG_NOFOG; act.keep.changed(); });
        y += 86;

        // звук
        section(y, hasVibration ? 148 : 108, "Звук");
        text("Звуки игры", 26, y + 51, 12.5f, th.ink, true, Paint.Align.LEFT, 200);
        toggle(336 - 44, y + 36, soundOn, "Звуки игры", () -> act.setSoundOn(!soundOn));
        text("Громкость", 26, y + 86, 11.5f, th.muted, false, Paint.Align.LEFT, 80);
        final float slx = 100; sliderX = slx + ox; sliderW = 190; sliderY = y + 82 - (scrolling ? scrolls[pane] : 0); sliderOn = true;
        float sy = y + 82;
        rr(slx, sy - 2, sliderW, 4, 2, th.track);
        rr(slx, sy - 2, sliderW * volume / 100f, 4, 2, soundOn ? th.accent : th.muted);
        p.setStyle(Paint.Style.FILL); p.setColor(soundOn ? th.accent : th.muted); cv.drawCircle(slx + sliderW * volume / 100f, sy, 8, p);
        text(volume + "%", 336, sy + 4, 11, th.muted, true, Paint.Align.RIGHT, 40);
        if (hasVibration) {
            text("Вибрация", 26, y + 127, 12.5f, th.ink, true, Paint.Align.LEFT, 200);
            toggle(336 - 44, y + 112, vibOn, "Вибрация", () -> act.setVibration(!vibOn));
        }
        y += hasVibration ? 156 : 116;

        // сохранение
        section(y, 178, "Сохранение");
        paragraph("Прогресс хранится на телефоне и сохраняется сам. Перенести его на другое устройство можно файлом или кодом.", 26, y + 41, 308, 10.5f, th.muted, 13.5f, 3);
        button(24, y + 82, 150, 38, "Сохранить в файл", 0, S_TAP, () -> act.exportFile());
        button(186, y + 82, 150, 38, "Открыть файл", 1, S_TAP, () -> act.importFile());
        float bw3 = (312 - 16) / 3f;
        button(24, y + 128, bw3, 38, "Копировать код", 1, S_TAP, () -> act.copyCode());
        button(24 + bw3 + 8, y + 128, bw3, 38, "Вставить код", 1, S_TAP, () -> act.pasteCode());
        button(24 + 2 * (bw3 + 8), y + 128, bw3, 38, "Вернуть копию", 1, S_TAP, () -> act.keep.restoreBackup());
        y += 186;

        // аккаунт
        if (act.hasCloud()) {
        section(y, 122, "Аккаунт и облако");
        if (!act.keep.signedIn()) {
            paragraph("Войдите, чтобы прогресс хранился в облаке. Аккаунт тот же, что на сайтах.", 26, y + 42, 308, 11, th.muted, 14, 3);
            button(24, y + 76, 150, 36, "Войти", 0, S_TAP, () -> act.showAuth(false));
            button(186, y + 76, 150, 36, "Регистрация", 1, S_TAP, () -> act.showAuth(true));
        } else {
            text(act.keep.email(), 26, y + 42, 12.5f, th.ink, true, Paint.Align.LEFT, 308);
            text(cloudLine.isEmpty() ? "Прогресс сохраняется в облако раз в минуту" : cloudLine, 26, y + 59, 10.5f, th.muted, false, Paint.Align.LEFT, 308);
            float bw = (312 - 16) / 3f;
            button(24, y + 72, bw, 38, "Сохранить", 0, S_TAP, () -> act.keep.cloudSaveManual());
            button(24 + bw + 8, y + 72, bw, 38, "Загрузить", 1, S_TAP, () -> act.keep.cloudLoadManual());
            button(24 + 2 * (bw + 8), y + 72, bw, 38, "Выйти", 1, S_TAP, () -> act.keep.signOut());
        }
        y += 130;

        // обновления
        float uh = updateAvailable ? 136 : 96;
        section(y, uh, "Обновления");
        text(L.f("Установлена версия %s", act.versionName()), 26, y + 42, 12, th.muted, false, Paint.Align.LEFT, 308);
        if (updateAvailable) {
            paragraph(updateText, 26, y + 58, 308, 11, th.ink, 14, 2);
            button(24, y + uh - 46, 150, 36, "Скачать", 0, S_TAP, () -> act.openUpdate());
            button(186, y + uh - 46, 150, 36, "Проверить снова", 1, S_TAP, () -> act.checkUpdate(true));
        } else {
            button(24, y + 52, 312, 34, "Проверить обновления", 1, S_TAP, () -> act.checkUpdate(true));
        }
        y += uh + 10;
        }
        button(24, y, 312, 36, "Как играть", 1, S_OPEN, () -> { settings = false; openOverlay(OV_HELLO); });
        y += 44;
        text(L.f("Клик %s · звуки Kenney.nl, лицензия CC0", act.versionName()), 180, y + 10, 9.5f, th.muted, false, Paint.Align.CENTER, 300);
        y += 24;
        endScroll(y);
    }
}

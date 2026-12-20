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
import java.util.Locale;
import java.util.Random;
import java.util.TimeZone;

/**
 * Весь экран игры, нарисованный на Canvas. Координаты «логические»: ширина всегда 360, высота подстраивается.
 * Страницы: 0–4 способности, 5 Тьма, 6 Перки, 7 Авто, 8 Фигуры, 9 Награды, 10 Престиж (путь и магазин), 11 Реликвии; плюс настройки
 * и всплывающие окна (возвращение, подарок дня, праздник престижа).
 */
final class GameView extends View {
    interface IntAction { void run(int index); }

    static final int S_NAV = 0, S_TAP = 1, S_BUY = 2, S_SWITCH = 3, S_OPEN = 4, S_REWARD = 5, S_PRESTIGE = 6, S_ERROR = 7;
    private static final int OV_NONE = 0, OV_OFFLINE = 1, OV_DAILY = 2, OV_PRESTIGE = 3;

    private static final class Hit { float x, y, w, h; int snd; Runnable run; }

    private static final float W = 360f, LIST_TOP = 128f, NAV_H = 86f;
    private static final Typeface BOLD = Typeface.create("sans-serif", Typeface.BOLD);
    private static final Typeface REG = Typeface.create("sans-serif", Typeface.NORMAL);

    private final MainActivity act;
    private final Economy e;
    private final SharedPreferences prefs;
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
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
    private float scale = 1f, H = 640f;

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
    private float scrollY = 0, maxScroll = 0;
    private boolean scrolling = false;
    private float clipT, clipB;
    /** На телефоне есть вибрация, на компьютере нет: тогда строка в настройках не рисуется. */
    boolean hasVibration = true;
    private boolean sliderOn = false, sliding = false, moved = false;
    private float sliderX, sliderY, sliderW, downY, lastY;

    GameView(MainActivity act, Economy e, SharedPreferences prefs) {
        super(act);
        this.act = act; this.e = e; this.prefs = prefs;
        setLayerType(View.LAYER_TYPE_HARDWARE, null);
    }

    // ---------------------------------------------------------------- жизненный цикл
    static long todayNumber() {
        long t = System.currentTimeMillis();
        return (t + TimeZone.getDefault().getOffset(t)) / 86400000L;
    }

    void resumeGame() {
        if (running) return;
        long nowMs = System.currentTimeMillis();
        long old = prefs.getLong("time", nowMs);
        double away = Math.max(0, (nowMs - old) / 1000.0);
        if (overlay != OV_OFFLINE && away >= 60) {
            offSeconds = Math.min(away, e.offlineMax());
            offAmount = e.offlineAmount(away);
            if (offAmount > 0) openOverlay(OV_OFFLINE);
        }
        if (overlay == OV_NONE) checkDaily();
        knownReady = readyMask();
        last = SystemClock.elapsedRealtime();
        lastCloud = last;
        running = true;
        invalidate();
    }

    void pauseGame() {
        running = false;
        if (overlay == OV_OFFLINE) { e.money += offAmount; offAmount = 0; overlay = OV_NONE; }
        Store.save(prefs, e);
    }

    private void openOverlay(int ov) { overlay = ov; overlayT0 = SystemClock.elapsedRealtime(); act.sfx(S_OPEN); }

    private void checkDaily() {
        long today = todayNumber();
        if (e.dailyDay(today) != 0 && dailyDismissedDay != today) openOverlay(OV_DAILY);
    }

    void toast(String s) { toastText = s; toastT0 = SystemClock.elapsedRealtime(); invalidate(); }

    void celebratePrestige(String l1, String l2) {
        celebrateLine1 = l1; celebrateLine2 = l2; page = Content.P_PREST; prestSub = 0; scrollY = 0;
        openOverlay(OV_PRESTIGE);
        act.sfx(S_PRESTIGE);
        invalidate();
    }

    private int readyMask() { int m = 0; for (int a = 0; a < Content.ACH_COUNT; a++) if (e.achReady(a)) m |= 1 << a; return m; }

    // ---------------------------------------------------------------- вспомогательное
    static String fmt(double x) {
        if (Double.isNaN(x) || x < 0) x = 0;
        if (x < 1e6) return String.format(Locale.US, "%,d", Math.round(x)).replace(',', ' ');
        if (x >= 1e18) return String.format(Locale.US, "%.2e", x).replace("e+", "e").replace('.', ',');
        String unit; double d;
        if (x >= 1e15) { d = 1e15; unit = "квадр."; } else if (x >= 1e12) { d = 1e12; unit = "трлн"; }
        else if (x >= 1e9) { d = 1e9; unit = "млрд"; } else { d = 1e6; unit = "млн"; }
        double q = x / d;
        return String.format(Locale.US, q >= 100 ? "%.0f" : q >= 10 ? "%.1f" : "%.2f", q).replace('.', ',') + " " + unit;
    }

    static String fmtMult(double m) {
        if (m == Math.floor(m)) return String.valueOf((int) m);
        return String.valueOf(m).replace('.', ',');
    }

    static String fmtTime(double sec) {
        int s = (int) sec, h = s / 3600, m = (s % 3600) / 60;
        if (h > 0) return h + " ч " + m + " мин";
        return Math.max(1, m) + " мин";
    }

    /** Названия способностей: музыкальные составы латиницей. Группа указана на странице. */
    static final String[] ENSEMBLE = {"Solo", "Duo", "Trio", "Quartet", "Quintet", "Sextet", "Septet", "Octet", "Nonet", "Decet"};

    static String abilityName(int group, int n) {
        return ENSEMBLE[Math.max(1, Math.min(10, n)) - 1];
    }

    private void hit(float x, float y, float w, float h, int snd, Runnable r) {
        if (scrolling) {
            y -= scrollY;
            float t = Math.max(y, clipT), b = Math.min(y + h, clipB);
            if (b <= t) return;
            y = t; h = b - t;
        }
        Hit t = new Hit(); t.x = x; t.y = y; t.w = w; t.h = h; t.snd = snd; t.run = r; hits.add(t);
    }

    private void hit(float x, float y, float w, float h, Runnable r) { hit(x, y, w, h, -1, r); }

    private void rr(float x, float y, float w, float h, float r, int color) {
        p.setStyle(Paint.Style.FILL); p.setColor(color); rf.set(x, y, x + w, y + h); cv.drawRoundRect(rf, r, r, p);
    }

    private void card(float x, float y, float w, float h, float r) {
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
        p.setTypeface(bold ? BOLD : REG); p.setTextSize(size * fs); return p.measureText(s);
    }

    /** Текст. maxW > 0 — при необходимости сжимается, чтобы не вылезти из места. */
    private void text(String s, float x, float y, float size, int color, boolean bold, Paint.Align al, float maxW) {
        p.setStyle(Paint.Style.FILL); p.setColor(color); p.setTypeface(bold ? BOLD : REG);
        float sz = size * fs; p.setTextSize(sz); p.setTextAlign(al);
        if (maxW > 0) { float w = p.measureText(s); if (w > maxW) { sz *= maxW / w; p.setTextSize(sz); } }
        cv.drawText(s, x, y, p);
    }

    /** Текст в несколько строк по словам. Возвращает y следующей строки. */
    private float paragraph(String s, float x, float y, float maxW, float size, int color, float lineH, int maxLines) {
        p.setTypeface(REG); p.setTextSize(size * fs);
        String[] words = s.split(" ");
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
        String[] words = s.split(" ");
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
        float sw = w / labels.length;
        for (int i = 0; i < labels.length; i++) {
            final int k = i;
            if (i == sel) rr(x + i * sw + 3, y + 3, sw - 6, h - 6, 9, th.accent);
            text(labels[i], x + i * sw + sw / 2, y + h / 2 + 4f * fs, 12, i == sel ? th.onAccent : th.ink, true, Paint.Align.CENTER, sw - 8);
            hit(x + i * sw, y, sw, h, S_TAP, () -> action.run(k));
        }
    }

    private void toggle(float x, float y, boolean on, Runnable r) {
        rr(x, y, 44, 26, 13, on ? th.accent : th.offBg);
        p.setStyle(Paint.Style.FILL); p.setColor(on ? th.onAccent : th.card);
        cv.drawCircle(on ? x + 31 : x + 13, y + 13, 9, p);
        hit(x - 6, y - 6, 56, 38, S_SWITCH, r);
    }

    private static float ease(float t) { t = Math.max(0, Math.min(1, t)); float u = 1 - t; return 1 - u * u * u; }

    // ---------------------------------------------------------------- кадр
    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        now = SystemClock.elapsedRealtime();
        if (running) {
            e.tick(Math.min(60, (now - last) / 1000.0));
            last = now;
            if (now - lastSave > 5000) { Store.save(prefs, e); lastSave = now; }
            if (act.signedIn() && now - lastCloud > 60000) { lastCloud = now; act.cloudAuto(); }
            if (e.newFigure >= 0) {
                int g = e.newFigure; e.newFigure = -1;
                toast("Фигура «" + Content.FIG_NAMES[g] + "» собрана: доход ×" + fmtMult(Content.FIG_MULT[g]));
                act.sfx(S_REWARD);
            }
            int rd = readyMask(), fresh = rd & ~knownReady;
            if (fresh != 0) {
                for (int a = 0; a < Content.ACH_COUNT; a++) if ((fresh & (1 << a)) != 0) { toast("Награда готова: «" + Content.ACH_NAMES[a] + "»"); break; }
                act.sfx(S_REWARD);
            }
            knownReady = rd;
            int cc = e.chapCount();
            if (e.newTrial >= 0) { toast("Испытание «" + Content.TRIAL_NAMES[e.newTrial] + "» пройдено: автоулучшения ваши!"); act.sfx(S_REWARD); e.newTrial = -1; Store.save(prefs, e); }
            if (knownChap < 0) knownChap = cc;
            else if (cc > knownChap) { knownChap = cc; toast("Новая глава: «" + Content.CHAP_NAMES[cc - 1] + "»"); act.sfx(S_REWARD); }
            int fr = e.furReadyCount(System.currentTimeMillis());
            if (fr > knownFur) { toast("Самоцвет готов: загляните в «Мир»"); act.sfx(S_REWARD); }
            knownFur = fr;
        }
        cv = canvas;
        scale = getWidth() / W; H = getHeight() / scale;
        hits.clear();
        sliderOn = false; scrolling = false;
        canvas.save();
        canvas.scale(scale, scale);
        canvas.drawColor(th.bg);
        if (settings) drawSettings(); else drawMain();
        drawToast();
        if (overlay != OV_NONE) drawOverlay();
        canvas.restore();
        boolean animating = overlay != OV_NONE || now - toastT0 < 3200 || now - bumpT < 300 || (page == Content.P_FIGS && !settings && anyFigDone());
        if (running) postInvalidateDelayed(animating ? 16 : 100);
    }

    private boolean anyFigDone() { return e.figDone != 0; }

    @Override public boolean onTouchEvent(MotionEvent ev) {
        float x = ev.getX() / scale, y = ev.getY() / scale;
        int a = ev.getAction();
        if (a == MotionEvent.ACTION_DOWN) {
            downY = y; lastY = y; moved = false;
            sliding = sliderOn && x >= sliderX - 12 && x <= sliderX + sliderW + 12 && y >= sliderY - 16 && y <= sliderY + 16;
            if (sliding) setSlider(x);
            return true;
        }
        if (a == MotionEvent.ACTION_MOVE) {
            if (sliding) { setSlider(x); invalidate(); return true; }
            if (!moved && Math.abs(y - downY) > 8) moved = true;
            if (moved && maxScroll > 0) { scrollY = Math.max(0, Math.min(maxScroll, scrollY - (y - lastY))); invalidate(); }
            lastY = y;
            return true;
        }
        if (a == MotionEvent.ACTION_UP) {
            if (sliding) { sliding = false; act.setVolume(volume, true); invalidate(); return true; }
            if (!moved) tap(x, y);
            invalidate();
            return true;
        }
        sliding = false;
        return true;
    }

    /** Колесо мыши (для компьютера): положительное значение листает список вниз. */
    void wheel(float dy) {
        if (maxScroll > 0 && overlay == OV_NONE) { scrollY = Math.max(0, Math.min(maxScroll, scrollY + dy / scale)); invalidate(); }
    }

    private void setSlider(float x) {
        volume = Math.round(100 * Math.max(0, Math.min(1, (x - sliderX) / sliderW)));
        act.setVolume(volume, false);
    }

    private void tap(float x, float y) {
        for (int i = hits.size() - 1; i >= 0; i--) {
            Hit t = hits.get(i);
            if (x >= t.x && x <= t.x + t.w && y >= t.y && y <= t.y + t.h) {
                if (t.snd >= 0) act.sfx(t.snd);
                t.run.run();
                return;
            }
        }
    }

    private float navTop() { return H - NAV_H - 8; }
    private float listBottom() { return navTop() - 8; }

    private void changePage(int pg) { if (page != pg) { page = pg; scrollY = 0; } }

    // ---------------------------------------------------------------- прокрутка
    private void beginScroll(float top, float bottom) {
        cv.save(); cv.clipRect(0, top, W, bottom); cv.translate(0, -scrollY);
        scrolling = true; clipT = top; clipB = bottom;
    }

    /** contentBottom — нижняя граница содержимого в тех же координатах, в каких оно нарисовано (при прокрутке 0). */
    private void endScroll(float contentBottom) {
        cv.restore();
        scrolling = false;
        float view = clipB - clipT, content = contentBottom - clipT + 8;
        maxScroll = Math.max(0, content - view);
        if (scrollY > maxScroll) scrollY = maxScroll;
        if (maxScroll > 0) {
            float th2 = Math.max(24, view * view / content);
            float ty = clipT + (view - th2) * (scrollY / maxScroll);
            rr(W - 4.5f, ty, 3, th2, 1.5f, Theme.alpha(this.th.muted, 0.5f));
        }
    }

    // ---------------------------------------------------------------- главный экран
    private void drawMain() {
        drawHeader();
        maxScroll = 0;
        if (page <= 4) drawAbilities();
        else if (page == Content.P_DARK) drawDark();
        else if (page == Content.P_PERKS) drawPerks();
        else if (page == Content.P_AUTO) drawAuto();
        else if (page == Content.P_FIGS) drawFigures();
        else if (page == Content.P_ACH) drawAchievements();
        else if (page == Content.P_PREST) drawPrestige();
        else if (page == Content.P_WORLD) drawWorld();
        else drawRelics();
        drawNav();
    }

    private void drawHeader() {
        p.setLetterSpacing(0.3f);
        text("КЛИК", 180, 21, 11, th.muted, true, Paint.Align.CENTER, 0);
        p.setLetterSpacing(0f);
        drawBall(158, 17, 7, e.skin);
        for (int k = 0; k < 3; k++) if (e.petOpen(k)) {
            final int pk = k;
            drawPet(k, 214 + k * 28, 18 + (float) Math.sin(now / 260.0 + k * 1.7) * 1.6f, 8);
            hit(214 + k * 28 - 12, 4, 24, 28, S_TAP, () -> toast(Content.PET_NAMES[pk] + ", ур. " + e.petLvl[pk] + ": " + Content.PET_EFFECT[pk]));
        }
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
        hit(304, 0, 56, 46, S_OPEN, () -> { settings = true; scrollY = 0; });

        float bump = 1 + 0.06f * (1 - Math.min(1, (now - bumpT) / 220f));
        cv.save(); cv.translate(180, 61); cv.scale(bump, bump); cv.translate(-180, -61);
        text(fmt(e.money), 180, 61, 30, th.ink, true, Paint.Align.CENTER, 330);
        cv.restore();
        String inc = "+" + fmt(e.income()) + " /с";
        float w = Math.min(300, measure(inc, 12.5f, true) + 24);
        rr(180 - w / 2, 68, w, 20, 10, th.soft);
        text(inc, 180, 82.5f, 12.5f, th.softText, true, Paint.Align.CENTER, w - 12);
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

    private void drawAbilities() {
        title(Content.TABS[page]);
        drawModeChips();
        drawAbilityRows(page, false, false);
    }

    private void drawDark() {
        title("Тьма");
        if (!e.darkOpen()) { drawLocked(); return; }
        drawModeChips();
        int slow = e.slowPercent();
        text(slow > 0 ? "Остальным −" + slow + "%" : "Остальным без штрафа", 70, 110, 10, th.muted, false, Paint.Align.LEFT, 116);
        drawAbilityRows(Economy.COUNT / 10, false, true);
    }

    private void drawLocked() {
        float y = LIST_TOP + 30;
        card(8, y, 344, 150, 16);
        shape(5, 180, y + 40, 18, th.muted, 2f);
        text("Тьма закрыта", 180, y + 84, 16, th.ink, true, Paint.Align.CENTER, 300);
        paragraphCentered("Откроется после " + Economy.DARK_OPEN_AT + "-го престижа. Сейчас престижей: " + e.prestige + ". Тёмные способности сильнее обычных, но замедляют остальные.", 180, y + 106, 300, 11, th.muted, 14, 3);
    }

    /**
     * Десять строк способностей: обычные покупки, автоулучшения (auto) или тёмная ветка (darkBranch, group = 5).
     */
    private void drawAbilityRows(int group, boolean auto, boolean darkBranch) {
        float top = LIST_TOP, rh = (listBottom() - top) / 10f, ch = rh - 4f;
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
                String sub = l + "/" + cp + " · +" + fmt(e.rate(i)) + "/с";
                if (darkBranch && e.darkPenalty(j) > 0) sub += " · −" + e.darkPenalty(j) + "%";
                text(sub, textX, y + ch * 0.62f, 9.5f * k, th.muted, false, Paint.Align.LEFT, barW);
                float by = y + ch * 0.8f;
                rr(textX, by, barW, 3.5f, 2, th.track);
                rr(textX, by, barW * l / cp, 3.5f, 2, th.accent);
                for (int m : Economy.MILESTONES) rr(textX + barW * m / cp - 0.75f, by - 1.5f, 1.5f, 6.5f, 1, l >= m ? th.accent : th.muted);
                for (int m : Economy.MIL_EXTRA) if (m <= cp) rr(textX + barW * m / cp - 0.75f, by - 1.5f, 1.5f, 6.5f, 1, l >= m ? th.accent : th.muted);
                double[] q = e.quote(i, mode);
                boolean maxed = l >= cp, ok = !maxed && q[1] > 0 && q[0] <= e.money;
                rr(btnX, btnY, btnW, btnH, 10, ok ? th.accent : th.offBg);
                int fg = ok ? th.onAccent : th.offText;
                if (maxed) text("MAX", btnX + btnW / 2, btnY + btnH / 2 + 4 * fs, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                else {
                    text("+" + Math.max(1, (int) q[1]) + " ур.", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text(fmt(q[1] > 0 ? q[0] : e.price(i, l)), btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                }
                if (ok) hit(btnX, y, 8 + 344 - btnX, ch, S_BUY, () -> { if (e.buy(i, mode)) { bumpT = now; Store.save(prefs, e); } });
            } else {
                String sub = e.autoOwned[i] ? "Куплено · ур. " + l + "/" + e.cap(i) : "Сама покупает уровни";
                text(sub, textX, y + ch * 0.64f, 10f * k, th.muted, false, Paint.Align.LEFT, barW);
                if (!e.autoOwned[i]) {
                    boolean ok = e.money >= e.autoPrice(i);
                    rr(btnX, btnY, btnW, btnH, 10, ok ? th.accent : th.offBg);
                    int fg = ok ? th.onAccent : th.offText;
                    text("Купить", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text(fmt(e.autoPrice(i)), btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                    if (ok) hit(btnX, y, 8 + 344 - btnX, ch, S_BUY, () -> { if (e.buyAuto(i)) { bumpT = now; Store.save(prefs, e); } });
                } else {
                    boolean on = e.autoOn[i];
                    rr(btnX, btnY, btnW, btnH, 10, on ? th.accent : th.offBg);
                    int fg = on ? th.onAccent : th.offText;
                    text(on ? "ВКЛ" : "ВЫКЛ", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text("авто", btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                    hit(btnX, y, 8 + 344 - btnX, ch, S_SWITCH, () -> { e.autoOn[i] = !e.autoOn[i]; Store.save(prefs, e); });
                }
            }
        }
        th = base;
    }

    private void drawPerks() {
        title("Перки");
        text("Общий уровень " + e.total() + " · ×" + String.format(Locale.US, "%.2f", e.perkBonus()).replace('.', ','), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 230);
        float top = LIST_TOP, ph = (listBottom() - top) / 8f, ch = ph - 4f;
        for (int i = 0; i < 8; i++) {
            float y = top + i * ph;
            boolean on = e.total() >= Economy.PERK_NEED[i];
            card(8, y, 344, ch, 12);
            text(Content.PERKS[i], 20, y + ch * 0.36f, 13, th.ink, true, Paint.Align.LEFT, 230);
            text("×" + fmtMult(Economy.PERK_MULT[i]), 340, y + ch * 0.36f, 13, th.accent, true, Paint.Align.RIGHT, 80);
            text(on ? "Активировано" : e.total() + " / " + Economy.PERK_NEED[i], 20, y + ch * 0.62f, 10.5f, on ? th.softText : th.muted, false, Paint.Align.LEFT, 300);
            float by = y + ch - 11;
            rr(20, by, 320, 4, 2, th.track);
            rr(20, by, 320 * Math.min(1f, (float) e.total() / Economy.PERK_NEED[i]), 4, 2, th.accent);
        }
    }

    private void drawAuto() {
        text("Автоулучшения", 12, 113, 15, th.ink, true, Paint.Align.LEFT, 170);
        float x0 = W - 12 - (5 * 30 + 4 * 4);
        for (int g = 0; g < 5; g++) {
            final int gg = g;
            float x = x0 + g * 34;
            boolean on = autoGroup == g;
            rr(x, 93, 30, 26, 8, on ? th.accent : th.offBg);
            shape(g, x + 15, 106, 6, on ? th.onAccent : th.ink, 1.4f);
            hit(x - 1, 90, 32, 32, S_TAP, () -> autoGroup = gg);
        }
        drawAbilityRows(autoGroup, true, false);
    }

    // ---------------------------------------------------------------- фигуры
    private void drawFigures() {
        title("Фигуры");
        int done = Integer.bitCount(e.figDone);
        text(done + " из 5 собрано", W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 150);
        float top = LIST_TOP, ph = (listBottom() - top) / 5f, ch = ph - 6f;
        for (int g = 0; g < 5; g++) {
            float y = top + g * ph;
            boolean ok = e.figDone(g);
            int c = ok ? 10 : e.figCount(g);
            card(8, y, 344, ch, 14);
            float cx = 52, cy = y + ch / 2, rad = Math.min(25f, ch / 2 - 8);
            float rot = ok ? (now % 24000) / 24000f * (float) (2 * Math.PI) : 0;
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
            text(ok ? "Фигура собрана" : "Все 10 способностей на 100 уровне: " + c + " из 10", tx, y + ch * 0.46f, 10f, th.muted, false, Paint.Align.LEFT, tw);
            float by = y + ch * 0.58f;
            rr(tx, by, tw, 5, 2.5f, th.track); rr(tx, by, tw * c / 10f, 5, 2.5f, th.accent);
            text((ok ? "Работает: доход навсегда ×" : "Награда: доход навсегда ×") + fmtMult(Content.FIG_MULT[g]), tx, y + ch * 0.86f, 10.5f, ok ? th.softText : th.muted, true, Paint.Align.LEFT, tw);
        }
    }

    // ---------------------------------------------------------------- награды
    private void drawAchievements() {
        title("Награды");
        text(e.achDoneCount() + " из " + Content.ACH_COUNT + " · +" + e.achPercent() + "%", W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 150);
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
                String num = Content.ACH_GOAL[a] <= 25 ? String.valueOf((int) cur) : "";
                if (!num.isEmpty()) text(num, bx, by + 3.5f * fs, 9.5f, th.muted, true, Paint.Align.CENTER, 18);
            }
            float tx = 52, right = ready ? 96 : 52;
            String desc = Content.ACH_DESC[a];
            if (!done && !ready) desc += " · " + fmt(Math.min(e.achCur(a), Content.ACH_GOAL[a])) + "/" + fmt(Content.ACH_GOAL[a]);
            text(Content.ACH_NAMES[a], tx, y + 19, 13, th.ink, true, Paint.Align.LEFT, 344 + 8 - right - tx);
            text(desc, tx, y + 34, 10, th.muted, false, Paint.Align.LEFT, 344 + 8 - right - tx);
            if (ready) {
                float bw = 78;
                rr(352 - 8 - bw, y + 7, bw, 32, 10, th.accent);
                text("Забрать +" + Content.ACH_PCT[a] + "%", 352 - 8 - bw / 2, y + 27, 11, th.onAccent, true, Paint.Align.CENTER, bw - 8);
                hit(352 - 8 - bw, y, bw + 8, rh - 6, S_REWARD, () -> {
                    if (e.claimAch(a)) { toast("Награда «" + Content.ACH_NAMES[a] + "»: доход +" + Content.ACH_PCT[a] + "%"); Store.save(prefs, e); }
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
        segmented(W - 12 - 124, 93, 124, 26, new String[]{"Путь", "Магазин"}, prestSub, i -> { prestSub = i; scrollY = 0; });
        if (prestSub == 1) drawShop(); else drawPrestigePath();
    }

    private void drawPrestigePath() {
        float x = 8, w = 344, y = LIST_TOP, bottom = listBottom();
        card(x, y, w, 84, 14);
        text("Бонус престижа", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text("×" + fmtMult(e.prestigeMult()), x + 14, y + 56, 30, th.ink, true, Paint.Align.LEFT, 120);
        if (e.prestige < Economy.PRESTIGE_MAX) {
            text("Следующий", x + w - 14, y + 22, 11, th.muted, false, Paint.Align.RIGHT, 150);
            text("×" + fmtMult(Economy.PRESTIGE_MULT[e.prestige + 1]), x + w - 14, y + 54, 26, th.accent, true, Paint.Align.RIGHT, 120);
        } else text("Максимум", x + w - 14, y + 50, 18, th.accent, true, Paint.Align.RIGHT, 150);
        text("Получено: " + e.prestige + " из " + Economy.PRESTIGE_MAX + " · очков: " + e.pts, x + 14, y + 75, 10.5f, th.muted, false, Paint.Align.LEFT, 300);
        y += 92;
        card(x, y, w, 84, 14);
        int maxed = e.maxedCount();
        text("Условие", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text("Все способности на 500 уровне", x + 14, y + 42, 12.5f, th.ink, true, Paint.Align.LEFT, w - 28);
        rr(x + 14, y + 52, w - 28, 6, 3, th.track);
        rr(x + 14, y + 52, (w - 28) * maxed / Economy.PRESTIGE_NEED, 6, 3, th.accent);
        text(maxed + " из " + Economy.PRESTIGE_NEED, x + w - 14, y + 76, 11, th.muted, false, Paint.Align.RIGHT, 150);
        y += 92;
        card(x, y, w, 94, 14);
        for (int k = 1; k <= 3; k++) {
            float yy = y + 10 + (k - 1) * 26;
            boolean done = e.prestige >= k, next = e.prestige + 1 == k;
            p.setStyle(done ? Paint.Style.FILL : Paint.Style.STROKE); p.setStrokeWidth(1.6f);
            p.setColor(done || next ? th.accent : th.muted);
            cv.drawCircle(x + 24, yy + 12, 6.5f, p);
            p.setStyle(Paint.Style.FILL);
            text("Престиж " + k + " — ×" + fmtMult(Economy.PRESTIGE_MULT[k]) + (k == Economy.DARK_OPEN_AT ? " · открывает Тьму" : ""), x + 42, yy + 16, 12.5f, th.ink, done || next, Paint.Align.LEFT, 200);
            text(done ? "получен" : next ? "следующий" : "позже", x + w - 14, yy + 16, 10.5f, done ? th.softText : th.muted, false, Paint.Align.RIGHT, 90);
        }
        float bh = 44, by = bottom - bh;
        paragraph("Престиж обнуляет деньги и уровни. Остаются автоулучшения, фигуры, награды и реликвии. За каждый престиж — очки для магазина.", x + 4, by - 38, w - 8, 10.5f, th.muted, 13, 3);
        if (e.canPrestige()) {
            button(x, by, w, bh, "Получить престиж ×" + fmtMult(Economy.PRESTIGE_MULT[e.prestige + 1]) + " · +" + e.nextPrestigePoints() + " оч.", 0, S_OPEN, () -> act.confirmPrestige());
        } else if (e.prestige >= Economy.PRESTIGE_MAX) {
            button(x, by, w, bh, "Максимальный престиж", 2, -1, null);
        } else {
            button(x, by, w, bh, "Нужно ещё " + (Economy.PRESTIGE_NEED - maxed) + " способн. на 500 ур.", 2, -1, null);
        }
    }

    private void drawShop() {
        float x = 8, w = 344, y = LIST_TOP;
        card(x, y, w, 72, 14);
        text("Очки престижа", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text(String.valueOf(e.pts), x + 14, y + 56, 30, th.ink, true, Paint.Align.LEFT, 100);
        paragraph("Даются за каждый престиж. Улучшения остаются навсегда.", x + 120, y + 34, w - 134, 10.5f, th.muted, 13, 3);
        y += 80;
        float ih = Math.min(66, (listBottom() - y) / 4f - 6);
        for (int k = 0; k < 4; k++) {
            final int kk = k;
            card(x, y, w, ih, 14);
            text(Content.SHOP_NAMES[k], x + 14, y + ih * 0.3f, 13, th.ink, true, Paint.Align.LEFT, w - 120);
            text(Content.SHOP_DESC[k], x + 14, y + ih * 0.52f, 10, th.muted, false, Paint.Align.LEFT, w - 120);
            float px = x + 14, py = y + ih - 12;
            for (int s = 0; s < Content.SHOP_MAX[k]; s++) { rr(px + s * 17, py, 14, 5, 2.5f, s < e.shop[k] ? th.accent : th.track); }
            boolean maxed = e.shopMaxed(k), ok = !maxed && e.pts >= e.shopPrice(k);
            float bw = 84, bh = 34, bx = x + w - 12 - bw, by = y + (ih - bh) / 2;
            rr(bx, by, bw, bh, 10, ok ? th.accent : th.offBg);
            text(maxed ? "MAX" : "Купить " + e.shopPrice(k) + " оч.", bx + bw / 2, by + bh / 2 + 4 * fs, 11, ok ? th.onAccent : th.offText, true, Paint.Align.CENTER, bw - 8);
            if (ok) hit(bx - 4, y, bw + 16, ih, S_BUY, () -> { if (e.shopBuy(kk)) Store.save(prefs, e); });
            y += ih + 6;
        }
    }

    // ---------------------------------------------------------------- реликвии
    private int rarityColor(int r) { return r == 2 ? th.gold : r == 1 ? th.accent : th.muted; }

    private void gem(float x, float y, float r, int rarity, boolean on) { shape(11, x, y, r, on ? rarityColor(rarity) : th.muted, 1.6f); }

    private void drawRelics() {
        title("Реликвии");
        int used = 0; for (int s = 0; s < e.slots(); s++) if (e.equip[s] >= 0) used++;
        text(used + " из " + e.slots() + " слотов", W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 150);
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
                hit(x, y, sw, sh, S_TAP, () -> { e.unequip(slot); Store.save(prefs, e); });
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
            if (freeSlot) hit(352 - 8 - bw, y, bw + 8, rh, S_REWARD, () -> { if (e.equipRelic(rel)) Store.save(prefs, e); });
            y += rh + 6;
        }
        if (shown == 0) {
            card(8, y, 344, 72, 12);
            paragraphCentered(Integer.bitCount(e.relicOwned) == 0
                    ? "Пока ни одной реликвии. Их дарят за 7-й день подарка и за каждый престиж."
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
    private void drawBall(float cx, float cy, float r, int skin) {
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
            case World.I_SKIN: drawBall(cx, cy, 12, r.idx); if (r.dim) { p.setColor(Theme.alpha(th.card, 0.55f)); cv.drawCircle(cx, cy, 12.5f, p); } break;
            case World.I_SCHOOL: shape(r.idx < 0 ? 6 : r.idx == 0 ? 0 : r.idx == 1 ? 1 : 3, cx, cy, 11, col, 2f); break;
            case World.I_TRIAL: for (float[] poly : World.glyph(5)) fillPoly(poly, cx, cy, 12, col); break;
            case World.I_BREAK: fillPoly(new float[]{0, -1f, 0.8f, -0.05f, 0.3f, -0.05f, 0.3f, 0.9f, -0.3f, 0.9f, -0.3f, -0.05f, -0.8f, -0.05f}, cx, cy, 11, col); break;
            default: p.setColor(col); cv.drawCircle(cx, cy, 5, p);
        }
    }

    private float worldRow(World.Row r, float y, long nowMs) {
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
        float h = 54;
        card(8, y, 344, h, 12);
        if (r.sel) ring(8, y, 344, h, 12, 2f, th.accent);
        drawWorldIcon(r, 31, y + h / 2, r.dim);
        float btnW = 84, btnX = 8 + 344 - 7 - btnW, tx = 54;
        boolean hasBtn = !r.btn.isEmpty();
        float tw = (hasBtn ? btnX : 8 + 344 - 70) - 8 - tx;
        text(r.title, tx, y + h * 0.36f, 12.5f, r.dim ? th.muted : th.ink, true, Paint.Align.LEFT, tw);
        text(r.sub, tx, y + h * 0.6f, 9.5f, th.muted, false, Paint.Align.LEFT, tw);
        if (r.frac >= 0) { rr(tx, y + h * 0.76f, tw, 4, 2, th.track); rr(tx, y + h * 0.76f, tw * (float) Math.min(1, r.frac), 4, 2, r.on ? th.accent : th.muted); }
        if (hasBtn) {
            float bh = h - 14, by = y + 7;
            rr(btnX, by, btnW, bh, 10, r.on ? th.accent : (r.sel ? th.soft : th.offBg));
            int fg = r.on ? th.onAccent : (r.sel ? th.softText : th.offText);
            if (r.right.isEmpty()) text(r.btn, btnX + btnW / 2, by + bh / 2 + 4 * fs, 11.5f, fg, true, Paint.Align.CENTER, btnW - 6);
            else { text(r.btn, btnX + btnW / 2, by + bh * 0.44f, 11.5f, fg, true, Paint.Align.CENTER, btnW - 6); text(r.right, btnX + btnW / 2, by + bh * 0.8f, 9f, fg, false, Paint.Align.CENTER, btnW - 6); }
            if (r.on && r.act != null) hit(btnX, y, 8 + 344 - btnX, h, S_BUY, () -> runWorldAct(r));
        } else if (!r.right.isEmpty()) text(r.right, 8 + 344 - 12, y + h * 0.5f, 9.5f, th.muted, false, Paint.Align.RIGHT, 80);
        return y + h + 6;
    }

    private void runWorldAct(World.Row r) {
        String msg = r.act.run();
        if (msg != null) toast(msg);
        Store.save(prefs, e);
        bumpT = now;
    }

    private void drawWorld() {
        title("Мир");
        segmented(58, 93, 290, 26, Content.WORLD_TABS, worldSub, i -> { worldSub = i; scrollY = 0; });
        long nowMs = System.currentTimeMillis();
        java.util.ArrayList<World.Row> rows = World.rows(e, worldSub, nowMs);
        beginScroll(LIST_TOP - 4, listBottom());
        float y = LIST_TOP;
        for (World.Row r : rows) y = worldRow(r, y, nowMs);
        endScroll(y);
    }

    // ---------------------------------------------------------------- нижнее меню
    private void drawNav() {
        float top = navTop();
        card(8, top, 344, NAV_H, 18);
        float cw = (344 - 8) / 7f;
        long nowMs = System.currentTimeMillis();
        for (int i = 0; i < 13; i++) {
            final int pg = i;
            float x = 12 + (i % 7) * cw, y = top + 3 + (i / 7) * 40;
            boolean on = page == i && !settings;
            boolean closed = !e.pageOpen(i);
            if (on) rr(x + 1, y + 1, cw - 2, 38, 12, th.navActive);
            int c = on ? th.softText : th.ink;
            if ((i == Content.P_DARK && !e.darkOpen()) || closed) c = Theme.alpha(th.ink, 0.38f);
            shape(i, x + cw / 2, y + 14, 6.2f, c, 1.5f);
            text(closed ? "???" : Content.TABS[i], x + cw / 2, y + 33, 8.8f, c, true, Paint.Align.CENTER, cw - 3);
            boolean dot = (i == Content.P_ACH && e.achReadyCount() > 0) || (i == Content.P_PREST && e.canPrestige()) || (i == Content.P_WORLD && World.attention(e, nowMs) > 0);
            if (dot) { p.setStyle(Paint.Style.FILL); p.setColor(th.danger); cv.drawCircle(x + cw - 8, y + 8, 3f, p); }
            hit(x, y, cw, 40, S_NAV, () -> { if (e.pageOpen(pg)) changePage(pg); else toast("Откроется позже: " + e.pageHint(pg)); });
        }
    }

    // ---------------------------------------------------------------- уведомление
    private void drawToast() {
        long age = now - toastT0;
        if (age > 3000 || toastText.isEmpty()) return;
        float a = age < 200 ? age / 200f : age > 2600 ? (3000 - age) / 400f : 1f;
        p.setTypeface(BOLD); p.setTextSize(11.5f * fs);
        float w = Math.min(320, p.measureText(toastText) + 28);
        boolean two = p.measureText(toastText) + 28 > 320;
        float h = two ? 46 : 32, y = (settings ? H - 70 : navTop() - h - 8) + (1 - ease(Math.min(1, age / 200f))) * 10;
        rr(180 - w / 2, y, w, h, 14, Theme.alpha(th.dark ? th.ink : 0xff16213A, 0.95f * a));
        int fg = th.dark ? th.bg : 0xffFFFFFF;
        if (two) paragraphCentered(toastText, 180, y + 19, w - 20, 11.5f, Theme.alpha(fg, a), 14, 2);
        else text(toastText, 180, y + h / 2 + 4 * fs, 11.5f, Theme.alpha(fg, a), true, Paint.Align.CENTER, w - 20);
    }

    // ---------------------------------------------------------------- всплывающие окна
    private void closeOverlay() { overlay = OV_NONE; }

    private void claimOffline() {
        e.money += offAmount; offAmount = 0;
        if (e.money > e.maxMoney) e.maxMoney = e.money;
        Store.save(prefs, e);
        overlay = OV_NONE;
        checkDaily();
    }

    private void claimDaily() {
        long today = todayNumber();
        int day = e.dailyDay(today);
        double amount = day == 0 ? 0 : e.dailyAmount(day);
        int relic = e.claimDaily(today, rnd);
        if (relic == -2) { closeOverlay(); return; }
        Store.save(prefs, e);
        closeOverlay();
        String msg = "Подарок дня: +" + fmt(amount);
        if (day == 7) msg += relic >= 0 ? " и реликвия «" + Content.RELIC_NAMES[relic] + "»" : " и 5 очков престижа";
        toast(msg);
        act.sfx(S_REWARD);
    }

    private void drawOverlay() {
        float t = Math.min(1, (now - overlayT0) / 280f), k = 0.92f + 0.08f * ease(t);
        rr(0, 0, W, H, 0, Theme.alpha(th.scrim, ease(t)));
        Runnable dismiss = overlay == OV_DAILY ? () -> { dailyDismissedDay = todayNumber(); closeOverlay(); } : overlay == OV_PRESTIGE ? this::closeOverlay : () -> { };
        hit(0, 0, W, H, dismiss);
        if (overlay == OV_PRESTIGE) { drawCelebrate(t); return; }
        float sh = overlay == OV_OFFLINE ? 330 : 364, sx = 22, sw = W - 44, sy = Math.max(30, (H - sh) / 2 - 20);
        cv.save(); cv.translate(180, sy + sh / 2); cv.scale(k, k); cv.translate(-180, -(sy + sh / 2));
        card(sx, sy, sw, sh, 24);
        hit(sx, sy, sw, sh, () -> { });
        if (overlay == OV_OFFLINE) drawOffline(sx, sy, sw, sh); else drawDaily(sx, sy, sw, sh);
        cv.restore();
    }

    private void drawOffline(float x, float y, float w, float h) {
        text("С возвращением", x + 18, y + 40, 21, th.ink, true, Paint.Align.LEFT, w - 36);
        paragraph("Вас не было " + fmtTime(offSeconds) + ". Пока вас не было, накопилось:", x + 18, y + 64, w - 36, 12, th.muted, 16, 2);
        float c = ease((now - overlayT0 - 250) / 1300f);
        text("+" + fmt(offAmount * c), x + 18, y + 126, 32, th.accent, true, Paint.Align.LEFT, w - 36);
        int bonus = e.offlineBonusPercent();
        text("Доход " + fmt(e.income()) + " /с" + (bonus > 0 ? " · бонус отсутствия +" + bonus + "%" : " · половина обычного"), x + 18, y + 146, 10.5f, th.muted, false, Paint.Align.LEFT, w - 36);
        float by = y + 172;
        text("Накоплено", x + 18, by, 10.5f, th.muted, false, Paint.Align.LEFT, 100);
        text(fmtTime(offSeconds) + " из " + (e.offlineMax() / 3600) + " ч", x + w - 18, by, 10.5f, th.muted, false, Paint.Align.RIGHT, 140);
        rr(x + 18, by + 8, w - 36, 8, 4, th.track);
        rr(x + 18, by + 8, (w - 36) * (float) (offSeconds / e.offlineMax()) * c, 8, 4, th.accent);
        paragraph("Копится не дольше " + (e.offlineMax() / 3600) + " ч, за это время набегает половина обычного дохода. Бонус даёт магазин престижа.", x + 18, y + 218, w - 36, 10.5f, th.muted, 14, 3);
        button(x + 18, y + h - 66, w - 36, 48, "Забрать", 0, S_REWARD, this::claimOffline);
    }

    private void drawDaily(float x, float y, float w, float h) {
        long today = todayNumber();
        int day = e.dailyDay(today), streak = e.streakNow(today);
        text("Ежедневный подарок", x + 18, y + 40, 21, th.ink, true, Paint.Align.LEFT, w - 36);
        text("Серия: " + streak + " дн. Сегодня — " + day + "-й день.", x + 18, y + 62, 12, th.muted, false, Paint.Align.LEFT, w - 36);
        float gx = x + 18, gw = (w - 36 - 3 * 8) / 4f, gy = y + 80, gh = 70;
        for (int d = 1; d <= 7; d++) {
            int row = d <= 4 ? 0 : 1, col = d <= 4 ? d - 1 : d - 5;
            float tx = gx + col * (gw + 8), ty = gy + row * (gh + 8), tw = d == 7 ? gw * 2 + 8 : gw;
            boolean done = d <= streak, cur = d == day;
            rr(tx, ty, tw, gh, 12, done ? th.soft : th.tile);
            if (cur) ring(tx, ty, tw, gh, 12, 2f, th.accent);
            text(cur ? "Сегодня" : "День " + d, tx + tw / 2, ty + 16, 10, th.muted, true, Paint.Align.CENTER, tw - 6);
            float ix = tx + tw / 2, iy = ty + 36;
            if (done) drawCheck(ix, iy, th.accent);
            else if (d == 7) gem(ix, iy, 9, 2, true);
            else { p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.6f); p.setColor(th.accent); cv.drawCircle(ix, iy, 8.5f, p); p.setStyle(Paint.Style.FILL);
                p.setStrokeWidth(1.6f); p.setStyle(Paint.Style.STROKE); cv.drawLine(ix - 4, iy, ix + 4, iy, p); cv.drawLine(ix, iy - 4, ix, iy + 4, p); p.setStyle(Paint.Style.FILL); }
            text(Content.DAILY_LABEL[d - 1], tx + tw / 2, ty + 60, 11, th.ink, true, Paint.Align.CENTER, tw - 6);
        }
        paragraph("Пропустите день, и серия начнётся заново. На 7-й день выпадает реликвия.", x + 18, gy + 2 * gh + 30, w - 36, 10.5f, th.muted, 14, 2);
        button(x + 18, y + h - 66, w - 36, 48, "Забрать +" + fmt(e.dailyAmount(Math.max(1, day))), 0, -1, this::claimDaily);
    }

    private void drawCelebrate(float t) {
        rr(0, 0, W, H, 0, Theme.alpha(0xff050A18, 0.88f * ease(t)));
        float cx = 180, cy = H * 0.32f;
        float rot = (now - overlayT0) / 4000f;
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
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(2.2f); p.setColor(th.ink); p.setStrokeCap(Paint.Cap.ROUND); p.setStrokeJoin(Paint.Join.ROUND);
        path.reset(); path.moveTo(32, 20); path.lineTo(24, 30); path.lineTo(32, 40); cv.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
        text("Настройки", 48, 37, 19, th.ink, true, Paint.Align.LEFT, 250);
        hit(4, 6, 80, 48, S_TAP, () -> { settings = false; scrollY = 0; });
        beginScroll(54, H);
        float y = 60;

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
        }
        y += 86;

        // размер шрифта
        section(y, 110, "Размер шрифта");
        int sel = fs < 0.95f ? 0 : fs > 1.05f ? 2 : 1;
        segmented(24, y + 36, 312, 36, new String[]{"Мелкий", "Обычный", "Крупный"}, sel, i -> act.setFontScale(i == 0 ? 0.9f : i == 2 ? 1.12f : 1f));
        text("Пример: 12 345 · +678 /с", 26, y + 96, 12, th.muted, false, Paint.Align.LEFT, 300);
        y += 118;

        // туман неизвестности
        section(y, 78, "Туман неизвестности");
        text(e.fog() ? "Вкладки и способности открываются по мере игры" : "Всё открыто с самого начала", 26, y + 56, 10.5f, th.muted, false, Paint.Align.LEFT, 250);
        toggle(336 - 44, y + 36, e.fog(), () -> { e.flags ^= Economy.FLAG_NOFOG; Store.save(prefs, e); });
        y += 86;

        // звук
        section(y, hasVibration ? 148 : 108, "Звук");
        text("Звуки игры", 26, y + 51, 12.5f, th.ink, true, Paint.Align.LEFT, 200);
        toggle(336 - 44, y + 36, soundOn, () -> act.setSoundOn(!soundOn));
        text("Громкость", 26, y + 86, 11.5f, th.muted, false, Paint.Align.LEFT, 80);
        sliderX = 100; sliderW = 190; sliderY = y + 82 - (scrolling ? scrollY : 0); sliderOn = true;
        float sy = y + 82;
        rr(sliderX, sy - 2, sliderW, 4, 2, th.track);
        rr(sliderX, sy - 2, sliderW * volume / 100f, 4, 2, soundOn ? th.accent : th.muted);
        p.setStyle(Paint.Style.FILL); p.setColor(soundOn ? th.accent : th.muted); cv.drawCircle(sliderX + sliderW * volume / 100f, sy, 8, p);
        text(volume + "%", 336, sy + 4, 11, th.muted, true, Paint.Align.RIGHT, 40);
        if (hasVibration) {
            text("Вибрация", 26, y + 127, 12.5f, th.ink, true, Paint.Align.LEFT, 200);
            toggle(336 - 44, y + 112, vibOn, () -> act.setVibration(!vibOn));
        }
        y += hasVibration ? 156 : 116;

        // аккаунт
        section(y, 122, "Аккаунт и облако");
        if (!act.signedIn()) {
            paragraph("Войдите, чтобы прогресс хранился в облаке. Аккаунт тот же, что на сайтах.", 26, y + 42, 308, 11, th.muted, 14, 3);
            button(24, y + 76, 150, 36, "Войти", 0, S_TAP, () -> act.showAuth(false));
            button(186, y + 76, 150, 36, "Регистрация", 1, S_TAP, () -> act.showAuth(true));
        } else {
            text(act.email(), 26, y + 42, 12.5f, th.ink, true, Paint.Align.LEFT, 308);
            text(cloudLine.isEmpty() ? "Прогресс сохраняется в облако раз в минуту" : cloudLine, 26, y + 59, 10.5f, th.muted, false, Paint.Align.LEFT, 308);
            float bw = (312 - 16) / 3f;
            button(24, y + 72, bw, 38, "Сохранить", 0, S_TAP, () -> act.cloudSaveManual());
            button(24 + bw + 8, y + 72, bw, 38, "Загрузить", 1, S_TAP, () -> act.cloudLoadManual());
            button(24 + 2 * (bw + 8), y + 72, bw, 38, "Выйти", 1, S_TAP, () -> act.signOut());
        }
        y += 130;

        // обновления
        float uh = updateAvailable ? 136 : 96;
        section(y, uh, "Обновления");
        text("Установлена версия " + act.versionName(), 26, y + 42, 12, th.muted, false, Paint.Align.LEFT, 308);
        if (updateAvailable) {
            paragraph(updateText, 26, y + 58, 308, 11, th.ink, 14, 2);
            button(24, y + uh - 46, 150, 36, "Скачать", 0, S_TAP, () -> act.openUpdate());
            button(186, y + uh - 46, 150, 36, "Проверить снова", 1, S_TAP, () -> act.checkUpdate(true));
        } else {
            button(24, y + 52, 312, 34, "Проверить обновления", 1, S_TAP, () -> act.checkUpdate(true));
        }
        y += uh + 10;
        text("Звуки: Kenney.nl, лицензия CC0", 180, y + 10, 9.5f, th.muted, false, Paint.Align.CENTER, 300);
        y += 24;
        endScroll(y);
    }
}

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

/**
 * Весь экран игры, нарисованный на Canvas. Координаты «логические»: ширина всегда 360, высота подстраивается.
 * Вкладки: 0–4 — способности (по 10 в группе), 5 — перки, 6 — автоулучшения, 7 — престиж; плюс окно настроек.
 */
final class GameView extends View {
    interface IntAction { void run(int index); }

    private static final class Hit { float x, y, w, h; Runnable run; }

    static final String[] TABS = {"Точки", "Треуг.", "Квадрат", "Пятиуг.", "Шестиуг.", "Перки", "Авто", "Престиж"};
    static final String[] PERKS = {"Первый импульс", "Ускорение", "Резонанс", "Порядок", "Сверхпроводимость", "Сингулярность", "Новый предел", "Бесконечность"};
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
    private Canvas cv;

    Theme th = Theme.light();
    float fs = 1f;
    int page = 0, mode = 1, autoGroup = 0;
    boolean settings = false, running = false;
    boolean updateAvailable = false;
    String status = "", cloudLine = "", updateText = "";
    private long last, lastSave, lastCloud;
    private float scale = 1f, H = 640f;

    GameView(MainActivity act, Economy e, SharedPreferences prefs) {
        super(act);
        this.act = act; this.e = e; this.prefs = prefs;
        setLayerType(View.LAYER_TYPE_HARDWARE, null);
    }

    // ---------------------------------------------------------------- жизненный цикл
    void resumeGame() {
        if (running) return;
        long now = System.currentTimeMillis();
        long old = prefs.getLong("time", now);
        e.tick(Math.min(86400, Math.max(0, (now - old) / 1000.0)));
        last = SystemClock.elapsedRealtime();
        lastCloud = last;
        running = true;
        invalidate();
    }

    void pauseGame() { running = false; Store.save(prefs, e); }

    // ---------------------------------------------------------------- вспомогательное
    static String fmt(double x) {
        if (x >= 1e9) return String.format(Locale.US, "%.2e", x);
        return String.format(Locale.US, "%,.0f", x).replace(',', ' ');
    }

    static String fmtMult(double m) { return m == Math.floor(m) ? String.valueOf((int) m) : String.valueOf(m); }

    static String abilityName(int page, int n) {
        if (page == 0) return n + (n == 1 ? " точка" : n < 5 ? " точки" : " точек");
        return n + " · " + TABS[page];
    }

    private void hit(float x, float y, float w, float h, Runnable r) {
        Hit t = new Hit(); t.x = x; t.y = y; t.w = w; t.h = h; t.run = r; hits.add(t);
    }

    private void rr(float x, float y, float w, float h, float r, int color) {
        p.setStyle(Paint.Style.FILL); p.setColor(color); rf.set(x, y, x + w, y + h); cv.drawRoundRect(rf, r, r, p);
    }

    private void card(float x, float y, float w, float h, float r) {
        rr(x, y, w, h, r, th.card);
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1f); p.setColor(th.border);
        rf.set(x + 0.5f, y + 0.5f, x + w - 0.5f, y + h - 0.5f); cv.drawRoundRect(rf, r, r, p);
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

    /** Значок вкладки или фигура способности. kind: 0 точка, 1–4 многоугольники, 5 перки, 6 авто, 7 престиж. */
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
        } else if (kind == 5) {
            float d = r * 0.7f;
            path.moveTo(x - r, y); path.lineTo(x + r, y); path.moveTo(x, y - r); path.lineTo(x, y + r);
            path.moveTo(x - d, y - d); path.lineTo(x + d, y + d); path.moveTo(x + d, y - d); path.lineTo(x - d, y + d);
        } else if (kind == 6) {
            path.moveTo(x + r * 0.2f, y - r); path.lineTo(x - r * 0.6f, y + r * 0.15f); path.lineTo(x - r * 0.05f, y + r * 0.15f);
            path.lineTo(x - r * 0.25f, y + r); path.lineTo(x + r * 0.6f, y - r * 0.2f); path.lineTo(x + r * 0.05f, y - r * 0.2f);
            path.close();
        } else {
            for (int j = 0; j < 10; j++) {
                double a = -Math.PI / 2 + Math.PI * j / 5;
                float rad = j % 2 == 0 ? r : r * 0.45f;
                float xx = x + (float) Math.cos(a) * rad, yy = y + (float) Math.sin(a) * rad;
                if (j == 0) path.moveTo(xx, yy); else path.lineTo(xx, yy);
            }
            path.close();
        }
        cv.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
    }

    /** n фигур в плитке: как в прежней игре, но крупнее. */
    private void cluster(int kind, int n, float tx, float ty, float tsz, int color) {
        float cx = tx + tsz / 2, cy = ty + tsz / 2;
        int cols = n <= 3 ? n : 4, rows = (n - 1) / cols + 1;
        float sp = n <= 3 ? tsz * 0.3f : tsz * 0.215f, sr = n <= 3 ? tsz * 0.15f : tsz * 0.1f;
        for (int z = 0; z < n; z++) {
            int row = z / cols, inRow = row == rows - 1 ? n - row * cols : cols;   // неполный нижний ряд — по центру
            float xx = cx + (z % cols - (inRow - 1) / 2f) * sp;
            float yy = cy + (row - (rows - 1) / 2f) * sp;
            shape(kind, xx, yy, sr, color, 1.3f);
        }
    }

    private void button(float x, float y, float w, float h, String label, int style, Runnable r) {
        int bg = style == 0 ? th.accent : style == 1 ? th.soft : th.offBg;
        int fg = style == 0 ? th.onAccent : style == 1 ? th.softText : th.offText;
        rr(x, y, w, h, 10, bg);
        text(label, x + w / 2, y + h / 2 + 4f * fs, 12, fg, true, Paint.Align.CENTER, w - 10);
        if (style != 2 && r != null) hit(x, y, w, h, r);
    }

    private void segmented(float x, float y, float w, float h, String[] labels, int sel, IntAction act) {
        rr(x, y, w, h, 11, th.tile);
        float sw = w / labels.length;
        for (int i = 0; i < labels.length; i++) {
            final int k = i;
            if (i == sel) rr(x + i * sw + 3, y + 3, sw - 6, h - 6, 9, th.accent);
            text(labels[i], x + i * sw + sw / 2, y + h / 2 + 4f * fs, 12, i == sel ? th.onAccent : th.ink, true, Paint.Align.CENTER, sw - 8);
            hit(x + i * sw, y, sw, h, new Runnable() { public void run() { act.run(k); } });
        }
    }

    // ---------------------------------------------------------------- кадр
    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        long now = SystemClock.elapsedRealtime();
        if (running) {
            e.tick(Math.min(60, (now - last) / 1000.0));
            last = now;
            if (now - lastSave > 5000) { Store.save(prefs, e); lastSave = now; }
            if (act.signedIn() && now - lastCloud > 60000) { lastCloud = now; act.cloudAuto(); }
        }
        cv = canvas;
        scale = getWidth() / W; H = getHeight() / scale;
        hits.clear();
        canvas.save();
        canvas.scale(scale, scale);
        canvas.drawColor(th.bg);
        if (settings) drawSettings(); else drawMain();
        canvas.restore();
        if (running) postInvalidateDelayed(100);
    }

    @Override public boolean onTouchEvent(MotionEvent ev) {
        if (ev.getAction() == MotionEvent.ACTION_DOWN) return true;
        if (ev.getAction() != MotionEvent.ACTION_UP) return true;
        float x = ev.getX() / scale, y = ev.getY() / scale;
        for (int i = hits.size() - 1; i >= 0; i--) {
            Hit t = hits.get(i);
            if (x >= t.x && x <= t.x + t.w && y >= t.y && y <= t.y + t.h) { t.run.run(); invalidate(); return true; }
        }
        invalidate();
        return true;
    }

    private float navTop() { return H - NAV_H - 8; }
    private float listBottom() { return navTop() - 8; }

    // ---------------------------------------------------------------- главный экран
    private void drawMain() {
        drawHeader();
        if (page <= 4) drawAbilities();
        else if (page == 5) drawPerks();
        else if (page == 6) drawAuto();
        else drawPrestige();
        drawNav();
    }

    private void drawHeader() {
        p.setLetterSpacing(0.3f);
        text("КЛИК", 180, 21, 11, th.muted, true, Paint.Align.CENTER, 0);
        p.setLetterSpacing(0f);
        if (e.prestige > 0) {
            shape(7, 18, 17, 6, th.accent, 1.4f);
            text("×" + fmtMult(e.prestigeMult()), 28, 21, 11.5f, th.accent, true, Paint.Align.LEFT, 0);
        }
        // шестерёнка «Настройки»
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
        hit(304, 0, 56, 46, new Runnable() { public void run() { settings = true; } });

        text(fmt(e.money), 180, 61, 30, th.ink, true, Paint.Align.CENTER, 330);
        String inc = "+" + fmt(e.income()) + " /с";
        float w = Math.min(300, measure(inc, 12.5f, true) + 24);
        rr(180 - w / 2, 68, w, 20, 10, th.soft);
        text(inc, 180, 82.5f, 12.5f, th.softText, true, Paint.Align.CENTER, w - 12);
    }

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
            hit(x - 2, 90, 42, 32, new Runnable() { public void run() { mode = m; } });
        }
    }

    private void drawAbilities() {
        text(TABS[page], 12, 113, 16, th.ink, true, Paint.Align.LEFT, 150);
        drawModeChips();
        drawAbilityRows(page, false);
    }

    /** Десять строк способностей одной группы: обычные покупки (auto = false) или автоулучшения (auto = true). */
    private void drawAbilityRows(int group, boolean auto) {
        float top = LIST_TOP, rh = (listBottom() - top) / 10f, ch = rh - 4f;
        float k = Math.max(0.85f, Math.min(1f, ch / 46f));
        for (int j = 0; j < 10; j++) {
            final int i = group * 10 + j;
            float y = top + j * rh;
            card(8, y, 344, ch, 12);
            float tsz = Math.min(ch - 10, 38), tx = 15, ty = y + (ch - tsz) / 2;
            rr(tx, ty, tsz, tsz, 9, th.tile);
            cluster(group, j + 1, tx, ty, tsz, th.ink);
            float textX = tx + tsz + 10, btnW = 80, btnX = 8 + 344 - 7 - btnW;
            float btnH = Math.max(24, ch - 10), btnY = y + (ch - btnH) / 2;
            float barW = btnX - 10 - textX;
            text(abilityName(group, j + 1), textX, y + ch * 0.38f, 12.5f * k, th.ink, true, Paint.Align.LEFT, barW);
            int l = e.levels[i];
            if (!auto) {
                text(l + "/500 · +" + fmt(e.rate(i)) + "/с", textX, y + ch * 0.62f, 9.5f * k, th.muted, false, Paint.Align.LEFT, barW);
                float by = y + ch * 0.8f;
                rr(textX, by, barW, 3.5f, 2, th.track);
                rr(textX, by, barW * l / 500f, 3.5f, 2, th.accent);
                for (int m : Economy.MILESTONES) {
                    rr(textX + barW * m / 500f - 0.75f, by - 1.5f, 1.5f, 6.5f, 1, l >= m ? th.accent : th.muted);
                }
                double[] q = e.quote(i, mode);
                boolean maxed = l >= Economy.MAX_LEVEL, ok = !maxed && q[1] > 0 && q[0] <= e.money;
                rr(btnX, btnY, btnW, btnH, 10, ok ? th.accent : th.offBg);
                int fg = ok ? th.onAccent : th.offText;
                if (maxed) text("MAX", btnX + btnW / 2, btnY + btnH / 2 + 4 * fs, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                else {
                    text("+" + Math.max(1, (int) q[1]) + " ур.", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text(fmt(q[1] > 0 ? q[0] : e.price(i, l)), btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                }
                if (ok) hit(btnX, y, 8 + 344 - btnX, ch, new Runnable() { public void run() { if (e.buy(i, mode)) Store.save(prefs, e); } });
            } else {
                String sub = e.autoOwned[i] ? "Куплено · ур. " + l + "/500" : "Сама покупает уровни";
                text(sub, textX, y + ch * 0.64f, 10f * k, th.muted, false, Paint.Align.LEFT, barW);
                if (!e.autoOwned[i]) {
                    boolean ok = e.money >= e.autoPrice(i);
                    rr(btnX, btnY, btnW, btnH, 10, ok ? th.accent : th.offBg);
                    int fg = ok ? th.onAccent : th.offText;
                    text("Купить", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text(fmt(e.autoPrice(i)), btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                    if (ok) hit(btnX, y, 8 + 344 - btnX, ch, new Runnable() { public void run() { if (e.buyAuto(i)) Store.save(prefs, e); } });
                } else {
                    boolean on = e.autoOn[i];
                    rr(btnX, btnY, btnW, btnH, 10, on ? th.accent : th.offBg);
                    int fg = on ? th.onAccent : th.offText;
                    text(on ? "ВКЛ" : "ВЫКЛ", btnX + btnW / 2, btnY + btnH * 0.44f, 11.5f * k, fg, true, Paint.Align.CENTER, btnW - 6);
                    text("авто", btnX + btnW / 2, btnY + btnH * 0.8f, 9.5f * k, fg, false, Paint.Align.CENTER, btnW - 6);
                    hit(btnX, y, 8 + 344 - btnX, ch, new Runnable() { public void run() { e.autoOn[i] = !e.autoOn[i]; Store.save(prefs, e); } });
                }
            }
        }
    }

    private void drawPerks() {
        text("Перки", 12, 113, 16, th.ink, true, Paint.Align.LEFT, 100);
        text("Общий уровень " + e.total() + " · ×" + String.format(Locale.US, "%.2f", e.perkBonus()), W - 12, 112, 11, th.muted, false, Paint.Align.RIGHT, 230);
        float top = LIST_TOP, ph = (listBottom() - top) / 8f, ch = ph - 4f;
        for (int i = 0; i < 8; i++) {
            float y = top + i * ph;
            boolean on = e.total() >= Economy.PERK_NEED[i];
            card(8, y, 344, ch, 12);
            text(PERKS[i], 20, y + ch * 0.36f, 13, th.ink, true, Paint.Align.LEFT, 230);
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
            hit(x - 1, 90, 32, 32, new Runnable() { public void run() { autoGroup = gg; } });
        }
        drawAbilityRows(autoGroup, true);
    }

    private void drawPrestige() {
        text("Престиж", 12, 113, 16, th.ink, true, Paint.Align.LEFT, 150);
        float x = 8, w = 344, y = LIST_TOP, bottom = listBottom();
        // бонус
        card(x, y, w, 84, 14);
        text("Бонус престижа", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text("×" + fmtMult(e.prestigeMult()), x + 14, y + 56, 30, th.ink, true, Paint.Align.LEFT, 120);
        if (e.prestige < Economy.PRESTIGE_MAX) {
            text("Следующий", x + w - 14, y + 22, 11, th.muted, false, Paint.Align.RIGHT, 150);
            text("×" + fmtMult(Economy.PRESTIGE_MULT[e.prestige + 1]), x + w - 14, y + 54, 26, th.accent, true, Paint.Align.RIGHT, 120);
        } else text("Максимум", x + w - 14, y + 50, 18, th.accent, true, Paint.Align.RIGHT, 150);
        text("Получено: " + e.prestige + " из " + Economy.PRESTIGE_MAX, x + 14, y + 75, 10.5f, th.muted, false, Paint.Align.LEFT, 200);
        y += 92;
        // условие
        card(x, y, w, 84, 14);
        int maxed = e.maxedCount();
        text("Условие", x + 14, y + 22, 11, th.muted, false, Paint.Align.LEFT, 150);
        text("Все способности на 500 уровне", x + 14, y + 42, 12.5f, th.ink, true, Paint.Align.LEFT, w - 28);
        rr(x + 14, y + 52, w - 28, 6, 3, th.track);
        rr(x + 14, y + 52, (w - 28) * maxed / Economy.PRESTIGE_NEED, 6, 3, th.accent);
        text(maxed + " из " + Economy.PRESTIGE_NEED, x + w - 14, y + 76, 11, th.muted, false, Paint.Align.RIGHT, 150);
        y += 92;
        // ступени
        card(x, y, w, 94, 14);
        for (int k = 1; k <= 3; k++) {
            float yy = y + 10 + (k - 1) * 26;
            boolean done = e.prestige >= k, next = e.prestige + 1 == k;
            p.setStyle(done ? Paint.Style.FILL : Paint.Style.STROKE); p.setStrokeWidth(1.6f);
            p.setColor(done || next ? th.accent : th.muted);
            cv.drawCircle(x + 24, yy + 12, 6.5f, p);
            p.setStyle(Paint.Style.FILL);
            text("Престиж " + k + " — ×" + fmtMult(Economy.PRESTIGE_MULT[k]), x + 42, yy + 16, 12.5f, th.ink, done || next, Paint.Align.LEFT, 200);
            text(done ? "получен" : next ? "следующий" : "позже", x + w - 14, yy + 16, 10.5f, done ? th.softText : th.muted, false, Paint.Align.RIGHT, 90);
        }
        y += 102;
        // кнопка внизу
        float bh = 44, by = bottom - bh;
        paragraph("Престиж обнуляет деньги и уровни способностей. Автоулучшения и множитель остаются.", x + 4, by - 26, w - 8, 10.5f, th.muted, 13, 2);
        if (e.canPrestige()) {
            button(x, by, w, bh, "Получить престиж ×" + fmtMult(Economy.PRESTIGE_MULT[e.prestige + 1]), 0, new Runnable() { public void run() { act.confirmPrestige(); } });
        } else if (e.prestige >= Economy.PRESTIGE_MAX) {
            button(x, by, w, bh, "Максимальный престиж", 2, null);
        } else {
            button(x, by, w, bh, "Нужно ещё " + (Economy.PRESTIGE_NEED - maxed) + " способн. на 500 ур.", 2, null);
        }
    }

    private void drawNav() {
        float top = navTop();
        card(8, top, 344, NAV_H, 18);
        float cw = (344 - 8) / 4f;
        for (int i = 0; i < 8; i++) {
            final int pg = i;
            float x = 12 + (i % 4) * cw, y = top + 3 + (i / 4) * 40;
            boolean on = page == i;
            if (on) rr(x + 1, y + 1, cw - 2, 38, 12, th.navActive);
            int c = on ? th.softText : th.ink;
            shape(i, x + cw / 2, y + 14, 6.2f, c, 1.5f);
            text(TABS[i], x + cw / 2, y + 33, 9.5f, c, true, Paint.Align.CENTER, cw - 6);
            hit(x, y, cw, 40, new Runnable() { public void run() { page = pg; } });
        }
    }

    // ---------------------------------------------------------------- настройки
    private float section(float y, float h, String title) {
        card(12, y, 336, h, 14);
        text(title, 26, y + 23, 12.5f, th.ink, true, Paint.Align.LEFT, 300);
        return y;
    }

    private void drawSettings() {
        // шапка
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(2.2f); p.setColor(th.ink); p.setStrokeCap(Paint.Cap.ROUND); p.setStrokeJoin(Paint.Join.ROUND);
        path.reset(); path.moveTo(32, 20); path.lineTo(24, 30); path.lineTo(32, 40); cv.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
        text("Настройки", 48, 37, 19, th.ink, true, Paint.Align.LEFT, 250);
        hit(4, 6, 80, 48, new Runnable() { public void run() { settings = false; } });
        float y = 60;

        // тема
        section(y, 82, "Тема");
        segmented(24, y + 36, 312, 36, new String[]{"Светлая", "Тёмная"}, th.dark ? 1 : 0, new IntAction() {
            public void run(int i) { act.setDark(i == 1); }
        });
        y += 90;

        // размер шрифта
        section(y, 110, "Размер шрифта");
        int sel = fs < 0.95f ? 0 : fs > 1.05f ? 2 : 1;
        segmented(24, y + 36, 312, 36, new String[]{"Мелкий", "Обычный", "Крупный"}, sel, new IntAction() {
            public void run(int i) { act.setFontScale(i == 0 ? 0.9f : i == 2 ? 1.12f : 1f); }
        });
        text("Пример: 12 345 · +678 /с", 26, y + 96, 12, th.muted, false, Paint.Align.LEFT, 300);
        y += 118;

        // аккаунт
        if (!act.signedIn()) {
            section(y, 122, "Аккаунт и облако");
            paragraph("Войдите, чтобы прогресс хранился в облаке. Аккаунт тот же, что на сайтах.", 26, y + 42, 308, 11, th.muted, 14, 3);
            button(24, y + 76, 150, 36, "Войти", 0, new Runnable() { public void run() { act.showAuth(false); } });
            button(186, y + 76, 150, 36, "Регистрация", 1, new Runnable() { public void run() { act.showAuth(true); } });
            y += 130;
        } else {
            section(y, 122, "Аккаунт и облако");
            text(act.email(), 26, y + 42, 12.5f, th.ink, true, Paint.Align.LEFT, 308);
            text(cloudLine.isEmpty() ? "Прогресс сохраняется в облако раз в минуту" : cloudLine, 26, y + 59, 10.5f, th.muted, false, Paint.Align.LEFT, 308);
            float bw = (312 - 16) / 3f;
            button(24, y + 72, bw, 38, "Сохранить", 0, new Runnable() { public void run() { act.cloudSaveManual(); } });
            button(24 + bw + 8, y + 72, bw, 38, "Загрузить", 1, new Runnable() { public void run() { act.cloudLoadManual(); } });
            button(24 + 2 * (bw + 8), y + 72, bw, 38, "Выйти", 1, new Runnable() { public void run() { act.signOut(); } });
            y += 130;
        }

        // обновления
        float uh = updateAvailable ? 136 : 96;
        section(y, uh, "Обновления");
        text("Установлена версия " + act.versionName(), 26, y + 42, 12, th.muted, false, Paint.Align.LEFT, 308);
        float by = y + 52;
        if (updateAvailable) {
            float ny = paragraph(updateText, 26, y + 58, 308, 11, th.ink, 14, 2);
            by = Math.max(by, ny - 2);
            button(24, y + uh - 46, 150, 36, "Скачать", 0, new Runnable() { public void run() { act.openUpdate(); } });
            button(186, y + uh - 46, 150, 36, "Проверить снова", 1, new Runnable() { public void run() { act.checkUpdate(true); } });
        } else {
            button(24, y + 52, 312, 34, "Проверить обновления", 1, new Runnable() { public void run() { act.checkUpdate(true); } });
        }
        y += uh + 8;

        if (!status.isEmpty()) paragraph(status, 18, Math.max(y + 12, H - 46), 324, 11, th.muted, 14, 3);
    }
}

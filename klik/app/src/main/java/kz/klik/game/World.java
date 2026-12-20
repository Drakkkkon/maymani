package kz.klik.game;

import java.util.ArrayList;

/**
 * Страница «Мир» (0.4.0): школа забега и карта миров, мастерская самоцветов, питомцы, сюжетные главы,
 * сравнения больших чисел и гардероб шара. Здесь только содержимое строк; рисуют их экран телефона и экран компьютера.
 */
final class World {
    private World() {}

    interface Act { String run(); }

    static final int K_HEAD = 0, K_TEXT = 1, K_ITEM = 2, K_BIG = 3;
    static final int I_NONE = 0, I_WORLD = 1, I_GEM = 2, I_PET = 3, I_BOOK = 4, I_SKIN = 5, I_SCHOOL = 6, I_MARK = 7, I_TRIAL = 8, I_BREAK = 9;

    static final class Row {
        int kind, icon, color, idx;
        String title = "", sub = "", right = "", btn = "";
        boolean on, sel, dim;
        double frac = -1;
        Act act;
    }

    private static Row head(String t, String right) { Row r = new Row(); r.kind = K_HEAD; r.title = t; r.right = right; return r; }
    private static Row text(String t) { Row r = new Row(); r.kind = K_TEXT; r.title = t; return r; }

    static String mmss(long sec) {
        sec = Math.max(0, sec);
        long h = sec / 3600, m = (sec % 3600) / 60, s = sec % 60;
        return h > 0 ? h + ":" + (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s : m + ":" + (s < 10 ? "0" : "") + s;
    }

    static String pct(double v) {
        double r = Math.round(v * 10) / 10.0;
        return r == Math.floor(r) ? String.valueOf((int) r) : String.valueOf(r).replace('.', ',');
    }

    /** Есть ли на странице «Мир» что-то, что стоит заметить: готовая печь или непрочитанная глава. */
    static int attention(Economy e, long nowMs) { return e.furReadyCount(nowMs) + e.chapUnread() + (e.breakOpen() ? Math.min(1, e.readyToBreakCount()) : 0); }

    static ArrayList<Row> rows(final Economy e, int sub, long nowMs) {
        ArrayList<Row> out = new ArrayList<>();
        switch (sub) {
            case 0: forRun(e, out); break;
            case 1: gems(e, out, nowMs); break;
            case 2: pets(e, out); break;
            case 3: chapters(e, out); break;
            case 4: numbers(e, out); break;
            case 5: skins(e, out); break;
            default: challenge(e, out); break;
        }
        return out;
    }

    // ---------------------------------------------------------------- забег: школа и мир
    private static void forRun(final Economy e, ArrayList<Row> out) {
        boolean pick = e.canPickRun();
        out.add(head("Школа забега", pick ? "можно выбрать" : "забег идёт"));
        out.add(text("Школа усиливает одни фигуры и ослабляет другие. Выбрать её можно в начале забега, пока ничего не куплено."));
        for (int s = -1; s < 3; s++) {
            final int sc = s;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_SCHOOL; r.idx = s;
            r.title = s < 0 ? "Без школы" : Content.SCHOOL_NAMES[s];
            r.sub = s < 0 ? "Ничего не усиливается и не ослабляется" : Content.SCHOOL_DESC[s];
            r.sel = e.school == s;
            r.btn = r.sel ? "Выбрана" : pick ? "Выбрать" : "Занято";
            r.on = pick && !r.sel;
            r.color = s < 0 ? 0xff8A93A8 : 0xff2F5BEA;
            r.act = () -> e.setSchool(sc) ? "Школа: " + (sc < 0 ? "без школы" : Content.SCHOOL_NAMES[sc]) : null;
            out.add(r);
        }
        out.add(head("Карта миров", "миры открывает престиж"));
        out.add(text("У каждого мира своё правило. Мир меняется так же, как школа: только в начале забега."));
        for (int w = 0; w < 4; w++) {
            final int wd = w;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_WORLD; r.idx = w; r.color = Content.WORLD_COLOR[w];
            boolean open = e.worldOpen(w);
            r.title = Content.WORLD_NAMES[w];
            r.sub = open ? Content.WORLD_RULE[w] : "? ? ?";
            r.right = open ? "" : "престиж " + w;
            r.sel = e.world == w; r.dim = !open;
            r.btn = !open ? "Закрыт" : r.sel ? "Здесь" : pick ? "Войти" : "Занято";
            r.on = open && pick && !r.sel;
            r.act = () -> e.setWorld(wd) ? "Мир: " + Content.WORLD_NAMES[wd] : null;
            out.add(r);
        }
    }

    // ---------------------------------------------------------------- испытания и слом предела
    private static int armed = -1;

    private static void challenge(final Economy e, ArrayList<Row> out) {
        boolean open = e.trialOpen();
        out.add(head("Испытания", e.trialsDoneCount() + " из " + Economy.TRIALS));
        out.add(text(open
                ? "Испытание сбрасывает забег и добавляет правило. Доведите все 10 способностей нужной группы до 100 уровня — и её автоулучшения станут вашими навсегда. Перед сбросом нажмите кнопку два раза."
                : "Испытания откроются после первого престижа."));
        for (int t = 0; t < Economy.TRIALS; t++) {
            final int tr = t;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_TRIAL; r.idx = t; r.color = 0xffE0A21B;
            boolean done = e.trialIsDone(t), active = e.trial == t;
            r.title = Content.TRIAL_NAMES[t];
            r.sub = Content.TRIAL_RULE[t] + " · цель: 100 ур. у всех " + Content.TRIAL_GROUP[t];
            r.dim = !open || done;
            if (done) { r.btn = "Пройдено"; r.right = "автоулучшения ваши"; r.sel = true; }
            else if (active) {
                r.frac = e.figCount(t) / 10.0;
                r.sel = true; r.on = true; r.btn = "Сдаться"; r.right = e.figCount(t) + " из 10";
                r.act = () -> { armed = -1; return e.quitTrial() ? "Испытание прервано, прогресс забега остался" : null; };
            } else {
                r.btn = !open ? "Закрыто" : e.trial >= 0 ? "Занято" : armed == t ? "Точно?" : "Начать";
                r.on = open && e.trial < 0;
                r.act = () -> {
                    if (armed != tr) { armed = tr; return "Нажмите ещё раз: текущий забег будет сброшен"; }
                    armed = -1;
                    return e.startTrial(tr) ? "Испытание «" + Content.TRIAL_NAMES[tr] + "» началось" : null;
                };
            }
            out.add(r);
        }
        out.add(head("Сломать предел", "сломано: " + e.brokenCount() + " из " + (Economy.COUNT * Economy.BRK_MAX)));
        if (!e.breakOpen()) { out.add(text("После первого престижа способность на пределе можно «сломать»: предел растёт на 100 уровней (до 800), а на каждой новой сотне доход способности удваивается. Слом остаётся навсегда.")); return; }
        out.add(text("Способность на пределе можно «сломать»: предел растёт на 100 уровней (до 800), а на каждой новой сотне доход способности удваивается. Слом остаётся навсегда, даже после престижа."));
        int shown = 0, ready = e.readyToBreakCount();
        for (int i = 0; i < Economy.COUNT && shown < 10; i++) {
            if (!e.breakReady(i)) continue;
            shown++;
            final int ab = i;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_BREAK; r.idx = i / 10; r.color = 0xff2F5BEA;
            r.title = GameView.abilityName(i / 10, i % 10 + 1) + " · " + Content.TRIAL_GROUP[i / 10];
            r.sub = "Предел " + e.cap(i) + " уровней, станет " + (e.cap(i) + Economy.BRK_STEP);
            r.btn = "Сломать"; r.right = GameView.fmt(e.breakCost(i));
            r.on = e.money >= e.breakCost(i);
            r.act = () -> e.breakLimit(ab) ? "Предел сломан: теперь " + e.cap(ab) + " уровней" : null;
            out.add(r);
        }
        if (ready == 0) out.add(text("Пока нет способностей на пределе. Доведите любую до 500 уровня (или до нового предела) — здесь появится кнопка."));
        else if (ready > shown) out.add(text("Ещё готовых к слому: " + (ready - shown) + ". Они появятся, когда вы сломаете эти."));
    }

    // ---------------------------------------------------------------- мастерская самоцветов
    private static void gems(final Economy e, ArrayList<Row> out, final long nowMs) {
        out.add(head("Печи", e.furnaces() + " из 3"));
        for (int s = 0; s < 3; s++) {
            final int sl = s;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_GEM; r.idx = s;
            if (s >= e.furnaces()) {
                r.title = "Печь " + (s + 1); r.sub = "Откроется после " + s + "-го престижа"; r.btn = "Закрыта"; r.dim = true; r.color = 0xff8A93A8;
            } else if (e.furType[s] < 0) {
                r.title = "Печь " + (s + 1) + " свободна"; r.sub = "Выберите самоцвет ниже"; r.color = 0xff8A93A8; r.dim = true;
            } else {
                int t = e.furType[s];
                long left = Math.max(0, (e.furEnd[s] - nowMs) / 1000);
                boolean ready = e.furReady(s, nowMs);
                r.color = Content.GEM_COLOR[t];
                r.title = "Печь " + (s + 1) + " · " + Content.GEM_NAMES[t];
                r.sub = ready ? "Готово" : "Осталось " + mmss(left);
                r.frac = ready ? 1 : 1 - left / (double) Economy.GEM_SEC[t];
                r.btn = ready ? "Забрать" : "Варится"; r.on = ready;
                final int tt = t;
                r.act = () -> e.collect(sl, nowMs) ? "Получен самоцвет: " + Content.GEM_NAMES[tt] : null;
            }
            out.add(r);
        }
        out.add(head("Самоцветы", "хранятся навсегда"));
        for (int t = 0; t < 4; t++) {
            final int tp = t;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_GEM; r.idx = t; r.color = Content.GEM_COLOR[t];
            r.title = Content.GEM_NAMES[t] + " · " + e.gems[t];
            r.sub = Content.GEM_EFFECT[t];
            double cost = e.gemCost(t);
            boolean ok = e.freeFurnace() >= 0 && e.money >= cost && e.gems[t] < 99;
            r.btn = e.gems[t] >= 99 ? "Максимум" : "Варить";
            r.right = GameView.fmt(cost) + " · " + (Economy.GEM_SEC[t] / 60) + " мин";
            r.on = ok;
            r.act = () -> e.cook(tp, nowMs) ? "Печь запущена: " + Content.GEM_NAMES[tp] : null;
            out.add(r);
        }
        out.add(text("Варка стоит около десяти минут вашего дохода. Печи работают и когда игра закрыта."));
    }

    // ---------------------------------------------------------------- питомцы
    private static void pets(final Economy e, ArrayList<Row> out) {
        out.add(head("Питомцы-помощники", "растут, пока вы играете"));
        out.add(text("Питомцы живут в углу окна. Чем дольше вы играете, тем выше их уровень, и тем больше польза. Максимум — 10-й уровень."));
        for (int k = 0; k < 3; k++) {
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_PET; r.idx = k; r.color = Content.PET_COLOR[k];
            boolean open = e.petOpen(k);
            if (!open) {
                r.title = "? ? ?"; r.sub = "Придёт после " + k + "-го престижа"; r.dim = true; r.btn = "Закрыт";
            } else {
                int l = e.petLvl[k];
                r.title = Content.PET_NAMES[k] + " · ур. " + l;
                r.sub = Content.PET_EFFECT[k];
                if (l >= 10) { r.frac = 1; r.right = "максимум"; }
                else { r.frac = e.petXp[k] / Economy.petNeed(l); r.right = "ещё " + mmss((long) (Economy.petNeed(l) - e.petXp[k])); }
            }
            out.add(r);
        }
    }

    // ---------------------------------------------------------------- главы
    private static void chapters(final Economy e, ArrayList<Row> out) {
        int c = e.chapCount();
        out.add(head("Сюжетные главы", c + " из " + Content.CHAP_NAMES.length));
        for (int k = 0; k < Content.CHAP_NAMES.length; k++) {
            final int ch = k;
            if (k < c) {
                boolean unread = !e.chapterRead(k);
                Row r = new Row(); r.kind = K_ITEM; r.icon = I_BOOK; r.idx = k; r.color = 0xff7A5CE0;
                r.title = "Глава " + (k + 1) + ". " + Content.CHAP_NAMES[k] + (unread ? " · новая" : "");
                r.sub = "Открыто: " + Content.CHAP_MECH[k];
                r.btn = unread ? "Прочитано" : ""; r.on = unread;
                r.act = () -> { e.chapRead |= 1 << ch; return null; };
                out.add(r);
                out.add(text(Content.CHAP_TEXT[k]));
            } else if (k == c) {
                Row r = new Row(); r.kind = K_ITEM; r.icon = I_BOOK; r.idx = k; r.color = 0xff8A93A8; r.dim = true;
                r.title = "Глава " + (k + 1) + ". ? ? ?";
                r.sub = "Откроется при рекорде денег " + GameView.fmt(Economy.CHAP_AT[k]);
                r.frac = Math.max(0, Math.min(1, Math.log10(Math.max(1, e.maxMoney)) / Math.log10(Economy.CHAP_AT[k])));
                out.add(r);
            }
        }
    }

    // ---------------------------------------------------------------- числа
    private static void numbers(Economy e, ArrayList<Row> out) {
        double v = e.maxMoney;
        Row big = new Row(); big.kind = K_BIG; big.title = GameView.fmt(v); big.sub = "рекорд денег за всё время";
        out.add(big);
        int last = -1;
        for (int i = 0; i < Content.NUM_AT.length; i++) if (v >= Content.NUM_AT[i]) last = i;
        if (last < 0) out.add(text("Меньше, чем число " + Content.NUM_NAME[0] + ". Копите дальше: игра будет сравнивать ваши числа с настоящими."));
        else out.add(text("Больше, чем число " + Content.NUM_NAME[last] + "."));
        if (last + 1 < Content.NUM_AT.length) out.add(text("Следующая отметка: число " + Content.NUM_NAME[last + 1] + ", это " + GameView.fmt(Content.NUM_AT[last + 1]) + "."));
        else out.add(text("Вы обогнали все отметки: дальше только числа, у которых нет названия."));
        out.add(head("Все отметки", ""));
        for (int i = 0; i < Content.NUM_AT.length; i++) {
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_MARK; r.idx = i;
            boolean done = v >= Content.NUM_AT[i];
            r.title = done || i == last + 1 ? Content.NUM_NAME[i] : "? ? ?";
            r.sub = GameView.fmt(Content.NUM_AT[i]);
            r.frac = Math.max(0, Math.min(1, Math.log10(Math.max(1, v)) / Math.log10(Content.NUM_AT[i])));
            r.right = done ? "пройдено" : ""; r.dim = !done; r.color = done ? 0xff2DAA6B : 0xff8A93A8;
            out.add(r);
        }
    }

    // ---------------------------------------------------------------- гардероб шара
    private static void skins(final Economy e, ArrayList<Row> out) {
        out.add(head("Гардероб шара", "только красота"));
        out.add(text("Виды шара открываются за награды и не влияют на игру. Шар виден в заголовке и в окне программы."));
        for (int s = 0; s < Content.SKIN_NAMES.length; s++) {
            final int sk = s;
            Row r = new Row(); r.kind = K_ITEM; r.icon = I_SKIN; r.idx = s; r.color = Content.SKIN_COLOR[s];
            boolean open = e.skinOpen(s);
            r.title = Content.SKIN_NAMES[s];
            r.sub = s == 0 ? "Первый вид, он всегда с вами" : open ? "Открыт" : "Награда «" + Content.ACH_NAMES[Content.SKIN_ACH[s]] + "»";
            r.sel = e.skin == s; r.dim = !open;
            r.btn = r.sel ? "Надет" : open ? "Надеть" : "Закрыт";
            r.on = open && !r.sel;
            r.act = () -> e.setSkin(sk) ? "Шар: " + Content.SKIN_NAMES[sk] : null;
            out.add(r);
        }
    }

    // ---------------------------------------------------------------- рисунок шара: многоугольники в квадрате −1…1
    /** Значок на шаре для вида skin: набор замкнутых многоугольников (x0,y0,x1,y1,…). Для обычного шара пусто. */
    static float[][] glyph(int skin) {
        switch (skin) {
            case 1: return new float[][]{circle(-0.3f, 0.5f, 0.32f, 12), {0.0f, -0.7f, 0.12f, -0.7f, 0.12f, 0.5f, 0.0f, 0.5f}, {0.12f, -0.7f, 0.6f, -0.3f, 0.12f, -0.3f}};
            case 2: return new float[][]{star(5, 0, 0.02f, 0.8f, 0.34f)};
            case 3: {
                float[] h = new float[40];
                for (int i = 0; i < 20; i++) {
                    double t = 2 * Math.PI * i / 20;
                    h[i * 2] = (float) (0.055 * 16 * Math.pow(Math.sin(t), 3));
                    h[i * 2 + 1] = (float) (-0.055 * (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) - 0.05);
                }
                return new float[][]{h};
            }
            case 4: {
                float[] m = new float[48];
                for (int i = 0; i < 12; i++) { double a = Math.PI * (-0.55 + 1.1 * i / 11.0) + Math.PI; m[i * 2] = (float) (Math.cos(a) * 0.75); m[i * 2 + 1] = (float) (Math.sin(a) * 0.75); }
                for (int i = 0; i < 12; i++) { double a = Math.PI * (0.45 - 0.9 * i / 11.0); m[24 + i * 2] = (float) (Math.cos(a) * 0.5 - 0.05); m[24 + i * 2 + 1] = (float) (Math.sin(a) * 0.62); }
                return new float[][]{m};
            }
            case 5: return new float[][]{star(8, 0, 0.0f, 0.82f, 0.4f)};
            case 6: return new float[][]{{0, -0.75f, 0.6f, -0.2f, 0, 0.8f, -0.6f, -0.2f}, {-0.6f, -0.2f, 0.6f, -0.2f, 0.45f, -0.5f, -0.45f, -0.5f}};
            case 7: return new float[][]{{-0.7f, 0.5f, -0.7f, -0.35f, -0.35f, 0.0f, 0, -0.55f, 0.35f, 0.0f, 0.7f, -0.35f, 0.7f, 0.5f}};
            default: return new float[0][];
        }
    }

    private static float[] circle(float cx, float cy, float r, int n) {
        float[] a = new float[n * 2];
        for (int i = 0; i < n; i++) { double t = 2 * Math.PI * i / n; a[i * 2] = cx + (float) Math.cos(t) * r; a[i * 2 + 1] = cy + (float) Math.sin(t) * r; }
        return a;
    }

    private static float[] star(int n, float cx, float cy, float ro, float ri) {
        float[] a = new float[n * 4];
        for (int i = 0; i < n * 2; i++) {
            double t = -Math.PI / 2 + Math.PI * i / n;
            float rad = i % 2 == 0 ? ro : ri;
            a[i * 2] = cx + (float) Math.cos(t) * rad; a[i * 2 + 1] = cy + (float) Math.sin(t) * rad;
        }
        return a;
    }
}

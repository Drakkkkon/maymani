package kz.klik.game;

import android.content.SharedPreferences;
import java.awt.*;
import java.awt.event.*;
import java.io.File;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.StandardOpenOption;
import java.util.Random;
import javax.swing.*;

/** Окно программы для Windows: хозяйство вокруг игры — окно, меню по правой кнопке, настройки, вход в облако, диалоги, обновления. */
public class MainActivity {
    static final String VERSION_NAME = "0.3.0-alpha";
    static final int VERSION_CODE = 4;
    static final String UPDATE_URL = "https://drakkkkon.github.io/maymani/updates/klik-win.json";
    private static final String[] MONTHS = {"янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"};

    private final Economy economy = new Economy();
    final Stats stats = new Stats();
    private boolean active = false;
    private GameView game;
    private SharedPreferences prefs;
    private Cloud.Session session;
    private Cloud.Update update;
    private boolean cloudBusy, conflictOpen;
    private Sfx sfx;
    private JFrame frame;
    private GamePanel panel;
    private DesktopView desk;
    private JPanel root;
    private CardLayout cards;
    private JCheckBoxMenuItem topItem;
    private boolean deskMode = true, modeApplied = false;
    private FileChannel lockChannel;
    private final Random rnd = new Random();

    // ---------------------------------------------------------------- запуск
    static File dataDir() {
        String app = System.getenv("APPDATA");
        File base = app != null && !app.isEmpty() ? new File(app) : new File(System.getProperty("user.home"));
        return new File(base, app != null && !app.isEmpty() ? "Klik" : ".klik");
    }

    /** Вторую копию программы не пускаем: две копии затирали бы сохранения друг друга. */
    private boolean takeLock(File dir) {
        try {
            dir.mkdirs();
            lockChannel = FileChannel.open(new File(dir, "klik.lock").toPath(), StandardOpenOption.CREATE, StandardOpenOption.WRITE);
            FileLock l = lockChannel.tryLock();
            return l != null;
        } catch (Exception ex) { return true; }
    }

    void start() {
        File dir = dataDir();
        if (!takeLock(dir)) {
            JOptionPane.showMessageDialog(null, "Клик уже запущен. Найдите его окно на панели задач.", "Клик", JOptionPane.INFORMATION_MESSAGE);
            System.exit(0);
            return;
        }
        prefs = new FilePrefs(new File(dir, "klik.properties"));
        Store.load(prefs, economy);
        stats.load(prefs);
        Theme.seasonPref = prefs.getInt("season", -1);
        game = new GameView(this, economy, prefs);
        game.hasVibration = false;
        game.themeId = prefs.getInt("theme", 0); game.accentId = prefs.getInt("accent", 0);
        game.th = Theme.make(game.themeId, game.accentId);
        game.fs = prefs.getFloat("fs", 1f);
        game.soundOn = prefs.getBoolean("sound", true); game.volume = prefs.getInt("volume", 60); game.vibOn = false;
        try { sfx = new Sfx(); } catch (Throwable ex) { sfx = null; }
        loadSession();
        if (session != null) economy.flags |= Economy.FLAG_CLOUD;
        if (game.themeId == 1) economy.flags |= Economy.FLAG_NIGHT;
        buildWindow();
        active = true;
        javax.swing.Timer st = new javax.swing.Timer(1000, ev -> {
            if (!active) return;
            stats.tick(economy, 1.0);
            if (stats.dueSave()) stats.save(prefs);
        });
        st.start();
        checkUpdate(false);
        if (signedIn()) cloudCheckOnStart();
    }

    private void buildWindow() {
        frame = new JFrame("Клик");
        frame.setDefaultCloseOperation(WindowConstants.DO_NOTHING_ON_CLOSE);
        try { frame.setIconImages(java.util.Arrays.asList(javax.imageio.ImageIO.read(MainActivity.class.getResourceAsStream("/klik.png")))); } catch (Exception ignored) { }

        final JPopupMenu menu = new JPopupMenu();
        topItem = new JCheckBoxMenuItem("Поверх всех окон", prefs.getBoolean("ontop", false));
        topItem.addActionListener(e -> setAlwaysOnTop(topItem.isSelected()));
        menu.add(topItem);
        JMenuItem full = new JMenuItem("Большое окно с меню слева");
        full.addActionListener(e -> toFull());
        menu.add(full);
        JMenu sizes = new JMenu("Размер маленького окна");
        addSize(sizes, "Маленькое", 300, 566);
        addSize(sizes, "Обычное", 360, 680);
        addSize(sizes, "Большое", 440, 836);
        menu.add(sizes);
        menu.addSeparator();
        JMenuItem quit = new JMenuItem("Выйти из игры");
        quit.addActionListener(e -> exit());
        menu.add(quit);

        panel = new GamePanel(game, menu);
        game.repaintHook = () -> { if (deskMode) desk.repaint(); else panel.repaint(); };
        desk = new DesktopView(this, economy, prefs, game);
        panel.getInputMap(JComponent.WHEN_IN_FOCUSED_WINDOW).put(KeyStroke.getKeyStroke(KeyEvent.VK_ESCAPE, 0), "back");
        panel.getActionMap().put("back", new AbstractAction() {
            public void actionPerformed(ActionEvent e) { if (game.settings) { game.settings = false; game.invalidate(); } }
        });
        cards = new CardLayout();
        root = new JPanel(cards);
        root.add(panel, "mini");
        root.add(desk, "desk");
        deskMode = prefs.getBoolean("full", true);
        Rectangle scr = GraphicsEnvironment.getLocalGraphicsEnvironment().getMaximumWindowBounds();
        int dw = Math.max(800, Math.min(prefs.getInt("dwin_w", 1280), scr.width - 20)), dh = Math.max(600, Math.min(prefs.getInt("dwin_h", 800), scr.height - 40));
        root.setPreferredSize(deskMode ? new Dimension(dw, dh) : new Dimension(prefs.getInt("win_w", 360), prefs.getInt("win_h", 680)));
        frame.setContentPane(root);
        frame.pack();
        frame.setMinimumSize(new Dimension(280, 480));
        frame.setAlwaysOnTop(topItem.isSelected());
        int x = prefs.getInt("win_x", Integer.MIN_VALUE), y = prefs.getInt("win_y", Integer.MIN_VALUE);
        if (x != Integer.MIN_VALUE && onScreen(new Rectangle(x, y, frame.getWidth(), frame.getHeight()))) frame.setLocation(x, y);
        else frame.setLocationRelativeTo(null);
        frame.addWindowListener(new WindowAdapter() {
            @Override public void windowClosing(WindowEvent e) { exit(); }
            @Override public void windowIconified(WindowEvent e) { pauseAll(); if (signedIn()) cloudUpload(false); }
            @Override public void windowDeiconified(WindowEvent e) { resumeAll(); }
        });
        root.addComponentListener(new ComponentAdapter() {
            @Override public void componentResized(ComponentEvent e) {
                if (!modeApplied) return;
                int w = root.getWidth();
                if (deskMode && w < 640) setMode(false);
                else if (!deskMode && w >= 760) setMode(true);
            }
        });
        frame.setVisible(true);
        setMode(deskMode);
    }

    /** Большое окно (меню слева) или маленькое вертикальное: переключается по ширине окна, обе версии играют в один и тот же прогресс. */
    private void setMode(boolean full) {
        if (modeApplied && full == deskMode) return;
        deskMode = full; modeApplied = true;
        if (full) { game.pauseGame(); cards.show(root, "desk"); desk.resume(); desk.requestFocusInWindow(); }
        else { desk.pause(); cards.show(root, "mini"); game.resumeGame(); panel.requestFocusInWindow(); }
    }

    private void pauseAll() { active = false; stats.save(prefs); if (deskMode) desk.pause(); else game.pauseGame(); }
    private void resumeAll() { active = true; if (deskMode) desk.resume(); else game.resumeGame(); }

    void toMini() {
        if (deskMode) prefs.edit().putInt("dwin_w", root.getWidth()).putInt("dwin_h", root.getHeight()).apply();
        frame.setExtendedState(JFrame.NORMAL);
        root.setPreferredSize(new Dimension(prefs.getInt("win_w", 360), prefs.getInt("win_h", 680)));
        frame.pack();
    }

    void toFull() {
        if (!deskMode) prefs.edit().putInt("win_w", root.getWidth()).putInt("win_h", root.getHeight()).apply();
        Rectangle scr = GraphicsEnvironment.getLocalGraphicsEnvironment().getMaximumWindowBounds();
        int dw = Math.max(800, Math.min(prefs.getInt("dwin_w", 1280), scr.width - 20)), dh = Math.max(600, Math.min(prefs.getInt("dwin_h", 800), scr.height - 40));
        root.setPreferredSize(new Dimension(dw, dh));
        frame.pack();
    }

    boolean isAlwaysOnTop() { return frame != null && frame.isAlwaysOnTop(); }

    void setAlwaysOnTop(boolean on) {
        frame.setAlwaysOnTop(on);
        if (topItem != null) topItem.setSelected(on);
        prefs.edit().putBoolean("ontop", on).apply();
        if (desk != null) desk.repaint();
    }

    private void addSize(JMenu menu, String name, final int w, final int h) {
        JMenuItem it = new JMenuItem(name + " · " + w + "×" + h);
        it.addActionListener(e -> { prefs.edit().putInt("win_w", w).putInt("win_h", h).apply(); toMini(); });
        menu.add(it);
    }

    private static boolean onScreen(Rectangle r) {
        for (GraphicsDevice d : GraphicsEnvironment.getLocalGraphicsEnvironment().getScreenDevices()) {
            Rectangle b = d.getDefaultConfiguration().getBounds();
            Rectangle i = b.intersection(new Rectangle(r.x, r.y, r.width, 60));
            if (i.width > 80 && i.height > 20) return true;
        }
        return false;
    }

    /** Закрытие окна: сохранить игру, положить в облако (если вошли) и выйти. */
    private void exit() {
        pauseAll();
        Dimension d = root.getSize(); Point p = frame.getLocation();
        SharedPreferences.Editor ed = prefs.edit().putBoolean("full", deskMode).putInt("win_x", p.x).putInt("win_y", p.y);
        if (deskMode) ed.putInt("dwin_w", d.width).putInt("dwin_h", d.height); else ed.putInt("win_w", d.width).putInt("win_h", d.height);
        ed.apply();
        if (session != null) {
            Thread t = new Thread(() -> {
                try {
                    long remoteTs = Cloud.readUpdatedAt(session);
                    if (remoteTs == 0 || remoteTs == prefs.getLong("cloud_ts", 0)) Cloud.write(session, Store.toJson(economy), System.currentTimeMillis());
                } catch (Exception ignored) { }
            });
            t.setDaemon(true); t.start();
            try { t.join(4000); } catch (InterruptedException ignored) { }
        }
        if (sfx != null) sfx.release();
        System.exit(0);
    }

    private void runOnUiThread(Runnable r) { SwingUtilities.invokeLater(r); }
    private void say(String text) { game.toast(text); if (desk != null) desk.toast(text); }

    // ---------------------------------------------------------------- настройки внешнего вида
    void chooseTheme(int t) {
        game.themeId = t;
        game.th = Theme.make(t, game.accentId);
        prefs.edit().putInt("theme", t).apply();
        if (t == 1) { economy.flags |= Economy.FLAG_NIGHT; Store.save(prefs, economy); }
        game.invalidate();
    }

    /** Сезонная схема темы «Windows 95»: -1 — по дате, 0..5 — выбранная. */
    void chooseSeason(int s) {
        Theme.seasonPref = s;
        prefs.edit().putInt("season", s).apply();
        game.th = Theme.make(game.themeId, game.accentId);
        game.invalidate();
    }

    void setAccent(int a) {
        game.accentId = a;
        game.th = Theme.make(game.themeId, a);
        prefs.edit().putInt("accent", a).apply();
        game.invalidate();
    }

    void setFontScale(float f) { game.fs = f; prefs.edit().putFloat("fs", f).apply(); game.invalidate(); }

    void setSoundOn(boolean on) {
        game.soundOn = on;
        prefs.edit().putBoolean("sound", on).apply();
        if (on) sfx(GameView.S_SWITCH);
        game.invalidate();
    }

    void setVibration(boolean on) { }

    void setVolume(int v, boolean persist) {
        game.volume = v;
        if (persist) { prefs.edit().putInt("volume", v).apply(); sfx(GameView.S_TAP); }
    }

    void sfx(int kind) { if (sfx != null && game.soundOn && game.volume > 0) sfx.play(kind, game.volume / 100f); }

    // ---------------------------------------------------------------- версия и обновления
    String versionName() { return VERSION_NAME + " для Windows"; }

    void checkUpdate(final boolean manual) {
        if (manual) say("Проверяю обновления…");
        new Thread(() -> {
            Cloud.Update u = null; String err = null;
            try { u = Cloud.fetchUpdate(UPDATE_URL); } catch (Cloud.CloudException ex) { err = ex.getMessage(); }
            final Cloud.Update fu = u; final String ferr = err;
            runOnUiThread(() -> {
                if (fu != null && fu.versionCode > VERSION_CODE && fu.url.length() > 0) {
                    update = fu;
                    game.updateAvailable = true;
                    game.updateText = "Доступна версия " + fu.version + (fu.notes.isEmpty() ? "" : ": " + fu.notes);
                    if (manual) say("Нашлась новая версия " + fu.version + ".");
                } else {
                    game.updateAvailable = false;
                    if (manual) say(ferr != null ? ferr : "У вас последняя версия.");
                }
                game.invalidate();
            });
        }).start();
    }

    void openUpdate() {
        if (update == null) return;
        try { Desktop.getDesktop().browse(new java.net.URI(update.url)); }
        catch (Exception ex) { say("Не удалось открыть ссылку: " + update.url); }
    }

    // ---------------------------------------------------------------- вход и регистрация
    private void loadSession() {
        String uid = prefs.getString("fb_uid", ""), rt = prefs.getString("fb_refresh", "");
        if (uid.isEmpty() || rt.isEmpty()) return;
        session = new Cloud.Session();
        session.uid = uid; session.refreshToken = rt; session.email = prefs.getString("fb_email", "");
    }

    private void saveSession() {
        SharedPreferences.Editor ed = prefs.edit();
        if (session == null) ed.remove("fb_uid").remove("fb_refresh").remove("fb_email").remove("cloud_ts");
        else ed.putString("fb_uid", session.uid).putString("fb_refresh", session.refreshToken).putString("fb_email", session.email);
        ed.apply();
    }

    boolean signedIn() { return session != null; }
    String email() { return session == null ? "" : session.email; }

    /** Окно с несколькими кнопками; возвращает номер нажатой (или -1, если закрыли крестиком). */
    private int ask(String title, String message, String... buttons) {
        JTextArea t = new JTextArea(message, 0, 32);
        t.setLineWrap(true); t.setWrapStyleWord(true); t.setEditable(false); t.setOpaque(false); t.setFocusable(false);
        t.setFont(UIManager.getFont("Label.font"));
        return JOptionPane.showOptionDialog(frame, t, title, JOptionPane.DEFAULT_OPTION, JOptionPane.PLAIN_MESSAGE, null, buttons, buttons[0]);
    }

    void showAuth(final boolean register) {
        final JTextField mail = new JTextField(24);
        final JPasswordField pass = new JPasswordField(24);
        JPanel box = new JPanel(new GridLayout(0, 1, 0, 4));
        box.add(new JLabel(register ? "Новый аккаунт. Пароль — не меньше 6 символов." : "Тот же аккаунт, что на сайтах."));
        box.add(new JLabel("Почта")); box.add(mail);
        box.add(new JLabel("Пароль")); box.add(pass);
        while (true) {
            int r = JOptionPane.showOptionDialog(frame, box, register ? "Регистрация" : "Вход", JOptionPane.DEFAULT_OPTION, JOptionPane.PLAIN_MESSAGE,
                    null, new Object[]{register ? "Зарегистрироваться" : "Войти", "Отмена"}, null);
            if (r != 0) return;
            String em = mail.getText().trim(), pw = new String(pass.getPassword());
            if (em.isEmpty() || !em.contains("@")) { JOptionPane.showMessageDialog(frame, "Введите почту."); continue; }
            if (pw.length() < 6) { JOptionPane.showMessageDialog(frame, "Пароль не меньше 6 символов."); continue; }
            signInWith(em, pw, register);
            return;
        }
    }

    private void signInWith(final String email, final String pw, final boolean register) {
        say(register ? "Создаю аккаунт…" : "Вхожу…");
        new Thread(() -> {
            Cloud.Session s = null; String err = null;
            try { s = register ? Cloud.signUp(email, pw) : Cloud.signIn(email, pw); }
            catch (Cloud.CloudException ex) { err = ex.getMessage(); }
            final Cloud.Session fs = s; final String ferr = err;
            runOnUiThread(() -> {
                if (fs == null) { say(ferr); return; }
                session = fs; saveSession();
                economy.flags |= Economy.FLAG_CLOUD; Store.save(prefs, economy);
                prefs.edit().remove("cloud_ts").apply();
                say("Вы вошли как " + fs.email + ".");
                cloudCheckOnStart();
            });
        }).start();
    }

    void signOut() {
        session = null; saveSession();
        game.cloudLine = "";
        say("Вы вышли из аккаунта. Прогресс остался на этом компьютере.");
    }

    // ---------------------------------------------------------------- облако
    private static String stamp(long t) {
        java.util.Calendar c = java.util.Calendar.getInstance(); c.setTimeInMillis(t);
        return c.get(java.util.Calendar.DAY_OF_MONTH) + " " + MONTHS[c.get(java.util.Calendar.MONTH)] + ", "
                + String.format("%02d:%02d", c.get(java.util.Calendar.HOUR_OF_DAY), c.get(java.util.Calendar.MINUTE));
    }

    /** При входе и запуске: если в облаке есть более новое или чужое сохранение — спросить; если нет — просто сохранить. */
    private void cloudCheckOnStart() {
        if (cloudBusy) return;
        cloudBusy = true;
        final String local = Store.toJson(economy);
        final long knownTs = prefs.getLong("cloud_ts", 0);
        new Thread(() -> {
            Cloud.Remote r = null; String err = null; boolean expired = false;
            try { r = Cloud.read(session); } catch (Cloud.CloudException ex) { err = ex.getMessage(); expired = ex.sessionExpired; }
            final Cloud.Remote fr = r; final String ferr = err; final boolean fexp = expired;
            runOnUiThread(() -> {
                cloudBusy = false;
                if (ferr != null) { if (fexp) signOut(); say(ferr); return; }
                if (fr == null) { cloudUpload(true); return; }
                if (fr.updatedAt == knownTs) { cloudUpload(false); return; }
                askConflict(fr, local);
            });
        }).start();
    }

    /** Облако и компьютер разошлись — пусть решит игрок. */
    private void askConflict(final Cloud.Remote remote, String localJson) {
        if (conflictOpen) return;
        conflictOpen = true;
        String msg = "В облаке (" + stamp(remote.updatedAt) + "): " + Store.summary(remote.json) + ".\n\nНа этом компьютере: "
                + Store.summary(localJson) + ".\n\nКакой прогресс оставить?";
        int r = ask("Два сохранения", msg, "Из облака", "С компьютера", "Позже");
        conflictOpen = false;
        if (r == 0) applyRemote(remote);
        else if (r == 1) cloudUpload(true);
    }

    private void applyRemote(Cloud.Remote remote) {
        if (Store.applyJson(economy, remote.json)) {
            prefs.edit().putLong("cloud_ts", remote.updatedAt).apply();
            Store.save(prefs, economy);
            game.cloudLine = "Загружено из облака: " + stamp(remote.updatedAt);
            say("Прогресс загружен из облака.");
        } else say("Сохранение в облаке повреждено, компьютер не изменён.");
    }

    /** Раз в минуту: тихо сохранить в облако, если там не появилось чужого. */
    void cloudAuto() { cloudUpload(false); }

    /** force = true — перезаписать облако, не проверяя, что там было. */
    private void cloudUpload(final boolean force) {
        if (session == null || cloudBusy) return;
        cloudBusy = true;
        final String json = Store.toJson(economy);
        final long ts = System.currentTimeMillis(), knownTs = prefs.getLong("cloud_ts", 0);
        final Cloud.Session s = session;
        new Thread(() -> {
            String err = null; boolean expired = false, changed = false; Cloud.Remote remote = null;
            try {
                long remoteTs = force ? knownTs : Cloud.readUpdatedAt(s);
                if (!force && remoteTs != 0 && remoteTs != knownTs) { changed = true; remote = Cloud.read(s); }
                else Cloud.write(s, json, ts);
            } catch (Cloud.CloudException ex) { err = ex.getMessage(); expired = ex.sessionExpired; }
            final String ferr = err; final boolean fexp = expired, fch = changed; final Cloud.Remote fr = remote;
            runOnUiThread(() -> {
                cloudBusy = false;
                saveSession();
                if (ferr != null) { if (fexp) signOut(); game.cloudLine = ferr; game.invalidate(); return; }
                if (fch && fr != null) { askConflict(fr, json); return; }
                prefs.edit().putLong("cloud_ts", ts).apply();
                game.cloudLine = "Сохранено в облако: " + stamp(ts);
                game.invalidate();
            });
        }).start();
    }

    void cloudSaveManual() {
        if (cloudBusy) { say("Подождите, облако занято."); return; }
        say("Сохраняю в облако…");
        cloudUpload(false);
    }

    void cloudLoadManual() {
        if (cloudBusy) { say("Подождите, облако занято."); return; }
        cloudBusy = true;
        say("Читаю облако…");
        new Thread(() -> {
            Cloud.Remote r = null; String err = null; boolean expired = false;
            try { r = Cloud.read(session); } catch (Cloud.CloudException ex) { err = ex.getMessage(); expired = ex.sessionExpired; }
            final Cloud.Remote fr = r; final String ferr = err; final boolean fexp = expired;
            runOnUiThread(() -> {
                cloudBusy = false;
                saveSession();
                if (ferr != null) { if (fexp) signOut(); say(ferr); return; }
                if (fr == null) { say("В облаке пока нет сохранения."); return; }
                int a = ask("Загрузить из облака?", "В облаке (" + stamp(fr.updatedAt) + "): " + Store.summary(fr.json) + ".\n\nНа компьютере: "
                        + Store.summary(Store.toJson(economy)) + ".\n\nПрогресс на компьютере будет заменён.", "Загрузить", "Отмена");
                if (a == 0) applyRemote(fr);
            });
        }).start();
    }

    // ---------------------------------------------------------------- престиж
    void confirmPrestige() {
        if (!economy.canPrestige()) return;
        final double next = Economy.PRESTIGE_MULT[economy.prestige + 1];
        final int points = economy.nextPrestigePoints();
        int a = ask("Получить престиж?", "Деньги и уровни всех способностей обнулятся. Доход навсегда станет ×" + GameView.fmtMult(next)
                + ", и вы получите " + points + " очков престижа и случайную реликвию. Автоулучшения, фигуры, награды и реликвии останутся.", "Получить", "Отмена");
        if (a != 0 || !economy.doPrestige()) return;
        int relic = economy.dropRelic(rnd);
        stats.event("Престиж ×" + GameView.fmtMult(Economy.PRESTIGE_MULT[economy.prestige]));
        stats.save(prefs);
        Store.save(prefs, economy);
        String l2 = "Доход навсегда ×" + GameView.fmtMult(Economy.PRESTIGE_MULT[economy.prestige]) + ". Очков престижа: +" + points + ".";
        if (economy.prestige == Economy.DARK_OPEN_AT) l2 += " Открыта «Тьма».";
        l2 += relic >= 0 ? " Найдена реликвия «" + Content.RELIC_NAMES[relic] + "»." : " Все реликвии собраны: +5 очков.";
        game.page = 0;
        if (deskMode) desk.celebrate("Престиж ×" + GameView.fmtMult(Economy.PRESTIGE_MULT[economy.prestige]), l2);
        else game.celebratePrestige("Престиж ×" + GameView.fmtMult(Economy.PRESTIGE_MULT[economy.prestige]), l2);
    }
}

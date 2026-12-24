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

/** Окно программы для Windows: хозяйство вокруг игры — окно, меню по правой кнопке, настройки, диалоги, файлы, обновления. Прогрессом и облаком занимается общий с телефоном Keeper. */
public class MainActivity implements Keeper.Host {
    static final String VERSION_NAME = "2.0.0-beta2";
    static final int VERSION_CODE = 21;
    static final String UPDATE_URL = "https://drakkkkon.github.io/maymani/updates/klik-win.json";

    private final Economy economy = new Economy();
    final Stats stats = new Stats();
    private boolean active = false;
    private GameView game;
    private SharedPreferences prefs;
    Keeper keep;
    private Cloud.Update update;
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
        backupOld(dir);
        prefs = new FilePrefs(new File(dir, "klik.properties"));
        applyLanguage();
        Fmt.scientific = prefs.getBoolean("sci", false);
        SaveFile.mover = MainActivity::replaceFile;
        keep = new Keeper(this, economy, new SaveFile(dir), prefs);
        String note = keep.load();
        stats.load(prefs);
        Theme.seasonPref = prefs.getInt("season", -1);
        game = new GameView(this, economy, prefs);
        keep.game = game;
        game.hasVibration = false; game.animOn = prefs.getBoolean("anim", true);
        game.themeId = prefs.getInt("theme", 0); game.accentId = prefs.getInt("accent", 0);
        game.th = Theme.make(game.themeId, game.accentId);
        game.fs = prefs.getFloat("fs", 1f);
        game.soundOn = prefs.getBoolean("sound", true); game.volume = prefs.getInt("volume", 60); game.vibOn = false;
        try { sfx = new Sfx(); } catch (Throwable ex) { sfx = null; }
        keep.loadSession();
        if (game.themeId == 1) economy.flags |= Economy.FLAG_NIGHT;
        keep.begin();
        buildWindow();
        active = true;
        if (note != null) say(note);
        javax.swing.Timer st = new javax.swing.Timer(1000, ev -> {
            if (!active) return;
            stats.tick(economy, 1.0);
            if (stats.dueSave()) stats.save(prefs);
        });
        st.start();
        checkUpdate(false);
        keep.resume();
    }

    /** Прогресс версии 0.4.2 лежит в klik.properties. Перед первым запуском 2.0 откладываем нетронутую копию: с ней можно вернуться. */
    private static void backupOld(File dir) {
        File old = new File(dir, "klik.properties"), copy = new File(dir, "klik-0.4.2.properties");
        if (!old.isFile() || copy.exists() || new File(dir, SaveFile.MAIN).exists()) return;
        try { java.nio.file.Files.copy(old.toPath(), copy.toPath()); } catch (java.io.IOException ignored) { }
    }

    /** Замена файла одним действием: в Windows обычный renameTo не пишет поверх существующего. */
    static boolean replaceFile(File from, File to) {
        try {
            try { java.nio.file.Files.move(from.toPath(), to.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING, java.nio.file.StandardCopyOption.ATOMIC_MOVE); }
            catch (java.nio.file.AtomicMoveNotSupportedException ex) { java.nio.file.Files.move(from.toPath(), to.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING); }
            return true;
        } catch (java.io.IOException ex) { return false; }
    }

    /** Игра без окна: для самопроверки и снимков при сборке. */
    static MainActivity headless(File dir) {
        MainActivity a = new MainActivity();
        a.prefs = new FilePrefs(new File(dir, "klik.properties"));
        SaveFile.mover = MainActivity::replaceFile;
        a.keep = new Keeper(a, a.economy, new SaveFile(dir), a.prefs);
        a.keep.load();
        a.game = a.keep.game = new GameView(a, a.economy, a.prefs);
        a.game.hasVibration = false; a.game.th = Theme.make(0, 0);
        a.desk = new DesktopView(a, a.economy, a.prefs, a.game);
        return a;
    }
    GameView view() { return game; }
    DesktopView desk() { return desk; }
    Economy economy() { return economy; }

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
            @Override public void windowIconified(WindowEvent e) { pauseAll(); keep.pause(); }
            @Override public void windowDeiconified(WindowEvent e) { resumeAll(); keep.resume(); }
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
        deskMode = full; modeApplied = true; applyLanguage();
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
        keep.lastCloud(4000);
        keep.close();
        if (sfx != null) sfx.release();
        System.exit(0);
    }

    private void runOnUiThread(Runnable r) { SwingUtilities.invokeLater(r); }

    // ---------------------------------------------------------------- окна и время для Keeper
    public void ui(Runnable r) { SwingUtilities.invokeLater(r); }
    public void say(String text) { game.toast(text); if (desk != null) desk.toast(L.t(text)); }
    public void ask(String title, String text, String[] buttons, boolean canClose, GameView.IntAction then) { int i = ask(title, text, buttons); then.run(i < 0 && !canClose ? buttons.length - 1 : i); }
    public void pick(String title, String[] items, GameView.IntAction then) {
        JList<String> list = new JList<>(items); list.setSelectedIndex(0); list.setSelectionMode(ListSelectionModel.SINGLE_SELECTION); list.setFixedCellHeight(28);
        if (JOptionPane.showOptionDialog(frame, new JScrollPane(list), title, JOptionPane.DEFAULT_OPTION, JOptionPane.PLAIN_MESSAGE, null, new String[]{L.t("Вернуть"), L.t("Отмена")}, null) == 0 && list.getSelectedIndex() >= 0) then.run(list.getSelectedIndex());
    }
    public void reloaded(double away) { if (deskMode) { game.reloaded(0); desk.reloaded(away); } else game.reloaded(away); }
    public long elapsed() { return System.nanoTime() / 1000000L; }
    /** Номер включения компьютера без установки чего-либо не узнать, поэтому время без игры считаем по часам (с защитой SaveFile.maxWall). */
    public int boot() { return -1; }
    public String device() { return "Windows"; }

    void nextFrame(long wait) { game.postInvalidateDelayed(wait); }
    void redrawHead() { }
    void announce(String text) { }

    // ---------------------------------------------------------------- язык, числа, перенос прогресса
    int languagePref() { return prefs.getInt("lang", 0); }
    private void applyLanguage() {
        int l = prefs.getInt("lang", 0); String sys = java.util.Locale.getDefault().getLanguage();
        // большое окно пока только на русском, маленькое переведено, как на телефоне
        L.en = !deskMode && (l == 2 || l == 0 && !java.util.Arrays.asList("ru", "kk", "be", "uk", "ky").contains(sys));
    }
    void setLanguage(int i) { prefs.edit().putInt("lang", i).apply(); applyLanguage(); redrawAll(); }
    void setScientific(boolean on) { Fmt.scientific = on; prefs.edit().putBoolean("sci", on).apply(); redrawAll(); }
    void setAnimations(boolean on) { game.animOn = on; prefs.edit().putBoolean("anim", on).apply(); redrawAll(); }
    boolean hasCloud() { return true; }
    private void redrawAll() { game.invalidate(); if (desk != null) desk.repaint(); }

    void exportFile() {
        JFileChooser c = new JFileChooser(); c.setSelectedFile(new File(Keeper.fileName()));
        if (c.showSaveDialog(frame) != JFileChooser.APPROVE_OPTION) return;
        try {
            java.nio.file.Files.write(c.getSelectedFile().toPath(), SaveFile.exportCode(economy).getBytes("UTF-8"));
            economy.flags |= Economy.FLAG_CLOUD; keep.saveLater();
            say("Прогресс сохранён в файл");
        } catch (java.io.IOException ex) { say("Не удалось записать файл"); }
    }

    void importFile() {
        JFileChooser c = new JFileChooser();
        if (c.showOpenDialog(frame) != JFileChooser.APPROVE_OPTION) return;
        try { keep.askImport(SaveFile.read(new java.io.FileInputStream(c.getSelectedFile()))); } catch (java.io.IOException ex) { say("Не удалось прочитать файл"); }
    }

    void copyCode() {
        Toolkit.getDefaultToolkit().getSystemClipboard().setContents(new java.awt.datatransfer.StringSelection(SaveFile.exportCode(economy)), null);
        say("Код скопирован. Сохраните его в заметках или отправьте себе.");
    }

    void pasteCode() {
        String t = null;
        try { t = (String) Toolkit.getDefaultToolkit().getSystemClipboard().getData(java.awt.datatransfer.DataFlavor.stringFlavor); } catch (Exception ignored) { }
        keep.askImport(t == null || t.length() > 1 << 20 ? null : t);
    }

    // ---------------------------------------------------------------- настройки внешнего вида
    void chooseTheme(int t) {
        game.themeId = t;
        game.th = Theme.make(t, game.accentId);
        prefs.edit().putInt("theme", t).apply();
        if (t == 1) { economy.flags |= Economy.FLAG_NIGHT; keep.saveLater(); }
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
    String versionName() { return VERSION_NAME; }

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
            keep.signIn(em, pw, register);
            return;
        }
    }

    // ---------------------------------------------------------------- престиж
    void confirmPrestige() {
        if (!economy.canPrestige()) return;
        final double next = Economy.prestigeMultAt(economy.prestige + 1);
        final int points = economy.nextPrestigePoints();
        int a = ask(L.t("Получить престиж?"), L.f("Деньги, уровни и выбор перков обнулятся. Доход навсегда станет ×%s, и вы получите %s очков престижа и случайную реликвию. Всё остальное останется.", GameView.fmtMult(next), points),
                L.t("Получить"), L.t("Отмена"));
        if (a != 0 || !economy.doPrestige()) return;
        int relic = economy.dropRelic(rnd);
        stats.event("Престиж ×" + GameView.fmtMult(next));
        stats.save(prefs);
        keep.changed(); keep.saveNow();
        String l1 = L.f("Престиж ×%s", GameView.fmtMult(next)), l2 = L.f("Доход навсегда ×%s. Очков престижа: +%s.", GameView.fmtMult(next), points);
        if (economy.prestige == Economy.DARK_OPEN_AT) l2 += " " + L.t("Открыта «Тьма».");
        l2 += " " + (relic >= 0 ? L.f("Найдена реликвия «%s»", L.t(Content.RELIC_NAMES[relic])) + "." : L.t("Все реликвии собраны: +5 очков."));
        if (deskMode) desk.celebrate(l1, l2); else game.celebratePrestige(l1, l2);
    }
}

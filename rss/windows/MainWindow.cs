using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Win32;
using Map = System.Collections.Generic.Dictionary<string, object>;

class MainWindow : Form
{
    const string Home = "https://lenta.example/", Pics = "https://pic.lenta.example/", UpdateUrl = "https://drakkkkon.github.io/maymani/rss/update_win.json", RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    readonly string app; readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
    WebView2 web; readonly NotifyIcon tray; readonly Timer wake = new Timer(), toastTimer = new Timer { Interval = 7000 }, daily = new Timer { Interval = 30000 }, unload = new Timer(); Map onReady; bool brief; static bool loaderSet;
    readonly Queue<Map> toasts = new Queue<Map>(); Map lastToast;
    bool toTray = true, lan, exiting, sleeping, full, pageReady; FormWindowState before; Map pendingUpdate; DateTime lastUpdateCheck = DateTime.MinValue;

    static string S(Map m, string k) { object v; return m.TryGetValue(k, out v) && v != null ? Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture) : ""; }
    static bool B(Map m, string k) { object v; return m.TryGetValue(k, out v) && v is bool && (bool)v; }
    static double D(Map m, string k) { double d; return double.TryParse(S(m, k), System.Globalization.NumberStyles.Any, System.Globalization.CultureInfo.InvariantCulture, out d) ? d : 0; }
    static Map M(params object[] kv) { var m = new Map(); for (int i = 0; i < kv.Length; i += 2) m[(string)kv[i]] = kv[i + 1]; return m; }
    string PathOf(string n) { return Path.Combine(Program.Data, n); }

    public MainWindow(string appDir)
    {
        app = appDir; Text = Program.Name; Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); BackColor = Color.FromArgb(0xf3, 0xf2, 0xf1);
        AutoScaleMode = AutoScaleMode.None; float k = DeviceDpi / 96f; MinimumSize = new Size((int)(400 * k), (int)(420 * k));
        var area = Screen.PrimaryScreen.WorkingArea; StartPosition = FormStartPosition.CenterScreen; Size = new Size(Math.Min((int)(1280 * k), area.Width), Math.Min((int)(820 * k), area.Height)); RestorePlace();
        var menu = new ContextMenuStrip();
        menu.Items.Add("Открыть", null, delegate { ShowMe(); }); menu.Items.Add("Непрочитанное", null, delegate { ShowMe(); Send(M("ev", "go", "view", "unread")); }); menu.Items.Add("Моя газета", null, delegate { ShowMe(); Send(M("ev", "go", "page", "paper")); });
        menu.Items.Add("Обновить ленты", null, delegate { Wake("refresh"); }); menu.Items.Add(new ToolStripSeparator()); menu.Items.Add("Выход", null, delegate { exiting = true; Close(); });
        menu.Items[0].Font = new Font(menu.Font, FontStyle.Bold);
        tray = new NotifyIcon { Icon = Icon, Text = Program.Name, ContextMenuStrip = menu, Visible = true };
        tray.MouseClick += delegate(object o, MouseEventArgs e) { if (e.Button == MouseButtons.Left) ShowMe(); };
        tray.BalloonTipClicked += delegate { var t = lastToast; if (t == null) return; if (S(t, "url") != "") Open(S(t, "url")); else { ShowMe(); if (B(t, "update")) Send(M("ev", "go", "page", "settings")); else Send(M("ev", "go", "view", S(t, "view"), "page", S(t, "page"))); } };
        toastTimer.Tick += delegate { NextToast(); }; wake.Tick += delegate { wake.Stop(); Wake("tick"); }; unload.Tick += delegate { unload.Stop(); Unload(); };
        daily.Tick += delegate { daily.Interval = 3600000; if (!Program.Test && DateTime.UtcNow - lastUpdateCheck > TimeSpan.FromHours(24)) CheckUpdate(true); Task.Run(delegate { Net.Trim(); }); };
        FormClosing += OnClosingForm; SystemEvents.PowerModeChanged += OnPower;
        if (Program.Hidden) { WindowState = FormWindowState.Minimized; ShowInTaskbar = false; }
        var h = Handle; StartWeb(); daily.Start();
    }
    void OnPower(object o, PowerModeChangedEventArgs e) { if (e.Mode == PowerModes.Resume && IsHandleCreated) BeginInvoke((Action)delegate { Wake("tick"); }); }
    protected override void SetVisibleCore(bool v) { if (Program.Hidden) { Program.Hidden = false; hiddenStart = true; base.SetVisibleCore(false); return; } base.SetVisibleCore(v); }
    bool hiddenStart;

    /* ---------- окно ---------- */
    void ShowMe()
    {
        if (hiddenStart) { hiddenStart = false; WindowState = FormWindowState.Normal; ShowInTaskbar = true; }
        wake.Stop(); unload.Stop(); brief = false; if (sleeping) { sleeping = false; try { web.CoreWebView2.Resume(); } catch { } }
        Show(); PageVisible(true); if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal; Activate(); Native.SetForegroundWindow(Handle); if (web == null) StartWeb(); else { web.Focus(); Send(M("ev", "shown")); }
    }
    protected override void WndProc(ref Message m) { if (m.Msg == Program.ShowMessage && Program.ShowMessage != 0) { ShowMe(); return; } base.WndProc(ref m); }
    void OnClosingForm(object o, FormClosingEventArgs e)
    {
        SavePlace();
        if (!exiting && toTray && e.CloseReason == CloseReason.UserClosing && pageReady)
        {
            e.Cancel = true; if (full) Full(false); Hide(); Send(M("ev", "hidden"));
            string f = PathOf("tray.txt"); if (!File.Exists(f)) { File.WriteAllText(f, "1"); Toast(M("title", "Мое_лента работает возле часов", "text", "Ленты обновляются. Выйти: правая кнопка на значке, «Выход».")); }
            return;
        }
        SystemEvents.PowerModeChanged -= OnPower; tray.Visible = false; tray.Dispose(); wake.Stop(); unload.Stop(); toastTimer.Stop(); daily.Stop();
        if (web != null) { web.Dispose(); web = null; }
    }
    void SavePlace() { try { if (hiddenStart || full) return; var r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds; File.WriteAllText(PathOf("window.txt"), string.Join(" ", new[] { r.X, r.Y, r.Width, r.Height, WindowState == FormWindowState.Maximized ? 1 : 0 })); } catch { } }
    void RestorePlace()
    {
        try
        {
            var p = Array.ConvertAll(File.ReadAllText(PathOf("window.txt")).Split(' '), int.Parse); var r = new Rectangle(p[0], p[1], p[2], p[3]);
            if (r.Width < 300 || r.Height < 300 || !Screen.AllScreens.Any(s => { var i = Rectangle.Intersect(s.WorkingArea, r); return i.Width > 150 && i.Height > 100; })) return;
            StartPosition = FormStartPosition.Manual; Bounds = r; if (p[4] == 1) WindowState = FormWindowState.Maximized;
        }
        catch { }
    }
    void Full(bool on)
    {
        if (on == full) return; full = on;
        if (on) { before = WindowState; WindowState = FormWindowState.Normal; FormBorderStyle = FormBorderStyle.None; WindowState = FormWindowState.Maximized; }
        else { FormBorderStyle = FormBorderStyle.Sizable; WindowState = before; }
    }
    void Look(Map m)
    {
        try
        {
            var bg = ColorTranslator.FromHtml(S(m, "bg")); BackColor = bg; if (web != null) web.DefaultBackgroundColor = bg;
            int dark = B(m, "dark") ? 1 : 0, c = ColorTranslator.ToWin32(bg), round = 2;
            Native.DwmSetWindowAttribute(Handle, 20, ref dark, 4); Native.DwmSetWindowAttribute(Handle, 35, ref c, 4); Native.DwmSetWindowAttribute(Handle, 33, ref round, 4);
            double z = D(m, "zoom"); if (z >= 0.5 && z <= 2 && Math.Abs(web.ZoomFactor - z) > 0.01) web.ZoomFactor = z;
        }
        catch { }
    }

    /* ---------- страница ---------- */
    async void StartWeb()
    {
        try
        {
            if (!loaderSet) { loaderSet = true; CoreWebView2Environment.SetLoaderDllFolderPath(app); } // разрешено один раз за запуск
            web = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = BackColor }; Controls.Add(web); var made = web.Handle;
            var opt = new CoreWebView2EnvironmentOptions { Language = "ru" }; if (Program.Test && Program.Port != "") opt.AdditionalBrowserArguments = "--remote-debugging-port=" + Program.Port;
            var env = await CoreWebView2Environment.CreateAsync(null, PathOf("web"), opt); await web.EnsureCoreWebView2Async(env);
            var c = web.CoreWebView2; var s = c.Settings;
            s.AreDevToolsEnabled = false; s.IsStatusBarEnabled = false; s.IsZoomControlEnabled = false; s.AreBrowserAcceleratorKeysEnabled = false; s.IsGeneralAutofillEnabled = false; s.IsPasswordAutosaveEnabled = false; s.AreHostObjectsAllowed = false; s.IsPinchZoomEnabled = false; s.IsSwipeNavigationEnabled = false;
            c.SetVirtualHostNameToFolderMapping("lenta.example", app, CoreWebView2HostResourceAccessKind.DenyCors);
            c.AddWebResourceRequestedFilter(Pics + "*", CoreWebView2WebResourceContext.All); c.WebResourceRequested += OnPicture;
            c.NavigationStarting += delegate(object o, CoreWebView2NavigationStartingEventArgs e) { if (!e.Uri.StartsWith(Home)) e.Cancel = true; };
            c.NewWindowRequested += delegate(object o, CoreWebView2NewWindowRequestedEventArgs e) { e.Handled = true; if (e.IsUserInitiated) Open(e.Uri); };
            c.DownloadStarting += delegate(object o, CoreWebView2DownloadStartingEventArgs e) { e.Cancel = true; };
            c.PermissionRequested += delegate(object o, CoreWebView2PermissionRequestedEventArgs e) { e.State = CoreWebView2PermissionState.Deny; };
            c.ContextMenuRequested += delegate(object o, CoreWebView2ContextMenuRequestedEventArgs e)
            {
                if (!e.ContextMenuTarget.IsEditable && !e.ContextMenuTarget.HasSelection) { e.Handled = true; return; }
                var keep = new[] { "undo", "redo", "cut", "copy", "paste", "selectAll" };
                for (int i = e.MenuItems.Count - 1; i >= 0; i--) if (!keep.Contains(e.MenuItems[i].Name)) e.MenuItems.RemoveAt(i);
            };
            c.WebMessageReceived += OnMessage;
            c.ProcessFailed += delegate(object o, CoreWebView2ProcessFailedEventArgs e) { Program.Log("страница: " + e.ProcessFailedKind + " " + e.Reason); if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) BeginInvoke((Action)delegate { try { web.CoreWebView2.Reload(); } catch { } }); };
            c.Navigate(Home + "index.html");
        }
        catch (WebView2RuntimeNotFoundException)
        {
            if (MessageBox.Show("Для программы нужен бесплатный компонент Microsoft WebView2. В Windows 11 он уже есть, в Windows 10 обычно тоже.\n\nОткрыть страницу загрузки Microsoft?", Program.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes) Open("https://go.microsoft.com/fwlink/p/?LinkId=2124703");
            exiting = true; Close();
        }
        catch (Exception e)
        {
            Program.Log(e);
            if (!Visible) { if (web != null) { Controls.Remove(web); web.Dispose(); web = null; } wake.Stop(); wake.Interval = 600000; wake.Start(); return; } // в фоне не беспокоим, попробуем позже
            MessageBox.Show("Не удалось открыть окно ленты.\n\n" + e.Message, Program.Name, MessageBoxButtons.OK, MessageBoxIcon.Error); exiting = true; Close();
        }
    }
    // Через 10 минут возле часов страница выгружается совсем: остаётся только сама программа. К сроку проверки лент страница поднимается на несколько секунд.
    void Unload()
    {
        if (Visible || web == null) return; pageReady = false; sleeping = false;
        var w = web; web = null; Controls.Remove(w); w.Dispose(); GC.Collect();
        if (Program.Test) File.AppendAllText(PathOf("sleep.txt"), DateTime.Now.ToString("T") + " выгружена\r\n");
    }
    void Send(Map m) { if ((web == null || !pageReady) && S(m, "ev") == "go") { onReady = m; return; } if (web != null && web.CoreWebView2 != null) try { web.CoreWebView2.PostWebMessageAsString(json.Serialize(m)); } catch (Exception e) { Program.Log(e); } }
    // Готовый элемент WebView2 не сообщает странице, что окно спрятано, поэтому говорим это напрямую: без этого страница не засыпает.
    void PageVisible(bool on)
    {
        if (web == null) return;
        foreach (var f in typeof(WebView2).GetFields(System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic))
            if (f.FieldType == typeof(CoreWebView2Controller)) { var c = (CoreWebView2Controller)f.GetValue(web); if (c != null && c.IsVisible != on) c.IsVisible = on; }
    }
    void Wake(string ev) { if (web == null) { brief = !Visible; StartWeb(); return; } if (sleeping) { sleeping = false; try { web.CoreWebView2.Resume(); } catch { } } Send(M("ev", ev)); }
    async void Sleep(double until)
    {
        if (Visible || web == null) return;
        double ms = (new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc) + TimeSpan.FromMilliseconds(until) - DateTime.UtcNow).TotalMilliseconds;
        wake.Stop(); wake.Interval = (int)Math.Max(Program.Test ? 3000 : 30000, Math.Min(ms, 6 * 3600000)); wake.Start();
        PageVisible(false); unload.Stop(); unload.Interval = brief ? 5000 : Program.Test ? 20000 : 600000; unload.Start(); await Task.Delay(1500); if (Visible || web == null || sleeping) return;
        try { sleeping = await web.CoreWebView2.TrySuspendAsync(); if (Program.Test) File.AppendAllText(PathOf("sleep.txt"), DateTime.Now.ToString("T") + " " + sleeping + " до " + wake.Interval + "\r\n"); } catch (Exception e) { Program.Log(e); }
        if (Visible && sleeping) { sleeping = false; web.CoreWebView2.Resume(); }
    }
    async void OnPicture(object o, CoreWebView2WebResourceRequestedEventArgs e)
    {
        var d = e.GetDeferral(); byte[] b = null; var env = web.CoreWebView2.Environment;
        try { var q = System.Web.HttpUtility.ParseQueryString(new Uri(e.Request.Uri).Query); if (e.Request.Method == "GET") b = await Net.Picture(q["u"] ?? "", q["k"] == "1", lan); } catch { }
        try
        {
            e.Response = b == null ? env.CreateWebResourceResponse(null, 404, "Not Found", "Cache-Control: max-age=600")
                : env.CreateWebResourceResponse(new MemoryStream(b), 200, "OK", "Content-Type: " + Net.PicType(b) + "\r\nAccess-Control-Allow-Origin: https://lenta.example\r\nCache-Control: max-age=86400\r\nX-Content-Type-Options: nosniff\r\nContent-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; sandbox");
        }
        catch (Exception x) { Program.Log(x); }
        d.Complete();
    }
    static void Open(string url) { Uri u; if (Uri.TryCreate(url, UriKind.Absolute, out u) && (u.Scheme == "http" || u.Scheme == "https")) try { Process.Start(new ProcessStartInfo(u.AbsoluteUri) { UseShellExecute = true }); } catch { } }

    /* ---------- команды страницы ---------- */
    async void OnMessage(object o, CoreWebView2WebMessageReceivedEventArgs e)
    {
        if (!e.Source.StartsWith(Home)) return;
        Map m; try { m = (Map)json.DeserializeObject(e.TryGetWebMessageAsString()); } catch { return; }
        object id; m.TryGetValue("id", out id); Map answer;
        try { answer = M("id", id, "res", await Do(S(m, "op"), m)); }
        catch (Exception x) { if (id == null) { Program.Log(x); return; } answer = M("id", id, "err", x.Message); }
        if (id != null) Send(answer);
    }
    async Task<object> Do(string op, Map m)
    {
        switch (op)
        {
            case "fetch":
                var a = await Net.Get(S(m, "url"), (int)Math.Max(3000, Math.Min(D(m, "ms"), 60000)), S(m, "etag"), S(m, "lastmod"), S(m, "post"), lan, 12000000, "application/rss+xml, application/atom+xml, application/feed+json, application/xml;q=0.9, text/html;q=0.8, */*;q=0.5");
                return M("status", a.Status, "url", a.Url, "moved", a.Moved, "etag", a.ETag, "lastmod", a.LastModified, "type", a.Type, "retry", a.Retry, "wire", a.Body.Length, "data", Convert.ToBase64String(a.Body));
            case "ai": return M("text", await Net.Ai(S(m, "url"), S(m, "post"), (int)Math.Min(Math.Max(D(m, "ms"), 3000), 600000)));
            case "aiStop": Net.AiStop(); return null;
            case "keep": int kept = 0; foreach (var u in (object[])m["urls"]) try { if (await Net.Picture((string)u, true, lan) != null) kept++; } catch { } return kept;
            case "info": using (var r = Registry.CurrentUser.OpenSubKey(RunKey)) return M("version", Program.Version, "autostart", r != null && r.GetValue("MoeLenta") != null, "prev", PrevVersion(), "syncDir", SyncDir());
            case "autostart":
                using (var r = Registry.CurrentUser.CreateSubKey(RunKey)) { if (B(m, "on")) r.SetValue("MoeLenta", "\"" + Application.ExecutablePath + "\" --hidden"); else r.DeleteValue("MoeLenta", false); return B(m, "on"); }
            case "set": Setting(S(m, "k"), S(m, "v")); return null;
            case "look": Look(m); return null;
            case "open": Open(S(m, "url")); return null;
            case "full": Full(B(m, "on")); return null;
            case "badge": int n = (int)D(m, "n"); tray.Text = n > 0 ? Program.Name + "\nНепрочитано: " + n : Program.Name; return null;
            case "toast": Toast(m); return null;
            case "sleep": Sleep(D(m, "until")); return null;
            case "ready": pageReady = true; if (Program.Test) File.WriteAllText(PathOf("ready.txt"), ((int)(DateTime.Now - Process.GetCurrentProcess().StartTime).TotalMilliseconds) + " " + S(m, "err")); if (!Visible) { if (hiddenStart) brief = true; Send(M("ev", "hidden")); } if (onReady != null) { var g = onReady; onReady = null; Send(g); } return null;
            case "save": return SaveFile(S(m, "name"), Convert.FromBase64String(S(m, "data")));
            case "pdf": return await Pdf(S(m, "name"));
            case "print": web.CoreWebView2.ShowPrintUI(CoreWebView2PrintDialogKind.System); return null;
            case "copy": return Copy(Convert.FromBase64String(S(m, "data")), S(m, "tag"));
            case "copies": return Directory.Exists(PathOf("copies")) ? new DirectoryInfo(PathOf("copies")).GetFiles("*.lenta").OrderByDescending(f => f.LastWriteTimeUtc).Select(f => M("name", f.Name, "size", f.Length)).ToArray() : new Map[0];
            case "readCopy": return Convert.ToBase64String(File.ReadAllBytes(Path.Combine(PathOf("copies"), Path.GetFileName(S(m, "name")))));
            case "folder": Directory.CreateDirectory(PathOf("copies")); Process.Start("explorer.exe", "\"" + PathOf("copies") + "\""); return null;
            case "syncPick": using (var d = new FolderBrowserDialog { Description = "Папка для синхронизации «Мое_лента»" }) { if (d.ShowDialog(this) == DialogResult.OK) File.WriteAllText(PathOf("sync.txt"), d.SelectedPath); return SyncDir(); }
            case "syncOff": File.Delete(PathOf("sync.txt")); return "";
            case "syncRead": return SyncDir() == "" ? new string[0] : Directory.GetFiles(SyncDir(), "moe_lenta_sync_*.json").Where(f => f != SyncFile() && new FileInfo(f).Length < 30000000).Take(20).Select(f => { try { return File.ReadAllText(f, Encoding.UTF8); } catch { return ""; } }).ToArray();
            case "syncWrite": if (SyncDir() == "") return false; Replace(SyncFile(), new UTF8Encoding(false).GetBytes(S(m, "text"))); return true;
            case "update": return await CheckUpdate(false);
            case "install": await Install(); return true;
            case "rollback": string p = PrevVersion(); if (p == "") throw new Exception("прежней версии нет"); RunSetup(SetupFile(p)); return true;
        }
        throw new Exception("неизвестная команда " + op);
    }
    void Setting(string k, string v)
    {
        if (k == "tray") toTray = v == "true"; if (k == "top") TopMost = v == "true"; if (k == "lan") lan = v == "true";
        int n; if (k == "opacity" && int.TryParse(v, out n)) Opacity = Math.Max(60, Math.Min(100, n)) / 100.0;
        if (k == "cacheMb" && int.TryParse(v, out n)) { Net.CacheLimit = Math.Max(50, n) * 1000000L; Task.Run(delegate { Net.Trim(); }); }
    }
    static void Replace(string path, byte[] data) { string t = path + ".tmp"; File.WriteAllBytes(t, data); if (File.Exists(path)) File.Replace(t, path, null); else File.Move(t, path); }
    static string SafeName(string n) { foreach (char c in Path.GetInvalidFileNameChars()) n = n.Replace(c, '_'); return n.Length > 100 ? n.Substring(0, 100) : n == "" ? "file" : n; }
    string AskPath(string name)
    {
        name = SafeName(name); if (Program.Test) { Directory.CreateDirectory(PathOf("out")); return Path.Combine(PathOf("out"), name); }
        string ext = Path.GetExtension(name).TrimStart('.');
        using (var d = new SaveFileDialog { FileName = name, DefaultExt = ext, Filter = "*." + ext + "|*." + ext, InitialDirectory = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments) }) return d.ShowDialog(this) == DialogResult.OK ? d.FileName : null;
    }
    string SaveFile(string name, byte[] b) { string p = AskPath(name); if (p == null) return ""; File.WriteAllBytes(p, b); return Path.GetFileName(p); }
    async Task<string> Pdf(string name)
    {
        string p = AskPath(name + ".pdf"); if (p == null) return ""; var s = web.CoreWebView2.Environment.CreatePrintSettings();
        s.PageWidth = 8.27; s.PageHeight = 11.69; s.MarginTop = s.MarginBottom = s.MarginLeft = s.MarginRight = 0.47; s.ShouldPrintBackgrounds = true; s.ShouldPrintHeaderAndFooter = false;
        var bg = web.DefaultBackgroundColor; web.DefaultBackgroundColor = Color.White; // поля листа красятся цветом окна
        try { if (!await web.CoreWebView2.PrintToPdfAsync(p, s)) throw new Exception("файл PDF не записался"); } finally { if (web != null) web.DefaultBackgroundColor = bg; }
        return Path.GetFileName(p);
    }
    string Copy(byte[] b, string tag)
    {
        string d = PathOf("copies"); Directory.CreateDirectory(d); string n = "Moe_lenta_" + DateTime.Now.ToString("yyyy-MM-dd") + (tag == "" ? "" : "_" + SafeName(tag)) + ".lenta"; Replace(Path.Combine(d, n), b);
        foreach (var f in new DirectoryInfo(d).GetFiles("*.lenta").OrderByDescending(x => x.LastWriteTimeUtc).Skip(7)) try { f.Delete(); } catch { }
        return n;
    }
    string SyncDir() { try { string p = File.ReadAllText(PathOf("sync.txt")).Trim(); return Directory.Exists(p) ? p : ""; } catch { return ""; } }
    string SyncFile() { return Path.Combine(SyncDir(), "moe_lenta_sync_" + SafeName(Environment.MachineName) + ".json"); }

    /* ---------- уведомления: обычные всплывающие уведомления Windows ---------- */
    void Toast(Map m) { if (toasts.Count < 8) toasts.Enqueue(m); if (!toastTimer.Enabled) { NextToast(); toastTimer.Start(); } }
    void NextToast()
    {
        if (toasts.Count == 0) { toastTimer.Stop(); return; }
        var m = lastToast = toasts.Dequeue(); string t = S(m, "title"), x = S(m, "text");
        if (Program.Test) File.AppendAllText(PathOf("toasts.txt"), t + " | " + x.Replace("\n", " / ") + "\r\n");
        tray.ShowBalloonTip(7000, t.Length > 62 ? t.Substring(0, 61) + "…" : t, x == "" ? " " : x.Length > 250 ? x.Substring(0, 249) + "…" : x, ToolTipIcon.None);
    }

    /* ---------- обновление ---------- */
    static Version V(string s) { Version v; return Version.TryParse(Regex.Match(s, @"^\d+\.\d+\.\d+").Value, out v) ? v : new Version(0, 0, 0); }
    string SetupFile(string v) { return Path.Combine(PathOf("setups"), "Moe_lenta_Setup_" + v + ".exe"); }
    string PrevVersion()
    {
        try { return Directory.GetFiles(PathOf("setups"), "Moe_lenta_Setup_*.exe").Select(f => Regex.Match(f, @"Setup_(\d+\.\d+\.\d+)\.exe$").Groups[1].Value).Where(v => v != "" && V(v) < V(Program.Version)).OrderByDescending(v => V(v)).FirstOrDefault() ?? ""; } catch { return ""; }
    }
    async Task<Map> CheckUpdate(bool silent)
    {
        lastUpdateCheck = DateTime.UtcNow; string text;
        try
        {
            bool lab = Program.Test && Program.UpdateFrom != ""; // проверочный сервер вместо настоящего
            var a = await Net.Get((lab ? Program.UpdateFrom : UpdateUrl) + "?t=" + DateTime.UtcNow.Ticks / 6000000000L, 20000, "", "", "", lab, 100000, "application/json");
            if (a.Status == 404) text = "Новых версий пока нет.";
            else
            {
                if (a.Status != 200) throw new Exception("сервер ответил " + a.Status);
                var m = (Map)json.DeserializeObject(Encoding.UTF8.GetString(a.Body).TrimStart('\ufeff')); string url = S(m, "url");
                if (V(S(m, "version")) <= V(Program.Version)) { pendingUpdate = null; text = "Установлена последняя версия."; }
                else if (!(lab || url.StartsWith("https://raw.githubusercontent.com/Drakkkkon/maymani/")) || !Regex.IsMatch(S(m, "sha256"), "^[0-9a-f]{64}$") || !Regex.IsMatch(S(m, "version"), @"^\d+\.\d+\.\d+$")) throw new Exception("описание обновления не прошло проверку");
                else { pendingUpdate = m; text = "Доступна версия " + S(m, "version") + "."; if (silent) Toast(M("title", "Доступна новая версия Мое_лента", "text", "Версия " + S(m, "version") + ". Нажмите, чтобы открыть настройки.", "update", true)); }
            }
        }
        catch (Exception e) { if (silent) return null; text = "Не получилось проверить: " + e.Message + "."; }
        var info = M("info", pendingUpdate, "text", text); if (silent) Send(M("ev", "update", "info", pendingUpdate, "text", text)); return info;
    }
    async Task Install()
    {
        var m = pendingUpdate; if (m == null) throw new Exception("сначала проверьте обновление");
        var a = await Net.Get(S(m, "url"), 300000, "", "", "", Program.Test && Program.UpdateFrom != "", 80000000, "*/*"); string sum;
        using (var h = System.Security.Cryptography.SHA256.Create()) sum = BitConverter.ToString(h.ComputeHash(a.Body)).Replace("-", "").ToLowerInvariant();
        if (a.Status != 200 || sum != S(m, "sha256") || a.Body.Length < 2 || a.Body[0] != 'M' || a.Body[1] != 'Z') throw new Exception("скачанный файл не прошёл проверку, обновление отменено");
        Directory.CreateDirectory(PathOf("setups")); string f = SetupFile(S(m, "version")); Replace(f, a.Body); RunSetup(f);
    }
    void RunSetup(string f) { Process.Start(new ProcessStartInfo(f, "/SILENT /SUPPRESSMSGBOXES /NORESTART /RELAUNCH") { UseShellExecute = false }); exiting = true; BeginInvoke((Action)Close); }
}

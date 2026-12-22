// Печатная машинка для Windows 10/11: окно без панели Windows, внутри core/index.html в WebView2.
// Тексты: %APPDATA%\PechatnayaMashinka\texts.json. Интернет не нужен.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

[assembly: AssemblyTitle("Печатная машинка")]
[assembly: AssemblyProduct("Печатная машинка")]
[assembly: AssemblyDescription("Печатная машинка")]
[assembly: AssemblyCompany("Drakkkkon")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

static class Program
{
    public const string Version = "1.0.0";
    public static string Data, Cache, Shots;

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--test") { Shots = Path.GetFullPath(args[1]); Directory.CreateDirectory(Shots); }
        Data = Shots != null ? Path.Combine(Shots, "data") : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "PechatnayaMashinka");
        Cache = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "PechatnayaMashinka");
        bool first;
        using (var one = new Mutex(true, "PechatnayaMashinka.One" + (Shots != null ? ".test" : ""), out first))
        {
            if (!first) { Native.ShowOther(); return 0; }
            AppDomain.CurrentDomain.AssemblyResolve += Resolve;
            try { return Run(); }
            catch (Exception e)
            {
                if (Shots != null) { File.WriteAllText(Path.Combine(Shots, "error.txt"), e.ToString()); return 1; }
                MessageBox.Show("Не удалось запустить программу.\n\n" + e.Message, "Печатная машинка", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }
    }

    static int Run()
    {
        Directory.CreateDirectory(Data);
        string app = Path.Combine(Cache, "app");
        Unpack(app);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var w = new MainWindow(app);
        Application.Run(w);
        return w.Code;
    }

    static Assembly Resolve(object s, ResolveEventArgs a)
    {
        string n = new AssemblyName(a.Name).Name + ".dll";
        using (var r = Assembly.GetExecutingAssembly().GetManifestResourceStream("lib/" + n))
        {
            if (r == null) return null;
            var m = new MemoryStream(); r.CopyTo(m); return Assembly.Load(m.ToArray());
        }
    }

    // Файлы страницы лежат внутри exe и при запуске кладутся в папку кэша.
    static void Unpack(string dir)
    {
        var asm = Assembly.GetExecutingAssembly();
        foreach (string n in asm.GetManifestResourceNames())
        {
            if (!n.StartsWith("app/")) continue;
            string p = Path.Combine(dir, n.Substring(4).Replace('/', Path.DirectorySeparatorChar));
            using (var r = asm.GetManifestResourceStream(n))
            {
                var m = new MemoryStream(); r.CopyTo(m); byte[] b = m.ToArray();
                if (File.Exists(p) && Same(File.ReadAllBytes(p), b)) continue;
                Directory.CreateDirectory(Path.GetDirectoryName(p)); File.WriteAllBytes(p, b);
            }
        }
    }
    static bool Same(byte[] a, byte[] b)
    {
        if (a.Length != b.Length) return false;
        for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
        return true;
    }
}

static class Native
{
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [DllImport("user32.dll")] public static extern bool ReleaseCapture();
    [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int g, uint f);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static void ShowOther()
    {
        int me = System.Diagnostics.Process.GetCurrentProcess().Id;
        foreach (var p in System.Diagnostics.Process.GetProcessesByName(System.Diagnostics.Process.GetCurrentProcess().ProcessName))
            if (p.Id != me && p.MainWindowHandle != IntPtr.Zero) { if (IsIconic(p.MainWindowHandle)) ShowWindow(p.MainWindowHandle, 9); SetForegroundWindow(p.MainWindowHandle); }
    }
}

partial class MainWindow : Form
{
    public int Code;
    readonly string app;
    readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
    string Texts { get { return Path.Combine(Program.Data, "texts.json"); } }
    string Place { get { return Path.Combine(Program.Data, "window.txt"); } }

    public MainWindow(string appDir)
    {
        app = appDir;
        Text = "Печатная машинка";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor = Color.FromArgb(0xEF, 0xEA, 0xDD);
        AutoScaleMode = AutoScaleMode.None;
        float k = DeviceDpi / 96f;
        MinimumSize = new Size((int)(520 * k), (int)(480 * k));
        StartPosition = FormStartPosition.CenterScreen;
        var area = Screen.PrimaryScreen.WorkingArea;
        Size = new Size(Math.Min((int)(1120 * k), area.Width), Math.Min((int)(720 * k), area.Height));
        RestorePlace();
        Load += delegate { StartWeb(); };
        FormClosing += OnClosingWindow;
        SizeChanged += delegate { KeepSize(); Tell(); };
    }

    // Перед закрытием забираем из страницы последние буквы.
    bool flushed;
    async void OnClosingWindow(object o, FormClosingEventArgs e)
    {
        SavePlace();
        if (flushed || web == null || web.CoreWebView2 == null) return;
        e.Cancel = true; flushed = true;
        try { await System.Threading.Tasks.Task.WhenAny(Js("flushNow()"), System.Threading.Tasks.Task.Delay(2000)); await System.Threading.Tasks.Task.Delay(60); } catch { }
        Close();
    }

    void RestorePlace()
    {
        try
        {
            var p = Array.ConvertAll(File.ReadAllText(Place).Split(' '), int.Parse);
            var r = new Rectangle(p[0], p[1], p[2], p[3]);
            if (r.Width < 200 || r.Height < 200 || !Array.Exists(Screen.AllScreens, delegate(Screen s) { var i = Rectangle.Intersect(s.WorkingArea, r); return i.Width > 150 && i.Height > 100; })) return;
            StartPosition = FormStartPosition.Manual; Bounds = r;
            if (p[4] == 1) WindowState = FormWindowState.Maximized;
        }
        catch { }
    }
    void SavePlace()
    {
        try { var r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds; File.WriteAllText(Place, string.Join(" ", new[] { r.X, r.Y, r.Width, r.Height, WindowState == FormWindowState.Maximized ? 1 : 0 })); } catch { }
    }

    string LoadTexts()
    {
        foreach (string p in new[] { Texts, Texts + ".bak" })
            try { string s = File.ReadAllText(p, Encoding.UTF8); json.DeserializeObject(s); if (s.Length > 0) return s; } catch { }
        return "";
    }
    void SaveTexts(string s)
    {
        try
        {
            string t = Texts + ".tmp"; File.WriteAllText(t, s, new UTF8Encoding(false));
            if (File.Exists(Texts)) File.Replace(t, Texts, Texts + ".bak"); else File.Move(t, Texts);
        }
        catch (Exception e)
        {
            if (warned) return; warned = true;
            MessageBox.Show(this, "Не получилось сохранить тексты:\n" + e.Message, "Печатная машинка", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
    bool warned;

    // Окно с обычной рамкой Windows (тень, растягивание, прилипание к краям), но без верхней панели.
    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        Native.SetWindowPos(Handle, IntPtr.Zero, 0, 0, 0, 0, 0x37);
        try { int c = 0x00171A1C; Native.DwmSetWindowAttribute(Handle, 34, ref c, 4); } catch { }
    }
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x83 && m.WParam != IntPtr.Zero) // WM_NCCALCSIZE
        {
            var r = (Native.RECT)Marshal.PtrToStructure(m.LParam, typeof(Native.RECT)); int top = r.T;
            base.WndProc(ref m);
            r = (Native.RECT)Marshal.PtrToStructure(m.LParam, typeof(Native.RECT));
            r.T = top + (Native.IsZoomed(Handle) ? Native.GetSystemMetrics(33) + Native.GetSystemMetrics(92) : 0);
            Marshal.StructureToPtr(r, m.LParam, false); m.Result = IntPtr.Zero; return;
        }
        base.WndProc(ref m);
    }
    // После «Свернуть/Развернуть» WinForms прибавляет высоту убранной панели — возвращаем прежний размер.
    FormWindowState was = FormWindowState.Normal; Size normal; int changed;
    void KeepSize()
    {
        var now = WindowState;
        if (now != was) { was = now; changed = Environment.TickCount; if (now == FormWindowState.Normal && !normal.IsEmpty) { var n = normal; BeginInvoke((Action)delegate { if (WindowState == FormWindowState.Normal && Size != n) Size = n; }); } }
        else if (now == FormWindowState.Normal && (changed == 0 || Environment.TickCount - changed > 400)) normal = Size;
    }
    protected override Size SizeFromClientSize(Size c)
    {
        int b = Native.GetSystemMetrics(32) + Native.GetSystemMetrics(92); return new Size(c.Width + 2 * b, c.Height + b);
    }

    void Command(Dictionary<string, object> o)
    {
        string t = o.ContainsKey("t") ? (string)o["t"] : "";
        switch ((string)o["a"])
        {
            case "save": SaveTexts(t); break;
            case "drag": Native.ReleaseCapture(); Native.SendMessage(Handle, 0xA1, (IntPtr)2, IntPtr.Zero); break;
            case "top": Native.ReleaseCapture(); Native.SendMessage(Handle, 0xA1, (IntPtr)12, IntPtr.Zero); break;
            case "min": WindowState = FormWindowState.Minimized; break;
            case "max": WindowState = WindowState == FormWindowState.Maximized ? FormWindowState.Normal : FormWindowState.Maximized; break;
            case "close": BeginInvoke((Action)Close); break;
            case "copy": try { if (t.Length > 0) Clipboard.SetText(t.Replace("\n", "\r\n")); } catch { } break;
            case "paste": string c = ""; try { c = Clipboard.GetText(); } catch { } Post(new Dictionary<string, object> { { "a", "paste" }, { "t", c } }); break;
            case "file": BeginInvoke((Action)delegate { ToFile((string)o["name"], t); }); break;
        }
    }
    void ToFile(string name, string t)
    {
        foreach (char c in Path.GetInvalidFileNameChars()) name = name.Replace(c, ' ');
        name = name.Trim().TrimEnd('.'); if (name.Length > 60) name = name.Substring(0, 60).Trim();
        using (var d = new SaveFileDialog { Filter = "Текст (*.txt)|*.txt", FileName = name + ".txt", DefaultExt = "txt", InitialDirectory = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments) })
            if (d.ShowDialog(this) == DialogResult.OK)
                try { File.WriteAllText(d.FileName, t.Replace("\n", "\r\n"), new UTF8Encoding(true)); }
                catch (Exception e) { MessageBox.Show(this, e.Message, "Печатная машинка", MessageBoxButtons.OK, MessageBoxIcon.Warning); }
    }
}

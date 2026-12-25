// Мое_лента для Windows 10/11: окно с WebView2, внутри тот же сайт rss/. Программа добавляет то, чего браузер не умеет:
// загрузку лент напрямую, картинки на диске, значок у часов, уведомления, копии базы, обновление и связь с локальным ИИ.
// Данные: %LOCALAPPDATA%\MoeLenta (web — база и настройки, pics — картинки, copies — копии базы, setups — установщики для отката).
using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Мое_лента")]
[assembly: AssemblyProduct("Мое_лента")]
[assembly: AssemblyDescription("Мое_лента")]
[assembly: AssemblyCompany("Drakkkkon")]
[assembly: AssemblyVersion("2.0.0.0")]
[assembly: AssemblyFileVersion("2.0.0.0")]
[assembly: TargetFramework(".NETFramework,Version=v4.8", FrameworkDisplayName = ".NET Framework 4.8")]

static class Program
{
    public const string Name = "Мое_лента", Version = "2.0.0";
    public static string Data; public static bool Hidden, Test;
    public static int ShowMessage; public static string Port = "", UpdateFrom = "";

    [STAThread]
    static int Main(string[] args)
    {
        Data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoeLenta");
        for (int i = 0; i < args.Length; i++)
        {
            if (args[i] == "--hidden") Hidden = true;
            if (args[i] == "--data" && i + 1 < args.Length) { Data = Path.GetFullPath(args[++i]); Test = true; }
            if (args[i] == "--port" && i + 1 < args.Length) Port = int.Parse(args[++i]).ToString(); // только для проверок, вместе с --data
            if (args[i] == "--update" && i + 1 < args.Length) UpdateFrom = args[++i];
        }
        ShowMessage = Native.RegisterWindowMessage("MoeLenta.Show");
        bool first;
        using (var one = new Mutex(true, "MoeLenta.One" + (Test ? "." + Data.GetHashCode().ToString("x") : ""), out first))
        {
            if (!first) { if (!Hidden) { Native.AllowSetForegroundWindow(-1); Native.PostMessage((IntPtr)0xffff, ShowMessage, IntPtr.Zero, IntPtr.Zero); } return 0; }
            AppDomain.CurrentDomain.AssemblyResolve += Resolve;
            Application.ThreadException += delegate(object o, ThreadExceptionEventArgs e) { Log(e.Exception); };
            AppDomain.CurrentDomain.UnhandledException += delegate(object o, UnhandledExceptionEventArgs e) { Log(e.ExceptionObject); };
            try { return Run(); }
            catch (Exception e) { Log(e); MessageBox.Show("Не удалось запустить программу.\n\n" + e.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error); return 1; }
        }
    }
    static int Run()
    {
        Directory.CreateDirectory(Data);
        string app = Path.Combine(Data, "app");
        Unpack(app);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        using (var w = new MainWindow(app)) Application.Run(w);
        return 0;
    }
    // Журнал ошибок остаётся на компьютере: %LOCALAPPDATA%\MoeLenta\errors.txt
    public static void Log(object e)
    {
        try { string p = Path.Combine(Data, "errors.txt"); if (File.Exists(p) && new FileInfo(p).Length > 200000) File.Delete(p); File.AppendAllText(p, DateTime.Now.ToString("s") + " " + e + "\r\n"); } catch { }
    }
    static Assembly Resolve(object s, ResolveEventArgs a)
    {
        using (var r = Assembly.GetExecutingAssembly().GetManifestResourceStream("lib/" + new AssemblyName(a.Name).Name + ".dll"))
        { if (r == null) return null; var m = new MemoryStream(); r.CopyTo(m); return Assembly.Load(m.ToArray()); }
    }
    // Страница лежит внутри exe; при запуске сверяем папку app и меняем только отличающиеся файлы.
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
    static bool Same(byte[] a, byte[] b) { if (a.Length != b.Length) return false; for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false; return true; }
}

static class Native
{
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int RegisterWindowMessage(string s);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, int m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern bool AllowSetForegroundWindow(int pid);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool DestroyIcon(IntPtr h);
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
}

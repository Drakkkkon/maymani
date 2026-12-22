using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

partial class MainWindow
{
    WebView2 web;

    async void StartWeb()
    {
        try
        {
            CoreWebView2Environment.SetLoaderDllFolderPath(app);
            web = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = BackColor };
            Controls.Add(web);
            var opt = new CoreWebView2EnvironmentOptions("--autoplay-policy=no-user-gesture-required");
            await web.EnsureCoreWebView2Async(await CoreWebView2Environment.CreateAsync(null, Path.Combine(Program.Cache, Program.Shots != null ? "web-test" : "web"), opt));
            var c = web.CoreWebView2; var s = c.Settings;
            s.AreDefaultContextMenusEnabled = false; s.AreDevToolsEnabled = false; s.IsStatusBarEnabled = false; s.IsZoomControlEnabled = false;
            s.AreBrowserAcceleratorKeysEnabled = false; s.IsGeneralAutofillEnabled = false; s.IsPasswordAutosaveEnabled = false;
            c.SetVirtualHostNameToFolderMapping("mashinka.local", app, CoreWebView2HostResourceAccessKind.Allow);
            c.NewWindowRequested += delegate(object o, CoreWebView2NewWindowRequestedEventArgs e) { e.Handled = true; };
            c.NavigationStarting += delegate(object o, CoreWebView2NavigationStartingEventArgs e) { if (!e.Uri.StartsWith("https://mashinka.local/")) e.Cancel = true; };
            c.WebMessageReceived += delegate(object o, CoreWebView2WebMessageReceivedEventArgs e) { Command((Dictionary<string, object>)json.DeserializeObject(e.TryGetWebMessageAsString())); };
            c.ProcessFailed += delegate(object o, CoreWebView2ProcessFailedEventArgs e) { if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) Restart(); };
            c.NavigationCompleted += delegate { web.Focus(); Tell(); if (Program.Shots != null) Test(); };
            await Seed();
            c.Navigate("https://mashinka.local/index.html");
        }
        catch (WebView2RuntimeNotFoundException)
        {
            if (Program.Shots != null) { Fail("нет WebView2"); return; }
            if (MessageBox.Show(this, "Для программы нужен бесплатный компонент Microsoft WebView2 (в Windows 11 он уже есть).\n\nОткрыть страницу загрузки?", "Печатная машинка", MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                Process.Start("https://go.microsoft.com/fwlink/p/?LinkId=2124703");
            Close();
        }
        catch (Exception e)
        {
            if (Program.Shots != null) { Fail(e.ToString()); return; }
            MessageBox.Show(this, "Не удалось открыть лист.\n\n" + e.Message, "Печатная машинка", MessageBoxButtons.OK, MessageBoxIcon.Error); Close();
        }
    }

    string seedId;
    async Task Seed()
    {
        if (seedId != null) web.CoreWebView2.RemoveScriptToExecuteOnDocumentCreated(seedId);
        seedId = await web.CoreWebView2.AddScriptToExecuteOnDocumentCreatedAsync("window.__saved=" + json.Serialize(LoadTexts()) + ";");
    }
    async void Restart() { try { await Seed(); web.CoreWebView2.Reload(); } catch { } }
    void Post(Dictionary<string, object> o) { if (web != null && web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsString(json.Serialize(o)); }
    void Tell() { Post(new Dictionary<string, object> { { "a", "max" }, { "v", WindowState == FormWindowState.Maximized } }); }

    /* ---------- самопроверка: Mashinka.exe --test папка ---------- */
    void Fail(string s) { File.WriteAllText(Path.Combine(Program.Shots, "error.txt"), s); Code = 1; Close(); }
    async Task<string> Js(string s) { return await web.CoreWebView2.ExecuteScriptAsync(s); }
    void Shot(string n)
    {
        var r = Bounds; r.Inflate(20, 20); r.Intersect(Screen.FromControl(this).Bounds);
        using (var b = new Bitmap(r.Width, r.Height)) { using (var g = Graphics.FromImage(b)) g.CopyFromScreen(r.Location, Point.Empty, r.Size); b.Save(Path.Combine(Program.Shots, n + ".png")); }
    }
    bool started;
    async void Test()
    {
        if (started) return; started = true;
        try
        {
            normal = Size; string size0 = Size.ToString(); Activate(); web.Focus(); await Task.Delay(1500); Shot("1-empty");
            SendKeys.SendWait("Hello from Windows{ENTER}{ENTER}"); await Task.Delay(400);
            await Js("__app.insert('Дождь шёл с самого утра.\\n\\nГород за окном притих, и только машинка стучала в пустой комнате: тук, тук, тук — дзынь. ')");
            await Task.Delay(500); Shot("2-text");
            await Js("__app.act('car')"); SendKeys.SendWait("abcd{BACKSPACE}{BACKSPACE}"); await Task.Delay(500); Shot("3-carriage");
            string doc = await Js("__app.doc()");
            await Js("__app.act('menu')"); await Task.Delay(600); Shot("4-menu"); await Js("__app.act('hide')");
            Command(new Dictionary<string, object> { { "a", "max" } }); await Task.Delay(900); Shot("5-max");
            var wa = Screen.FromControl(this).WorkingArea; var top = PointToScreen(Point.Empty); string size = ClientSize + " " + top + " " + wa;
            Command(new Dictionary<string, object> { { "a", "max" } }); await Task.Delay(700); Shot("6-normal"); size += " до " + size0 + " после " + Size;
            Clipboard.SetText("вставка"); Command(new Dictionary<string, object> { { "a", "paste" } }); await Task.Delay(1200);
            string doc2 = await Js("__app.doc()"), saved = LoadTexts();
            File.WriteAllText(Path.Combine(Program.Shots, "result.txt"), doc + "\n" + doc2 + "\n" + size + "\n" + saved + "\nсекунды: " + (DateTime.Now - Process.GetCurrentProcess().StartTime).TotalSeconds + "\nзвук: " + await Js("(typeof AudioContext)+' '+Object.keys(SOUNDS).length") + "\nшрифт: " + await Js("document.fonts.check('20px Mashinka')"));
            if (doc.IndexOf("Hello from Windows") < 0 || doc.IndexOf("d\u0336") < 0 || doc2.IndexOf("вставка") < 0 || saved.IndexOf("вставка") < 0 || size0 != Size.ToString()) Fail("тест не сошёлся");
            Close();
        }
        catch (Exception e) { Fail(e.ToString()); }
    }
}

// Сеть: ленты, статьи и картинки. Содержимое сайтов считается чужим: ограничены размер, время, переадресации и адреса.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

class Answer { public int Status, Retry; public string Url = "", ETag = "", LastModified = "", Type = ""; public bool Moved; public byte[] Body = new byte[0]; }

static class Net
{
    const string Agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) MoeLenta/" + Program.Version + " (+https://drakkkkon.github.io/maymani/rss/)";
    static Net() { ServicePointManager.DefaultConnectionLimit = 4; ServicePointManager.Expect100Continue = false; ServicePointManager.MaxServicePointIdleTime = 15000; ServicePointManager.DnsRefreshTimeout = 60000; }

    // Домашняя сеть, сам компьютер и служебные адреса закрыты: лента с чужого сайта не должна до них дотянуться.
    public static bool IsPrivate(IPAddress a)
    {
        if (a.IsIPv4MappedToIPv6) a = a.MapToIPv4();
        if (IPAddress.IsLoopback(a)) return true;
        byte[] b = a.GetAddressBytes();
        if (a.AddressFamily == AddressFamily.InterNetwork)
            return b[0] == 0 || b[0] == 10 || b[0] == 127 || b[0] >= 224 || (b[0] == 100 && b[1] >= 64 && b[1] < 128) || (b[0] == 169 && b[1] == 254) || (b[0] == 172 && b[1] >= 16 && b[1] < 32) || (b[0] == 192 && b[1] == 168) || (b[0] == 192 && b[1] == 0 && b[2] == 0) || (b[0] == 198 && (b[1] == 18 || b[1] == 19));
        if (a.Equals(IPAddress.IPv6Any) || a.IsIPv6LinkLocal || a.IsIPv6SiteLocal || a.IsIPv6Multicast || (b[0] & 0xfe) == 0xfc) return true;
        if (b[0] == 0x20 && b[1] == 0x02) return IsPrivate(new IPAddress(new[] { b[2], b[3], b[4], b[5] }));                         // 6to4
        if (b[0] == 0 && b[1] == 0x64 && b[2] == 0xff && b[3] == 0x9b) return IsPrivate(new IPAddress(new[] { b[12], b[13], b[14], b[15] })); // NAT64
        return false;
    }
    static void Check(Uri u, bool lan)
    {
        if (u.Scheme != "http" && u.Scheme != "https") throw new Exception("такой адрес не подходит");
        if (u.UserInfo != "") throw new Exception("адрес с логином и паролем не подходит");
        if (lan) return;
        IPAddress ip; IPAddress[] all;
        if (IPAddress.TryParse(u.DnsSafeHost, out ip)) all = new[] { ip };
        else try { all = Dns.GetHostAddresses(u.DnsSafeHost); } catch { if (Proxied(u)) return; throw new Exception("сайт не найден, проверьте адрес и интернет"); }
        if (all.Any(IsPrivate)) throw new Exception("адрес из домашней сети закрыт. Разрешить его можно в «Настройках», «Вид», «Сеть»");
    }
    static bool Proxied(Uri u) { var p = WebRequest.DefaultWebProxy; return p != null && !p.IsBypassed(u); }

    public static async Task<Answer> Get(string url, int ms, string etag, string mod, string post, bool lan, int max, string accept)
    {
        var u = new Uri(url); bool perm = true; int hops = 0; var jar = new CookieContainer(); var until = DateTime.UtcNow.AddMilliseconds(ms);
        for (;;)
        {
            var at = u; await Task.Run(() => Check(at, lan));
            var q = (HttpWebRequest)WebRequest.Create(u);
            q.AllowAutoRedirect = false; q.UserAgent = Agent; q.Accept = accept; q.CookieContainer = jar; q.KeepAlive = true;
            q.AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate; q.Headers["Accept-Language"] = "ru,en;q=0.7";
            if (hops == 0) { DateTime d; if (etag != "") q.Headers["If-None-Match"] = etag; if (mod != "" && DateTime.TryParse(mod, null, System.Globalization.DateTimeStyles.AdjustToUniversal, out d)) q.IfModifiedSince = d.ToLocalTime(); }
            // Проверяем и сам адрес подключения: имя сайта могло поменять его между проверкой и запросом.
            bool direct = !Proxied(u); IPEndPoint bad = null;
            q.ServicePoint.BindIPEndPointDelegate = delegate(ServicePoint sp, IPEndPoint remote, int retry) { if (direct && !lan && IsPrivate(remote.Address)) { bad = remote; throw new InvalidOperationException("private"); } return null; };
            int left = (int)(until - DateTime.UtcNow).TotalMilliseconds; if (left < 1) throw new Exception("сайт не ответил вовремя");
            bool late = false;
            using (var timer = new Timer(delegate { late = true; try { q.Abort(); } catch { } }, null, left, Timeout.Infinite))
            {
                HttpWebResponse r = null;
                try
                {
                    if (!string.IsNullOrEmpty(post)) { q.Method = "POST"; q.ContentType = "application/json"; var pb = Encoding.UTF8.GetBytes(post); using (var s = await q.GetRequestStreamAsync()) await s.WriteAsync(pb, 0, pb.Length); }
                    try { r = (HttpWebResponse)await q.GetResponseAsync(); }
                    catch (WebException e) { r = e.Response as HttpWebResponse; if (r == null) throw; }
                    int code = (int)r.StatusCode;
                    if (code >= 300 && code < 400 && code != 304 && r.Headers["Location"] != null)
                    {
                        if (++hops > 6) throw new Exception("сайт переадресует по кругу");
                        if (code != 301 && code != 308) perm = false;
                        var to = new Uri(u, r.Headers["Location"]);
                        if (u.Scheme == "https" && to.Scheme == "http") perm = false;
                        u = to; continue;
                    }
                    var a = new Answer { Status = code, Url = u.AbsoluteUri, Moved = hops > 0 && perm, ETag = r.Headers["ETag"] ?? "", LastModified = r.Headers["Last-Modified"] ?? "", Type = r.ContentType ?? "" };
                    int sec; DateTime when; string ra = r.Headers["Retry-After"];
                    if (int.TryParse(ra, out sec)) a.Retry = Math.Max(0, Math.Min(sec, 86400)); else if (DateTime.TryParse(ra, out when)) a.Retry = Math.Max(0, Math.Min((int)(when - DateTime.Now).TotalSeconds, 86400));
                    if (r.ContentLength > max) throw new Exception("файл слишком большой");
                    if (code != 304) using (var s = r.GetResponseStream())
                    {
                        var m = new MemoryStream(); var buf = new byte[32768]; int n;
                        while ((n = await s.ReadAsync(buf, 0, buf.Length)) > 0) { m.Write(buf, 0, n); if (m.Length > max) { q.Abort(); throw new Exception("файл слишком большой"); } }
                        a.Body = m.ToArray();
                    }
                    return a;
                }
                catch (Exception e)
                {
                    if (bad != null) throw new Exception("адрес из домашней сети закрыт");
                    if (late) throw new Exception("сайт не ответил вовремя");
                    var w = e as WebException; if (w == null) { if (e is IOException) throw new Exception("связь с сайтом оборвалась"); throw; }
                    if (w.Status == WebExceptionStatus.TrustFailure || w.Status == WebExceptionStatus.SecureChannelFailure) throw new Exception("у сайта неисправна защита соединения (сертификат)");
                    if (w.Status == WebExceptionStatus.NameResolutionFailure) throw new Exception("сайт не найден, проверьте адрес и интернет");
                    throw new Exception("нет связи с сайтом");
                }
                finally { if (r != null) r.Close(); }
            }
        }
    }

    // Локальный ИИ: только этот компьютер и только адреса Ollama и LM Studio.
    static HttpWebRequest aiNow;
    public static async Task<string> Ai(string url, string post, int ms)
    {
        var u = new Uri(url); IPAddress ip;
        bool local = u.Host == "localhost" || (IPAddress.TryParse(u.DnsSafeHost, out ip) && IPAddress.IsLoopback(ip));
        if (u.Scheme != "http" || !local || !(u.AbsolutePath == "/api/chat" || u.AbsolutePath == "/api/tags" || u.AbsolutePath == "/v1/models" || u.AbsolutePath == "/v1/chat/completions")) throw new Exception("адрес ИИ должен быть на этом компьютере");
        var q = (HttpWebRequest)WebRequest.Create(u); q.Proxy = null; q.AllowAutoRedirect = false; q.Timeout = ms; bool late = false;
        using (var timer = new Timer(delegate { late = true; q.Abort(); }, null, ms, Timeout.Infinite))
            try
            {
                aiNow = q;
                if (post != "") { q.Method = "POST"; q.ContentType = "application/json"; var b = Encoding.UTF8.GetBytes(post); using (var s = await q.GetRequestStreamAsync()) await s.WriteAsync(b, 0, b.Length); }
                HttpWebResponse r; try { r = (HttpWebResponse)await q.GetResponseAsync(); } catch (WebException e) { r = e.Response as HttpWebResponse; if (r == null) throw; }
                using (r) using (var t = new StreamReader(r.GetResponseStream(), Encoding.UTF8)) return await t.ReadToEndAsync();
            }
            catch (WebException e) { if (e.Status == WebExceptionStatus.RequestCanceled) throw new Exception(late ? "модель отвечала слишком долго" : "остановлено"); throw new Exception("программа с моделью не запущена на этом компьютере"); }
            finally { aiNow = null; }
    }
    public static void AiStop() { var q = aiNow; if (q != null) q.Abort(); }

    /* ---------- картинки ---------- */
    public static long CacheLimit = 300L * 1000 * 1000;
    static readonly SemaphoreSlim gate = new SemaphoreSlim(6);
    static string PicDir(bool keep) { return Path.Combine(Program.Data, "pics", keep ? "keep" : "temp"); }
    static string PicName(string url) { using (var h = SHA256.Create()) return BitConverter.ToString(h.ComputeHash(Encoding.UTF8.GetBytes(url)), 0, 16).Replace("-", "").ToLowerInvariant(); }
    // Тип узнаём по содержимому, а не по словам сайта: всё, что не картинка, не сохраняем и не показываем.
    public static string PicType(byte[] b)
    {
        if (b.Length < 12) return null;
        if (b[0] == 0xff && b[1] == 0xd8) return "image/jpeg"; if (b[0] == 0x89 && b[1] == 0x50) return "image/png"; if (b[0] == 0x47 && b[1] == 0x49 && b[2] == 0x46) return "image/gif";
        if (b[0] == 0x52 && b[1] == 0x49 && b[8] == 0x57 && b[9] == 0x45) return "image/webp"; if (b[4] == 0x66 && b[5] == 0x74 && b[6] == 0x79 && b[7] == 0x70 && b[8] == 0x61 && b[9] == 0x76) return "image/avif";
        if (b[0] == 0x42 && b[1] == 0x4d) return "image/bmp"; if (b[0] == 0 && b[1] == 0 && b[2] == 1 && b[3] == 0) return "image/x-icon";
        string s = Encoding.UTF8.GetString(b, 0, Math.Min(b.Length, 600)); return s.IndexOf("<svg", StringComparison.OrdinalIgnoreCase) >= 0 && s.IndexOf("<html", StringComparison.OrdinalIgnoreCase) < 0 ? "image/svg+xml" : null;
    }
    public static async Task<byte[]> Picture(string url, bool keep, bool lan)
    {
        string n = PicName(url), k = Path.Combine(PicDir(true), n), t = Path.Combine(PicDir(false), n);
        foreach (var p in new[] { k, t }) if (File.Exists(p)) { try { if (p == t && keep) { Directory.CreateDirectory(PicDir(true)); File.Move(t, k); return File.ReadAllBytes(k); } if (File.GetLastAccessTimeUtc(p) < DateTime.UtcNow.AddDays(-1)) File.SetLastAccessTimeUtc(p, DateTime.UtcNow); return File.ReadAllBytes(p); } catch (IOException) { } }
        await gate.WaitAsync();
        try
        {
            var a = await Get(url, 20000, "", "", "", lan, 15000000, "image/avif,image/webp,image/*,*/*;q=0.5");
            if (a.Status != 200 || PicType(a.Body) == null) return null;
            try { Directory.CreateDirectory(PicDir(keep)); string f = keep ? k : t, tmp = f + "." + Guid.NewGuid().ToString("N").Substring(0, 6); File.WriteAllBytes(tmp, a.Body); try { File.Move(tmp, f); } catch { File.Delete(tmp); } } catch (IOException) { }
            return a.Body;
        }
        finally { gate.Release(); }
    }
    public static void Trim()
    {
        try
        {
            var d = new DirectoryInfo(PicDir(false)); if (!d.Exists) return;
            var all = d.GetFiles().OrderByDescending(f => f.LastAccessTimeUtc).ToList(); long sum = 0;
            foreach (var f in all) { sum += f.Length; if (sum > CacheLimit) try { f.Delete(); } catch { } }
        }
        catch (Exception e) { Program.Log(e); }
    }
}

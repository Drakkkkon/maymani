package kz.klik.game;

import static org.junit.Assert.*;
import android.content.SharedPreferences;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.JSONObject;
import org.junit.*;

/**
 * Облачные сохранения. Рабочую базу тесты не трогают: отвечает маленький сервер с теми же правилами ETag, а если задана
 * переменная KLIK_EMULATOR (например, http://127.0.0.1:9000), то настоящий эмулятор Firebase с правилами из klik/firebase.
 */
public class CloudTest {
    static final String EMU = System.getenv("KLIK_EMULATOR");
    static ServerSocket srv; static int port;
    /** Дерево сервера: путь → текст JSON. */
    static final Map<String, String> store = new HashMap<>();
    /** Сбои: сколько ближайших записей сервер примет, но не ответит; сколько запросов не дойдут вовсе; сколько раз ответит «вход устарел». */
    static int dropReply, dropRequest, expire;
    /** Java и Android при обрыве сами повторяют запрос один раз. true — повтор тоже не дойдёт. */
    static boolean killRetry;
    static int requests;
    String ns;

    @BeforeClass public static void up() throws Exception {
        if (EMU != null) return;
        srv = new ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")); port = srv.getLocalPort();
        Thread t = new Thread(() -> { while (!srv.isClosed()) try (Socket x = srv.accept()) { serve(x); } catch (IOException ignored) { } }); t.setDaemon(true); t.start();
    }
    @AfterClass public static void down() throws Exception { if (srv != null) srv.close(); Cloud.db = Cloud.LIVE_DB; Cloud.dbQuery = ""; }

    static String etag(String v) { return v == null ? "null_etag" : SaveFile.crc(v); }
    static String line(InputStream in) throws IOException { StringBuilder b = new StringBuilder(); int c; while ((c = in.read()) >= 0 && c != '\n') if (c != '\r') b.append((char) c); return b.toString(); }
    static void serve(Socket x) throws IOException {
        InputStream in = new BufferedInputStream(x.getInputStream());
        String[] first = line(in).split(" "); String want = null, h; int len = 0;
        if (first.length < 2) return;
        while (!(h = line(in)).isEmpty()) { String k = h.toLowerCase(Locale.ROOT), v = h.substring(h.indexOf(':') + 1).trim(); if (k.startsWith("if-match:")) want = v; if (k.startsWith("content-length:")) len = Integer.parseInt(v); }
        byte[] data = new byte[len]; for (int n = 0; n < len; ) n += in.read(data, n, len - n);
        requests++;
        String body = new String(data, StandardCharsets.UTF_8), path = first[1].replaceAll("\\?.*", "");
        if (dropRequest > 0) { dropRequest--; return; }
        String code = "200 OK", out;
        if (expire > 0) { expire--; code = "401 Unauthorized"; out = "{\"error\":\"Auth token is expired\"}"; }
        else if (path.startsWith("/token")) out = "{\"id_token\":\"t\",\"expires_in\":\"3600\"}";
        else {
            String cur = store.get(path);
            if (first[0].equals("PUT")) {
                if (want != null && !want.equals(etag(cur))) { code = "412 Precondition Failed"; out = String.valueOf(cur); }
                else {
                    out = cur = body.replaceAll("\\{\"\\.sv\":\"timestamp\"\\}", String.valueOf(System.currentTimeMillis())); store.put(path, cur);
                    if (dropReply > 0) { dropReply--; if (killRetry) { killRetry = false; dropRequest = 1; } return; }
                }
            } else out = String.valueOf(cur);
        }
        byte[] b = out.getBytes(StandardCharsets.UTF_8);
        x.getOutputStream().write(("HTTP/1.1 " + code + "\r\nConnection: close\r\nETag: " + etag(store.get(path)) + "\r\nContent-Length: " + b.length + "\r\n\r\n").getBytes(StandardCharsets.UTF_8));
        x.getOutputStream().write(b); x.getOutputStream().flush();
    }

    /** Настройки одного устройства. */
    static SharedPreferences prefs() {
        final Map<String, Object> m = new HashMap<>();
        return new SharedPreferences() {
            Object g(String k, Object d) { return m.getOrDefault(k, d); }
            public String getString(String k, String d) { return (String) g(k, d); }
            public long getLong(String k, long d) { return (Long) g(k, d); }
            public int getInt(String k, int d) { return (Integer) g(k, d); }
            public boolean getBoolean(String k, boolean d) { return (Boolean) g(k, d); }
            public float getFloat(String k, float d) { return (Float) g(k, d); }
            public Map<String, ?> getAll() { return m; }
            public Set<String> getStringSet(String k, Set<String> d) { return d; }
            public boolean contains(String k) { return m.containsKey(k); }
            public void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { }
            public void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { }
            public Editor edit() {
                return new Editor() {
                    public Editor putString(String k, String v) { m.put(k, v); return this; }
                    public Editor putLong(String k, long v) { m.put(k, v); return this; }
                    public Editor putInt(String k, int v) { m.put(k, v); return this; }
                    public Editor putBoolean(String k, boolean v) { m.put(k, v); return this; }
                    public Editor putFloat(String k, float v) { m.put(k, v); return this; }
                    public Editor putStringSet(String k, Set<String> v) { return this; }
                    public Editor remove(String k) { m.remove(k); return this; }
                    public Editor clear() { m.clear(); return this; }
                    public boolean commit() { return true; }
                    public void apply() { }
                };
            }
        };
    }

    static String jwt(String uid) {
        Base64.Encoder b = Base64.getUrlEncoder().withoutPadding(); long now = System.currentTimeMillis() / 1000;
        String h = "{\"alg\":\"none\",\"typ\":\"JWT\"}", p = "{\"sub\":\"" + uid + "\",\"user_id\":\"" + uid + "\",\"iat\":" + now + ",\"exp\":" + (now + 3600) + ",\"aud\":\"klik-test\",\"iss\":\"https://securetoken.google.com/klik-test\",\"firebase\":{\"sign_in_provider\":\"password\",\"identities\":{}}}";
        return b.encodeToString(h.getBytes()) + "." + b.encodeToString(p.getBytes()) + ".";
    }
    static Cloud.Session user(String uid) { Cloud.Session s = new Cloud.Session(); s.uid = uid; s.idToken = EMU == null ? "t" : jwt(uid); s.refreshToken = "r"; s.expiresAt = Long.MAX_VALUE; return s; }

    static String raw(String method, String path, String body) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(Cloud.db + path + ".json?x=1" + Cloud.dbQuery).openConnection(Proxy.NO_PROXY);
        c.setRequestMethod(method); c.setRequestProperty("Authorization", "Bearer owner");
        if (body != null) { c.setDoOutput(true); c.getOutputStream().write(body.getBytes(StandardCharsets.UTF_8)); }
        if (c.getResponseCode() >= 400) throw new IOException(c.getResponseCode() + " " + new String(c.getErrorStream().readAllBytes(), StandardCharsets.UTF_8));
        return new String(c.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
    }

    @Before public void clean() throws Exception {
        store.clear(); dropReply = dropRequest = expire = requests = 0; killRetry = false;
        if (EMU == null) { Cloud.db = "http://127.0.0.1:" + port; Cloud.tokenUrl = Cloud.db + "/token?"; return; }
        ns = "k" + System.nanoTime(); Cloud.db = EMU; Cloud.dbQuery = "&ns=" + ns;
        String rules = new String(java.nio.file.Files.readAllBytes(new File("../firebase/klik2.rules.json").toPath()), StandardCharsets.UTF_8);
        raw("PUT", "/.settings/rules", rules);
    }

    /** Одно устройство: своя игра, свои настройки. */
    static final class Dev {
        final SharedPreferences pr = prefs(); final Economy e = new Economy(); final Cloud.Session s; CloudSync.State st; final String name;
        Dev(String uid, String name) { s = user(uid); st = new CloudSync.State(pr, uid); this.name = name; }
        String json() { return Store.toJson(e); }
        CloudSync c() { return new CloudSync(s, st, name); }
        boolean isClean() { return CloudSync.clean(st, json()); }
        CloudSync.Result sync() throws Exception { return c().sync(json(), isClean(), e.bought == 0 && e.prestige == 0); }
        CloudSync.Result loadIfTold(CloudSync.Result r) { if (r.kind == CloudSync.Kind.LOADED) take(r.remote); return r; }
        void take(CloudSync.Remote m) { assertTrue(Store.applyJson(e, m.json)); c().loaded(m, json()); }
        void play(int levels) { e.levels[0] = Math.min(500, e.levels[0] + levels); e.bought += levels; e.money += levels; }
        /** Процесс закрыли и открыли: остаются только настройки и сохранение. */
        void restart() { st = new CloudSync.State(pr, s.uid); }
    }
    static void is(CloudSync.Kind k, CloudSync.Result r) { assertEquals(k, r.kind); }
    static String cloud(String uid, String tail) throws Exception { return EMU != null ? raw("GET", "/users/" + uid + "/apps/" + tail, null) : String.valueOf(store.get("/users/" + uid + "/apps/" + tail + ".json")); }
    static void putCloud(String uid, String tail, String v) throws Exception { if (EMU != null) raw("PUT", "/users/" + uid + "/apps/" + tail, v); else store.put("/users/" + uid + "/apps/" + tail + ".json", v); }
    static int lv(Dev d) { return d.e.levels[0]; }

    @Test public void twoDevicesTakeTurnsWithoutQuestions() throws Exception {
        Dev a = new Dev("u1", "Android"), b = new Dev("u1", "Windows");
        a.play(50); is(CloudSync.Kind.SAVED, a.sync()); is(CloudSync.Kind.SAME, a.sync());
        is(CloudSync.Kind.LOADED, b.loadIfTold(b.sync())); assertEquals(50, lv(b)); is(CloudSync.Kind.SAME, b.sync());
        b.play(10); is(CloudSync.Kind.SAVED, b.sync());
        a.restart(); is(CloudSync.Kind.LOADED, a.loadIfTold(a.sync())); assertEquals(60, lv(a));
        a.play(5); is(CloudSync.Kind.SAVED, a.sync());
        assertEquals(3, new JSONObject(cloud("u1", "klik2/cur")).getLong("rev"));
    }

    @Test public void simultaneousPlayAsksAndKeepsBoth() throws Exception {
        Dev a = new Dev("u1", "Android"), b = new Dev("u1", "Windows");
        a.play(50); a.sync(); b.loadIfTold(b.sync());
        a.play(1); b.play(100); is(CloudSync.Kind.SAVED, a.sync());
        CloudSync.Result r = b.sync(); is(CloudSync.Kind.CONFLICT, r); assertEquals("Android", r.remote.name);
        is(CloudSync.Kind.CONFLICT, b.sync());                                              // «Позже» ничего не портит
        assertEquals(51, levels(cloud("u1", "klik2/cur")));
        is(CloudSync.Kind.SAVED, b.c().replace(r.remote, b.json()));                        // выбран компьютер
        assertEquals(150, levels(cloud("u1", "klik2/cur"))); assertEquals(51, levels(cloud("u1", "klik2/alt/" + a.st.dev)));
        a.play(1); r = a.sync(); is(CloudSync.Kind.CONFLICT, r); a.c().keepAside(a.json()); a.take(r.remote);   // выбрано облако
        assertEquals(150, lv(a)); assertEquals(52, levels(cloud("u1", "klik2/alt/" + a.st.dev))); is(CloudSync.Kind.SAME, a.sync());
    }
    static boolean same(String a, String b) throws Exception { JSONObject x = new JSONObject(a), y = new JSONObject(b); for (Iterator<String> k = x.keys(); k.hasNext(); ) { String n = k.next(); if (!String.valueOf(x.get(n)).equals(String.valueOf(y.opt(n)))) return false; } return x.length() == y.length(); }
    static int levels(String cur) throws Exception { return new JSONObject(new JSONObject(cur).getString("json")).getJSONArray("levels").getInt(0); }

    @Test public void choiceIsAskedAgainIfTheCloudMovedMeanwhile() throws Exception {
        Dev a = new Dev("u1", "Android"), b = new Dev("u1", "Windows");
        a.play(50); a.sync(); b.play(7); CloudSync.Result r = b.sync(); is(CloudSync.Kind.CONFLICT, r);
        a.play(1); a.sync();                                                                // пока окно открыто, телефон записал ещё
        assertNull(b.c().replace(r.remote, b.json())); is(CloudSync.Kind.CONFLICT, b.sync()); assertEquals(51, levels(cloud("u1", "klik2/cur")));
    }

    @Test public void lostReplyIsNotAConflict() throws Exception {
        Assume.assumeTrue(EMU == null);
        Dev a = new Dev("u1", "Android"); a.play(5); a.sync(); a.play(5);
        dropReply = 1; killRetry = true; try { a.sync(); fail(); } catch (Cloud.CloudException ex) { assertEquals(Cloud.NO_NET, ex.getMessage()); }
        assertEquals(10, levels(cloud("u1", "klik2/cur")));
        a.play(5); a.restart(); is(CloudSync.Kind.SAVED, a.sync());
        assertEquals(15, levels(cloud("u1", "klik2/cur"))); assertEquals(3, new JSONObject(cloud("u1", "klik2/cur")).getLong("rev"));
    }

    @Test public void automaticRetryAfterABreakIsNotAConflict() throws Exception {
        Assume.assumeTrue(EMU == null);
        Dev a = new Dev("u1", "Android"); a.play(5); a.sync(); a.play(5); dropReply = 1; is(CloudSync.Kind.SAVED, a.sync());
        assertEquals(10, levels(cloud("u1", "klik2/cur"))); a.play(1); is(CloudSync.Kind.SAVED, a.sync());
    }

    @Test public void lostRequestAndLostFirstReply() throws Exception {
        Assume.assumeTrue(EMU == null);
        Dev a = new Dev("u1", "Android"); a.play(5);
        dropRequest = 2; try { a.sync(); fail(); } catch (Cloud.CloudException ex) { assertFalse(ex.sessionExpired); }
        dropRequest = 0; dropReply = 1; killRetry = true; try { a.sync(); fail(); } catch (Cloud.CloudException ignored) { }
        a.play(1); is(CloudSync.Kind.SAVED, a.sync()); assertEquals(6, levels(cloud("u1", "klik2/cur")));
    }

    @Test public void expiredSignInIsRenewedOnce() throws Exception {
        Assume.assumeTrue(EMU == null);
        Dev a = new Dev("u1", "Android"); a.play(5); expire = 1; is(CloudSync.Kind.SAVED, a.sync());
    }

    @Test public void usualSaveTakesOneRequest() throws Exception {
        Assume.assumeTrue(EMU == null);
        Dev a = new Dev("u1", "Android"); a.play(5); a.sync(); requests = 0; a.play(1); a.sync(); assertEquals(1, requests);
    }

    static String old(int level, long at) throws Exception { return new JSONObject().put("json", new JSONObject(res()).put("levels", lv0(level)).toString()).put("updatedAt", at).put("v", 1).toString(); }
    static String res() { try { return SaveTest.res("klik042_month.json"); } catch (IOException ex) { throw new RuntimeException(ex); } }
    static org.json.JSONArray lv0(int l) { org.json.JSONArray a = new org.json.JSONArray(); for (int i = 0; i < 50; i++) a.put(i == 0 ? l : 0); return a; }

    @Test public void oldFormatIsMigratedOnceAndNeverWritten() throws Exception {
        String v1 = old(300, 1000); putCloud("u1", "klik", v1);
        Dev a = new Dev("u1", "Android");
        CloudSync.Result r = a.sync(); is(CloudSync.Kind.LOADED, r); assertTrue(r.remote.legacy); a.take(r.remote); assertEquals(300, lv(a));
        a.play(1); is(CloudSync.Kind.SAVED, a.sync()); assertEquals(301, levels(cloud("u1", "klik2/cur")));
        assertTrue(same(v1, cloud("u1", "klik"))); assertTrue(same(v1, cloud("u1", "klik2/orig1")));
        // старая версия продолжает писать в своё место: новое сохранение этого не замечает, копия не меняется
        putCloud("u1", "klik", old(5, 2000)); a.play(1); is(CloudSync.Kind.SAVED, a.sync());
        assertEquals(302, levels(cloud("u1", "klik2/cur"))); assertTrue(same(v1, cloud("u1", "klik2/orig1")));
        Dev b = new Dev("u1", "Windows"); is(CloudSync.Kind.LOADED, b.loadIfTold(b.sync())); assertEquals(302, lv(b));
    }

    @Test public void migrationAsksWhenThePhoneHasItsOwnProgress() throws Exception {
        putCloud("u1", "klik", old(300, 1000));
        Dev a = new Dev("u1", "Android"); a.play(20); CloudSync.Result r = a.sync(); is(CloudSync.Kind.CONFLICT, r);
        is(CloudSync.Kind.SAVED, a.c().replace(r.remote, a.json())); assertEquals(20, levels(cloud("u1", "klik2/cur"))); assertEquals(300, levels(cloud("u1", "klik2/alt/cloud")));
        // телефон сам отправил старое сохранение до обновления: спрашивать не о чем
        putCloud("u2", "klik", old(300, 1000)); Dev b = new Dev("u2", "Android"); b.pr.edit().putLong("cloud_ts", 1000); b.restart(); b.play(310);
        is(CloudSync.Kind.SAVED, b.sync()); assertEquals(300, levels(cloud("u2", "klik2/orig1")));
    }

    @Test public void damagedOldSaveIsBackedUpAndSkipped() throws Exception {
        putCloud("u1", "klik", new JSONObject().put("json", "{\"levels\":[1").put("updatedAt", 5).toString());
        Dev a = new Dev("u1", "Android"); a.play(5); is(CloudSync.Kind.SAVED, a.sync()); assertTrue(cloud("u1", "klik2/orig1").contains("levels"));
    }

    @Test public void damagedCloudSaveIsNotLoadedAndNotErased() throws Exception {
        Dev a = new Dev("u1", "Android"), b = new Dev("u1", "Windows"); a.play(50); a.sync(); b.loadIfTold(b.sync());
        JSONObject o = new JSONObject(cloud("u1", "klik2/cur")); o.put("json", o.getString("json").substring(0, 300)); putCloud("u1", "klik2/cur", o.toString());
        CloudSync.Result r = b.sync(); is(CloudSync.Kind.BROKEN, r); assertEquals(50, lv(b));
        a.play(1); r = a.sync(); is(CloudSync.Kind.BROKEN, r); is(CloudSync.Kind.SAVED, a.c().replace(r.remote, a.json()));
        assertEquals(51, levels(cloud("u1", "klik2/cur"))); assertTrue(same(o.toString(), cloud("u1", "klik2/alt/broken")));
    }

    @Test public void newerFormatIsLeftAlone() throws Exception {
        Dev a = new Dev("u1", "Android"); a.play(50); a.sync();
        JSONObject o = new JSONObject(cloud("u1", "klik2/cur")).put("fmt", 3).put("json", "{\"ver\":3}").put("rev", 2); putCloud("u1", "klik2/cur", o.toString());
        a.play(1); is(CloudSync.Kind.NEWER, a.sync()); Dev n = new Dev("u1", "Windows"); is(CloudSync.Kind.NEWER, n.sync());
        assertEquals(3, new JSONObject(cloud("u1", "klik2/cur")).getInt("fmt"));
        assertFalse("снимок новой версии не читаем", Store.applyJson(new Economy(), new JSONObject(a.json()).put("ver", 3).toString()));
    }

    @Test public void anotherAccountStartsFromScratch() throws Exception {
        Dev a = new Dev("u1", "Android"); a.play(50); a.sync();
        CloudSync.State other = new CloudSync.State(a.pr, "u2"); assertEquals(0, other.rev); assertEquals("", other.local); assertEquals(a.st.dev, other.dev);
        CloudSync.Result r = new CloudSync(user("u2"), other, "Android").sync(a.json(), false, false); is(CloudSync.Kind.SAVED, r);
        assertEquals(1, new JSONObject(cloud("u2", "klik2/cur")).getLong("rev"));
    }

    /** Случайная игра на трёх устройствах со сбоями сети: ни одна версия, от которой не отказались, не пропадает. */
    @Test public void randomPlayNeverLosesProgressSilently() throws Exception {
        Assume.assumeTrue(EMU == null);
        for (int seed = 0; seed < 60; seed++) {
            clean(); Random r = new Random(seed); Dev[] d = {new Dev("u", "A"), new Dev("u", "B"), new Dev("u", "C")};
            int[] own = new int[3];                                                          // уровни, набранные с последнего обмена
            for (int n = 0; n < 120; n++) {
                int i = r.nextInt(3); Dev x = d[i];
                if (r.nextInt(3) > 0) { x.play(1); own[i]++; continue; }
                if (r.nextInt(5) == 0) { dropReply = 1; killRetry = r.nextBoolean(); } else if (r.nextInt(6) == 0) dropRequest = 1 + r.nextInt(2);
                if (r.nextInt(4) == 0) x.restart();
                int before = lv(x); CloudSync.Result q;
                try { q = x.sync(); } catch (Cloud.CloudException ex) { dropReply = dropRequest = 0; assertEquals(before, lv(x)); continue; }
                dropReply = dropRequest = 0;
                if (q.kind == CloudSync.Kind.LOADED) { assertTrue("взяли облако поверх своей игры, seed " + seed, own[i] == 0 || x.e.bought == 0); x.take(q.remote); own[i] = 0; }
                else if (q.kind == CloudSync.Kind.CONFLICT) { assertTrue(own[i] > 0); if (r.nextBoolean()) { x.c().keepAside(x.json()); x.take(q.remote); } else assertNotNull(x.c().replace(q.remote, x.json())); own[i] = 0; }
                else { assertTrue(q.kind == CloudSync.Kind.SAVED || q.kind == CloudSync.Kind.SAME); assertEquals(lv(x), levels(cloud("u", "klik2/cur"))); own[i] = 0; }
            }
        }
    }

    // ---------------------------------------------------------------- правила доступа: только на эмуляторе Firebase
    @Test public void strangersCannotReadOrWrite() throws Exception {
        Assume.assumeTrue(EMU != null);
        Dev a = new Dev("u1", "Android"); a.play(50); a.sync();
        Cloud.Session evil = user("u2"); evil.uid = "u1";                                   // вошёл как u2, а путь подставил чужой
        for (String tail : new String[]{"klik2/cur", "klik2", "klik", ""}) try { Cloud.get(evil, tail); fail(tail); } catch (Cloud.CloudException ex) { assertTrue(ex.getMessage(), ex.getMessage().contains("Нет доступа")); }
        try { Cloud.put(evil, "klik2/cur", "null", null); fail(); } catch (Cloud.CloudException ignored) { }
        Cloud.Session none = user("u1"); none.idToken = "";
        assertEquals(401, code("GET", "/users/u1/apps/klik2/cur", "")); assertEquals(401, code("GET", "/users", "&auth=" + jwt("u1")));
        assertEquals(401, code("GET", "/users/u1/apps/klik2/cur", "&auth=" + jwt("u2"))); assertEquals(200, code("GET", "/users/u1/apps/klik2/cur", "&auth=" + jwt("u1")));
        assertEquals(50, levels(cloud("u1", "klik2/cur")));
    }
    static int code(String m, String path, String q) throws IOException { HttpURLConnection c = (HttpURLConnection) new URL(Cloud.db + path + ".json?x=1" + Cloud.dbQuery + q).openConnection(Proxy.NO_PROXY); c.setRequestMethod(m); return c.getResponseCode(); }

    @Test public void rulesRejectStaleAndOldFormatWrites() throws Exception {
        Assume.assumeTrue(EMU != null);
        Dev a = new Dev("u1", "Android"); a.play(50); a.sync(); a.play(1); a.sync();
        JSONObject cur = new JSONObject(cloud("u1", "klik2/cur")); JSONObject ts = new JSONObject().put(".sv", "timestamp");
        JSONObject[] bad = {new JSONObject().put("json", "{}").put("updatedAt", 1).put("v", 1),              // так пишет 0.4.2
                new JSONObject(cur.toString()).put("at", ts).put("op", "x"),                                  // та же ревизия
                new JSONObject(cur.toString()).put("at", ts).put("op", "x").put("rev", 1),                    // откат
                new JSONObject(cur.toString()).put("at", ts).put("op", "x").put("rev", 9),                    // пропуск
                new JSONObject(cur.toString()).put("at", ts).put("op", "x").put("rev", 3).put("fmt", 1),
                new JSONObject(cur.toString()).put("at", 5).put("op", "x").put("rev", 3)};                    // своё время вместо серверного
        for (JSONObject o : bad) try { Cloud.put(a.s, "klik2/cur", o.toString(), null); fail(o.toString().substring(0, 80)); } catch (Cloud.CloudException ignored) { }
        Cloud.put(a.s, "klik2/cur", new JSONObject(cur.toString()).put("at", ts).put("op", "x").put("rev", 3).toString(), null);
    }
}

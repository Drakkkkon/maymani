package kz.klik.game;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import org.json.JSONObject;

/**
 * Сеть: вход через Firebase (тот же проект money99774 и тот же аккаунт, что на сайтах), чтение и запись базы,
 * проверка новой версии игры. Всё блокирующее: вызывать только из фонового потока.
 * Что и куда писать, решает CloudSync; здесь только запросы.
 */
final class Cloud {
    private Cloud() {}

    static final String API_KEY = "AIzaSyB27Rqisiz2OyavjImphW-M0PBg5hbIdiE";
    static final String LIVE_DB = "https://money99774-default-rtdb.firebaseio.com";
    /** Адрес базы и добавка к запросу. Меняются только в тестах: там отвечает эмулятор Firebase, а не рабочая база. */
    static String db = LIVE_DB, dbQuery = "", tokenUrl = "https://securetoken.googleapis.com/v1/token?key=" + API_KEY;
    static final String UPDATE_URL = "https://drakkkkon.github.io/maymani/updates/klik.json";

    static final class Session {
        String email = "", uid = "", idToken = "", refreshToken = "";
        long expiresAt;
    }

    /** Ответ базы. code 412 — запись не прошла: данные успели измениться. */
    static final class Reply { int code; String text = "", etag = ""; /** Время по часам сервера. */ long now; }

    static final class Update {
        String version = "", url = "", notes = ""; int versionCode;
    }

    static final class CloudException extends Exception {
        final boolean sessionExpired;
        CloudException(String message, boolean sessionExpired) { super(message); this.sessionExpired = sessionExpired; }
    }

    // ---------- вход ----------
    static Session signIn(String email, String password) throws CloudException {
        return auth("signInWithPassword", email, password);
    }

    static Session signUp(String email, String password) throws CloudException {
        return auth("signUp", email, password);
    }

    private static Session auth(String method, String email, String password) throws CloudException {
        try {
            JSONObject b = new JSONObject();
            b.put("email", email); b.put("password", password); b.put("returnSecureToken", true);
            String url = "https://identitytoolkit.googleapis.com/v1/accounts:" + method + "?key=" + API_KEY;
            JSONObject r = new JSONObject(request("POST", url, b.toString(), "application/json"));
            Session s = new Session();
            s.email = r.optString("email", email);
            s.uid = r.getString("localId");
            s.idToken = r.getString("idToken");
            s.refreshToken = r.getString("refreshToken");
            s.expiresAt = System.currentTimeMillis() + Long.parseLong(r.optString("expiresIn", "3600")) * 1000L;
            return s;
        } catch (CloudException ex) { throw ex; }
        catch (Exception ex) { throw new CloudException("Не удалось войти: " + ex.getMessage(), false); }
    }

    /** Обновляет токен, если он скоро истечёт. Если вход больше не действует — бросает ошибку с sessionExpired. */
    static void refreshIfNeeded(Session s) throws CloudException {
        if (s.idToken.length() > 0 && System.currentTimeMillis() < s.expiresAt - 60000L) return;
        try {
            String body = "grant_type=refresh_token&refresh_token=" + URLEncoder.encode(s.refreshToken, "UTF-8");
            JSONObject r = new JSONObject(request("POST", tokenUrl, body, "application/x-www-form-urlencoded"));
            s.idToken = r.getString("id_token");
            s.refreshToken = r.optString("refresh_token", s.refreshToken);
            s.expiresAt = System.currentTimeMillis() + Long.parseLong(r.optString("expires_in", "3600")) * 1000L;
        } catch (CloudException ex) {
            if (NO_NET.equals(ex.getMessage())) throw ex;
            throw new CloudException("Вход устарел. Войдите снова.", true);
        } catch (Exception ex) { throw new CloudException("Вход устарел. Войдите снова.", true); }
    }

    // ---------- данные ----------
    /** Метка «здесь ничего нет»: запись с ней пройдёт, только если место всё ещё пустое. */
    static final String EMPTY = "null_etag";

    /** Читает users/<uid>/apps/<tail> вместе с меткой версии (ETag). */
    static Reply get(Session s, String tail) throws CloudException { return call(s, "GET", tail, null, null); }

    /**
     * Записывает целиком. etag — метка, с которой данные были прочитаны: если их с тех пор изменил кто-то ещё, база ответит 412 и ничего не запишет.
     * etag == null — записать без проверки.
     */
    static Reply put(Session s, String tail, String json, String etag) throws CloudException { return call(s, "PUT", tail, json, etag); }

    private static Reply call(Session s, String method, String tail, String body, String etag) throws CloudException {
        refreshIfNeeded(s);
        for (int attempt = 0; ; attempt++) {
            Reply r = send(method, db + "/users/" + s.uid + "/apps/" + tail + ".json?auth=" + s.idToken + dbQuery, body, "application/json", etag, true);
            if (r.code == 401 && attempt == 0 && !r.text.toLowerCase().contains("permission")) { s.expiresAt = 0; refreshIfNeeded(s); continue; }   // часы на устройстве могли отстать: обновляем вход и пробуем ещё раз
            if (r.code >= 400 && r.code != 412) throw new CloudException(friendly(r.text), false);
            return r;
        }
    }

    // ---------- обновления ----------
    static Update fetchUpdate() throws CloudException { return fetchUpdate(UPDATE_URL); }

    static Update fetchUpdate(String url) throws CloudException {
        try {
            JSONObject o = new JSONObject(request("GET", url, null, null));
            Update u = new Update();
            u.version = o.optString("version", "");
            u.versionCode = o.optInt("versionCode", 0);
            u.url = o.optString("url", "");
            u.notes = o.optString("notes", "");
            return u;
        } catch (CloudException ex) { throw ex; }
        catch (Exception ex) { throw new CloudException("Не удалось прочитать данные об обновлении.", false); }
    }

    // ---------- сеть ----------
    private static String request(String method, String url, String body, String contentType) throws CloudException {
        Reply r = send(method, url, body, contentType, null, false);
        if (r.code >= 400) throw new CloudException(friendly(r.text), false);
        return r.text;
    }

    private static Reply send(String method, String url, String body, String contentType, String etag, boolean wantEtag) throws CloudException {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setRequestMethod(method);
            c.setConnectTimeout(15000);
            c.setReadTimeout(20000);
            c.setRequestProperty("Accept", "application/json");
            if (wantEtag) c.setRequestProperty("X-Firebase-ETag", "true");
            if (etag != null) c.setRequestProperty("if-match", etag);
            if (body != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", contentType);
                OutputStream out = c.getOutputStream();
                out.write(body.getBytes("UTF-8"));
                out.close();
            }
            Reply r = new Reply();
            r.code = c.getResponseCode();
            InputStream in = r.code >= 400 ? c.getErrorStream() : c.getInputStream();
            r.text = in == null ? "" : readAll(in);
            if (c.getHeaderField("ETag") != null) r.etag = c.getHeaderField("ETag");
            r.now = c.getHeaderFieldDate("Date", System.currentTimeMillis());
            return r;
        }
        catch (java.io.IOException ex) { throw new CloudException(NO_NET, false); }
        finally { if (c != null) c.disconnect(); }
    }

    static final String NO_NET = "Нет связи с сервером. Проверьте интернет.";

    private static String readAll(InputStream in) throws java.io.IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] buf = new byte[4096]; int n;
        while ((n = in.read(buf)) > 0) b.write(buf, 0, n);
        in.close();
        return b.toString("UTF-8");
    }

    /** Понятный текст по ответу сервера с ошибкой. */
    static String friendly(String text) {
        String code = text == null ? "" : text;
        try {
            JSONObject o = new JSONObject(text);
            Object er = o.opt("error");
            if (er instanceof JSONObject) code = ((JSONObject) er).optString("message", code);
            else if (er != null) code = String.valueOf(er);
        } catch (Exception ignored) { }
        if (code.startsWith("EMAIL_EXISTS")) return "Аккаунт с этой почтой уже есть. Нажмите «Войти».";
        if (code.startsWith("INVALID_EMAIL")) return "Почта записана неправильно.";
        if (code.startsWith("WEAK_PASSWORD")) return "Слишком простой пароль: нужно не меньше 6 символов.";
        if (code.startsWith("INVALID_LOGIN_CREDENTIALS") || code.startsWith("INVALID_PASSWORD") || code.startsWith("EMAIL_NOT_FOUND"))
            return "Неверная почта или пароль.";
        if (code.startsWith("USER_DISABLED")) return "Этот аккаунт отключён.";
        if (code.startsWith("TOO_MANY_ATTEMPTS")) return "Слишком много попыток. Подождите несколько минут.";
        if (code.toLowerCase().contains("permission")) return "Нет доступа к облаку. Прогресс на устройстве цел. Попробуйте выйти и войти снова.";
        if (code.startsWith("MISSING_PASSWORD")) return "Введите пароль.";
        return "Ошибка сервера: " + (code.length() > 80 ? code.substring(0, 80) : code);
    }
}

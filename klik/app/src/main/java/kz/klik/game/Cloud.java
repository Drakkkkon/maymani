package kz.klik.game;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import org.json.JSONObject;

/**
 * Облако: вход и сохранение прогресса через Firebase (тот же проект money99774 и тот же аккаунт, что на сайтах),
 * а также проверка новой версии игры. Всё блокирующее: вызывать только из фонового потока.
 * Данные лежат там же, где у остальных сайтов: users/<uid>/apps/klik = { json, updatedAt, v }.
 */
final class Cloud {
    private Cloud() {}

    static final String API_KEY = "AIzaSyB27Rqisiz2OyavjImphW-M0PBg5hbIdiE";
    static final String DB = "https://money99774-default-rtdb.firebaseio.com";
    static final String APP = "klik";
    static final String UPDATE_URL = "https://drakkkkon.github.io/maymani/updates/klik.json";

    static final class Session {
        String email = "", uid = "", idToken = "", refreshToken = "";
        long expiresAt;
    }

    static final class Remote {
        String json; long updatedAt;
    }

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
            String url = "https://securetoken.googleapis.com/v1/token?key=" + API_KEY;
            JSONObject r = new JSONObject(request("POST", url, body, "application/x-www-form-urlencoded"));
            s.idToken = r.getString("id_token");
            s.refreshToken = r.optString("refresh_token", s.refreshToken);
            s.expiresAt = System.currentTimeMillis() + Long.parseLong(r.optString("expires_in", "3600")) * 1000L;
        } catch (CloudException ex) {
            if (ex.getMessage() != null && ex.getMessage().startsWith("Нет связи")) throw ex;
            throw new CloudException("Вход устарел. Войдите снова.", true);
        } catch (Exception ex) { throw new CloudException("Вход устарел. Войдите снова.", true); }
    }

    // ---------- данные ----------
    private static String path(Session s, String tail) {
        return DB + "/users/" + s.uid + "/apps/" + APP + tail + ".json?auth=" + s.idToken;
    }

    /** Сохранение из облака или null, если его там ещё нет. */
    static Remote read(Session s) throws CloudException {
        refreshIfNeeded(s);
        String t = request("GET", path(s, ""), null, null).trim();
        if (t.equals("null") || t.isEmpty()) return null;
        try {
            JSONObject o = new JSONObject(t);
            Remote r = new Remote();
            r.json = o.optString("json", "");
            r.updatedAt = o.optLong("updatedAt", 0);
            return r.json.isEmpty() ? null : r;
        } catch (Exception ex) { throw new CloudException("Сохранение в облаке повреждено.", false); }
    }

    /** Время последнего сохранения в облаке (0 — сохранения нет). */
    static long readUpdatedAt(Session s) throws CloudException {
        refreshIfNeeded(s);
        String t = request("GET", path(s, "/updatedAt"), null, null).trim();
        if (t.equals("null") || t.isEmpty()) return 0;
        try { return (long) Double.parseDouble(t); } catch (Exception ex) { return 0; }
    }

    static void write(Session s, String json, long updatedAt) throws CloudException {
        refreshIfNeeded(s);
        try {
            JSONObject b = new JSONObject();
            b.put("json", json); b.put("updatedAt", updatedAt); b.put("v", 1);
            request("PUT", path(s, ""), b.toString(), "application/json");
        } catch (CloudException ex) { throw ex; }
        catch (Exception ex) { throw new CloudException("Не удалось сохранить: " + ex.getMessage(), false); }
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
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setRequestMethod(method);
            c.setConnectTimeout(15000);
            c.setReadTimeout(20000);
            c.setRequestProperty("Accept", "application/json");
            if (body != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", contentType);
                OutputStream out = c.getOutputStream();
                out.write(body.getBytes("UTF-8"));
                out.close();
            }
            int code = c.getResponseCode();
            InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
            String text = in == null ? "" : readAll(in);
            if (code >= 400) throw new CloudException(friendly(text), false);
            return text;
        } catch (CloudException ex) { throw ex; }
        catch (java.io.IOException ex) { throw new CloudException("Нет связи с сервером. Проверьте интернет.", false); }
        finally { if (c != null) c.disconnect(); }
    }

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
        if (code.toLowerCase().contains("permission")) return "Нет доступа к облаку. Выйдите и войдите снова.";
        if (code.startsWith("MISSING_PASSWORD")) return "Введите пароль.";
        return "Ошибка сервера: " + (code.length() > 80 ? code.substring(0, 80) : code);
    }
}

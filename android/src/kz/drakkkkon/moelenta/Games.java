package kz.drakkkkon.moelenta;

import java.net.URLDecoder;
import java.net.URLEncoder;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Игры Steam и Epic Games. Идентификаторы записей те же, что в rss/feedlite.js. */
final class Games {
    private static final String EPIC_FREE =
            "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=ru&country=KZ&allowCountries=KZ";

    static boolean is(String url) {
        return url.startsWith("game:steam:") || url.startsWith("game:epic:") || url.equals("epic:free");
    }

    /** Адрес и тело запроса (null, если это обычный GET). */
    static String[] request(String url, String key, String id) throws Exception {
        if (url.startsWith("game:steam:"))
            return new String[]{"https://store.steampowered.com/api/appdetails?appids=" + URLEncoder.encode(url.substring(11), "UTF-8")
                    + "&cc=kz&l=russian&filters=basic,price_overview", null};
        if (url.startsWith("game:epic:") && !key.isEmpty() && !id.isEmpty())
            return new String[]{"https://api.isthereanydeal.com/games/prices/v3?country=KZ&key=" + URLEncoder.encode(key, "UTF-8"),
                    new JSONArray().put(id).toString()};
        return new String[]{EPIC_FREE, null};
    }

    static List<Feeds.Item> parse(String body, String url) throws Exception {
        List<Feeds.Item> out = new ArrayList<>();
        if (url.equals("epic:free")) {
            JSONArray list = elements(body);
            for (int i = 0; i < list.length(); i++) {
                JSONObject e = list.getJSONObject(i);
                String title = e.optString("title");
                JSONObject now = active(e);
                if (!isFree(e, now) || title.toLowerCase(Locale.ROOT).contains("mystery game")) continue;
                add(out, "free:" + e.optString("id") + ":" + now.getString("startDate"),
                        "🎁 Бесплатно в Epic Games: " + title, "https://store.epicgames.com/ru/free-games");
            }
            return out;
        }
        if (url.startsWith("game:steam:")) {
            String app = url.substring(11);
            JSONObject r = new JSONObject(body).getJSONObject(app);
            if (!r.optBoolean("success")) throw new Exception("нет игры");
            JSONObject d = r.getJSONObject("data");
            JSONObject p = d.optJSONObject("price_overview");
            String name = d.optString("name"), link = "https://store.steampowered.com/app/" + app + "/";
            if (d.optBoolean("is_free")) add(out, "steam:" + app + ":free", "🎮 " + name + ": бесплатная игра в Steam", link);
            else if (p == null) add(out, "steam:" + app + ":none", "🎮 " + name + ": в Steam пока нет цены", link);
            else {
                String price = money(p.getLong("final") / 100.0, p.optString("currency"));
                int cut = p.optInt("discount_percent");
                add(out, "steam:" + app + ":" + p.getLong("final") + ":" + p.getLong("initial"),
                        cut > 0 ? "🔥 " + name + ": скидка −" + cut + "% в Steam, " + price : "🎮 " + name + ": " + price + " в Steam", link);
            }
            return out;
        }
        String name = URLDecoder.decode(url.substring("game:epic:".length()).replace("+", "%2B"), "UTF-8");
        String search = "https://store.epicgames.com/ru/browse?q=" + URLEncoder.encode(name, "UTF-8");
        if (body.trim().startsWith("[")) {
            JSONArray found = new JSONArray(body);
            JSONArray deals = found.length() == 0 ? null : found.getJSONObject(0).optJSONArray("deals");
            for (int i = 0; deals != null && i < deals.length(); i++) {
                JSONObject x = deals.getJSONObject(i);
                if (!x.getJSONObject("shop").optString("name").toLowerCase(Locale.ROOT).contains("epic")) continue;
                double amount = x.getJSONObject("price").getDouble("amount");
                double regular = x.getJSONObject("regular").getDouble("amount");
                String price = money(amount, x.getJSONObject("price").optString("currency"));
                int cut = x.optInt("cut");
                add(out, "itad:" + number(amount) + ":" + number(regular),
                        amount == 0 ? "🎁 " + name + ": бесплатно в Epic Games"
                                : cut > 0 ? "🔥 " + name + ": скидка −" + cut + "% в Epic Games, " + price
                                : "🎮 " + name + ": " + price + " в Epic Games", x.optString("url", search));
                return out;
            }
            add(out, "itad:none", "🎮 " + name + ": в Epic Games сейчас нет цены", search);
            return out;
        }
        JSONArray list = elements(body);
        String want = norm(name);
        JSONObject game = null;
        for (int i = 0; i < list.length() && game == null; i++)
            if (norm(list.getJSONObject(i).optString("title")).equals(want)) game = list.getJSONObject(i);
        for (int i = 0; i < list.length() && game == null && want.length() > 4; i++)
            if (norm(list.getJSONObject(i).optString("title")).startsWith(want)) game = list.getJSONObject(i);
        if (game != null) {
            JSONObject now = active(game);
            JSONObject price = game.getJSONObject("price").getJSONObject("totalPrice");
            if (isFree(game, now)) {
                add(out, "free:" + game.optString("id") + ":" + now.getString("startDate"), "🎁 " + name + ": бесплатно в Epic Games", search);
                return out;
            }
            if (now != null && price.optLong("discountPrice") < price.optLong("originalPrice")) {
                add(out, "sale:" + game.optString("id") + ":" + now.getString("startDate"), "🔥 " + name + ": скидка в Epic Games, "
                        + money(price.optLong("discountPrice") / 100.0, price.optString("currencyCode")), search);
                return out;
            }
            JSONObject next = next(game);
            if (next != null && left(next) == 0) {
                add(out, "soon:" + game.optString("id") + ":" + next.getString("startDate"), "⏳ " + name + ": скоро бесплатно в Epic Games", search);
                return out;
            }
        }
        add(out, "none", "🎮 " + name + ": раздачи и акции в Epic Games пока не видно", search);
        return out;
    }

    private static void add(List<Feeds.Item> out, String id, String title, String link) {
        out.add(new Feeds.Item(id, title, link, ""));
    }

    private static JSONArray elements(String body) throws Exception {
        return new JSONObject(body).getJSONObject("data").getJSONObject("Catalog").getJSONObject("searchStore").getJSONArray("elements");
    }

    private static List<JSONObject> offers(JSONObject e, String kind) {
        List<JSONObject> out = new ArrayList<>();
        JSONObject p = e.optJSONObject("promotions");
        JSONArray groups = p == null ? null : p.optJSONArray(kind);
        for (int i = 0; groups != null && i < groups.length(); i++) {
            JSONArray offers = groups.optJSONObject(i).optJSONArray("promotionalOffers");
            for (int j = 0; offers != null && j < offers.length(); j++) out.add(offers.optJSONObject(j));
        }
        return out;
    }

    private static long time(JSONObject o, String field) {
        try {
            return Instant.parse(o.optString(field)).toEpochMilli();
        } catch (Exception e) {
            return 0;
        }
    }

    private static JSONObject active(JSONObject e) {
        long now = System.currentTimeMillis();
        for (JSONObject o : offers(e, "promotionalOffers"))
            if (time(o, "startDate") <= now && now < time(o, "endDate")) return o;
        return null;
    }

    private static JSONObject next(JSONObject e) {
        JSONObject best = null;
        for (JSONObject o : offers(e, "upcomingPromotionalOffers"))
            if (time(o, "startDate") > System.currentTimeMillis() && (best == null || time(o, "startDate") < time(best, "startDate"))) best = o;
        return best;
    }

    private static int left(JSONObject offer) {
        JSONObject s = offer.optJSONObject("discountSetting");
        return s == null ? -1 : s.optInt("discountPercentage", -1);
    }

    private static boolean isFree(JSONObject e, JSONObject now) {
        JSONObject price = e.optJSONObject("price");
        JSONObject total = price == null ? null : price.optJSONObject("totalPrice");
        return now != null && left(now) == 0 && total != null && total.optLong("discountPrice", -1) == 0;
    }

    private static String norm(String s) {
        return s.toLowerCase(Locale.ROOT).replace('ё', 'е').replaceAll("[^\\p{L}\\p{N}]+", "");
    }

    // так же, как число записывает JavaScript: без «.0» у целых
    private static String number(double v) {
        return v == Math.rint(v) ? String.valueOf((long) v) : String.valueOf(v);
    }

    private static String money(double value, String currency) {
        java.text.NumberFormat f = java.text.NumberFormat.getInstance(new Locale("ru"));
        f.setMaximumFractionDigits(2);
        return f.format(value) + " " + (currency.equals("KZT") ? "₸" : currency);
    }
}

package kz.drakkkkon.anlimited;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.*;
import android.net.Uri;
import android.os.Build;
import android.view.View;
import android.widget.RemoteViews;
import org.json.JSONArray;
import org.json.JSONObject;

public class WidgetProvider extends AppWidgetProvider {
    static final String TAB = "kz.drakkkkon.anlimited.TAB";
    static final String REFRESH = "kz.drakkkkon.anlimited.REFRESH";

    static String tab(Context c) {
        return c.getSharedPreferences("widget", 0).getString("tab", "games");
    }

    static void updateAll(Context c) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        int[] ids = m.getAppWidgetIds(new ComponentName(c, WidgetProvider.class));
        for (int id : ids) m.updateAppWidget(id, build(c, id));
        m.notifyAppWidgetViewDataChanged(ids, R.id.grid);
    }

    static RemoteViews build(Context c, int id) {
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget);
        boolean games = tab(c).equals("games");
        v.setInt(R.id.tab_games, "setBackgroundResource", games ? R.drawable.lime : R.drawable.none);
        v.setInt(R.id.tab_apps, "setBackgroundResource", games ? R.drawable.none : R.drawable.lime);
        v.setTextColor(R.id.tab_games, games ? 0xFF0C0E13 : 0xFFA7AFBD);
        v.setTextColor(R.id.tab_apps, games ? 0xFFA7AFBD : 0xFF0C0E13);
        v.setOnClickPendingIntent(R.id.tab_games, self(c, TAB, "games", 1));
        v.setOnClickPendingIntent(R.id.tab_apps, self(c, TAB, "apps", 2));
        v.setOnClickPendingIntent(R.id.refresh, self(c, REFRESH, "", 3));

        int here = 0, updates = 0;
        JSONObject first = null;
        JSONArray l = Store.apps(c);
        for (int i = 0; i < l.length(); i++) {
            JSONObject a = l.optJSONObject(i);
            if (a == null) continue;
            if (Store.installedCode(c, a.optString("pkg")) >= 0) here++;
            if (Store.hasUpdate(c, a)) { updates++; if (first == null) first = a; }
        }
        v.setTextViewText(R.id.subtitle, "на телефоне " + here + " из " + l.length() + (updates > 0 ? " · обновлений: " + updates : ""));
        v.setViewVisibility(R.id.update_card, first == null ? View.GONE : View.VISIBLE);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        if (first != null) {
            v.setTextViewText(R.id.update_name, first.optString("name") + " " + first.optString("version"));
            Intent u = new Intent(c, MainActivity.class).putExtra("install", first.optString("id"))
                    .setData(Uri.parse("anlimited://install/" + first.optString("id")));
            v.setOnClickPendingIntent(R.id.update_btn, PendingIntent.getActivity(c, 10, u, flags));
        }
        v.setOnClickPendingIntent(R.id.all, PendingIntent.getActivity(c, 11,
                new Intent(c, MainActivity.class).setData(Uri.parse("anlimited://all")), flags));

        Intent svc = new Intent(c, WidgetService.class);
        svc.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id);
        svc.setData(Uri.parse(svc.toUri(Intent.URI_INTENT_SCHEME)));
        v.setRemoteAdapter(R.id.grid, svc);
        v.setEmptyView(R.id.grid, R.id.empty);
        int mutable = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
        v.setPendingIntentTemplate(R.id.grid, PendingIntent.getActivity(c, 12, new Intent(c, OpenActivity.class), mutable));
        return v;
    }

    private static PendingIntent self(Context c, String action, String tab, int code) {
        Intent i = new Intent(c, WidgetProvider.class).setAction(action).putExtra("tab", tab);
        return PendingIntent.getBroadcast(c, code, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    @Override public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        updateAll(c);
        background(c);
    }

    private void background(Context c) {
        final PendingResult r = goAsync();
        final Context app = c.getApplicationContext();
        new Thread(() -> {
            try { Store.refresh(app); updateAll(app); } finally { r.finish(); }
        }).start();
    }

    @Override public void onReceive(Context c, Intent i) {
        String a = i.getAction();
        if (TAB.equals(a)) {
            c.getSharedPreferences("widget", 0).edit().putString("tab", "apps".equals(i.getStringExtra("tab")) ? "apps" : "games").apply();
            updateAll(c);
        } else if (REFRESH.equals(a)) {
            background(c);
        } else super.onReceive(c, i);
    }
}

package kz.drakkkkon.anlimited;

import android.content.Context;
import android.content.Intent;
import android.view.View;
import android.widget.RemoteViews;
import android.widget.RemoteViewsService;
import java.text.Collator;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

public class WidgetService extends RemoteViewsService {
    @Override public RemoteViewsFactory onGetViewFactory(Intent intent) {
        final Context c = getApplicationContext();
        return new RemoteViewsFactory() {
            List<JSONObject> items = new ArrayList<>();
            void load() {
                List<JSONObject> out = new ArrayList<>();
                String tab = WidgetProvider.tab(c);
                JSONArray l = Store.apps(c);
                for (int i = 0; i < l.length(); i++) {
                    JSONObject a = l.optJSONObject(i);
                    if (a != null && tab.equals(a.optString("kind")) && !"anlimited".equals(a.optString("id"))) out.add(a);
                }
                final Collator col = Collator.getInstance(new Locale("ru"));
                Collections.sort(out, (x, y) -> {
                    boolean ix = Store.installedCode(c, x.optString("pkg")) >= 0, iy = Store.installedCode(c, y.optString("pkg")) >= 0;
                    if (ix != iy) return ix ? -1 : 1;
                    return col.compare(x.optString("name"), y.optString("name"));
                });
                items = out;
            }
            public void onCreate() { load(); }
            public void onDataSetChanged() { load(); }
            public void onDestroy() {}
            public int getCount() { return items.size(); }
            public RemoteViews getViewAt(int pos) {
                List<JSONObject> list = items;
                if (pos < 0 || pos >= list.size()) return null;
                JSONObject a = list.get(pos);
                RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget_item);
                v.setTextViewText(R.id.name, a.optString("name"));
                v.setImageViewBitmap(R.id.icon, Store.icon(c, a));
                boolean here = Store.installedCode(c, a.optString("pkg")) >= 0;
                v.setInt(R.id.icon, "setImageAlpha", here ? 255 : 110);
                v.setViewVisibility(R.id.dot, Store.hasUpdate(c, a) ? View.VISIBLE : View.GONE);
                v.setOnClickFillInIntent(R.id.item, new Intent().putExtra("id", a.optString("id")));
                return v;
            }
            public RemoteViews getLoadingView() { return null; }
            public int getViewTypeCount() { return 1; }
            public long getItemId(int pos) { return pos; }
            public boolean hasStableIds() { return false; }
        };
    }
}

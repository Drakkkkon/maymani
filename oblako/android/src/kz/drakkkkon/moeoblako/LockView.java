package kz.drakkkkon.moeoblako;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Экран ввода 4-значного кода поверх приложения (обычные элементы Android, не веб-страница). */
final class LockView extends FrameLayout {
    interface Listener { void onCode(String code); void onCancel(); }

    private final TextView title, dots, msg;
    private final StringBuilder buf = new StringBuilder();
    private Listener listener;
    private boolean cancelable;
    private final TextView cancel;

    LockView(Context c) {
        super(c);
        setBackgroundColor(Color.parseColor("#0C0C0E"));
        setClickable(true);
        setFocusable(true);
        LinearLayout col = new LinearLayout(c);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER_HORIZONTAL);
        int p = dp(24);
        col.setPadding(p, dp(40), p, dp(24));
        addView(col, new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        title = text(c, 22, "#F1F4F9", true);
        col.addView(title, wrap());
        dots = text(c, 34, "#F1F4F9", false);
        dots.setLetterSpacing(0.3f);
        LinearLayout.LayoutParams dl = wrap();
        dl.topMargin = dp(28);
        col.addView(dots, dl);
        msg = text(c, 14, "#FFB4A9", false);
        msg.setMinHeight(dp(40));
        LinearLayout.LayoutParams ml = wrap();
        ml.topMargin = dp(8);
        col.addView(msg, ml);

        View sp = new View(c);
        col.addView(sp, new LinearLayout.LayoutParams(1, 0, 1f));

        String[][] rows = {{"1", "2", "3"}, {"4", "5", "6"}, {"7", "8", "9"}, {"", "0", "⌫"}};
        for (String[] r : rows) {
            LinearLayout row = new LinearLayout(c);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER);
            for (String k : r) {
                TextView b = text(c, 28, "#F1F4F9", false);
                b.setGravity(Gravity.CENTER);
                if (!k.isEmpty()) {
                    GradientDrawable g = new GradientDrawable();
                    g.setShape(GradientDrawable.OVAL);
                    g.setColor(Color.parseColor("#24252B"));
                    b.setBackground(g);
                    b.setContentDescription(k.equals("⌫") ? "Стереть" : k);
                    final String key = k;
                    b.setOnClickListener(new OnClickListener() { public void onClick(View v) { press(key); } });
                }
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(72), dp(72));
                lp.setMargins(dp(14), dp(7), dp(14), dp(7));
                row.addView(b, lp);
            }
            col.addView(row, wrap());
        }
        cancel = text(c, 16, "#8FB4FF", false);
        cancel.setText("Отмена");
        cancel.setPadding(dp(24), dp(14), dp(24), dp(6));
        cancel.setOnClickListener(new OnClickListener() { public void onClick(View v) { if (listener != null) listener.onCancel(); } });
        col.addView(cancel, wrap());
        render();
    }

    private TextView text(Context c, int sp, String color, boolean bold) {
        TextView t = new TextView(c);
        t.setTextSize(sp);
        t.setTextColor(Color.parseColor(color));
        t.setGravity(Gravity.CENTER);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private LinearLayout.LayoutParams wrap() {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    /** Показать экран: заголовок, можно ли отменить, кто получит введённый код. */
    void open(String heading, boolean canCancel, Listener l) {
        listener = l;
        cancelable = canCancel;
        title.setText(heading);
        msg.setText("");
        buf.setLength(0);
        cancel.setVisibility(canCancel ? VISIBLE : GONE);
        render();
        setVisibility(VISIBLE);
        bringToFront();
    }

    void message(String m) {
        msg.setText(m);
    }

    void reset() {
        buf.setLength(0);
        render();
    }

    private void press(String k) {
        if (k.equals("⌫")) { if (buf.length() > 0) buf.setLength(buf.length() - 1); render(); return; }
        if (buf.length() >= 4) return;
        buf.append(k);
        render();
        if (buf.length() == 4 && listener != null) {
            final String code = buf.toString();
            post(new Runnable() { public void run() { if (listener != null) listener.onCode(code); } });
        }
    }

    private void render() {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < 4; i++) s.append(i < buf.length() ? "●" : "○").append(i < 3 ? " " : "");
        dots.setText(s.toString());
    }
}

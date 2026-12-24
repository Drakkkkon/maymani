package kz.klik.game;

import android.content.Context;
import android.graphics.Rect;
import android.os.Bundle;
import android.view.MotionEvent;
import android.view.View;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityManager;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityNodeProvider;
import java.util.ArrayList;

/**
 * Доступность: рассказывает TalkBack и другим программам, какие кнопки и тексты нарисованы на Canvas.
 * Каждая кнопка GameView становится виртуальным элементом. Штатные средства Android, без библиотек. Пока такие программы выключены, ничего не делает.
 */
final class Access extends AccessibilityNodeProvider {
    private final GameView v;
    private final AccessibilityManager am;
    private ArrayList<GameView.Node> nodes = new ArrayList<>();
    private int focused = -1, hovered = -1, screen = -1;

    Access(GameView view, View head) {
        v = view;
        am = (AccessibilityManager) view.getContext().getSystemService(Context.ACCESSIBILITY_SERVICE);
        head.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
        v.setAccessibilityDelegate(new View.AccessibilityDelegate() {
            @Override public AccessibilityNodeProvider getAccessibilityNodeProvider(View host) { return Access.this; }
        });
        v.setOnHoverListener((x, e) -> hover(e));
        am.addAccessibilityStateChangeListener(on -> listen());
        listen();
    }

    private void listen() {
        boolean on = am.isEnabled();
        if (on == v.listen) return;
        v.listen = on; v.redraw();
        if (on) v.postDelayed(watch, 500);
    }

    /** Раз в полсекунды: если открылась другая страница или окно, программа чтения перечитает экран. */
    private final Runnable watch = new Runnable() { public void run() {
        if (!v.listen) return;
        if (screen != v.screenId()) { screen = v.screenId(); focused = -1; send(View.NO_ID, AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED); }
        v.postDelayed(this, 500);
    } };

    @Override public AccessibilityNodeInfo createAccessibilityNodeInfo(int id) {
        if (!v.listen) { v.listen = true; v.redraw(); v.postDelayed(watch, 500); }   // спросили раньше, чем пришло извещение о включении
        if (id == View.NO_ID) {
            AccessibilityNodeInfo n = AccessibilityNodeInfo.obtain(v);
            v.onInitializeAccessibilityNodeInfo(n);
            n.setClassName(View.class.getName());
            nodes = v.nodes();
            for (int i = 0; i < nodes.size(); i++) n.addChild(v, i);
            boolean f = v.canPage(true), b = v.canPage(false);
            n.setScrollable(f || b);
            if (f) n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_FORWARD);
            if (b) n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_BACKWARD);
            return n;
        }
        if (id < 0 || id >= nodes.size()) return null;
        GameView.Node q = nodes.get(id);
        AccessibilityNodeInfo n = AccessibilityNodeInfo.obtain(v, id);
        n.setPackageName(v.getContext().getPackageName());
        n.setParent(v);
        n.setClassName(q.click != null ? "android.widget.Button" : "android.widget.TextView");
        if (q.click != null) n.setContentDescription(q.text); else n.setText(q.text);
        Rect r = new Rect(Math.round(q.l), Math.round(q.t), Math.round(q.r), Math.round(q.b));
        n.setBoundsInParent(r);
        int[] at = new int[2]; v.getLocationOnScreen(at); r.offset(at[0], at[1]);
        n.setBoundsInScreen(r);
        n.setEnabled(true); n.setVisibleToUser(v.isShown()); n.setClickable(q.click != null);
        if (q.click != null) n.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_CLICK);
        n.setAccessibilityFocused(id == focused);
        n.addAction(id == focused ? AccessibilityNodeInfo.AccessibilityAction.ACTION_CLEAR_ACCESSIBILITY_FOCUS : AccessibilityNodeInfo.AccessibilityAction.ACTION_ACCESSIBILITY_FOCUS);
        return n;
    }

    @Override public boolean performAction(int id, int action, Bundle args) {
        if (id == View.NO_ID) {
            if (action == AccessibilityNodeInfo.ACTION_SCROLL_FORWARD || action == AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD) {
                boolean ok = v.page(action == AccessibilityNodeInfo.ACTION_SCROLL_FORWARD);
                if (ok) v.postDelayed(() -> send(View.NO_ID, AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED), 100);
                return ok;
            }
            return v.performAccessibilityAction(action, args);
        }
        if (id < 0 || id >= nodes.size()) return false;
        if (action == AccessibilityNodeInfo.ACTION_CLICK && nodes.get(id).click != null) {
            nodes.get(id).click.run();
            send(id, AccessibilityEvent.TYPE_VIEW_CLICKED);
            v.postDelayed(() -> send(View.NO_ID, AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED), 150);
            return true;
        }
        if (action == AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS) {
            focused = id; v.invalidate(); send(id, AccessibilityEvent.TYPE_VIEW_ACCESSIBILITY_FOCUSED); return true;
        }
        if (action == AccessibilityNodeInfo.ACTION_CLEAR_ACCESSIBILITY_FOCUS) {
            if (focused == id) focused = -1;
            send(id, AccessibilityEvent.TYPE_VIEW_ACCESSIBILITY_FOCUS_CLEARED); return true;
        }
        return false;
    }

    /** Изучение касанием: палец ведут по экрану, программа чтения называет то, что под ним. */
    private boolean hover(MotionEvent e) {
        if (!am.isTouchExplorationEnabled()) return false;
        int at = -1;
        if (e.getAction() != MotionEvent.ACTION_HOVER_EXIT) for (int i = nodes.size() - 1; i >= 0; i--) {
            GameView.Node n = nodes.get(i);
            if (e.getX() >= n.l && e.getX() <= n.r && e.getY() >= n.t && e.getY() <= n.b && (at < 0 || n.click != null)) { at = i; if (n.click != null) break; }
        }
        if (at != hovered) {
            if (hovered >= 0) send(hovered, AccessibilityEvent.TYPE_VIEW_HOVER_EXIT);
            hovered = at;
            if (at >= 0) send(at, AccessibilityEvent.TYPE_VIEW_HOVER_ENTER);
        }
        return at >= 0;
    }

    @SuppressWarnings("deprecation")
    private void send(int id, int type) {
        if (!am.isEnabled() || v.getParent() == null) return;
        AccessibilityEvent e = AccessibilityEvent.obtain(type);
        e.setPackageName(v.getContext().getPackageName());
        e.setClassName(View.class.getName());
        if (id == View.NO_ID) { e.setSource(v); e.setContentChangeTypes(AccessibilityEvent.CONTENT_CHANGE_TYPE_SUBTREE); }
        else { e.setSource(v, id); if (id < nodes.size()) e.getText().add(nodes.get(id).text); }
        v.getParent().requestSendAccessibilityEvent(v, e);
    }
}

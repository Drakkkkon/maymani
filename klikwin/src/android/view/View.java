package android.view;

/** Заменитель android.view.View: игра рисуется в обычной Swing-панели, а эта прослойка передаёт ей «перерисуй». */
public class View {
    public static final int LAYER_TYPE_HARDWARE = 2;
    public Runnable repaintHook;
    public java.util.function.LongConsumer delayedHook;
    public int vw = 360, vh = 640;

    public View(Object ctx) {}
    public void setLayerType(int a, Object b) {}
    public int getWidth() { return vw; }
    public int getHeight() { return vh; }
    public void invalidate() { if (repaintHook != null) repaintHook.run(); }
    public void postInvalidateDelayed(long ms) { if (delayedHook != null) delayedHook.accept(ms); }
    protected void onDraw(android.graphics.Canvas c) {}
    public boolean onTouchEvent(MotionEvent e) { return false; }
}

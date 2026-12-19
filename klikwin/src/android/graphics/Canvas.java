package android.graphics;

import java.awt.*;
import java.awt.geom.*;

/** Заменитель android.graphics.Canvas поверх Java2D. */
public class Canvas {
    public final Graphics2D g;
    private final java.util.ArrayDeque<Object[]> st = new java.util.ArrayDeque<>();
    private final int w, h;
    private final AffineTransform base;

    public Canvas(Graphics2D g, int w, int h) {
        this.g = g; this.w = w; this.h = h; this.base = g.getTransform();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS, RenderingHints.VALUE_FRACTIONALMETRICS_ON);
        g.setRenderingHint(RenderingHints.KEY_STROKE_CONTROL, RenderingHints.VALUE_STROKE_PURE);
    }

    public void save() { st.push(new Object[]{g.getTransform(), g.getClip()}); }
    public void restore() { Object[] o = st.pop(); g.setTransform((AffineTransform) o[0]); g.setClip((Shape) o[1]); }
    public void translate(float x, float y) { g.translate(x, y); }
    public void scale(float x, float y) { g.scale(x, y); }
    public void clipRect(float l, float t, float r, float b) { g.clip(new Rectangle2D.Float(l, t, r - l, b - t)); }

    public void drawColor(int c) {
        AffineTransform t = g.getTransform(); Shape cl = g.getClip();
        g.setTransform(base); g.setClip(null);
        g.setColor(new java.awt.Color(c, true)); g.fillRect(0, 0, w, h);
        g.setTransform(t); g.setClip(cl);
    }

    private void paint(Paint p) {
        g.setColor(new java.awt.Color(p.color, true));
        g.setStroke(new BasicStroke(p.stroke, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
    }
    private void draw(Shape s, Paint p) { paint(p); if (p.style == Paint.Style.FILL) g.fill(s); else g.draw(s); }

    public void drawRoundRect(RectF r, float rx, float ry, Paint p) { draw(new RoundRectangle2D.Float(r.left, r.top, r.right - r.left, r.bottom - r.top, rx * 2, ry * 2), p); }
    public void drawCircle(float x, float y, float r, Paint p) { draw(new Ellipse2D.Float(x - r, y - r, 2 * r, 2 * r), p); }
    public void drawLine(float a, float b, float c, float d, Paint p) { paint(p); g.draw(new Line2D.Float(a, b, c, d)); }
    public void drawPath(Path pa, Paint p) { draw(pa.p, p); }
    public void drawText(String s, float x, float y, Paint p) {
        paint(p); g.setFont(p.font());
        float w = p.measureText(s);
        float xx = p.align == Paint.Align.CENTER ? x - w / 2 : p.align == Paint.Align.RIGHT ? x - w : x;
        g.drawString(s, xx, y);
    }
}

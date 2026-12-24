package android.graphics;

/** Заменитель android.graphics.Paint. */
public class Paint {
    public static final int ANTI_ALIAS_FLAG = 1, SUBPIXEL_TEXT_FLAG = 2, HINTING_OFF = 0;
    public enum Style { FILL, STROKE }
    public enum Align { LEFT, CENTER, RIGHT }
    public enum Join { ROUND }
    public enum Cap { ROUND }

    public int color; public Style style = Style.FILL; public float stroke = 1, size = 12; public Align align = Align.LEFT;
    public Typeface tf = Typeface.create("", 0);

    public Paint(int f) {}
    public void setStyle(Style s) { style = s; }
    public void setColor(int c) { color = c; }
    public void setStrokeWidth(float w) { stroke = w; }
    public void setStrokeJoin(Join j) {}
    public void setStrokeCap(Cap c) {}
    public void setLetterSpacing(float l) {}
    public void setHinting(int h) {}
    public void setTextSize(float s) { size = s; }
    public void setTypeface(Typeface t) { tf = t; }
    public void setTextAlign(Align a) { align = a; }

    private static final java.awt.Font REG, BOLD;
    private static final String FAMILY;
    private static final float K = 0.92f;
    static {
        java.awt.Font r = null, b = null;
        try {
            r = java.awt.Font.createFont(java.awt.Font.TRUETYPE_FONT, Paint.class.getResourceAsStream("/fonts/Roboto-Regular.ttf"));
            b = java.awt.Font.createFont(java.awt.Font.TRUETYPE_FONT, Paint.class.getResourceAsStream("/fonts/Roboto-Bold.ttf"));
        } catch (Throwable ignored) { r = null; b = null; }
        REG = r; BOLD = b;
        FAMILY = java.awt.Font.SANS_SERIF;
    }
    private static final java.util.Map<Long, java.awt.Font> CACHE = new java.util.HashMap<>();

    /** Шрифт Roboto лежит внутри программы, чтобы на любом компьютере всё выглядело одинаково. */
    public java.awt.Font font() {
        long key = ((long) Float.floatToIntBits(size) << 1) | (tf.bold ? 1 : 0);
        java.awt.Font f = CACHE.get(key);
        if (f == null) {
            java.awt.Font base = tf.bold ? BOLD : REG;
            f = base != null ? base.deriveFont(size * K)
                    : new java.awt.Font(FAMILY, tf.bold ? java.awt.Font.BOLD : java.awt.Font.PLAIN, 1).deriveFont(size * K);
            CACHE.put(key, f);
        }
        return f;
    }

    private static final java.awt.font.FontRenderContext FRC =
            new java.awt.font.FontRenderContext(null, java.awt.RenderingHints.VALUE_TEXT_ANTIALIAS_ON, java.awt.RenderingHints.VALUE_FRACTIONALMETRICS_ON);
    public float measureText(String s) { return (float) font().getStringBounds(s, FRC).getWidth(); }
}

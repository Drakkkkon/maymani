package kz.klik.game;

import java.awt.*;
import java.awt.geom.*;
import java.util.HashMap;
import org.json.*;

/** Значки из дизайна «Тихий свет»: линейные значки разделов и «костяшки» с числом фигур. Геометрия лежит в icons.json, цвета считаются так же, как в дизайне. */
final class Icons {
    private Icons() {}

    private static final class Ic { int h; Path2D.Double[] lines; boolean[] fill; Path2D.Double[] tints; double[][] off; }
    private static final class Cn { int h; float rj, rjh; Path2D.Double[][] shapes; }
    private static final HashMap<String, Ic> ICONS = new HashMap<>();
    private static final HashMap<String, Cn> COUNTS = new HashMap<>();

    static {
        try (java.io.InputStream in = Icons.class.getResourceAsStream("/icons.json")) {
            JSONObject root = new JSONObject(new String(in.readAllBytes(), "UTF-8"));
            JSONObject ic = root.getJSONObject("icons");
            for (String k : ic.keySet()) {
                JSONObject o = ic.getJSONObject(k);
                Ic c = new Ic(); c.h = o.getInt("h");
                JSONArray ls = o.getJSONArray("lines");
                c.lines = new Path2D.Double[ls.length()]; c.fill = new boolean[ls.length()];
                for (int i = 0; i < ls.length(); i++) { c.lines[i] = SvgPath.parse(ls.getJSONArray(i).getString(0)); c.fill[i] = ls.getJSONArray(i).getInt(1) != 0; }
                JSONArray ts = o.getJSONArray("tints");
                c.tints = new Path2D.Double[ts.length()]; c.off = new double[ts.length()][2];
                for (int i = 0; i < ts.length(); i++) { JSONArray a = ts.getJSONArray(i); c.tints[i] = SvgPath.parse(a.getString(0)); c.off[i][0] = a.getDouble(1); c.off[i][1] = a.getDouble(2); }
                ICONS.put(k, c);
            }
            JSONObject cn = root.getJSONObject("counts");
            for (String k : cn.keySet()) {
                JSONObject o = cn.getJSONObject(k);
                Cn c = new Cn(); c.h = o.getInt("h"); c.rj = (float) o.getDouble("rj"); c.rjh = (float) o.getDouble("rjh");
                JSONArray ss = o.getJSONArray("shapes");
                c.shapes = new Path2D.Double[ss.length()][3];
                for (int i = 0; i < ss.length(); i++) for (int j = 0; j < 3; j++) c.shapes[i][j] = SvgPath.parse(ss.getJSONArray(i).getString(j));
                COUNTS.put(k, c);
            }
        } catch (Exception ex) { throw new RuntimeException("icons.json: " + ex, ex); }
        // два значка для окна программы: шестерёнка настроек и маленькое окно
        StringBuilder gear = new StringBuilder();
        for (int i = 0; i < 32; i++) {
            double a = Math.PI * 2 * i / 32 - Math.PI / 2 - Math.PI / 64, r = (i / 2) % 2 == 0 ? 12.5 : 9.6;
            gear.append(i == 0 ? "M" : "L").append(String.format(java.util.Locale.US, "%.2f %.2f", 16 + r * Math.cos(a), 16 + r * Math.sin(a)));
        }
        gear.append("Z");
        addExtra("settings", 215, new String[]{gear.toString(), "M20.5 16a4.5 4.5 0 1 0 -9 0a4.5 4.5 0 1 0 9 0Z"}, new boolean[]{false, false}, gear.toString());
        String win = "M10 4H22A3 3 0 0 1 25 7V25A3 3 0 0 1 22 28H10A3 3 0 0 1 7 25V7A3 3 0 0 1 10 4Z";
        addExtra("stats", 140, new String[]{"M6 26V15H11V26Z", "M13.5 26V6H18.5V26Z", "M21 26V11H26V26Z", "M4 28H28"}, new boolean[]{false, false, false, false}, "M13.5 26V6H18.5V26Z");
        addExtra("mini", 160, new String[]{win, "M7 10H25", "M13 24H19"}, new boolean[]{false, false, false}, win);
        String globe = "M5 16a11 11 0 1 0 22 0a11 11 0 1 0 -22 0Z";
        addExtra("world", 150, new String[]{globe, "M5 16H27", "M16 5C10 9 10 23 16 27C22 23 22 9 16 5Z"}, new boolean[]{false, false, false}, globe);
    }

    private static void addExtra(String kind, int h, String[] lines, boolean[] fill, String tint) {
        Ic c = new Ic(); c.h = h;
        c.lines = new Path2D.Double[lines.length]; c.fill = fill;
        for (int i = 0; i < lines.length; i++) c.lines[i] = SvgPath.parse(lines[i]);
        c.tints = new Path2D.Double[]{SvgPath.parse(tint)}; c.off = new double[][]{{2.5, 2.5}};
        ICONS.put(kind, c);
    }

    /** hsl(h s% l%) в обычный цвет. */
    static Color hsl(int h, int s, int l) {
        float sf = s / 100f, lf = l / 100f, c = (1 - Math.abs(2 * lf - 1)) * sf, hp = (h % 360) / 60f;
        float x = c * (1 - Math.abs(hp % 2 - 1)), r = 0, g = 0, b = 0;
        if (hp < 1) { r = c; g = x; } else if (hp < 2) { r = x; g = c; } else if (hp < 3) { g = c; b = x; }
        else if (hp < 4) { g = x; b = c; } else if (hp < 5) { r = x; b = c; } else { r = c; b = x; }
        float m = lf - c / 2;
        return new Color(clamp(r + m), clamp(g + m), clamp(b + m));
    }
    private static float clamp(float v) { return Math.max(0, Math.min(1, v)); }

    static boolean has(String kind) { return ICONS.containsKey(kind); }

    /** Линейный значок раздела (сетка 32×32) в квадрате size с верхним левым углом (x, y). */
    static void draw(Graphics2D g, String kind, double x, double y, double size, boolean dark) {
        Ic ic = ICONS.get(kind);
        if (ic == null) return;
        Color line = dark ? hsl(ic.h, 92, 72) : hsl(ic.h, 68, 40), tint = dark ? hsl(ic.h, 48, 28) : hsl(ic.h, 90, 86);
        AffineTransform old = g.getTransform(); Stroke os = g.getStroke();
        g.translate(x, y); g.scale(size / 32.0, size / 32.0);
        g.setColor(tint);
        for (int i = 0; i < ic.tints.length; i++) {
            AffineTransform t = g.getTransform();
            g.translate(ic.off[i][0], ic.off[i][1]); g.fill(ic.tints[i]); g.setTransform(t);
        }
        g.setColor(line);
        g.setStroke(new BasicStroke(2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
        for (int i = 0; i < ic.lines.length; i++) { if (ic.fill[i]) g.fill(ic.lines[i]); g.draw(ic.lines[i]); }
        g.setStroke(os); g.setTransform(old);
    }

    /** Костяшка: плитка с n фигурами (shape: dots, tri, sq, pent, hex, moon). */
    static void drawCount(Graphics2D g, String shape, int n, double x, double y, double size, boolean dark) {
        Cn c = COUNTS.get(shape + ":" + Math.max(1, Math.min(10, n)));
        if (c == null) return;
        int h = c.h;
        Color tile = dark ? hsl(h, 38, 20) : hsl(h, 85, 95), lip = dark ? hsl(h, 40, 12) : hsl(h, 55, 84);
        Color main = dark ? hsl(h, 85, 64) : hsl(h, 72, 50), sh = dark ? hsl(h, 70, 40) : hsl(h, 70, 35), hi = dark ? hsl(h, 95, 80) : hsl(h, 95, 76);
        AffineTransform old = g.getTransform(); Stroke os = g.getStroke();
        g.translate(x, y); g.scale(size / 40.0, size / 40.0);
        g.setColor(lip); g.fill(new RoundRectangle2D.Double(1, 3.2, 38, 35.8, 20, 20));
        g.setColor(tile); g.fill(new RoundRectangle2D.Double(1, 1, 38, 35.8, 20, 20));
        BasicStroke s1 = new BasicStroke(c.rj, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND), s2 = new BasicStroke(c.rjh, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND);
        for (Path2D.Double[] s : c.shapes) { g.setColor(sh); g.fill(s[1]); g.setStroke(s1); g.draw(s[1]); }
        for (Path2D.Double[] s : c.shapes) { g.setColor(main); g.fill(s[0]); g.setStroke(s1); g.draw(s[0]); }
        for (Path2D.Double[] s : c.shapes) { g.setColor(hi); g.fill(s[2]); g.setStroke(s2); g.draw(s[2]); }
        g.setStroke(os); g.setTransform(old);
    }
}

package kz.klik.game;

import java.awt.geom.*;
import java.util.regex.*;

/** Разбор путей в формате SVG (M L H V C S Q T A Z, большие и маленькие буквы) в Path2D: значки взяты из дизайна как есть. */
final class SvgPath {
    private SvgPath() {}
    private static final Pattern TOK = Pattern.compile("[MmLlHhVvCcSsQqTtAaZz]|-?\\d*\\.?\\d+(?:[eE][-+]?\\d+)?");

    static Path2D.Double parse(String d) {
        Path2D.Double p = new Path2D.Double();
        Matcher m = TOK.matcher(d);
        java.util.ArrayList<String> t = new java.util.ArrayList<>();
        while (m.find()) t.add(m.group());
        int i = 0; char cmd = 'M';
        double x = 0, y = 0, sx = 0, sy = 0, lcx = 0, lcy = 0; char prev = ' ';
        while (i < t.size()) {
            String s = t.get(i);
            if (Character.isLetter(s.charAt(0))) { cmd = s.charAt(0); i++; if (cmd == 'Z' || cmd == 'z') { p.closePath(); x = sx; y = sy; prev = 'Z'; continue; } }
            boolean rel = Character.isLowerCase(cmd);
            char c = Character.toUpperCase(cmd);
            switch (c) {
                case 'M': { double nx = num(t, i++), ny = num(t, i++); if (rel) { nx += x; ny += y; } p.moveTo(nx, ny); x = sx = nx; y = sy = ny; cmd = rel ? 'l' : 'L'; prev = 'M'; break; }
                case 'L': { double nx = num(t, i++), ny = num(t, i++); if (rel) { nx += x; ny += y; } p.lineTo(nx, ny); x = nx; y = ny; prev = 'L'; break; }
                case 'H': { double nx = num(t, i++); if (rel) nx += x; p.lineTo(nx, y); x = nx; prev = 'L'; break; }
                case 'V': { double ny = num(t, i++); if (rel) ny += y; p.lineTo(x, ny); y = ny; prev = 'L'; break; }
                case 'C': {
                    double x1 = num(t, i++), y1 = num(t, i++), x2 = num(t, i++), y2 = num(t, i++), nx = num(t, i++), ny = num(t, i++);
                    if (rel) { x1 += x; y1 += y; x2 += x; y2 += y; nx += x; ny += y; }
                    p.curveTo(x1, y1, x2, y2, nx, ny); lcx = x2; lcy = y2; x = nx; y = ny; prev = 'C'; break;
                }
                case 'S': {
                    double x2 = num(t, i++), y2 = num(t, i++), nx = num(t, i++), ny = num(t, i++);
                    if (rel) { x2 += x; y2 += y; nx += x; ny += y; }
                    double x1 = prev == 'C' ? 2 * x - lcx : x, y1 = prev == 'C' ? 2 * y - lcy : y;
                    p.curveTo(x1, y1, x2, y2, nx, ny); lcx = x2; lcy = y2; x = nx; y = ny; prev = 'C'; break;
                }
                case 'Q': {
                    double x1 = num(t, i++), y1 = num(t, i++), nx = num(t, i++), ny = num(t, i++);
                    if (rel) { x1 += x; y1 += y; nx += x; ny += y; }
                    p.quadTo(x1, y1, nx, ny); lcx = x1; lcy = y1; x = nx; y = ny; prev = 'Q'; break;
                }
                case 'T': {
                    double nx = num(t, i++), ny = num(t, i++);
                    if (rel) { nx += x; ny += y; }
                    double x1 = prev == 'Q' ? 2 * x - lcx : x, y1 = prev == 'Q' ? 2 * y - lcy : y;
                    p.quadTo(x1, y1, nx, ny); lcx = x1; lcy = y1; x = nx; y = ny; prev = 'Q'; break;
                }
                case 'A': {
                    double rx = num(t, i++), ry = num(t, i++), rot = num(t, i++);
                    boolean large = num(t, i++) != 0, sweep = num(t, i++) != 0;
                    double nx = num(t, i++), ny = num(t, i++);
                    if (rel) { nx += x; ny += y; }
                    arc(p, x, y, rx, ry, rot, large, sweep, nx, ny); x = nx; y = ny; prev = 'A'; break;
                }
                default: i++;
            }
        }
        return p;
    }

    private static double num(java.util.ArrayList<String> t, int i) { return i < t.size() ? Double.parseDouble(t.get(i)) : 0; }

    /** Дуга SVG (по двум концам) разбивается на кривые Безье. */
    private static void arc(Path2D.Double p, double x1, double y1, double rx, double ry, double deg, boolean large, boolean sweep, double x2, double y2) {
        if (x1 == x2 && y1 == y2) return;
        rx = Math.abs(rx); ry = Math.abs(ry);
        if (rx == 0 || ry == 0) { p.lineTo(x2, y2); return; }
        double phi = Math.toRadians(deg), cp = Math.cos(phi), sp = Math.sin(phi);
        double dx = (x1 - x2) / 2, dy = (y1 - y2) / 2;
        double x1p = cp * dx + sp * dy, y1p = -sp * dx + cp * dy;
        double lam = x1p * x1p / (rx * rx) + y1p * y1p / (ry * ry);
        if (lam > 1) { double s = Math.sqrt(lam); rx *= s; ry *= s; }
        double num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p;
        double den = rx * rx * y1p * y1p + ry * ry * x1p * x1p;
        double co = Math.sqrt(Math.max(0, num / den)) * (large == sweep ? -1 : 1);
        double cxp = co * rx * y1p / ry, cyp = -co * ry * x1p / rx;
        double cx = cp * cxp - sp * cyp + (x1 + x2) / 2, cy = sp * cxp + cp * cyp + (y1 + y2) / 2;
        double th1 = Math.atan2((y1p - cyp) / ry, (x1p - cxp) / rx);
        double th2 = Math.atan2((-y1p - cyp) / ry, (-x1p - cxp) / rx);
        double dth = th2 - th1;
        if (sweep && dth < 0) dth += 2 * Math.PI; else if (!sweep && dth > 0) dth -= 2 * Math.PI;
        int n = (int) Math.ceil(Math.abs(dth) / (Math.PI / 2) - 1e-9);
        double step = dth / n, k = 4.0 / 3.0 * Math.tan(step / 4);
        double a = th1;
        for (int j = 0; j < n; j++) {
            double a2 = a + step;
            double c1 = Math.cos(a), s1 = Math.sin(a), c2 = Math.cos(a2), s2 = Math.sin(a2);
            double[] q = {c1 - k * s1, s1 + k * c1, c2 + k * s2, s2 - k * c2, c2, s2};
            double[] o = new double[6];
            for (int m = 0; m < 6; m += 2) {
                double ex = q[m] * rx, ey = q[m + 1] * ry;
                o[m] = cp * ex - sp * ey + cx; o[m + 1] = sp * ex + cp * ey + cy;
            }
            p.curveTo(o[0], o[1], o[2], o[3], o[4], o[5]);
            a = a2;
        }
    }
}

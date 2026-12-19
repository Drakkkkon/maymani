package kz.klik.game;

import android.graphics.Canvas;
import android.view.MotionEvent;
import java.awt.*;
import java.awt.event.*;
import javax.swing.*;

/** Панель окна: рисует игру и превращает мышь в «касания» для GameView. */
final class GamePanel extends JPanel {
    private final GameView v;
    private final Timer frameTimer;

    GamePanel(final GameView v, final JPopupMenu menu) {
        this.v = v;
        setOpaque(true);
        setFocusable(true);
        frameTimer = new Timer(16, e -> repaint());
        frameTimer.setRepeats(false);
        v.repaintHook = this::repaint;
        v.delayedHook = ms -> { if (!frameTimer.isRunning()) { frameTimer.setInitialDelay((int) Math.max(1, ms)); frameTimer.start(); } };
        MouseAdapter ma = new MouseAdapter() {
            private void send(MouseEvent e, int action) {
                MotionEvent m = new MotionEvent(); m.a = action; m.x = e.getX(); m.y = e.getY();
                v.onTouchEvent(m);
            }
            @Override public void mousePressed(MouseEvent e) {
                requestFocusInWindow();
                if (e.isPopupTrigger()) { menu.show(GamePanel.this, e.getX(), e.getY()); return; }
                if (SwingUtilities.isLeftMouseButton(e)) send(e, MotionEvent.ACTION_DOWN);
            }
            @Override public void mouseDragged(MouseEvent e) { if (SwingUtilities.isLeftMouseButton(e)) send(e, MotionEvent.ACTION_MOVE); }
            @Override public void mouseReleased(MouseEvent e) {
                if (e.isPopupTrigger()) { menu.show(GamePanel.this, e.getX(), e.getY()); return; }
                if (SwingUtilities.isLeftMouseButton(e)) send(e, MotionEvent.ACTION_UP);
            }
            @Override public void mouseWheelMoved(MouseWheelEvent e) { v.wheel((float) (e.getPreciseWheelRotation() * 70)); }
        };
        addMouseListener(ma);
        addMouseMotionListener(ma);
        addMouseWheelListener(ma);
    }

    @Override protected void paintComponent(Graphics g0) {
        Graphics2D g = (Graphics2D) g0.create();
        try {
            v.vw = getWidth(); v.vh = getHeight();
            v.onDraw(new Canvas(g, getWidth(), getHeight()));
        } finally { g.dispose(); }
    }
}

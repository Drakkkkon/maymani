package kz.klik.game;

import java.io.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.sound.sampled.*;

/** Короткие звуки интерфейса: записи Kenney «Interface Sounds» (лицензия CC0), лежат внутри программы. */
final class Sfx {
    private static final String[] NAMES = {"sfx_nav", "sfx_tap", "sfx_buy", "sfx_switch", "sfx_open", "sfx_reward", "sfx_prestige", "sfx_error"};
    private final byte[][] data = new byte[NAMES.length][];
    private final AudioFormat[] fmt = new AudioFormat[NAMES.length];
    private final ExecutorService worker = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "sfx"); t.setDaemon(true); return t; });

    Sfx() throws Exception {
        int[] order = {GameView.S_NAV, GameView.S_TAP, GameView.S_BUY, GameView.S_SWITCH, GameView.S_OPEN, GameView.S_REWARD, GameView.S_PRESTIGE, GameView.S_ERROR};
        for (int i = 0; i < NAMES.length; i++) {
            try (InputStream in = Sfx.class.getResourceAsStream("/sfx/" + NAMES[i] + ".wav")) {
                if (in == null) continue;
                AudioInputStream ais = AudioSystem.getAudioInputStream(new BufferedInputStream(in));
                AudioFormat f = ais.getFormat();
                if (f.getEncoding() != AudioFormat.Encoding.PCM_SIGNED) {
                    AudioFormat pcm = new AudioFormat(AudioFormat.Encoding.PCM_SIGNED, f.getSampleRate(), 16, f.getChannels(), f.getChannels() * 2, f.getSampleRate(), false);
                    ais = AudioSystem.getAudioInputStream(pcm, ais); f = pcm;
                }
                data[order[i]] = ais.readAllBytes(); fmt[order[i]] = f;
            }
        }
    }

    void play(final int kind, final float volume) {
        if (kind < 0 || kind >= data.length || data[kind] == null) return;
        worker.execute(() -> {
            try {
                final Clip clip = AudioSystem.getClip();
                clip.open(fmt[kind], data[kind], 0, data[kind].length);
                if (clip.isControlSupported(FloatControl.Type.MASTER_GAIN)) {
                    FloatControl c = (FloatControl) clip.getControl(FloatControl.Type.MASTER_GAIN);
                    float db = (float) (20 * Math.log10(Math.max(0.0001, Math.min(1, volume))));
                    c.setValue(Math.max(c.getMinimum(), Math.min(c.getMaximum(), db)));
                }
                clip.addLineListener(ev -> { if (ev.getType() == LineEvent.Type.STOP) clip.close(); });
                clip.start();
            } catch (Exception ignored) { }
        });
    }

    void release() { worker.shutdownNow(); }
}

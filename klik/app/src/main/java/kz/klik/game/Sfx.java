package kz.klik.game;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.SoundPool;

/** Короткие звуки интерфейса: записи Kenney «Interface Sounds» (лицензия CC0) из res/raw. */
final class Sfx {
    private final SoundPool pool;
    private final int[] ids = new int[8];

    Sfx(Context c) {
        pool = new SoundPool.Builder().setMaxStreams(6)
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()).build();
        ids[GameView.S_NAV] = pool.load(c, R.raw.sfx_nav, 1);
        ids[GameView.S_TAP] = pool.load(c, R.raw.sfx_tap, 1);
        ids[GameView.S_BUY] = pool.load(c, R.raw.sfx_buy, 1);
        ids[GameView.S_SWITCH] = pool.load(c, R.raw.sfx_switch, 1);
        ids[GameView.S_OPEN] = pool.load(c, R.raw.sfx_open, 1);
        ids[GameView.S_REWARD] = pool.load(c, R.raw.sfx_reward, 1);
        ids[GameView.S_PRESTIGE] = pool.load(c, R.raw.sfx_prestige, 1);
        ids[GameView.S_ERROR] = pool.load(c, R.raw.sfx_error, 1);
    }

    void play(int kind, float volume) {
        if (kind < 0 || kind >= ids.length) return;
        pool.play(ids[kind], volume, volume, 1, 0, 1f);
    }

    void release() { pool.release(); }
}

package kz.drakkkkon.moeoblako;

import java.io.IOException;
import java.io.InputStream;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/** Поток байт, который наполняет JavaScript по мере скачивания файла из Telegram; WebView читает его как обычный ответ сервера. */
final class Pipe extends InputStream {
    static final byte[] END = new byte[0], FAIL = new byte[0];
    interface Closed { void run(int id); }

    final int id;
    final AtomicInteger pending = new AtomicInteger();
    private final LinkedBlockingQueue<byte[]> q = new LinkedBlockingQueue<>();
    private final Closed onClosed;
    private byte[] cur;
    private int pos;
    private boolean done;
    volatile boolean closed;

    Pipe(int id, Closed onClosed) {
        this.id = id;
        this.onClosed = onClosed;
    }

    void put(byte[] d) {
        if (closed) return;
        pending.addAndGet(d.length);
        q.add(d);
    }

    void finish(boolean ok) {
        q.add(ok ? END : FAIL);
    }

    @Override
    public int read() throws IOException {
        byte[] one = new byte[1];
        int n = read(one, 0, 1);
        return n < 0 ? -1 : one[0] & 0xff;
    }

    @Override
    public int read(byte[] b, int off, int len) throws IOException {
        if (done) return -1;
        try {
            while (cur == null || pos >= cur.length) {
                byte[] n = q.poll(90, TimeUnit.SECONDS);
                if (n == null) throw new IOException("нет данных из Telegram");
                if (n == FAIL) { done = true; throw new IOException("ошибка загрузки"); }
                if (n == END) { done = true; return -1; }
                cur = n;
                pos = 0;
                pending.addAndGet(-n.length);
            }
        } catch (InterruptedException e) {
            throw new IOException("прервано");
        }
        int k = Math.min(len, cur.length - pos);
        System.arraycopy(cur, pos, b, off, k);
        pos += k;
        return k;
    }

    @Override
    public void close() {
        if (closed) return;
        closed = true;
        q.clear();
        onClosed.run(id);
    }
}

package kz.drakkkkon.moeoblako;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

public class PipeTest {
    static int fail = 0;
    static void check(boolean c, String m) { if (!c) fail++; System.out.println((c ? "ок: " : "НЕТ: ") + m); }
    public static void main(String[] a) throws Exception {
        final AtomicInteger closedId = new AtomicInteger(-1);
        final Pipe p = new Pipe(7, new Pipe.Closed() { public void run(int id) { closedId.set(id); } });
        new Thread(new Runnable() { public void run() {
            try { Thread.sleep(150); } catch (Exception e) { }
            p.put(new byte[]{1, 2, 3}); p.put(new byte[]{4, 5}); p.finish(true);
        } }).start();
        byte[] buf = new byte[10];
        int n1 = p.read(buf, 0, 10), n2 = p.read(buf, n1, 10 - n1), n3 = p.read(buf, 0, 10);
        check(n1 == 3 && n2 == 2 && n3 == -1 && buf[0] == 1 && buf[4] == 5, "читает куски по мере поступления и завершает потоком -1");
        check(p.pending.get() == 0, "счётчик непрочитанных байт обнуляется");
        Pipe q = new Pipe(8, new Pipe.Closed() { public void run(int id) { closedId.set(id); } });
        q.put(new byte[]{9}); q.finish(false);
        check(q.read() == 9, "байт до сбоя доходит");
        try { q.read(); check(false, "сбой загрузки виден как ошибка чтения"); } catch (IOException e) { check(true, "сбой загрузки виден как ошибка чтения"); }
        Pipe r = new Pipe(9, new Pipe.Closed() { public void run(int id) { closedId.set(id); } });
        r.put(new byte[]{1}); r.close(); r.put(new byte[]{2});
        check(closedId.get() == 9 && r.closed && r.pending.get() == 1, "закрытие сообщает о себе (JS остановит скачивание) и новые данные не копятся");
        r.close();
        System.out.println(fail == 0 ? "ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ" : "ОШИБОК " + fail);
        System.exit(fail);
    }
}

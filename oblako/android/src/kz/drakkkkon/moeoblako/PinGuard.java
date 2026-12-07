package kz.drakkkkon.moeoblako;

import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

/**
 * Проверка 4-значного кода. Без зависимостей от Android, чтобы её можно было проверить обычными тестами.
 * Код хранится только как PBKDF2-хеш с солью (в зашифрованном хранилище), неверные попытки считаются и замедляются,
 * после десятой подряд данные входа стираются.
 */
final class PinGuard {
    interface Store { String get(String k); void put(String k, String v); void remove(String k); }
    interface Clock { long now(); }
    enum Result { OK, WRONG, LOCKED, WIPE }

    static final int MAX_FAILS = 10;
    private static final int ITER = 120_000;
    private static final long[] DELAY = {0, 0, 0, 0, 0, 30_000, 60_000, 120_000, 300_000, 900_000};

    private final Store store;
    private final Clock clock;

    PinGuard(Store store, Clock clock) {
        this.store = store;
        this.clock = clock;
    }

    boolean isSet() {
        String v = store.get("pin");
        return v != null && v.indexOf(':') > 0;
    }

    static boolean valid(String pin) {
        if (pin == null || pin.length() != 4) return false;
        for (int i = 0; i < 4; i++) if (pin.charAt(i) < '0' || pin.charAt(i) > '9') return false;
        return true;
    }

    void set(String pin) {
        if (!valid(pin)) throw new IllegalArgumentException("нужно 4 цифры");
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        store.put("pin", hex(salt) + ":" + hex(hash(pin, salt)));
        store.remove("fails");
        store.remove("until");
    }

    void clear() {
        store.remove("pin");
        store.remove("fails");
        store.remove("until");
    }

    /** Сколько миллисекунд ещё нельзя вводить код. */
    long lockedFor() {
        long until = num(store.get("until"));
        long left = until - clock.now();
        return left > 0 ? left : 0;
    }

    Result verify(String pin) {
        if (!isSet()) return Result.OK;
        if (lockedFor() > 0) return Result.LOCKED;
        String[] parts = store.get("pin").split(":");
        boolean ok = false;
        if (valid(pin) && parts.length == 2) {
            ok = MessageDigest.isEqual(unhex(parts[1]), hash(pin, unhex(parts[0])));
        }
        if (ok) {
            store.remove("fails");
            store.remove("until");
            return Result.OK;
        }
        int fails = (int) num(store.get("fails")) + 1;
        store.put("fails", String.valueOf(fails));
        if (fails >= MAX_FAILS) return Result.WIPE;
        long d = DELAY[Math.min(fails, DELAY.length - 1)];
        if (d > 0) store.put("until", String.valueOf(clock.now() + d));
        return Result.WRONG;
    }

    int triesLeft() {
        return Math.max(0, MAX_FAILS - (int) num(store.get("fails")));
    }

    private static long num(String s) {
        try { return s == null ? 0 : Long.parseLong(s); } catch (NumberFormatException e) { return 0; }
    }

    private static byte[] hash(String pin, byte[] salt) {
        try {
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(new PBEKeySpec(pin.toCharArray(), salt, ITER, 256)).getEncoded();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(String.format("%02x", x & 0xff));
        return s.toString();
    }

    private static byte[] unhex(String s) {
        byte[] b = new byte[s.length() / 2];
        for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16);
        return b;
    }
}

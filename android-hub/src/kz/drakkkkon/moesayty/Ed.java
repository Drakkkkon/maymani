package kz.drakkkkon.moesayty;

import java.math.BigInteger;
import java.security.MessageDigest;

/** Проверка подписи Ed25519 (RFC 8032). Своя, потому что в Android 12 её ещё нет. Секретов здесь нет: только проверка. */
final class Ed {
    private static final BigInteger P = BigInteger.ONE.shiftLeft(255).subtract(BigInteger.valueOf(19));
    private static final BigInteger L = BigInteger.ONE.shiftLeft(252).add(new BigInteger("27742317777372353535851937790883648493"));
    private static final BigInteger D = BigInteger.valueOf(-121665).multiply(BigInteger.valueOf(121666).modInverse(P)).mod(P);
    private static final BigInteger I = BigInteger.valueOf(2).modPow(P.subtract(BigInteger.ONE).shiftRight(2), P);
    private static final BigInteger[] B = point(BigInteger.valueOf(4).multiply(BigInteger.valueOf(5).modInverse(P)).mod(P), false);

    private Ed() {}

    static boolean verify(byte[] key, byte[] message, byte[] sig) {
        try {
            if (key.length != 32 || sig.length != 64) return false;
            byte[] r = java.util.Arrays.copyOf(sig, 32), s = java.util.Arrays.copyOfRange(sig, 32, 64);
            BigInteger k = number(s);
            if (k.compareTo(L) >= 0) return false;
            BigInteger[] a = decode(key), rp = decode(r);
            if (a == null || rp == null) return false;
            MessageDigest md = MessageDigest.getInstance("SHA-512");
            md.update(r);
            md.update(key);
            BigInteger h = number(md.digest(message)).mod(L);
            BigInteger[] left = times(B, k), right = plus(rp, times(a, h));
            return left[0].multiply(right[2]).subtract(right[0].multiply(left[2])).mod(P).signum() == 0
                    && left[1].multiply(right[2]).subtract(right[1].multiply(left[2])).mod(P).signum() == 0;
        } catch (Exception e) {
            return false;
        }
    }

    private static BigInteger number(byte[] little) {
        byte[] b = new byte[little.length];
        for (int i = 0; i < b.length; i++) b[i] = little[b.length - 1 - i];
        return new BigInteger(1, b);
    }

    private static BigInteger[] decode(byte[] b) {
        byte[] c = b.clone();
        boolean odd = (c[31] & 0x80) != 0;
        c[31] &= 0x7f;
        BigInteger y = number(c);
        return y.compareTo(P) >= 0 ? null : point(y, odd);
    }

    /** Точка по y: x² = (y² − 1) / (d·y² + 1). */
    private static BigInteger[] point(BigInteger y, boolean odd) {
        BigInteger yy = y.multiply(y).mod(P);
        BigInteger xx = yy.subtract(BigInteger.ONE).multiply(D.multiply(yy).add(BigInteger.ONE).modInverse(P)).mod(P);
        BigInteger x = xx.modPow(P.add(BigInteger.valueOf(3)).shiftRight(3), P);
        if (x.multiply(x).subtract(xx).mod(P).signum() != 0) x = x.multiply(I).mod(P);
        if (x.multiply(x).subtract(xx).mod(P).signum() != 0) return null;
        if (x.signum() == 0 && odd) return null;
        if (x.testBit(0) != odd) x = P.subtract(x);
        return new BigInteger[]{x, y, BigInteger.ONE, x.multiply(y).mod(P)};
    }

    private static BigInteger[] plus(BigInteger[] p, BigInteger[] q) {
        BigInteger a = p[1].subtract(p[0]).multiply(q[1].subtract(q[0])).mod(P);
        BigInteger b = p[1].add(p[0]).multiply(q[1].add(q[0])).mod(P);
        BigInteger c = p[3].multiply(D).shiftLeft(1).multiply(q[3]).mod(P);
        BigInteger d = p[2].shiftLeft(1).multiply(q[2]).mod(P);
        BigInteger e = b.subtract(a), f = d.subtract(c), g = d.add(c), h = b.add(a);
        return new BigInteger[]{e.multiply(f).mod(P), g.multiply(h).mod(P), f.multiply(g).mod(P), e.multiply(h).mod(P)};
    }

    private static BigInteger[] times(BigInteger[] p, BigInteger n) {
        BigInteger[] r = {BigInteger.ZERO, BigInteger.ONE, BigInteger.ONE, BigInteger.ZERO};
        for (int i = n.bitLength() - 1; i >= 0; i--) {
            r = plus(r, r);
            if (n.testBit(i)) r = plus(r, p);
        }
        return r;
    }
}

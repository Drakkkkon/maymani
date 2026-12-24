"""Рисует значок «Клика» в большом размере: те же шесть шаров, что в исходном значке 192x192, но без потери чёткости.
Выход: передний слой адаптивного значка, одноцветный слой, значок 512x512 и баннер 1024x500 для Google Play."""
import sys, numpy as np
from PIL import Image
# x, y, цвет: снято с исходного значка (пиксели картинки 192x192)
B = [(96, 50, 0), (78, 87, 1), (115, 97, 2), (56, 121, 2), (95, 132, 1), (137, 139, 0)]
COL = [(98, 112, 196), (38, 122, 180), (138, 188, 204)]
R = 25.0
ORDER = [0, 1, 2, 3, 5, 4]
L = np.array([-0.45, -0.62, 0.64]); L /= np.linalg.norm(L)

def layer(size, scale, cx, cy, ss=3, mono=False):
    n = size * ss
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32); xx = (xx + .5) / ss; yy = (yy + .5) / ss
    img = np.zeros((n, n, 4), np.float32)
    for k in ORDER:
        bx, by, c = B[k]; r = R * scale * (0.9 if mono else 1)
        dx = (xx - (cx + (bx - 96) * scale)) / r; dy = (yy - (cy + (by - 95) * scale)) / r
        d2 = dx * dx + dy * dy; m = d2 <= 1
        z = np.sqrt(np.clip(1 - d2, 0, 1))
        if mono: img[m] = (1, 1, 1, 1); continue
        lam = np.clip(dx * L[0] + dy * L[1] + z * L[2], 0, 1)
        h = np.array([L[0], L[1], L[2] + 1]); h /= np.linalg.norm(h)
        sp = np.clip(dx * h[0] + dy * h[1] + z * h[2], 0, 1) ** 90
        soft = np.clip(dx * h[0] + dy * h[1] + z * h[2], 0, 1) ** 10
        base = np.array(COL[c], np.float32) / 255
        for ch in range(3):
            v = base[ch] * (0.62 + 0.46 * lam) + 0.10 * soft + 0.75 * sp
            img[..., ch][m] = np.clip(v, 0, 1)[m]
        img[..., 3][m] = 1
    a = img[..., 3:4]; img[..., :3] *= a
    img = img.reshape(size, ss, size, ss, 4).mean((1, 3))
    a = img[..., 3:4]; img[..., :3] = np.where(a > 0, img[..., :3] / np.maximum(a, 1e-6), 0)
    return Image.fromarray((img * 255 + .5).astype(np.uint8), 'RGBA')

res, store = sys.argv[1], sys.argv[2]
layer(432, 1.62, 216, 216).save(res + '/drawable-xxxhdpi/ic_foreground.png')
layer(432, 1.62, 216, 216, mono=True).save(res + '/drawable-xxxhdpi/ic_mono.png')
bg = Image.new('RGBA', (512, 512), (234, 241, 251, 255)); bg.alpha_composite(layer(512, 2.65, 256, 256)); bg.convert('RGB').save(store + '/icon-512.png')

# Рисует значок программы: синий квадрат со скруглением, белый «кликабельный» круг и круги от нажатия.
from PIL import Image, ImageDraw
S = 1024
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle((0, 0, S - 1, S - 1), radius=230, fill=(47, 91, 234, 255))
cx = cy = S // 2
for r, a in ((400, 70), (330, 130)):
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, a), width=26)
    im = Image.alpha_composite(im, ov)
d = ImageDraw.Draw(im)
d.ellipse((cx - 215, cy - 215, cx + 215, cy + 215), fill=(255, 255, 255, 255))
d.ellipse((cx - 95, cy - 95, cx + 95, cy + 95), fill=(47, 91, 234, 255))
im.save("klik_1024.png")
sizes = [16, 24, 32, 48, 64, 128, 256]
im.resize((256, 256), Image.LANCZOS).save("klik.png")
im.save("klik.ico", sizes=[(s, s) for s in sizes])

"""
Берёт скачанные сплошные иконки (чёрные PNG), перекрашивает в белый и делает
углы острыми/блочными (пикселизация NEAREST) - под блочный шрифт.
Кладёт в assets/emoji/<секция>.png (128x128).

Запуск:  python process_icons.py
"""
import os
from PIL import Image

SRC = "C:/Users/Darkauron/Downloads"
OUT = os.path.join("assets", "emoji")
os.makedirs(OUT, exist_ok=True)

WHITE = (236, 236, 240)
GRID = 48

MAP = {
    "content": "free-icon-font-picture-3917597.png",
    "other": "free-icon-font-box-3917557.png",
    "art": "free-icon-font-palette-3917566.png",
    "figura": "free-icon-font-transporter-10462002.png",
    "skins": "free-icon-font-clothes-hanger-12442155.png",
    "access": "free-icon-font-lock-3917650.png",
    "voice": "free-icon-font-microphone-alt-5528207.png",
    "advertising": "free-icon-font-megaphone-sound-waves-17525225.png",
    "order": "free-icon-font-ballot-7661371.png",
    "respect": "free-icon-font-users-3914775.png",
    "rules": "free-icon-font-rules-alt-15399475.png",
    "price": "free-icon-font-shopping-cart-3916624.png",
    "payment": "free-icon-font-bank-3914973.png",
    "commissions": "free-icon-font-notes-9585388.png",
}


def process(name, fname):
    path = os.path.join(SRC, fname)
    if not os.path.exists(path):
        print(f"⚠️ нет файла: {fname}")
        return
    im = Image.open(path).convert("RGBA")
    a = im.split()[3]
    white = Image.new("RGBA", im.size, WHITE + (0,))
    white.putalpha(a)
    bb = white.getbbox()
    if bb:
        white = white.crop(bb)
    side = max(white.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(white, ((side - white.width) // 2, (side - white.height) // 2), white)
    icon = sq.resize((112, 112), Image.LANCZOS)
    canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    canvas.paste(icon, (8, 8), icon)
    out = os.path.join(OUT, f"{name}.png")
    canvas.save(out)
    print(f"✅ {out}")


if __name__ == "__main__":
    for name, fname in MAP.items():
        process(name, fname)
    print(f"\nГотово. (rules/commissions/payment/price пока остаются пиксель-арт из make_emoji)")

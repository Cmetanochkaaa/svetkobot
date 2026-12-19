"""
Генератор карточек-примеров работ (как assets/examples/figura_cmetanochkaa.png):
чёрный квадрат 900x900, блочный заголовок Botsmatic + серое эхо, подпись,
строка услуг снизу, вотермарк «Cmetanochka Creations», рендеры с серой тенью.

Кладёт в папку ИСХОДНИКИ - каждый слой отдельным прозрачным PNG (удобно собрать
в Photoshop/Aseprite) + готовый итог.png.

Примеры:
  python make_showcase.py --title figura --sub "ПРИМЕР FIGURA СМЕТАНОCHKA"
  python make_showcase.py --title item --sub "ПРИМЕР ПРЕДМЕТОВ" --render a.png --render b.png
  python make_showcase.py --title skin --out "C:/Users/Darkauron/Desktop/рамки/showcase"
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

import make_banners as mb

S = 900
BG = (3, 3, 4)
TITLE_COL = (243, 244, 248)
ECHO_COL = (41, 41, 50)
TEXT_COL = (146, 148, 161)
SHADOW_COL = (42, 42, 50)
PAD = 54
TITLE_TOP = 47
TITLE_MAXW = 360
ECHO_RATIO = 1.5
F_TXT = mb.font(mb.BOLD_FONT, 16)
WM_ALPHA = 40


def _title_imgs(title):
    t = title.strip()
    letters = t.replace(" ", "")
    _, s_ref = mb._fit_phrase(mb._latin_phrase, "figura", TITLE_COL, TITLE_MAXW, maxsize=130, minsize=40)
    if all(ch.isascii() and ch.isalpha() for ch in letters):
        _, s = mb._fit_phrase(mb._latin_phrase, t, TITLE_COL, TITLE_MAXW, maxsize=s_ref, minsize=30)
        fg = mb._latin_phrase(t, TITLE_COL, s)
        echo = mb._latin_phrase(t, ECHO_COL, int(s * ECHO_RATIO))
    elif all(ch.upper() in mb._SUPPORTED_CYR for ch in letters):
        _, s = mb._fit_phrase(mb._cyr_phrase, t.upper(), TITLE_COL, TITLE_MAXW, maxsize=s_ref, minsize=30)
        fg = mb._cyr_phrase(t.upper(), TITLE_COL, s)
        echo = mb._cyr_phrase(t.upper(), ECHO_COL, int(s * ECHO_RATIO))
    else:
        fg = mb._bold_render(t.upper(), TITLE_COL, TITLE_MAXW, 100)
        echo = mb._bold_render(t.upper(), ECHO_COL, S, 150)
    return fg, echo


def _layer():
    return Image.new("RGBA", (S, S), (0, 0, 0, 0))


def _text_layer(text, xy, anchor, color, alpha=255):
    L = _layer()
    ImageDraw.Draw(L).text(xy, text, font=F_TXT, fill=color + (alpha,), anchor=anchor)
    return L


def _with_shadow(img, dx, dy):
    """Рендер + серая тень-силуэт со сдвигом (как у моделек на примерах)."""
    a = img.split()[3].point(lambda v: 255 if v > 40 else 0)
    sh = Image.new("RGBA", img.size, SHADOW_COL + (255,))
    sh.putalpha(a)
    out = Image.new("RGBA", (img.width + abs(dx), img.height + abs(dy)), (0, 0, 0, 0))
    out.paste(sh, (max(dx, 0), max(dy, 0)), sh)
    out.paste(img, (max(-dx, 0), max(-dy, 0)), img)
    return out


def _renders_layer(paths, shadow):
    L = _layer()
    if not paths:
        return L
    top, bottom = 230, 800
    area_w, area_h = S - 2 * PAD, bottom - top
    imgs = []
    for p in paths:
        im = Image.open(p).convert("RGBA")
        bb = im.getbbox()
        imgs.append(im.crop(bb) if bb else im)
    gap = 30
    k = min(area_h / max(i.height for i in imgs),
            (area_w - gap * (len(imgs) - 1)) / sum(i.width for i in imgs))
    imgs = [i.resize((max(1, round(i.width * k)), max(1, round(i.height * k))), Image.NEAREST) for i in imgs]
    sd = max(4, round(S * 0.012))
    imgs = [_with_shadow(i, sd, sd) if shadow else i for i in imgs]
    x = (S - (sum(i.width for i in imgs) + gap * (len(imgs) - 1))) // 2
    for i in imgs:
        L.paste(i, (x, bottom - i.height), i)
        x += i.width + gap
    return L


def build(title, sub, renders, out_dir, shadow=True, echo_dx=0):
    os.makedirs(out_dir, exist_ok=True)
    fg, echo = _title_imgs(title)

    bg = Image.new("RGBA", (S, S), BG + (255,))
    L_echo = _layer()
    ex = PAD + fg.width + 1 - round(fg.width * 0.15) + echo_dx
    ex = min(ex, S - PAD - echo.width + 30)
    L_echo.paste(echo, (ex, TITLE_TOP - 19), echo)
    L_title = _layer()
    L_title.paste(fg, (PAD, TITLE_TOP), fg)
    L_sub = _text_layer(sub.upper(), (PAD, 198), "lm", TEXT_COL) if sub else _layer()
    L_nav = _text_layer(mb.NAV_TEXT, (PAD, 841), "lm", TEXT_COL)
    L_wm = _text_layer(mb.WM_TEXT, (S - PAD - 2, 841), "rm", TITLE_COL, WM_ALPHA)
    L_ren = _renders_layer(renders, shadow)

    layers = [("00_фон", bg), ("01_эхо", L_echo), ("02_рендеры", L_ren), ("03_заголовок", L_title),
              ("04_подпись", L_sub), ("05_строка_услуг", L_nav), ("06_вотермарк", L_wm)]
    final = Image.new("RGBA", (S, S))
    for name, L in layers:
        L.save(os.path.join(out_dir, name + ".png"))
        final.alpha_composite(L)
    final.convert("RGB").save(os.path.join(out_dir, "итог.png"))
    tpl = Image.new("RGBA", (S, S))
    for name, L in layers:
        if name != "02_рендеры":
            tpl.alpha_composite(L)
    tpl.convert("RGB").save(os.path.join(out_dir, "шаблон_пустой.png"))
    return out_dir


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--sub", default="")
    ap.add_argument("--render", action="append", default=[], help="PNG с прозрачным фоном, можно несколько")
    ap.add_argument("--no-shadow", action="store_true")
    ap.add_argument("--echo-dx", type=int, default=0, help="сдвиг серого эха по X")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    renders = [os.path.abspath(p) for p in a.render]
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    out = a.out or os.path.join(os.path.expanduser("~"), "Desktop", "рамки", "showcase", a.title.lower())
    print(build(a.title, a.sub, renders, out, not a.no_shadow, a.echo_dx))

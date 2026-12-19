"""
Генератор баннеров-шапок: чистая чёткая типографика (без пикселизации),
чёрный фон, крупный жирный заголовок English-first, логотип, строка услуг,
тонкая акцентная линия и русский подзаголовок. Аккуратная композиция.
Результат: assets/banner_*.png

Запуск:  python make_banners.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

ASSETS = "assets"
os.makedirs(ASSETS, exist_ok=True)

W, H = 1280, 400
BG = (10, 10, 12)
TITLE_COL = (243, 244, 248)
SUB_COL = (152, 154, 164)
NAV_COL = (120, 122, 132)
LOGO_COL = (238, 239, 244)
ACCENT = (235, 236, 242)
PAD = 76

LOGO_TEXT = "cmetanochka."
NAV_TEXT = "SKINS  •  FIGURA  •  ART  •  MODELS  •  MODS"
NAV_TEXT_RU = "СКИНЫ  •  FIGURA  •  АРТ  •  МОДЕЛИ  •  МОДЫ"

BANNERS = {
    "orders":   ("COMMISSIONS", "Place your order"),
    "orders_ru": ("ЗАКАЗЫ",     "Приём заказов"),
    "rules_en": ("RULES",       "Server rules"),
    "rules_ru": ("RULES",       "Правила сервера"),
    "welcome":  ("WELCOME",     "Welcome to the studio"),
    "welcome_ru": ("ПРИВЕТ", "Добро пожаловать"),
    "prices":   ("PRICE",       "Service prices"),
    "prices_ru": ("ЦЕНЫ",       "Цены на услуги"),
    "news_en":  ("ANNOUNCEMENTS", "News & updates"),
    "news_ru":  ("ОБЪЯВЛЕНИЯ",  "Новости и апдейты"),
}

TITLE_FONT = "assets/fonts/BotsmaticDemo-MXOr.ttf"


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


_HERE = os.path.dirname(os.path.abspath(__file__))
_BOLD_CANDIDATES = [
    os.path.join(_HERE, "assets", "fonts", "arialbd.ttf"),
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]
BOLD_FONT = next((p for p in _BOLD_CANDIDATES if os.path.exists(p)), _BOLD_CANDIDATES[0])

F_SUB = font(BOLD_FONT, 24)
F_NAV = font(BOLD_FONT, 23)
F_LOGO = font(BOLD_FONT, 30)
WM_TEXT = "Cmetanochka Creations"
WM_ALPHA = 22
_m = ImageDraw.Draw(Image.new("RGB", (10, 10)))


def _watermark(img):
    """Почти прозрачная подпись бренда шрифтом nav-строчки в правом верхнем углу."""
    try:
        wf = F_NAV
        bb = _m.textbbox((0, 0), WM_TEXT, font=wf)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        tmp = Image.new("RGBA", (w + 6, h + 6), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((-bb[0] + 3, -bb[1] + 3), WM_TEXT, font=wf, fill=TITLE_COL + (255,))
        a = tmp.split()[3].point(lambda v: int(v * WM_ALPHA / 255))
        tmp.putalpha(a)
        img.paste(tmp, (W - PAD - tmp.width + 3, 44), tmp)
    except Exception:
        pass


def fit_title_font(text, maxw, maxsize=160, minsize=80):
    size = maxsize
    while size > minsize:
        f = font(TITLE_FONT, size)
        if _m.textbbox((0, 0), text, font=f)[2] <= maxw:
            return f
        size -= 4
    return font(TITLE_FONT, minsize)


def render_word(text, f_font, color, spacing):
    """Рендерит слово так, чтобы ВСЕ буквы были одной высоты: у Botsmatic круглые
    буквы (o,s,c) ниже прямых - берём истинную высоту через порог (без сглаживания)
    и масштабируем каждую букву к единой высоте."""
    sz = f_font.size
    glyphs = []
    for ch in text:
        c = Image.new("RGBA", (sz * 3, sz * 3), (0, 0, 0, 0))
        ImageDraw.Draw(c).text((sz, sz), ch, font=f_font, fill=color + (255,))
        a = c.split()[3].point(lambda v: 255 if v > 128 else 0)
        solid = Image.new("RGBA", c.size, color + (0,))
        solid.putalpha(a)
        bb = solid.getbbox()
        glyphs.append(solid.crop(bb) if bb else Image.new("RGBA", (sz // 3, 1), (0, 0, 0, 0)))
    target = max(g.height for g in glyphs)
    scaled = []
    for g in glyphs:
        if g.height > 1 and g.height != target:
            nw = max(1, round(g.width * target / g.height))
            g = g.resize((nw, target), Image.NEAREST)
        scaled.append(g)
    total = sum(g.width for g in scaled) + spacing * (len(scaled) - 1)
    out = Image.new("RGBA", (max(1, total), target), (0, 0, 0, 0))
    x = 0
    for g in scaled:
        out.paste(g, (x, 0), g)
        x += g.width + spacing
    return out


CYR_MAP = {"П": "n", "Р": "p", "А": "a", "В": "b", "О": "o", "Е": "e",
           "Т": "t", "С": "c", "К": "k", "М": "m", "Н": "h", "Х": "x", "Ё": "e"}
_U_ART = [
    "111100001111",
    "111100001111",
    "111100001111",
    "111100001111",
    "111100001111",
    "111100001111",
    "111100001111",
    "111100001111",
    "111111111111",
    "111111111111",
    "111111111111",
    "000000001111",
    "000000001111",
    "000000001111",
    "000000001111",
    "111111111111",
    "111111111111",
    "111111111111",
    "111111111111",
    "111111111111",
]


def _cyr_word(word, size, color):
    """Собирает кириллическое слово: похожие буквы - из глифов Botsmatic,
    И, Л, З, Д, Й, У - рисует вручную той же толщиной штриха."""
    fnt = font(TITLE_FONT, size)
    fill = color + (255,)

    def glyph(ch):
        c = Image.new("RGBA", (size * 3, size * 3), (0, 0, 0, 0))
        ImageDraw.Draw(c).text((size, size), ch, font=fnt, fill=fill)
        a = c.split()[3].point(lambda v: 255 if v > 128 else 0)
        s = Image.new("RGBA", c.size, color + (0,)); s.putalpha(a)
        bb = s.getbbox()
        return s.crop(bb) if bb else Image.new("RGBA", (size // 3, 1), (0, 0, 0, 0))

    ref = glyph("n"); Hh = ref.height

    def fit(im, h=None):
        h = h or Hh
        if im.height != h:
            w = max(1, round(im.width * h / im.height)); im = im.resize((w, h), Image.NEAREST)
        return im

    ref = fit(ref); pxl = ref.load(); ymid = Hh // 2; T = 0
    for x in range(ref.width):
        if pxl[x, ymid][3] > 0:
            T += 1
        elif T > 0:
            break
    Wl = ref.width

    def bI(w=Wl, h=Hh):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, h], fill=fill); d.rectangle([w - T, 0, w, h], fill=fill)
        bw = int((w - 2 * T) * 0.62); bh = int(h * 0.15)
        d.rectangle([T, int(h * 0.45), T + bw, int(h * 0.45) + bh], fill=fill)
        d.rectangle([w - T - bw, int(h * 0.38), w - T, int(h * 0.38) + bh], fill=fill); return im

    def bL():
        foot = max(4, int(T * 0.28))
        El = Image.new("RGBA", (Wl + foot, Hh), (0, 0, 0, 0)); El.paste(ref, (foot, 0), ref)
        aa = El.load(); yy = Hh - T - 3; xx = foot
        while xx < El.width and aa[xx, yy][3] > 0:
            xx += 1
        ImageDraw.Draw(El).rectangle([0, Hh - T, xx - 1, Hh], fill=fill); return El

    def bZ():
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, Wl, T], fill=fill); d.rectangle([Wl - T, 0, Wl, Hh], fill=fill)
        d.rectangle([int(Wl * 0.32), int(Hh * 0.5 - T * 0.5), Wl, int(Hh * 0.5 + T * 0.5)], fill=fill)
        d.rectangle([0, Hh - T, Wl, Hh], fill=fill); return im

    def bD():
        w = int(T * 0.72); ov = int(T * 0.43); base_y = Hh - int(Hh * 0.16); wD = int(Wl * 1.12)
        im = Image.new("RGBA", (wD, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([ov, 0, wD - ov, T], fill=fill)
        d.rectangle([ov, 0, ov + w, base_y], fill=fill); d.rectangle([wD - ov - w, 0, wD - ov, base_y], fill=fill)
        d.rectangle([0, base_y - T, wD, base_y], fill=fill)
        d.rectangle([0, base_y, T, Hh], fill=fill); d.rectangle([wD - T, base_y, wD, Hh], fill=fill); return im

    def bY():
        bhh = int(Hh * 0.20)
        im = Image.new("RGBA", (Wl, Hh + bhh), (0, 0, 0, 0)); im.paste(bI(Wl, Hh), (0, bhh), bI(Wl, Hh))
        d = ImageDraw.Draw(im); bw = int(Wl * 0.55); bx = (Wl - bw) // 2
        d.rectangle([bx, 0, bx + bw, int(bhh * 0.42)], fill=fill); return im

    def bU():
        rows = len(_U_ART); colsn = len(_U_ART[0])
        cw = Wl / colsn; chh = Hh / rows
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for r, line in enumerate(_U_ART):
            for c, ch in enumerate(line):
                if ch == "1":
                    d.rectangle([round(c * cw), round(r * chh), round((c + 1) * cw), round((r + 1) * chh)], fill=fill)
        return im

    def bB():
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        mid = int(Hh * 0.42)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([0, 0, Wl, T], fill=fill)
        d.rectangle([0, mid, Wl, mid + T], fill=fill)
        d.rectangle([Wl - T, mid, Wl, Hh], fill=fill)
        d.rectangle([0, Hh - T, Wl, Hh], fill=fill)
        return im

    def bHard():
        wB = int(Wl * 1.22); x0 = int(Wl * 0.34); mid = int(Hh * 0.46)
        im = Image.new("RGBA", (wB, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([x0, 0, x0 + T, Hh], fill=fill)
        d.rectangle([0, 0, x0 + T, T], fill=fill)
        d.rectangle([x0, mid, wB, mid + T], fill=fill)
        d.rectangle([wB - T, mid, wB, Hh], fill=fill)
        d.rectangle([x0, Hh - T, wB, Hh], fill=fill)
        return im

    def bYa():
        mid = int(Hh * 0.46)
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([Wl - T, 0, Wl, Hh], fill=fill)
        d.rectangle([0, 0, Wl, T], fill=fill)
        d.rectangle([0, 0, T, mid + T], fill=fill)
        d.rectangle([0, mid, Wl, mid + T], fill=fill)
        d.polygon([(Wl - T, mid), (Wl, mid),
                   (T, Hh), (0, Hh)], fill=fill)
        return im

    def bG():
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([0, 0, Wl, T], fill=fill)
        return im

    def bZh():
        w = int(Wl * 1.45); cx = w // 2
        im = Image.new("RGBA", (w, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([cx - T // 2, 0, cx + (T - T // 2), Hh], fill=fill)
        d.rectangle([w - T, 0, w, Hh], fill=fill)
        mid = int(Hh * 0.5)
        d.rectangle([0, mid - T // 2, w, mid + (T - T // 2)], fill=fill)
        return im

    def bF():
        w = int(Wl * 1.28); cx = w // 2
        im = Image.new("RGBA", (w, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([cx - T // 2, 0, cx + (T - T // 2), Hh], fill=fill)
        y1 = int(Hh * 0.16); y2 = int(Hh * 0.74)
        d.rectangle([0, y1, w, y1 + T], fill=fill)
        d.rectangle([0, y2 - T, w, y2], fill=fill)
        d.rectangle([0, y1, T, y2], fill=fill)
        d.rectangle([w - T, y1, w, y2], fill=fill)
        return im

    def bTs():
        tail = int(Hh * 0.15)
        im = Image.new("RGBA", (Wl, Hh + tail), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([Wl - T, 0, Wl, Hh], fill=fill)
        d.rectangle([0, Hh - T, Wl, Hh], fill=fill)
        d.rectangle([Wl - T, Hh, Wl, Hh + tail], fill=fill)
        return im, tail

    def bCh():
        mid = int(Hh * 0.45)
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([Wl - T, 0, Wl, Hh], fill=fill)
        d.rectangle([0, 0, T, mid + T], fill=fill)
        d.rectangle([0, mid, Wl, mid + T], fill=fill)
        return im

    def bSh():
        w = int(Wl * 1.45); cx = w // 2
        im = Image.new("RGBA", (w, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([cx - T // 2, 0, cx + (T - T // 2), Hh], fill=fill)
        d.rectangle([w - T, 0, w, Hh], fill=fill)
        d.rectangle([0, Hh - T, w, Hh], fill=fill)
        return im

    def bShch():
        w = int(Wl * 1.45); tail = int(Hh * 0.15); cx = w // 2
        im = Image.new("RGBA", (w, Hh + tail), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([cx - T // 2, 0, cx + (T - T // 2), Hh], fill=fill)
        d.rectangle([w - T, 0, w, Hh], fill=fill)
        d.rectangle([0, Hh - T, w, Hh], fill=fill)
        d.rectangle([w - T, Hh, w, Hh + tail], fill=fill)
        return im, tail

    def bYery():
        gapc = max(int(T * 0.30), int(Wl * 0.12))
        bw = 2 * T + gapc
        wY = int(Wl * 1.50)
        mid = int(Hh * 0.34)
        im = Image.new("RGBA", (wY, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([wY - T, 0, wY, Hh], fill=fill)
        d.rectangle([0, mid, bw, mid + T], fill=fill)
        d.rectangle([bw - T, mid, bw, Hh], fill=fill)
        d.rectangle([0, Hh - T, bw, Hh], fill=fill)
        return im

    def bSoft():
        im = Image.new("RGBA", (Wl, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        mid = int(Hh * 0.5)
        d.rectangle([0, mid, Wl, mid + T], fill=fill)
        d.rectangle([Wl - T, mid, Wl, Hh], fill=fill)
        d.rectangle([0, Hh - T, Wl, Hh], fill=fill)
        return im

    def bEr():
        return fit(glyph("e")).transpose(Image.FLIP_LEFT_RIGHT)

    def bYu():
        ox = int(Wl * 0.52)
        oc = max(int(T * 0.30), int(Wl * 0.12))
        w = ox + 2 * T + oc
        mid = int(Hh * 0.5)
        im = Image.new("RGBA", (w, Hh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, T, Hh], fill=fill)
        d.rectangle([T, mid, ox + T, mid + T], fill=fill)
        d.rectangle([ox, 0, w, T], fill=fill)
        d.rectangle([ox, Hh - T, w, Hh], fill=fill)
        d.rectangle([ox, 0, ox + T, Hh], fill=fill)
        d.rectangle([w - T, 0, w, Hh], fill=fill)
        return im

    def bYo():
        base = fit(glyph("e"))
        dh = int(Hh * 0.30)
        im = Image.new("RGBA", (base.width, Hh + dh), (0, 0, 0, 0))
        im.paste(base, (0, dh), base)
        d = ImageDraw.Draw(im)
        dot = max(4, int(T * 0.7))
        inner = max(2, int(dot * 0.7))
        cx = base.width // 2
        dy = int(dh * 0.05)
        d.rectangle([cx - inner // 2 - dot, dy, cx - inner // 2, dy + dot], fill=fill)
        d.rectangle([cx + inner // 2, dy, cx + inner // 2 + dot, dy + dot], fill=fill)
        return im

    builds = {"И": bI, "Л": bL, "З": bZ, "Д": bD, "Й": bY, "У": bU,
              "Б": bB, "Ъ": bHard, "Я": bYa, "Г": bG, "Ж": bZh, "Ф": bF,
              "Ц": bTs, "Ч": bCh, "Ш": bSh, "Щ": bShch, "Ы": bYery,
              "Ь": bSoft, "Э": bEr, "Ю": bYu, "Ё": bYo}
    raw = [builds[ch]() if ch in builds else fit(glyph(CYR_MAP.get(ch, ch.lower())))
           for ch in word]
    letters = [r if isinstance(r, tuple) else (r, 0) for r in raw]
    gap = int(size * 0.05)
    maxasc = max(im.height - desc for im, desc in letters)
    maxdesc = max(desc for _, desc in letters)
    tot = sum(im.width for im, _ in letters) + gap * (len(letters) - 1)
    out = Image.new("RGBA", (max(1, tot), max(1, maxasc + maxdesc)), (0, 0, 0, 0))
    x = 0
    for im, desc in letters:
        out.paste(im, (x, maxasc - (im.height - desc)), im)
        x += im.width + gap
    return out, maxdesc


def render_cyr(word, max_width, color, maxsize=150, minsize=60):
    size = maxsize
    while size > minsize:
        im, _ = _cyr_word(word, size, color)
        if im.width <= max_width:
            return im
        size -= 4
    return _cyr_word(word, minsize, color)[0]


def make(name, title, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    t = title.lower()
    cy = H // 2 + 6

    GRAY = (36, 37, 45)
    CFG = {
        "rules_en":   (1.65, "right"),
        "rules_ru":   (1.45, "right"),
        "welcome":    (1.45, "right"),
        "welcome_ru": (1.45, "right"),
        "orders":     (1.40, "right"),
        "orders_ru":  (1.40, "right"),
        "prices":     (1.45, "right"),
        "prices_ru":  (1.30, "right"),
        "news_en":    (1.45, "right"),
        "news_ru":    (1.15, "right"),
    }
    ratio, align = CFG.get(name, (1.65, "left"))

    TINT = {}

    MAXSIZE = {"prices": 175, "prices_ru": 188, "orders": 116, "orders_ru": 150}
    msize = MAXSIZE.get(name, 150)

    CYR_WORD = {"rules_ru": "ПРАВИЛА", "welcome_ru": "ПРИВЕТ", "news_ru": "ОБЪЯВЛЕНИЯ",
                "prices_ru": "ЦЕНЫ", "orders_ru": "ЗАКАЗЫ"}
    if name in CYR_WORD:
        wcyr = CYR_WORD[name]
        fg = render_cyr(wcyr, W - 2 * PAD, TITLE_COL, maxsize=msize)
        bg = render_cyr(wcyr, int(fg.width * ratio), GRAY, maxsize=300, minsize=90)
    else:
        tf = fit_title_font(t, W - 2 * PAD, maxsize=msize)
        fg = render_word(t, tf, TITLE_COL, spacing=int(tf.size * 0.05))
        bgf = font(TITLE_FONT, int(tf.size * ratio))
        bg = render_word(t, bgf, GRAY, spacing=int(bgf.size * 0.05))

    if align == "right":
        bx = W - PAD - bg.width
    elif align == "center":
        bx = PAD + (fg.width - bg.width) // 2
    else:
        bx = PAD
    img.paste(bg, (bx, cy - bg.height // 2), bg)
    if name in TINT:
        _tint_center(fg, TINT[name])
    img.paste(fg, (PAD, cy - fg.height // 2), fg)

    nav = NAV_TEXT_RU if name.endswith("_ru") else NAV_TEXT
    d.text((PAD, 44), nav, font=F_NAV, fill=NAV_COL, anchor="la")

    d.text((PAD, H - 44), subtitle.upper(), font=F_SUB, fill=NAV_COL, anchor="ls")
    _watermark(img)

    out = os.path.join(ASSETS, f"banner_{name}.png")
    img.save(out)
    print(f"✅ {out}")


_SUPPORTED_CYR = set("ПРАВОЕТСКМНХЁ") | set("ИЛЗДЙУБЪЯГЖФЦЧШЩЫЬЭЮ")


def _bold_render(text, color, maxw, size):
    """Фолбэк: любой текст жирным шрифтом (когда блочный не осилит буквы)."""
    f = font(BOLD_FONT, size)
    while size > 40:
        f = font(BOLD_FONT, size)
        bb = _m.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= maxw:
            break
        size -= 6
    bb = _m.textbbox((0, 0), text, font=f)
    im = Image.new("RGBA", (bb[2] - bb[0] + 6, bb[3] - bb[1] + 6), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-bb[0] + 3, -bb[1] + 3), text, font=f, fill=color + (255,))
    return im


def _compose_words(items, gap):
    """Склеить слова по горизонтали, выровняв по БАЗОВОЙ линии.
    items - список (картинка, свисание_под_базовой_линией)."""
    items = [it for it in items if it[0].height > 0]
    if not items:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    maxasc = max(im.height - desc for im, desc in items)
    maxdesc = max(desc for _, desc in items)
    total = sum(im.width for im, _ in items) + gap * (len(items) - 1)
    out = Image.new("RGBA", (max(1, total), max(1, maxasc + maxdesc)), (0, 0, 0, 0))
    x = 0
    for im, desc in items:
        out.paste(im, (x, maxasc - (im.height - desc)), im)
        x += im.width + gap
    return out


def _latin_phrase(text, color, s, gap_mul=0.35):
    f = font(TITLE_FONT, s)
    return _compose_words([(render_word(w.lower(), f, color, spacing=int(s * 0.05)), 0)
                           for w in text.split()], gap=int(s * gap_mul))


def _cyr_phrase(text, color, s, gap_mul=0.35):
    return _compose_words([_cyr_word(w, s, color) for w in text.split()], gap=int(s * gap_mul))


def _fit_phrase(builder, text, color, maxw, maxsize=150, minsize=54):
    s = maxsize
    while s > minsize:
        im = builder(text, color, s)
        if im.width <= maxw:
            return im, s
        s -= 6
    return builder(text, color, minsize), minsize


def _tint_center(img, color, power=1.6):
    """Горизонтальный градиент по непрозрачным пикселям: края белые, центр -> color."""
    px = img.load()
    w, h = img.size
    half = max(1, w / 2)
    for x in range(w):
        t = max(0.0, 1 - abs((x - w / 2) / half)) ** power
        r = int(255 + (color[0] - 255) * t)
        g = int(255 + (color[1] - 255) * t)
        b = int(255 + (color[2] - 255) * t)
        for y in range(h):
            a = px[x, y][3]
            if a:
                px[x, y] = (r, g, b, a)


def generate_plashka(title, subtitle, out_path, echo="right", echo_ratio=1.25,
                     echo_dx=0, echo_dy=0, echo_bright=30, echo_gap=35, echo_words=0,
                     nav_lang=None, honey=None):
    """Авто-генерация плашки-шапки: фраза рендерится блочным шрифтом ПО СЛОВАМ
    (латиница или поддерж. кириллица); цифры/редкие буквы -> жирный фолбэк.
    Серый текст сзади (echo): сторона right/left/center/off, размер echo_ratio,
    сдвиг echo_dx/echo_dy (px), заметность echo_bright (0..100)."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    cy = H // 2 + 6
    gc = max(12, min(140, int(18 + echo_bright / 100 * 90)))
    GRAY = (gc, gc, min(255, gc + 8))

    t = (title or "").strip()
    cyr = any("А" <= ch <= "я" or ch in "Ёё" for ch in t)
    letters = t.replace(" ", "")
    latin_ok = bool(t) and all(ch.isascii() and ch.isalpha() for ch in letters)
    cyr_ok = bool(t) and all(ch.upper() in _SUPPORTED_CYR for ch in letters)

    def echo_img(color, size):
        gm = max(0.0, echo_gap / 100.0)
        et = t if int(echo_words) <= 0 else " ".join(t.split()[:int(echo_words)])
        if not et:
            et = t
        if latin_ok:
            return _latin_phrase(et, color, size, gap_mul=gm)
        if cyr_ok:
            return _cyr_phrase(et.upper(), color, size, gap_mul=gm)
        return _bold_render(et.upper(), color, int(W * 1.4), size)

    if latin_ok:
        fg, s = _fit_phrase(_latin_phrase, t, TITLE_COL, W - 2 * PAD)
    elif cyr_ok:
        fg, s = _fit_phrase(_cyr_phrase, t.upper(), TITLE_COL, W - 2 * PAD)
    else:
        fg = _bold_render(t.upper(), TITLE_COL, W - 2 * PAD, 120); s = 120

    if echo and echo != "off":
        bg = echo_img(GRAY, max(1, int(s * echo_ratio)))
        if echo == "left":
            bx = PAD
        elif echo == "center":
            bx = (W - bg.width) // 2
        elif echo == "over":
            bx = PAD + (fg.width - bg.width) // 2
        else:
            bx = W - PAD - bg.width
        img.paste(bg, (bx + int(echo_dx), cy - bg.height // 2 + int(echo_dy)), bg)

    if honey:
        _tint_center(fg, honey)
    img.paste(fg, (PAD, cy - fg.height // 2), fg)

    if nav_lang == "ru":
        nav = NAV_TEXT_RU
    elif nav_lang == "en":
        nav = NAV_TEXT
    else:
        nav = NAV_TEXT_RU if cyr else NAV_TEXT
    d.text((PAD, 44), nav, font=F_NAV, fill=NAV_COL, anchor="la")
    if subtitle:
        d.text((PAD, H - 44), subtitle.upper(), font=F_SUB, fill=NAV_COL, anchor="ls")
    _watermark(img)
    img.save(out_path)
    return out_path


if __name__ == "__main__":
    for name, (title, sub) in BANNERS.items():
        make(name, title, sub)
    print("Готово — чистые баннеры в assets/")

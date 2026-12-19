"""
Интерактивный конструктор объявлений (Components V2).

Как пользоваться:
  1. В любом стафф-канале написать:  !announce
  2. Нажать кнопку «📢  Создать объявление» - откроется ПРИВАТНОЕ окно
     (видно только тебе) с живым превью.
  3. Кнопками задать заголовок / текст / медиа / язык / пинг.
  4. «✅ Опубликовать» - бот отправит красивое объявление в нужный канал:
        RU -> NEWS_RU_CHANNEL_ID     EN -> NEWS_EN_CHANNEL_ID

Медиа - по желанию: вставь прямую ссылку на картинку/гифку (или адрес файла,
загруженного в Discord). Видео/прочие ссылки добавятся отдельной строкой.
"""
import os
import json
import hashlib
import discord
import config
import make_banners

ASSETS = "assets"
IMG_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".apng")

DRAFTS = {}

PRESETS_FILE = "announce_presets.json"
PUBLISHED_FILE = "announce_published.json"
_SNAP_KEYS = ["lang", "title", "body", "media", "ping", "header", "header_text", "pl_sub",
              "pl_echo", "pl_scale", "pl_dx", "pl_dy", "pl_bright", "pl_gap", "pl_words",
              "pl_tint", "buttons"]


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _snapshot(d):
    return {k: d.get(k) for k in _SNAP_KEYS}


def save_preset(name, draft):
    p = _load_json(PRESETS_FILE, {})
    p[name] = _snapshot(draft)
    _save_json(PRESETS_FILE, p)


def preset_names():
    return list(_load_json(PRESETS_FILE, {}).keys())


def load_preset(draft, name):
    p = _load_json(PRESETS_FILE, {})
    if name in p:
        draft.update(p[name])


def record_published(channel_id, message_id, draft):
    pub = [r for r in _load_json(PUBLISHED_FILE, []) if r.get("message_id") != message_id]
    pub.insert(0, {"channel_id": channel_id, "message_id": message_id,
                   "lang": draft.get("lang"), "title": draft.get("title") or "(без заголовка)",
                   "snap": _snapshot(draft)})
    _save_json(PUBLISHED_FILE, pub[:25])


def published_list():
    return _load_json(PUBLISHED_FILE, [])


def remove_published(message_id):
    pub = [r for r in _load_json(PUBLISHED_FILE, []) if r.get("message_id") != message_id]
    _save_json(PUBLISHED_FILE, pub)


async def prune_deleted(client):
    """Убрать из лога объявления, которых больше нет (удалены вручную). Возвращает сколько убрано."""
    pub = _load_json(PUBLISHED_FILE, [])
    alive = []
    removed = 0
    for r in pub:
        ch = client.get_channel(r.get("channel_id"))
        if ch is None:
            removed += 1
            continue
        try:
            await ch.fetch_message(r.get("message_id"))
            alive.append(r)
        except discord.NotFound:
            removed += 1
        except discord.HTTPException:
            alive.append(r)
    if removed:
        _save_json(PUBLISHED_FILE, alive)
    return removed


def _default_draft():
    return {"lang": "ru", "title": "", "body": "", "media": [], "ping": "off",
            "header": "default", "header_text": "", "pl_sub": "",
            "pl_echo": "right", "pl_scale": 125, "pl_dx": 0, "pl_dy": 0,
            "pl_bright": 30, "pl_gap": 35, "pl_words": 0, "pl_tint": None,
            "buttons": [], "uid": "x", "edit_ref": None}


def _to_int(val, default):
    try:
        return int(round(float(str(val).strip().replace("%", "").replace("+", ""))))
    except (ValueError, TypeError):
        return default


TINT_PRESETS = {
    "мёд": (250, 214, 120), "мед": (250, 214, 120), "honey": (250, 214, 120),
    "красный": (250, 160, 160), "red": (250, 160, 160), "коралл": (250, 165, 160),
    "синий": (150, 195, 250), "blue": (150, 195, 250), "голубой": (150, 195, 250),
    "зелёный": (170, 235, 205), "зеленый": (170, 235, 205), "green": (170, 235, 205), "мята": (170, 235, 205),
    "золото": (240, 220, 140), "gold": (240, 220, 140), "жёлтый": (245, 225, 130), "желтый": (245, 225, 130),
    "розовый": (250, 175, 220), "pink": (250, 175, 220),
    "фиолетовый": (205, 175, 250), "purple": (205, 175, 250), "лаванда": (205, 178, 250),
    "оранжевый": (250, 195, 140), "orange": (250, 195, 140),
}


def _parse_tint(s):
    s = (s or "").strip().lower()
    if s in ("", "нет", "no", "none", "off", "-", "белый", "white"):
        return None
    if s in TINT_PRESETS:
        return list(TINT_PRESETS[s])
    if s.startswith("#") and len(s) == 7:
        try:
            return [int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16)]
        except ValueError:
            return None
    return None


def _media_list(draft):
    """media может быть строкой (старый черновик) или списком - вернуть список."""
    m = draft.get("media", [])
    if isinstance(m, str):
        return [x.strip() for x in m.splitlines() if x.strip()]
    return [x for x in m if x]


def _buttons_list(draft):
    """Кнопки-ссылки: список пар (label, url), до 5 штук."""
    out = []
    for item in draft.get("buttons", []):
        if isinstance(item, (list, tuple)) and len(item) == 2 and item[1]:
            out.append((str(item[0]), str(item[1])))
    return out[:5]


def _banner_name(lang):
    return "news_ru" if lang == "ru" else "news_en"


def _banner_file(lang):
    fname = f"banner_{_banner_name(lang)}.png"
    path = os.path.join(ASSETS, fname)
    return discord.File(path, filename=fname) if os.path.exists(path) else None


def _plashka_fname(draft):
    """Уникальное имя файла плашки под её содержимое - чтобы Discord не показывал
    кэш при смене текста/настроек."""
    parts = [draft.get(k) for k in ("header_text", "lang", "pl_sub", "pl_echo", "pl_scale",
                                    "pl_dx", "pl_dy", "pl_bright", "pl_gap", "pl_words", "pl_tint")]
    h = hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:10]
    return f"plashka_{h}.png"


def _header_file(draft):
    """Вложение шапки: стандартный баннер ИЛИ авто-плашка (генерится).
    Для своей картинки-URL или «нет» - вложение не нужно."""
    h = draft.get("header", "default")
    if h == "default":
        return _banner_file(draft["lang"])
    if h == "auto":
        text = draft.get("header_text", "").strip()
        if not text:
            return _banner_file(draft["lang"])
        path = os.path.join(ASSETS, f"_plashka_{draft.get('uid', 'x')}.png")
        sub = draft.get("pl_sub") or ("Объявление" if draft["lang"] == "ru" else "Announcement")
        try:
            make_banners.generate_plashka(
                text, sub, path,
                echo=draft.get("pl_echo", "right"),
                echo_ratio=max(50, draft.get("pl_scale", 125)) / 100.0,
                echo_dx=draft.get("pl_dx", 0),
                echo_dy=draft.get("pl_dy", 0),
                echo_bright=draft.get("pl_bright", 30),
                echo_gap=draft.get("pl_gap", 35),
                echo_words=draft.get("pl_words", 0),
                nav_lang=draft.get("lang"),
                honey=draft.get("pl_tint"))
            return discord.File(path, filename=_plashka_fname(draft))
        except Exception:
            return _banner_file(draft["lang"])
    return None


def _is_image(url):
    u = url.lower().split("?")[0]
    return u.endswith(IMG_EXT)


def _content_container(draft, *, editing, ping_text=None):
    c = discord.ui.Container()

    header = draft.get("header", "default")
    if header == "none":
        pass
    elif header == "auto" and draft.get("header_text", "").strip():
        c.add_item(discord.ui.MediaGallery(
            discord.MediaGalleryItem(f"attachment://{_plashka_fname(draft)}")))
    elif header in ("default", "auto"):
        fname = f"banner_{_banner_name(draft['lang'])}.png"
        if os.path.exists(os.path.join(ASSETS, fname)):
            c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{fname}")))
    else:
        c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(header)))

    if draft["title"]:
        c.add_item(discord.ui.TextDisplay(f"# {draft['title']}"))
    elif editing:
        c.add_item(discord.ui.TextDisplay("-# *(заголовок не задан)*"))

    if draft["body"]:
        c.add_item(discord.ui.TextDisplay(draft["body"]))
    elif editing:
        c.add_item(discord.ui.TextDisplay("-# *(текст не задан)*"))

    run = []

    def _flush():
        for i in range(0, len(run), 10):
            chunk = run[i:i + 10]
            c.add_item(discord.ui.MediaGallery(*[discord.MediaGalleryItem(u) for u in chunk]))
        run.clear()

    for u in _media_list(draft):
        if _is_image(u):
            run.append(u)
        else:
            _flush()
            c.add_item(discord.ui.TextDisplay(u))
    _flush()

    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    foot = config.BRAND_FOOTER or "Cmetanochka Creations"
    foot_line = f"-# {foot}"
    if ping_text:
        foot_line += f"  ·  {ping_text}"
    c.add_item(discord.ui.TextDisplay(foot_line))

    btns = _buttons_list(draft)
    if btns:
        row = discord.ui.ActionRow()
        for label, url in btns:
            row.add_item(discord.ui.Button(style=discord.ButtonStyle.link,
                                           label=label[:80], url=url))
        c.add_item(row)
    return c


def _resolve_ping(draft, guild):
    """Текст-упоминание для публикации: off / @everyone / @here / роль Rus / роль Eng."""
    p = draft.get("ping", "off")
    if p == "everyone":
        return "@everyone"
    if p == "here":
        return "@here"
    keys = {"rus": ("rus", "рус"), "eng": ("eng", "англ"),
            "birds": ("ambient", "birds", "птиц")}
    if p in keys and guild:
        for role in guild.roles:
            rn = role.name.lower()
            if any(k in rn for k in keys[p]):
                return role.mention
    return None


def build_published_view(draft, ping_text=None):
    v = discord.ui.LayoutView(timeout=None)
    v.add_item(_content_container(draft, editing=False, ping_text=ping_text))
    return v


class _TitleModal(discord.ui.Modal, title="Заголовок объявления"):
    field = discord.ui.TextInput(label="Заголовок", max_length=200, required=False,
                                 placeholder="Например: Новый дроп скинов!")

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.field.default = editor.draft["title"]

    async def on_submit(self, interaction):
        self.editor.draft["title"] = str(self.field.value)
        await self.editor.refresh(interaction)


class _BodyModal(discord.ui.Modal, title="Текст объявления"):
    field = discord.ui.TextInput(label="Текст", style=discord.TextStyle.paragraph,
                                 max_length=3500, required=False,
                                 placeholder="Основной текст. Поддерживается markdown.")

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.field.default = editor.draft["body"]

    async def on_submit(self, interaction):
        self.editor.draft["body"] = str(self.field.value)
        await self.editor.refresh(interaction)


class _MediaModal(discord.ui.Modal, title="Медиа (несколько — по строке)"):
    field = discord.ui.TextInput(
        label="Ссылки на медиа", style=discord.TextStyle.paragraph, required=False,
        max_length=2000,
        placeholder="По ОДНОЙ ссылке в строке.\nПорядок строк = порядок показа.\nУбрать = удалить строку.")

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.field.default = "\n".join(_media_list(editor.draft))

    async def on_submit(self, interaction):
        self.editor.draft["media"] = [x.strip() for x in str(self.field.value).splitlines() if x.strip()]
        await self.editor.refresh(interaction)


class _ButtonsModal(discord.ui.Modal):
    """Редактирование кнопок отдельными полями (без разделителей).
    Discord даёт максимум 5 полей в окне, поэтому по 2 кнопки за окно:
    pair=0 -> кнопки 1-2,  pair=1 -> кнопки 3-4."""
    l1 = discord.ui.TextInput(label="Кнопка — текст", required=False, max_length=80)
    u1 = discord.ui.TextInput(label="Кнопка — ссылка", required=False, placeholder="https://...")
    l2 = discord.ui.TextInput(label="Кнопка — текст", required=False, max_length=80)
    u2 = discord.ui.TextInput(label="Кнопка — ссылка", required=False, placeholder="https://...")

    def __init__(self, editor, pair=0):
        super().__init__(title=f"Кнопки-ссылки ({pair*2+1}–{pair*2+2})")
        self.editor = editor
        self.pair = pair
        b = _buttons_list(editor.draft)
        base = pair * 2
        if len(b) > base:
            self.l1.default, self.u1.default = b[base]
        if len(b) > base + 1:
            self.l2.default, self.u2.default = b[base + 1]

    async def on_submit(self, interaction):
        b = _buttons_list(self.editor.draft)
        base = self.pair * 2
        pageb = []
        for lbl, url in [(self.l1.value, self.u1.value), (self.l2.value, self.u2.value)]:
            lbl, url = str(lbl).strip(), str(url).strip()
            if url.lower().startswith(("http://", "https://")):
                pageb.append((lbl or url, url))
        new = b[:base] + pageb
        self.editor.draft["buttons"] = new[:5]
        await self.editor.refresh(interaction)


class _PresetSaveModal(discord.ui.Modal, title="Сохранить как пресет"):
    name = discord.ui.TextInput(label="Название пресета", max_length=80,
                                placeholder="напр. Заказы открыты")

    def __init__(self, editor):
        super().__init__()
        self.editor = editor

    async def on_submit(self, interaction):
        nm = str(self.name.value).strip()
        if nm:
            save_preset(nm, self.editor.draft)
        await self.editor.refresh(interaction)


class _HeaderModal(discord.ui.Modal, title="Шапка сверху / плашка"):
    field = discord.ui.TextInput(
        label="Шапка", required=False,
        placeholder="пусто = баннер · «нет» = убрать · ссылка = своя · слово = авто-плашка")
    sub = discord.ui.TextInput(
        label="Подпись снизу (для авто-плашки)", required=False,
        placeholder="напр.: Объявление / только для клиентов")
    tint = discord.ui.TextInput(
        label="Цвет-акцент по центру", required=False,
        placeholder="мёд · красный · синий · зелёный · золото · #RRGGBB · нет")

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        d = editor.draft
        cur = d.get("header", "default")
        if cur == "auto":
            self.field.default = d.get("header_text", "")
        elif cur in ("default", "none"):
            self.field.default = ""
        else:
            self.field.default = cur
        self.sub.default = d.get("pl_sub", "")
        t = d.get("pl_tint")
        self.tint.default = "#%02X%02X%02X" % tuple(t) if t else ""

    async def on_submit(self, interaction):
        d = self.editor.draft
        raw = str(self.field.value).strip()
        low = raw.lower()
        if raw == "":
            d["header"] = "default"
        elif low in ("нет", "no", "none", "-", "убрать", "off", "без"):
            d["header"] = "none"
        elif low.startswith(("http://", "https://")):
            d["header"] = raw
        else:
            d["header"] = "auto"
            d["header_text"] = raw
        d["pl_sub"] = str(self.sub.value).strip()
        if str(self.tint.value).strip():
            d["pl_tint"] = _parse_tint(self.tint.value)
        await self.editor.refresh(interaction)


class _EchoModal(discord.ui.Modal, title="Серый текст сзади (плашка)"):
    side = discord.ui.TextInput(label="Сторона", required=False,
                                placeholder="право / лево / центр / нет")
    sizebright = discord.ui.TextInput(label="Размер % · Яркость 0-100", required=False,
                                      placeholder="напр. 125, 30")
    offset = discord.ui.TextInput(label="Сдвиг X, Y (px)", required=False,
                                  placeholder="напр. -40, 10   (X минус=влево, Y минус=вверх)")
    gap = discord.ui.TextInput(label="Радиус между словами, %", required=False,
                               placeholder="напр. 35  (0 = слова вплотную, больше = шире)")
    words = discord.ui.TextInput(label="Сколько слов в сером", required=False,
                                 placeholder="все · 1 · 2 …  (1 = убрать второе слово)")

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        d = editor.draft
        self.side.default = {"right": "право", "left": "лево",
                             "center": "центр", "off": "нет"}.get(d.get("pl_echo", "right"), "право")
        self.sizebright.default = f"{d.get('pl_scale', 125)}, {d.get('pl_bright', 30)}"
        self.offset.default = f"{d.get('pl_dx', 0)}, {d.get('pl_dy', 0)}"
        self.gap.default = str(d.get("pl_gap", 35))
        self.words.default = "все" if d.get("pl_words", 0) <= 0 else str(d.get("pl_words"))

    async def on_submit(self, interaction):
        d = self.editor.draft
        e = str(self.side.value).strip().lower()
        echo_map = {"право": "right", "right": "right", "прав": "right", "п": "right",
                    "лево": "left", "left": "left", "лев": "left", "л": "left",
                    "центр": "center", "center": "center", "по центру": "center", "ц": "center",
                    "нет": "off", "off": "off", "выкл": "off", "-": "off", "без": "off"}
        if e:
            d["pl_echo"] = echo_map.get(e, d.get("pl_echo", "right"))

        sb = [p for p in str(self.sizebright.value).replace(";", ",").split(",")]
        if sb and sb[0].strip() != "":
            d["pl_scale"] = max(50, min(300, _to_int(sb[0], d.get("pl_scale", 125))))
        if len(sb) > 1 and sb[1].strip() != "":
            d["pl_bright"] = max(0, min(100, _to_int(sb[1], d.get("pl_bright", 30))))

        off = [p for p in str(self.offset.value).replace(";", ",").split(",")]
        if off and off[0].strip() != "":
            d["pl_dx"] = max(-600, min(600, _to_int(off[0], d.get("pl_dx", 0))))
        if len(off) > 1 and off[1].strip() != "":
            d["pl_dy"] = max(-200, min(200, _to_int(off[1], d.get("pl_dy", 0))))

        d["pl_gap"] = max(0, min(200, _to_int(self.gap.value, d.get("pl_gap", 35))))

        w = str(self.words.value).strip().lower()
        if w in ("", "все", "all", "всё", "0"):
            d["pl_words"] = 0
        else:
            d["pl_words"] = max(0, min(10, _to_int(w, d.get("pl_words", 0))))
        await self.editor.refresh(interaction)


class EditorView(discord.ui.LayoutView):
    def __init__(self, draft):
        super().__init__(timeout=900)
        self.draft = draft

        c = _content_container(draft, editing=True)

        lang_lbl = {"ru": "🌐 RU", "en": "🌐 EN", "birds": "🐦 Bird-news",
                    "sale": "💎 Sale"}.get(draft["lang"], "🌐 EN")
        ping_map = {"off": "🔔 Пинг: выкл", "everyone": "🔔 @everyone", "here": "🔔 @here",
                    "rus": "🔔 @Rus", "eng": "🔔 @Eng", "birds": "🔔 @Ambient Birds"}
        hdr = draft.get("header", "default")
        hdr_lbl = {"default": "🏞️ Шапка: баннер", "none": "🏞️ Шапка: нет",
                   "auto": "🏞️ Шапка: авто"}.get(hdr, "🏞️ Шапка: своя")
        n_media = len(_media_list(draft))
        media_lbl = f"🖼️ Медиа ({n_media})" if n_media else "🖼️ Медиа"
        n_btn = len(_buttons_list(draft))

        row1 = [
            self._btn("✏️ Заголовок", self.edit_title),
            self._btn("📝 Текст", self.edit_body),
            self._btn(media_lbl, self.edit_media),
            self._btn(hdr_lbl, self.edit_header),
        ]
        if draft.get("header") == "auto":
            row1.append(self._btn("🎨 Серое", self.edit_echo))
        c.add_item(discord.ui.ActionRow(*row1))
        c.add_item(discord.ui.ActionRow(
            self._btn(lang_lbl, self.toggle_lang),
            self._btn(ping_map[draft["ping"]], self.toggle_ping),
            self._btn(f"🔗 Кнопки 1-2{' ✓' if n_btn >= 1 else ''}", self.edit_buttons),
            self._btn(f"🔗 Кнопки 3-4{' ✓' if n_btn >= 3 else ''}", self.edit_buttons2),
        ))
        pub_lbl = "✅ Сохранить изменения" if draft.get("edit_ref") else "✅ Опубликовать"
        c.add_item(discord.ui.ActionRow(
            self._btn(pub_lbl, self.publish, style=discord.ButtonStyle.success),
            self._btn("💾 Пресет", self.save_preset_btn),
            self._btn("📂 Пресеты", self.open_presets),
            self._btn("❌ Отмена", self.cancel, style=discord.ButtonStyle.danger),
        ))
        self.add_item(c)

    def _btn(self, label, cb, style=discord.ButtonStyle.secondary):
        b = discord.ui.Button(label=label, style=style)
        b.callback = cb
        return b

    async def refresh(self, interaction):
        """Пересобрать превью в том же приватном сообщении."""
        f = _header_file(self.draft)
        view = EditorView(self.draft)
        if f:
            await interaction.response.edit_message(view=view, attachments=[f])
        else:
            await interaction.response.edit_message(view=view, attachments=[])

    async def edit_title(self, interaction):
        await interaction.response.send_modal(_TitleModal(self))

    async def edit_body(self, interaction):
        await interaction.response.send_modal(_BodyModal(self))

    async def edit_media(self, interaction):
        await interaction.response.send_modal(_MediaModal(self))

    async def edit_header(self, interaction):
        await interaction.response.send_modal(_HeaderModal(self))

    async def edit_echo(self, interaction):
        await interaction.response.send_modal(_EchoModal(self))

    async def edit_buttons(self, interaction):
        await interaction.response.send_modal(_ButtonsModal(self, pair=0))

    async def edit_buttons2(self, interaction):
        await interaction.response.send_modal(_ButtonsModal(self, pair=1))

    async def save_preset_btn(self, interaction):
        await interaction.response.send_modal(_PresetSaveModal(self))

    async def open_presets(self, interaction):
        await interaction.response.edit_message(view=_PresetPicker(self), attachments=[])

    async def toggle_lang(self, interaction):
        order = ["ru", "en", "birds", "sale"]
        cur = self.draft.get("lang", "ru")
        i = order.index(cur) if cur in order else 0
        self.draft["lang"] = order[(i + 1) % len(order)]
        await self.refresh(interaction)

    async def toggle_ping(self, interaction):
        order = ["off", "everyone", "here", "rus", "eng", "birds"]
        cur = self.draft.get("ping", "off")
        i = order.index(cur) if cur in order else 0
        self.draft["ping"] = order[(i + 1) % len(order)]
        await self.refresh(interaction)

    async def cancel(self, interaction):
        DRAFTS.pop(interaction.user.id, None)
        done = discord.ui.LayoutView(timeout=None)
        cc = discord.ui.Container()
        cc.add_item(discord.ui.TextDisplay("❌ Черновик отменён."))
        done.add_item(cc)
        await interaction.response.edit_message(view=done, attachments=[])

    async def publish(self, interaction):
        d = self.draft
        if not d["title"] and not d["body"]:
            await interaction.response.send_message(
                "⚠️ Добавь хотя бы заголовок или текст.", ephemeral=True)
            return

        mentions = discord.AllowedMentions(everyone=True, roles=True)
        ping_text = _resolve_ping(d, interaction.guild)
        f = _header_file(d)
        edit_ref = d.get("edit_ref")

        if edit_ref:
            ch = interaction.client.get_channel(edit_ref["channel_id"])
            if ch is None:
                await interaction.response.send_message("⚠️ Канал не найден.", ephemeral=True)
                return
            try:
                msg = await ch.fetch_message(edit_ref["message_id"])
                await msg.edit(view=build_published_view(d, ping_text),
                               attachments=[f] if f else [], allowed_mentions=mentions)
            except discord.HTTPException:
                remove_published(edit_ref["message_id"])
                await interaction.response.send_message(
                    "⚠️ Это объявление уже удалено — убрала его из списка. Создай новое.",
                    ephemeral=True)
                return
            record_published(ch.id, msg.id, d)
            done_txt = f"✅ Объявление обновлено в {ch.mention}"
        else:
            target_ch = {
                "ru": config.NEWS_RU_CHANNEL_ID,
                "en": config.NEWS_EN_CHANNEL_ID,
                "birds": config.BIRDS_NEWS_CHANNEL_ID,
                "sale": config.FOR_SALE_CHANNEL_ID,
            }
            cid = target_ch.get(d["lang"], config.NEWS_EN_CHANNEL_ID)
            channel = interaction.client.get_channel(cid)
            if channel is None:
                await interaction.response.send_message(
                    "⚠️ Целевой канал не найден. Проверь ID в .env и перезапусти бота.",
                    ephemeral=True)
                return
            kwargs = {"view": build_published_view(d, ping_text), "allowed_mentions": mentions}
            if f:
                kwargs["file"] = f
            msg = await channel.send(**kwargs)
            record_published(channel.id, msg.id, d)
            done_txt = f"✅ Объявление опубликовано в {channel.mention}"

        DRAFTS.pop(interaction.user.id, None)
        done = discord.ui.LayoutView(timeout=None)
        cc = discord.ui.Container()
        cc.add_item(discord.ui.TextDisplay(done_txt))
        done.add_item(cc)
        await interaction.response.edit_message(view=done, attachments=[])


class _PresetSelect(discord.ui.Select):
    def __init__(self, editor):
        names = preset_names()[:25]
        opts = [discord.SelectOption(label=n[:100]) for n in names] or \
               [discord.SelectOption(label="(нет сохранённых пресетов)", value="__none__")]
        super().__init__(placeholder="Выбери пресет для загрузки…", options=opts,
                         disabled=not names)
        self.editor = editor

    async def callback(self, interaction):
        if self.values[0] != "__none__":
            load_preset(self.editor.draft, self.values[0])
        await self.editor.refresh(interaction)


class _PresetPicker(discord.ui.LayoutView):
    def __init__(self, editor):
        super().__init__(timeout=900)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## 📂 Пресеты\nВыбери заготовку — она загрузится в редактор."))
        c.add_item(discord.ui.ActionRow(_PresetSelect(editor)))
        back = discord.ui.Button(label="← Назад", style=discord.ButtonStyle.secondary)
        back.callback = editor.refresh
        c.add_item(discord.ui.ActionRow(back))
        self.add_item(c)


class _PublishedSelect(discord.ui.Select):
    def __init__(self):
        pub = published_list()[:25]
        opts = [discord.SelectOption(label=(r.get("title") or "—")[:100], value=str(i),
                                     description=(r.get("lang") or "").upper() or None)
                for i, r in enumerate(pub)] or \
               [discord.SelectOption(label="(нет опубликованных)", value="__none__")]
        super().__init__(placeholder="Выбери объявление для правки…", options=opts,
                         disabled=not pub)

    async def callback(self, interaction):
        if self.values[0] == "__none__":
            return
        rec = published_list()[int(self.values[0])]
        ch = interaction.client.get_channel(rec["channel_id"])
        try:
            if ch is None:
                raise discord.NotFound(None, None)
            await ch.fetch_message(rec["message_id"])
        except (discord.NotFound, discord.HTTPException):
            remove_published(rec["message_id"])
            await interaction.response.edit_message(view=_PublishedPicker(
                note="🧹 Это объявление уже удалено — убрала из списка. Выбери другое."))
            return
        draft = _default_draft()
        draft["uid"] = interaction.user.id
        draft.update(rec.get("snap", {}))
        draft["edit_ref"] = {"channel_id": rec["channel_id"], "message_id": rec["message_id"]}
        DRAFTS[interaction.user.id] = draft
        f = _header_file(draft)
        await interaction.response.edit_message(
            view=EditorView(draft), attachments=[f] if f else [])


class _PublishedPicker(discord.ui.LayoutView):
    def __init__(self, note=None):
        super().__init__(timeout=900)
        c = discord.ui.Container()
        head = "## ✏️ Редактировать объявление\nВыбери из недавно опубликованных — откроется редактор."
        if note:
            head += "\n-# " + note
        c.add_item(discord.ui.TextDisplay(head))
        c.add_item(discord.ui.ActionRow(_PublishedSelect()))
        clean = discord.ui.Button(label="🧹 Убрать удалённые", style=discord.ButtonStyle.secondary)
        clean.callback = self._clean
        c.add_item(discord.ui.ActionRow(clean))
        self.add_item(c)

    async def _clean(self, interaction):
        n = await prune_deleted(interaction.client)
        await interaction.response.edit_message(view=_PublishedPicker(
            note=(f"Убрала {n} удалённых." if n else "Удалённых не найдено — список чистый.")))


class AnnounceEntry(discord.ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Конструктор объявлений"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(
            "Собери красивое объявление с **живым превью**: заголовок, текст, авто-плашка, "
            "медиа-галерея, кнопки-ссылки и пресеты. Или отредактируй уже опубликованное."))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large, visible=False))
        b1 = discord.ui.Button(label="📢 Создать объявление", style=discord.ButtonStyle.primary,
                               custom_id="announce_open")
        b1.callback = self.open
        b2 = discord.ui.Button(label="✏️ Редактировать", style=discord.ButtonStyle.secondary,
                               custom_id="announce_edit")
        b2.callback = self.edit
        c.add_item(discord.ui.ActionRow(b1, b2))
        self.add_item(c)

    async def open(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(
                "⚠️ Только для администрации.", ephemeral=True)
            return
        draft = _default_draft()
        draft["uid"] = interaction.user.id
        DRAFTS[interaction.user.id] = draft
        f = _header_file(draft)
        kwargs = {"view": EditorView(draft), "ephemeral": True}
        if f:
            kwargs["file"] = f
        await interaction.response.send_message(**kwargs)

    async def edit(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(
                "⚠️ Только для администрации.", ephemeral=True)
            return
        if not published_list():
            await interaction.response.send_message(
                "Пока нет опубликованных объявлений.", ephemeral=True)
            return
        await interaction.response.send_message(view=_PublishedPicker(), ephemeral=True)


async def send_entry(channel):
    """Отправить стильную карточку-вход в конструктор."""
    await channel.send(view=AnnounceEntry())

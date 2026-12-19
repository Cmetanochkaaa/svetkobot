"""
Редактор цен (Components V2), двуязычный (RU/EN).

Каждая категория - отдельный блок со своей картинкой, названием и ценами,
с текстами на двух языках. Публикация в свой канал:
  RU -> PRICES_CHANNEL_ID     EN -> PRICES_EN_CHANNEL_ID
Данные - prices_data.json.

Команда !prices ставит кнопку-редактор (или бери её в админ-панели).

Картинки: любую добавленную ссылку бот скачивает к себе (imagestore) и дальше
отдаёт файлом через attachment:// - чтобы они не протухали (см. imagestore.py).
"""
import os
import json
import copy
import time
import asyncio
import discord
import config
import imagestore
import workers

PRICES_FILE = "prices_data.json"
IMG_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".apng")

_CAT_UNITS = {
    "skins": ["skin"],
    "figura": ["figura-s", "figura-m", "figura-l"],
    "art": ["bust", "h-body", "f-body", "sti"],
    "other": ["item", "scr", "sale"],
}


def _master_price_lines(guild, units, lang):
    """Строки «**Мастер** - цена» для категории: сразу расценки мастеров, без общей цены.
    Мастер без своего прайса - «по договорённости в тикете». Если размеров несколько
    (арты/figura/другое), перед ценой подписывается размер."""
    ru = lang == "ru"
    multi = len(units) > 1
    order, segs, names = [], {}, {}
    for prefix in units:
        label = workers.unit_short(prefix, lang)
        for uid in workers.workers_for_group(workers.group_of(prefix)):
            m = guild.get_member(int(uid)) if guild else None
            if not m:
                continue
            if uid not in segs:
                segs[uid] = []
                order.append(uid)
                names[uid] = m.display_name
            price = workers.price_exact(uid, prefix, lang)
            if price:
                flat = price.replace("\n", " · ")
                segs[uid].append(f"{label}: {flat}" if multi else flat)
    fallback = "по договорённости в тикете" if ru else "discussed in the ticket"
    lines = []
    for uid in order:
        text = " · ".join(segs[uid]) if segs[uid] else fallback
        lines.append(f"**{names[uid]}** — {text}")
    return lines

DEFAULT_DATA = {
    "intro": {
        "ru": "Итоговая цена зависит от сложности и обсуждается в тикете.",
        "en": "Final price depends on complexity and is discussed in your ticket.",
    },
    "cats": [
        {"emoji": "skins", "image": "",
         "ru": {"title": "СКИНЫ", "text": "Полный скин — 750₽\nС Ears-mod — 850₽"},
         "en": {"title": "SKINS", "text": "Full skin — $20\nWith Ears-mod — $25"}},
        {"emoji": "figura", "image": "",
         "ru": {"title": "МОДЕЛИ FIGURA", "text": "Маленькая — 1650₽\nСредняя — 1950₽\nБольшая — 2250₽"},
         "en": {"title": "FIGURA MODELS", "text": "Small — $40\nMedium — $45\nLarge — $50"}},
        {"emoji": "art", "image": "",
         "ru": {"title": "АРТ", "text": "Бюст — 1500₽\nПолурост — 2000₽\nПолный рост — 2500₽"},
         "en": {"title": "ART", "text": "Bust — $20\nHalf-body — $40\nFull-body — $100"}},
        {"emoji": "other", "image": "",
         "ru": {"title": "ДРУГОЕ", "text": "Стикеры — от 350₽\nСкрипты — от 300₽\nПредметы/текстуры — от 100₽"},
         "en": {"title": "OTHER", "text": "Stickers — from $5\nScripts — from $5\nItems/textures — from $3"}},
        {"emoji": "payment", "image": "",
         "ru": {"title": "ОПЛАТА", "text": "СберБанк · Тинькофф · PayPal"},
         "en": {"title": "PAYMENT", "text": "PayPal · SberBank · Tinkoff"}},
    ],
}


def _norm(d):
    """Привести данные к двуязычному виду (в т.ч. миграция со старого формата)."""
    intro = d.get("intro")
    if isinstance(intro, str):
        d["intro"] = {"ru": intro, "en": intro}
    elif not isinstance(intro, dict):
        d["intro"] = copy.deepcopy(DEFAULT_DATA["intro"])
    d["intro"].setdefault("ru", DEFAULT_DATA["intro"]["ru"])
    d["intro"].setdefault("en", DEFAULT_DATA["intro"]["en"])

    cats = d.get("cats")
    if not isinstance(cats, list) or not cats:
        d["cats"] = copy.deepcopy(DEFAULT_DATA["cats"])
        return d
    for cat in cats:
        if "ru" not in cat or "en" not in cat:
            t, tx = cat.get("title", ""), cat.get("text", "")
            cat["ru"] = {"title": t, "text": tx}
            cat["en"] = {"title": t, "text": tx}
        cat.setdefault("image", "")
        cat.setdefault("emoji", "")
        cat.setdefault("examples", [])
    return d


def load_data():
    try:
        with open(PRICES_FILE, encoding="utf-8") as f:
            return _norm(json.load(f))
    except Exception:
        return copy.deepcopy(DEFAULT_DATA)


def save_data(d):
    try:
        with open(PRICES_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _is_image(u):
    """Проверка ссылки/файла на картинку. Локальные ссылки (без http) считаем картинкой."""
    if not u:
        return False
    if imagestore.is_local(u):
        return True
    return u.lower().split("?")[0].endswith(IMG_EXT)


def _banner_name(lang):
    return "prices_ru" if lang == "ru" else "prices"


def _banner_file(lang):
    fn = f"banner_{_banner_name(lang)}.png"
    p = os.path.join("assets", fn)
    return discord.File(p, filename=fn) if os.path.exists(p) else None


def _channel_id(lang):
    return config.PRICES_CHANNEL_ID if lang == "ru" else config.PRICES_EN_CHANNEL_ID


async def _edit(interaction, view, banner_lang=None):
    """edit_message с корректным набором вложений (баннер + локальные картинки вьюхи)."""
    files = []
    if banner_lang is not None:
        f = _banner_file(banner_lang)
        if f:
            files.append(f)
    files += list(getattr(view, "_files", []) or [])
    await interaction.response.edit_message(view=view, attachments=files)


def _content(data, guild, lang, files):
    c = discord.ui.Container()
    fn = f"banner_{_banner_name(lang)}.png"
    if os.path.exists(os.path.join("assets", fn)):
        c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{fn}")))
    intro = data.get("intro", {}).get(lang, "")
    if intro:
        c.add_item(discord.ui.TextDisplay(intro))
    for cat in data.get("cats", []):
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        img = (cat.get("image") or "").strip()
        if img and _is_image(img):
            imagestore.add_gallery(c, img, files)
        e = discord.utils.get(guild.emojis, name=cat.get("emoji")) if guild else None
        loc = cat.get(lang, {})
        title, body = loc.get("title", ""), loc.get("text", "")
        head = f"{e}  **{title}**" if e else f"**{title}**"
        c.add_item(discord.ui.TextDisplay(f"{head}\n{body}" if body else head))
    return c


def _header_view(data, lang):
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    fn = f"banner_{_banner_name(lang)}.png"
    if os.path.exists(os.path.join("assets", fn)):
        c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{fn}")))
    intro = data.get("intro", {}).get(lang, "")
    if intro:
        c.add_item(discord.ui.TextDisplay(intro))
    v.add_item(c)
    return v


def _append_examples(c, cat, lang, files):
    """Картинки-примеры категории - в одну галерею-сетку (рядом), автор = подпись под картинкой."""
    good = []
    for e in cat.get("examples", []):
        img = (e.get("image") or "").strip()
        if img and _is_image(img):
            good.append((e.get("author", "").strip(), img))
    if not good:
        return 0
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    if cat.get("emoji") != "payment":
        c.add_item(discord.ui.TextDisplay("**Примеры работ**" if lang == "ru" else "**Examples**"))
    items = []
    for _, img in good:
        it = imagestore.gallery_item(img, files)
        if it is not None:
            items.append(it)
    for i in range(0, len(items), 10):
        c.add_item(discord.ui.MediaGallery(*items[i:i + 10]))
    authors = [a for a, _ in good if a]
    if authors and cat.get("emoji") != "payment":
        c.add_item(discord.ui.TextDisplay("*" + "  ·  ".join(authors) + "*"))
    return len(good)


def _cat_view(cat, guild, lang):
    v = discord.ui.LayoutView(timeout=None)
    files = []
    c = discord.ui.Container()
    e = discord.utils.get(guild.emojis, name=cat.get("emoji")) if guild else None
    loc = cat.get(lang, {})
    title, body = loc.get("title", ""), loc.get("text", "")
    head = f"{e}  **{title}**" if e else f"**{title}**"

    if cat.get("emoji") == "payment":
        c.add_item(discord.ui.TextDisplay(f"{head}\n{body}" if body else head))
        line_ref = (cat.get("image") or "").strip()
        if not (line_ref and _is_image(line_ref)):
            line_ref = ""
            for ex in cat.get("examples", []):
                r = (ex.get("image") or "").strip()
                if r and _is_image(r):
                    line_ref = r
                    break
        if not line_ref and os.path.exists(os.path.join("assets", "line.png")):
            line_ref = "line.png"
        if line_ref:
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
            imagestore.add_gallery(c, line_ref, files)
        v.add_item(c)
        v._files = files
        return v

    units = _CAT_UNITS.get(cat.get("emoji"), [])
    master_lines = _master_price_lines(guild, units, lang) if units else []
    price_text = "\n".join(master_lines) if master_lines else body

    img = (cat.get("image") or "").strip()
    has_media = bool(img and _is_image(img))
    has_examples = any(_is_image((ex.get("image") or "").strip()) for ex in cat.get("examples", []))
    if has_media:
        imagestore.add_gallery(c, img, files)
    if not has_media and not has_examples:
        c.add_item(discord.ui.TextDisplay(head))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        if price_text:
            c.add_item(discord.ui.TextDisplay(price_text))
    else:
        c.add_item(discord.ui.TextDisplay(head))
        if price_text:
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
            c.add_item(discord.ui.TextDisplay(price_text))
        _append_examples(c, cat, lang, files)
    v.add_item(c)
    v._files = files
    return v


async def publish_all(channel, data, lang):
    """Опубликовать прайс на языке lang отдельными сообщениями в channel."""
    try:
        await channel.purge(limit=30)
    except discord.HTTPException:
        pass
    f = _banner_file(lang)
    hk = {"view": _header_view(data, lang)}
    if f:
        hk["file"] = f
    await channel.send(**hk)
    for cat in data.get("cats", []):
        v = _cat_view(cat, channel.guild, lang)
        files = getattr(v, "_files", []) or None
        await channel.send(view=v, files=files)


async def _edit_price_messages(channel, data, lang, with_files):
    """Отредактировать существующие карточки прайса на месте. with_files=True -
    заново прикрепить локальные картинки (для !fiximages: чинит битые). with_files=False -
    править ТОЛЬКО вьюху без пере-загрузки картинок (лёгкий запрос - для рутинных
    обновлений цены, чтобы не упираться в rate limit)."""
    me = channel.guild.me
    msgs = [m async for m in channel.history(limit=100, oldest_first=True)
            if me and m.author.id == me.id]
    views = []
    hf = _banner_file(lang) if with_files else None
    views.append((_header_view(data, lang), [hf] if hf else None))
    for cat in data.get("cats", []):
        v = _cat_view(cat, channel.guild, lang)
        views.append((v, list(getattr(v, "_files", []) or []) if with_files else None))
    n = min(len(msgs), len(views))
    fixed = 0
    for i in range(n):
        v, files = views[i]
        try:
            if files is None:
                await msgs[i].edit(view=v)
            else:
                await msgs[i].edit(view=v, attachments=files)
            fixed += 1
        except discord.HTTPException:
            pass
    return fixed, len(msgs), len(views)


async def repair_all(channel, data, lang):
    """Починить уже опубликованный прайс (для !fiximages): править на месте + заново
    прикрепить картинки из локальных файлов. Ничего не удаляя и не постя заново."""
    return await _edit_price_messages(channel, data, lang, with_files=True)


_refresh = {"last": 0.0, "pending": False}


async def _do_refresh_channels(client):
    data = load_data()
    for cid, lang in ((config.PRICES_CHANNEL_ID, "ru"), (config.PRICES_EN_CHANNEL_ID, "en")):
        if not cid:
            continue
        ch = client.get_channel(cid)
        if ch is None:
            continue
        try:
            await _edit_price_messages(ch, data, lang, with_files=False)
        except Exception:
            pass


async def refresh_channels(client):
    """Тихо обновить каналы цен на месте (после смены прайса). Не чаще раза в ~12 сек;
    последнее изменение догоняется отложенным обновлением (без шторма запросов)."""
    now = time.time()
    gap = now - _refresh["last"]
    if gap >= 12:
        _refresh["last"] = now
        await _do_refresh_channels(client)
        return
    if _refresh["pending"]:
        return
    _refresh["pending"] = True

    async def _later():
        try:
            await asyncio.sleep(12 - gap)
            _refresh["last"] = time.time()
            await _do_refresh_channels(client)
        finally:
            _refresh["pending"] = False

    asyncio.ensure_future(_later())


class _CatModal(discord.ui.Modal):
    c_title = discord.ui.TextInput(label="Название категории", max_length=100, required=False)
    c_text = discord.ui.TextInput(label="Цены / текст", style=discord.TextStyle.paragraph,
                                  max_length=1500, required=False)
    c_image = discord.ui.TextInput(label="Картинка (ссылка, общая для RU/EN)", required=False,
                                   placeholder="https://... (png/jpg/gif) или пусто")

    def __init__(self, editor, idx):
        cat = editor.data["cats"][idx]
        loc = cat.get(editor.lang, {})
        super().__init__(title=f"[{editor.lang.upper()}] {loc.get('title', '')[:30]}")
        self.editor = editor
        self.idx = idx
        self.c_title.default = loc.get("title", "")
        self.c_text.default = loc.get("text", "")
        self.c_image.default = cat.get("image", "")

    async def on_submit(self, interaction):
        cat = self.editor.data["cats"][self.idx]
        cat.setdefault(self.editor.lang, {})
        cat[self.editor.lang]["title"] = str(self.c_title.value).strip()
        cat[self.editor.lang]["text"] = str(self.c_text.value)
        cat["image"] = await imagestore.persist(str(self.c_image.value).strip(), "examples")
        save_data(self.editor.data)
        await self.editor.refresh(interaction)


class _IntroModal(discord.ui.Modal, title="Вступление прайса"):
    field = discord.ui.TextInput(label="Текст вступления", style=discord.TextStyle.paragraph,
                                 max_length=1500, required=False)

    def __init__(self, editor):
        super().__init__(title=f"Вступление [{editor.lang.upper()}]")
        self.editor = editor
        self.field.default = editor.data.get("intro", {}).get(editor.lang, "")

    async def on_submit(self, interaction):
        self.editor.data.setdefault("intro", {})
        self.editor.data["intro"][self.editor.lang] = str(self.field.value)
        save_data(self.editor.data)
        await self.editor.refresh(interaction)


class PricesEditor(discord.ui.LayoutView):
    def __init__(self, data, guild, lang="ru"):
        super().__init__(timeout=900)
        self.data = data
        self.guild = guild
        self.lang = lang
        self._files = []
        c = _content(data, guild, lang, self._files)

        cat_row = discord.ui.ActionRow()
        for i, cat in enumerate(data.get("cats", [])[:5]):
            cat_row.add_item(self._cat_btn(i, cat))
        c.add_item(cat_row)

        ex_row = discord.ui.ActionRow()
        for i, cat in enumerate(data.get("cats", [])[:5]):
            ex_row.add_item(self._ex_btn(i, cat))
        c.add_item(ex_row)

        mp_buttons = [self._mp_btn(i, cat) for i, cat in enumerate(data.get("cats", [])[:5])
                      if _CAT_UNITS.get(cat.get("emoji"))]
        if mp_buttons:
            c.add_item(discord.ui.TextDisplay(
                "-# 💰 Цены мастеров (выбрать мастера и задать цену):"))
            c.add_item(discord.ui.ActionRow(*mp_buttons))

        lang_b = discord.ui.Button(label=f"🌐 Язык: {lang.upper()}", style=discord.ButtonStyle.secondary)
        lang_b.callback = self.toggle_lang
        intro_b = discord.ui.Button(label="📝 Вступление", style=discord.ButtonStyle.secondary)
        intro_b.callback = self.edit_intro
        pub_b = discord.ui.Button(label=f"✅ Опубликовать {lang.upper()}", style=discord.ButtonStyle.success)
        pub_b.callback = self.publish
        cancel_b = discord.ui.Button(label="❌ Закрыть", style=discord.ButtonStyle.danger)
        cancel_b.callback = self.cancel
        c.add_item(discord.ui.ActionRow(lang_b, intro_b, pub_b, cancel_b))
        self.add_item(c)

    def _cat_btn(self, i, cat):
        loc = cat.get(self.lang, {})
        b = discord.ui.Button(label=f"✏️ {loc.get('title', '')[:14]}",
                              style=discord.ButtonStyle.secondary)

        async def cb(interaction, i=i):
            await interaction.response.send_modal(_CatModal(self, i))
        b.callback = cb
        return b

    def _ex_btn(self, i, cat):
        loc = cat.get(self.lang, {})
        n = len(cat.get("examples", []))
        b = discord.ui.Button(label=f"🖼 {loc.get('title', '')[:10]} ({n})",
                              style=discord.ButtonStyle.secondary)

        async def cb(interaction, i=i):
            view = ExamplesEditor(self.data, self.guild, self.lang, i)
            await interaction.response.edit_message(view=view, attachments=getattr(view, "_files", []))
        b.callback = cb
        return b

    def _mp_btn(self, i, cat):
        loc = cat.get(self.lang, {})
        b = discord.ui.Button(label=f"💰 {loc.get('title', '')[:11]}", emoji="👤",
                              style=discord.ButtonStyle.primary)

        async def cb(interaction, i=i):
            view = CatMastersEditor(self.data, self.guild, self.lang, i)
            await interaction.response.edit_message(view=view, attachments=[])
        b.callback = cb
        return b

    async def refresh(self, interaction):
        view = PricesEditor(self.data, self.guild, self.lang)
        await _edit(interaction, view, banner_lang=self.lang)

    async def toggle_lang(self, interaction):
        self.lang = "en" if self.lang == "ru" else "ru"
        await self.refresh(interaction)

    async def edit_intro(self, interaction):
        await interaction.response.send_modal(_IntroModal(self))

    async def cancel(self, interaction):
        done = discord.ui.LayoutView(timeout=None)
        cc = discord.ui.Container()
        cc.add_item(discord.ui.TextDisplay("❌ Закрыто (изменения сохранены в черновике)."))
        done.add_item(cc)
        await interaction.response.edit_message(view=done, attachments=[])

    async def publish(self, interaction):
        save_data(self.data)
        ch = interaction.client.get_channel(_channel_id(self.lang))
        if ch is None:
            await interaction.response.send_message(
                f"⚠️ Канал цен ({self.lang.upper()}) не найден. Запусти create_prices.py и перезапусти бота.",
                ephemeral=True)
            return
        wait = discord.ui.LayoutView(timeout=None)
        wc = discord.ui.Container()
        wc.add_item(discord.ui.TextDisplay(f"⏳ Публикую прайс ({self.lang.upper()})…"))
        wait.add_item(wc)
        await interaction.response.edit_message(view=wait, attachments=[])
        await publish_all(ch, self.data, self.lang)
        done = discord.ui.LayoutView(timeout=None)
        cc = discord.ui.Container()
        cc.add_item(discord.ui.TextDisplay(f"✅ Прайс ({self.lang.upper()}) опубликован в {ch.mention}"))
        done.add_item(cc)
        try:
            await interaction.edit_original_response(view=done)
        except discord.HTTPException:
            pass


class ExamplesEditor(discord.ui.LayoutView):
    def __init__(self, data, guild, lang, idx):
        super().__init__(timeout=900)
        self.data = data
        self.guild = guild
        self.lang = lang
        self.idx = idx
        self._files = []
        cat = data["cats"][idx]
        loc = cat.get(lang, {})
        exs = cat.get("examples", [])
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## Примеры · {loc.get('title', '')}"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(
            "Добавь картинки-примеры (можно от разных авторов). Автор — подпись под картинкой."))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        if not exs:
            c.add_item(discord.ui.TextDisplay("*Пока нет примеров.*"))
        else:
            for j, e in enumerate(exs):
                img = (e.get("image") or "").strip()
                if img and _is_image(img):
                    imagestore.add_gallery(c, img, self._files)
                c.add_item(discord.ui.TextDisplay(f"**{j + 1}.** {e.get('author', '') or '—'}"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        rm = []
        for j in range(len(exs)):
            rb = discord.ui.Button(label=f"🗑 {j + 1}", style=discord.ButtonStyle.danger)
            rb.callback = self._make_remove(j)
            rm.append(rb)
        for k in range(0, len(rm), 5):
            c.add_item(discord.ui.ActionRow(*rm[k:k + 5]))
        add_b = discord.ui.Button(label="➕ Добавить пример", style=discord.ButtonStyle.success)
        add_b.callback = self._add
        back_b = discord.ui.Button(label="⬅️ Назад", style=discord.ButtonStyle.primary)
        back_b.callback = self._back
        c.add_item(discord.ui.ActionRow(add_b, back_b))
        self.add_item(c)

    def _make_remove(self, j):
        async def cb(interaction):
            exs = self.data["cats"][self.idx].setdefault("examples", [])
            if 0 <= j < len(exs):
                exs.pop(j)
            save_data(self.data)
            view = ExamplesEditor(self.data, self.guild, self.lang, self.idx)
            await interaction.response.edit_message(view=view, attachments=getattr(view, "_files", []))
        return cb

    async def _add(self, interaction):
        await interaction.response.send_modal(
            _ExampleModal(self.data, self.guild, self.lang, self.idx))

    async def _back(self, interaction):
        view = PricesEditor(self.data, self.guild, self.lang)
        await _edit(interaction, view, banner_lang=self.lang)


class _ExampleModal(discord.ui.Modal):
    author = discord.ui.TextInput(label="Автор (подпись, необязательно)", required=False,
                                  max_length=80, placeholder="напр. Cmetanochka")
    image = discord.ui.TextInput(label="Ссылка на картинку", required=True, max_length=400,
                                 placeholder="https://… (png/jpg/gif)")

    def __init__(self, data, guild, lang, idx):
        super().__init__(title="Добавить пример")
        self.data = data
        self.guild = guild
        self.lang = lang
        self.idx = idx

    async def on_submit(self, interaction):
        cat = self.data["cats"][self.idx]
        ref = await imagestore.persist(str(self.image.value).strip(), "examples")
        cat.setdefault("examples", []).append({
            "author": str(self.author.value).strip(),
            "image": ref,
        })
        save_data(self.data)
        view = ExamplesEditor(self.data, self.guild, self.lang, self.idx)
        await interaction.response.edit_message(view=view, attachments=getattr(view, "_files", []))


class CatMastersEditor(discord.ui.LayoutView):
    """Редактор цен мастеров категории: выбрать/добавить мастера, дальше - цена по размерам."""
    def __init__(self, data, guild, lang, idx):
        super().__init__(timeout=900)
        self.data = data
        self.guild = guild
        self.lang = lang
        self.idx = idx
        cat = data["cats"][idx]
        units = _CAT_UNITS.get(cat.get("emoji"), [])
        multi = len(units) > 1
        loc = cat.get(lang, {})
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## Цены мастеров · {loc.get('title', '')}"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(
            "Выбери мастера (или добавь нового) — дальше поставишь ему цену по каждому размеру. "
            "Цена сразу попадёт в канал. Пусто у мастера — «по договорённости в тикете»."))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))

        seen, masters = set(), []
        for prefix in units:
            for uid in workers.workers_for_group(workers.group_of(prefix)):
                if uid in seen:
                    continue
                seen.add(uid)
                m = guild.get_member(int(uid)) if guild else None
                if m:
                    masters.append((uid, m.display_name))

        if not masters:
            c.add_item(discord.ui.TextDisplay("*Пока нет мастеров в этой категории — добавь ниже.*"))
        else:
            for uid, name in masters:
                segs = []
                for prefix in units:
                    p = workers.price_exact(uid, prefix, lang)
                    if p:
                        seg = p.replace("\n", " · ")
                        segs.append(f"{workers.unit_short(prefix, lang)}: {seg}" if multi else seg)
                c.add_item(discord.ui.TextDisplay(f"**{name}** — {' · '.join(segs) if segs else '—'}"))
            btns = []
            for uid, name in masters[:20]:
                b = discord.ui.Button(label=f"✏️ {name[:12]}", style=discord.ButtonStyle.secondary)
                b.callback = self._make_open(uid)
                btns.append(b)
            for k in range(0, len(btns), 5):
                c.add_item(discord.ui.ActionRow(*btns[k:k + 5]))

        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        sel = discord.ui.UserSelect(placeholder="➕ Добавить мастера в эту категорию…",
                                    min_values=1, max_values=1)
        sel.callback = self._add
        c.add_item(discord.ui.ActionRow(sel))
        back = discord.ui.Button(label="⬅️ Назад", style=discord.ButtonStyle.primary)
        back.callback = self._back
        c.add_item(discord.ui.ActionRow(back))
        self.add_item(c)

    def _make_open(self, uid):
        async def cb(interaction):
            member = self.guild.get_member(int(uid))
            if member is None:
                await interaction.response.send_message("Мастер не найден.", ephemeral=True)
                return
            view = _CatMasterSizesView(self.data, self.guild, self.lang, self.idx, int(uid))
            await interaction.response.edit_message(view=view, attachments=[])
        return cb

    async def _add(self, interaction):
        uid = int(interaction.data["values"][0])
        member = self.guild.get_member(uid)
        if member is None:
            await interaction.response.send_message("Участник не найден.", ephemeral=True)
            return
        units = _CAT_UNITS.get(self.data["cats"][self.idx].get("emoji"), [])
        if not units:
            await interaction.response.send_message("У категории нет услуг.", ephemeral=True)
            return
        g = workers.group_of(units[0])
        if g and not workers.is_assigned(g, uid):
            workers.toggle(g, uid)
        try:
            role = discord.utils.get(self.guild.roles, name="🎨 Мастер")
            if role and role not in member.roles:
                await member.add_roles(role, reason="назначен мастером через редактор цен")
        except Exception:
            pass
        view = _CatMasterSizesView(self.data, self.guild, self.lang, self.idx, uid)
        await interaction.response.edit_message(view=view, attachments=[])
        try:
            await refresh_channels(interaction.client)
        except Exception:
            pass
        try:
            import embeds
            await embeds.repost_order_menus(interaction.client)
        except Exception:
            pass

    async def _back(self, interaction):
        view = PricesEditor(self.data, self.guild, self.lang)
        await _edit(interaction, view, banner_lang=self.lang)


class _CatMasterSizesView(discord.ui.LayoutView):
    """Мастер × категория: цена по каждому размеру (кнопка на размер)."""
    def __init__(self, data, guild, lang, idx, uid):
        super().__init__(timeout=900)
        self.data = data
        self.guild = guild
        self.lang = lang
        self.idx = idx
        self.uid = uid
        cat = data["cats"][idx]
        units = _CAT_UNITS.get(cat.get("emoji"), [])
        member = guild.get_member(int(uid))
        name = member.display_name if member else str(uid)
        loc = cat.get(lang, {})
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## {name} · {loc.get('title', '')}"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(
            "Нажми на размер и задай цену (RU ₽ / EN $). Пусто — «по договорённости»."))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        for prefix in units:
            p = (workers.price_exact(uid, prefix, lang) or "—").replace("\n", " · ")
            c.add_item(discord.ui.TextDisplay(f"**{workers.unit_short(prefix, lang)}** — {p}"))
        btns = []
        for prefix in units:
            has = bool(workers.price_exact(uid, prefix, lang))
            b = discord.ui.Button(
                label=workers.unit_short(prefix, "ru") + ("  ✓" if has else ""),
                emoji=workers.unit_emoji(prefix),
                style=discord.ButtonStyle.success if has else discord.ButtonStyle.secondary)
            b.callback = self._make_edit(prefix)
            btns.append(b)
        for k in range(0, len(btns), 5):
            c.add_item(discord.ui.ActionRow(*btns[k:k + 5]))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        back = discord.ui.Button(label="К списку мастеров", emoji="⬅️", style=discord.ButtonStyle.primary)
        back.callback = self._back
        rm = discord.ui.Button(label="Убрать из категории", emoji="🗑", style=discord.ButtonStyle.danger)
        rm.callback = self._remove
        c.add_item(discord.ui.ActionRow(back, rm))
        self.add_item(c)

    def _make_edit(self, prefix):
        async def cb(interaction):
            member = self.guild.get_member(int(self.uid))
            if member is None:
                await interaction.response.send_message("Мастер не найден.", ephemeral=True)
                return
            await interaction.response.send_modal(
                _CatPriceModal(self.data, self.guild, self.lang, self.idx, member, prefix))
        return cb

    async def _remove(self, interaction):
        cat = self.data["cats"][self.idx]
        units = _CAT_UNITS.get(cat.get("emoji"), [])
        groups = {workers.group_of(p) for p in units if workers.group_of(p)}
        for g in groups:
            if workers.is_assigned(g, self.uid):
                workers.toggle(g, self.uid)
                try:
                    import utils
                    await utils.apply_worker_access(self.guild, self.uid, g, False)
                except Exception:
                    pass
        try:
            member = self.guild.get_member(int(self.uid))
            role = discord.utils.get(self.guild.roles, name="🎨 Мастер")
            if member and role and role in member.roles and not workers.groups_of_user(self.uid):
                await member.remove_roles(role, reason="снят с категории через редактор цен")
        except Exception:
            pass
        view = CatMastersEditor(self.data, self.guild, self.lang, self.idx)
        await interaction.response.edit_message(view=view, attachments=[])
        try:
            await refresh_channels(interaction.client)
        except Exception:
            pass
        try:
            import embeds
            await embeds.repost_order_menus(interaction.client)
        except Exception:
            pass

    async def _back(self, interaction):
        view = CatMastersEditor(self.data, self.guild, self.lang, self.idx)
        await interaction.response.edit_message(view=view, attachments=[])


class _CatPriceModal(discord.ui.Modal):
    """Цена мастера для одного размера - из редактора цен."""
    def __init__(self, data, guild, lang, idx, member, prefix):
        label = workers.unit_label(prefix)
        super().__init__(title=f"Цена · {member.display_name} · {label}"[:45])
        self.data = data
        self.guild = guild
        self.lang = lang
        self.idx = idx
        self.member = member
        self.prefix = prefix
        entry = workers.get_profile(member.id)["prices"].get(prefix, {})
        self._ru = discord.ui.TextInput(
            label="Цена — RU (₽)", style=discord.TextStyle.paragraph, required=False,
            max_length=400, default=entry.get("ru", ""),
            placeholder="Короткая цена для канала, напр. Скин: 750₽ · Ears-mod: 850₽")
        self._en = discord.ui.TextInput(
            label="Цена — EN ($)", style=discord.TextStyle.paragraph, required=False,
            max_length=400, default=entry.get("en", ""), placeholder="Skin: $20 · Ears-mod: $25")
        self.add_item(self._ru)
        self.add_item(self._en)

    async def on_submit(self, interaction):
        workers.set_price(self.member.id, self.prefix, str(self._ru.value).strip(),
                          str(self._en.value).strip())
        view = _CatMasterSizesView(self.data, self.guild, self.lang, self.idx, self.member.id)
        await interaction.response.edit_message(view=view, attachments=[])
        try:
            await refresh_channels(interaction.client)
        except Exception:
            pass
        try:
            import embeds
            await embeds.refresh_order_menus(interaction.client)
        except Exception:
            pass
        try:
            import utils
            await utils.update_master_tickets(interaction.client, self.member.id)
        except Exception:
            pass


class PricesEntry(discord.ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Редактор цен"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(
            "Редактируй прайс на двух языках (RU/EN) с живым превью. Каждая категория — "
            "свой блок с картинкой. Публикация в свой канал по языку."))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large, visible=False))
        b = discord.ui.Button(label="💳 Редактировать цены", style=discord.ButtonStyle.primary,
                              custom_id="prices_edit")
        b.callback = self.open
        c.add_item(discord.ui.ActionRow(b))
        self.add_item(c)

    async def open(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return
        data = load_data()
        view = PricesEditor(data, interaction.guild, "ru")
        files = []
        f = _banner_file("ru")
        if f:
            files.append(f)
        files += list(getattr(view, "_files", []) or [])
        await interaction.response.send_message(view=view, files=files, ephemeral=True)


async def send_entry(channel):
    await channel.send(view=PricesEntry())

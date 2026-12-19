"""
Работники по категориям услуг.

- Назначаешь конкретных людей на группу (Арты / Figura / Скины / Предметы / …).
- Когда открывается тикет категории - назначенные получают доступ к каналу (без пинга).
- Считается число выполненных заказов на каждого (засчитывается тому, кто закрыл тикет,
  если он назначен на эту категорию).

Данные - workers.json:
  { "groups": { "arts": [id, ...], ... }, "stats": { "id": N, ... } }
"""
import os
import json
import discord

import config
import imagestore
from config import CATEGORY_ARCHIVE

_FILE = "workers.json"

GROUPS = {
    "arts":   ("🎨", "Арты"),
    "figura": ("🧍", "Figura"),
    "skin":   ("👕", "Скины"),
    "item":   ("📦", "Предметы"),
    "scr":    ("📜", "Скрипты"),
    "sti":    ("🩹", "Стикеры"),
    "sale":   ("🏷", "Продажа"),
}

_PREFIX_GROUP = {
    "skin": "skin",
    "item": "item",
    "sale": "sale",
    "figura-s": "figura", "figura-m": "figura", "figura-l": "figura",
    "bust": "arts", "h-body": "arts", "f-body": "arts",
    "sti": "sti",
    "scr": "scr",
}

CLUSTERS = {
    "art":  ("Арты / Стикеры", "Arts / Stickers", ["arts", "sti"]),
    "shop": ("Скины / Предметы / Продажа / Figura", "Skins / Items / Sale / Figura",
             ["skin", "item", "sale", "figura"]),
    "scr":  ("Скрипты", "Scripts", ["scr"]),
}

_GROUP_CLUSTER = {g: ck for ck, (_ru, _en, gs) in CLUSTERS.items() for g in gs}

_SHORT = {
    "art": "Арты/Стикеры",
    "shop": "Скины/Предметы/Продажа/Figura",
    "scr": "Скрипты",
}


def cluster_of_group(group):
    return _GROUP_CLUSTER.get(group)


def cluster_of_prefix(prefix):
    return cluster_of_group(group_of(prefix))


def group_of(prefix):
    return _PREFIX_GROUP.get(prefix)


PRICE_UNITS = [
    ("skin",     "👕", "Скины"),
    ("figura-s", "🧍", "Figura · Маленькая"),
    ("figura-m", "🧍", "Figura · Средняя"),
    ("figura-l", "🧍", "Figura · Большая"),
    ("bust",     "🎨", "Арт · бюст"),
    ("h-body",   "🎨", "Арт · полурост"),
    ("f-body",   "🎨", "Арт · полный рост"),
    ("item",     "📦", "Предметы"),
    ("scr",      "📜", "Скрипты"),
    ("sti",      "🩹", "Стикеры"),
    ("sale",     "🏷", "Продажа"),
]
_UNIT_LABEL = {p: (e, l) for p, e, l in PRICE_UNITS}
_UNIT_SHORT = {
    "skin": ("Скин", "Skin"),
    "figura-s": ("Маленькая", "Small"), "figura-m": ("Средняя", "Medium"), "figura-l": ("Большая", "Large"),
    "bust": ("Бюст", "Bust"), "h-body": ("Полурост", "Half-body"), "f-body": ("Полный рост", "Full-body"),
    "item": ("Предметы", "Items"), "scr": ("Скрипты", "Scripts"),
    "sti": ("Стикеры", "Stickers"), "sale": ("Продажа", "Sale"),
}


def unit_label(prefix):
    return _UNIT_LABEL.get(prefix, ("", prefix))[1]


def unit_emoji(prefix):
    return _UNIT_LABEL.get(prefix, ("", prefix))[0]


def unit_short(prefix, lang):
    ru, en = _UNIT_SHORT.get(prefix, (prefix, prefix))
    return ru if lang == "ru" else en


def _load():
    d = {}
    if os.path.exists(_FILE):
        try:
            with open(_FILE, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            d = {}
    d.setdefault("groups", {})
    d.setdefault("stats", {})
    d.setdefault("profiles", {})
    changed = False
    if "shop" in d["groups"]:
        members = [int(x) for x in d["groups"].pop("shop")]
        for g in ("skin", "item", "sale", "figura"):
            dst = set(int(x) for x in d["groups"].get(g, []))
            dst.update(members)
            d["groups"][g] = list(dst)
        changed = True
    if d["groups"].get("arts") and not d["groups"].get("sti"):
        d["groups"]["sti"] = list(int(x) for x in d["groups"]["arts"])
        changed = True
    if changed:
        _save(d)
    for g in GROUPS:
        d["groups"].setdefault(g, [])
    return d


def _save(d):
    with open(_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def workers_for_group(group):
    return [int(x) for x in _load()["groups"].get(group, [])]


def workers_for_prefix(prefix):
    g = group_of(prefix)
    return workers_for_group(g) if g else []


def is_assigned(group, uid):
    return int(uid) in workers_for_group(group)


def groups_of_user(uid):
    d = _load()
    uid = int(uid)
    return [g for g in GROUPS if uid in [int(x) for x in d["groups"].get(g, [])]]


def toggle(group, uid):
    """Добавить/убрать работника из группы. Возвращает True если добавлен."""
    d = _load()
    uid = int(uid)
    lst = [int(x) for x in d["groups"].get(group, [])]
    if uid in lst:
        lst.remove(uid)
        added = False
    else:
        lst.append(uid)
        added = True
    d["groups"][group] = lst
    _save(d)
    return added


def bump_stat(uid):
    d = _load()
    key = str(int(uid))
    d["stats"][key] = int(d["stats"].get(key, 0)) + 1
    _save(d)
    return d["stats"][key]


def stat_of(uid):
    return int(_load()["stats"].get(str(int(uid)), 0))


def all_stats():
    return _load()["stats"]


def get_profile(uid):
    p = _load()["profiles"].get(str(int(uid)), {})
    legacy = p.get("style", "")
    return {
        "style_ru": p.get("style_ru", legacy),
        "style_en": p.get("style_en", legacy),
        "images": dict(p.get("images", {})),
        "legacy_image": p.get("image", ""),
        "active": p.get("active", True),
        "pay": p.get("pay", ""),
        "limit": int(p.get("limit", 0) or 0),
        "prices": dict(p.get("prices", {})),
        "price_ru": p.get("price_ru", ""),
        "price_en": p.get("price_en", ""),
    }


_PKEYS = ("ru", "en", "tru", "ten", "xru", "xen")


def _save_price_entry(uid, key, updates):
    d = _load()
    p = d["profiles"].setdefault(str(int(uid)), {})
    prices = dict(p.get("prices", {}))
    cur = dict(prices.get(key, {}))
    cur.update(updates)
    if any(cur.get(k) for k in _PKEYS):
        prices[key] = cur
    else:
        prices.pop(key, None)
    p["prices"] = prices
    _save(d)


def set_price(uid, key, price_ru, price_en):
    """Короткая цена мастера для КАНАЛА цен (по размеру). Текст тикета не трогает."""
    _save_price_entry(uid, key, {"ru": price_ru, "en": price_en})


def set_ticket_text(uid, key, tru, ten, xru, xen):
    """Текст ТИКЕТА мастера по размеру: Расценка (tru/ten) + Дополнительно (xru/xen).
    Короткую цену канала (ru/en) не трогает."""
    _save_price_entry(uid, key, {"tru": tru, "ten": ten, "xru": xru, "xen": xen})


def ticket_price_for(uid, prefix, lang):
    """Расценка для ТИКЕТА: свой текст тикета (tru/ten) если задан, иначе короткая цена
    канала, иначе базовая расценка услуги."""
    e = _load()["profiles"].get(str(int(uid)), {}).get("prices", {}).get(prefix) or {}
    v = e.get("tru" if lang == "ru" else "ten") or e.get("ten" if lang == "ru" else "tru")
    return v or price_for(uid, prefix, lang)


def extra_for(uid, prefix, lang):
    """Текст «Дополнительно» тикета мастера. None - не задавал (базовый), '' - убрал, текст - свой."""
    e = _load()["profiles"].get(str(int(uid)), {}).get("prices", {}).get(prefix)
    if not e or ("xru" not in e and "xen" not in e):
        return None
    return e.get("xru" if lang == "ru" else "xen", "")


def price_exact(uid, prefix, lang):
    """Цена, заданная ИМЕННО для этого размера (без фолбэка на группу). Для канала цен."""
    entry = _load()["profiles"].get(str(int(uid)), {}).get("prices", {}).get(prefix) or {}
    return entry.get(lang) or entry.get("en" if lang == "ru" else "ru") or ""


def price_for(uid, prefix, lang):
    """Прайс мастера для размера. Фолбэк: размер -> группа (старые данные) -> другой язык
    -> старый общий прайс. Для тикета и карточки выбора."""
    p = _load()["profiles"].get(str(int(uid)), {})
    prices = p.get("prices", {})
    entry = prices.get(prefix) or prices.get(group_of(prefix)) or {}
    val = entry.get(lang) or entry.get("en" if lang == "ru" else "ru")
    if val:
        return val
    legacy_primary = p.get("price_ru") if lang == "ru" else p.get("price_en")
    legacy_other = p.get("price_en") if lang == "ru" else p.get("price_ru")
    return legacy_primary or legacy_other or ""


def get_pay(uid):
    return _load()["profiles"].get(str(int(uid)), {}).get("pay", "") or ""


def set_pay(uid, text):
    d = _load()
    p = d["profiles"].setdefault(str(int(uid)), {})
    p["pay"] = text
    _save(d)


def get_limit(uid):
    return int(_load()["profiles"].get(str(int(uid)), {}).get("limit", 0) or 0)


def set_limit(uid, n):
    d = _load()
    p = d["profiles"].setdefault(str(int(uid)), {})
    try:
        p["limit"] = max(0, int(n))
    except (TypeError, ValueError):
        p["limit"] = 0
    _save(d)


def set_style(uid, style_ru, style_en):
    d = _load()
    p = d["profiles"].setdefault(str(int(uid)), {})
    p["style_ru"] = style_ru
    p["style_en"] = style_en
    p.pop("style", None)
    _save(d)


def set_image(uid, group, url):
    d = _load()
    p = d["profiles"].setdefault(str(int(uid)), {})
    imgs = dict(p.get("images", {}))
    if url:
        imgs[group] = url
    else:
        imgs.pop(group, None)
    p["images"] = imgs
    p.pop("image", None)
    _save(d)


def image_for(uid, prefix):
    """Картинка-пример для конкретной услуги (группы); фолбэк на кластер и старое единое фото."""
    return image_for_group(uid, group_of(prefix))


def image_for_group(uid, group):
    """Картинка-пример для конкретной группы; фолбэк на кластер и старое единое фото."""
    ck = cluster_of_group(group)
    p = _load()["profiles"].get(str(int(uid)), {})
    imgs = p.get("images", {})
    return imgs.get(group) or imgs.get(ck) or p.get("image", "") or ""


def style_for(uid, lang):
    """Описание стиля на нужном языке (с фолбэком на другой, если пусто)."""
    p = get_profile(uid)
    primary = p["style_ru"] if lang == "ru" else p["style_en"]
    other = p["style_en"] if lang == "ru" else p["style_ru"]
    return primary or other or ""


def _style_summary(prof):
    parts = []
    if prof["style_ru"]:
        parts.append(f"Стиль (RU): {prof['style_ru']}")
    if prof["style_en"]:
        parts.append(f"Style (EN): {prof['style_en']}")
    return "\n".join(parts)


def _price_summary(prof):
    prices = prof.get("prices", {})
    lines = []
    for prefix, emoji, label in PRICE_UNITS:
        e = prices.get(prefix)
        if not e:
            continue
        val = (e.get("ru") or e.get("en") or "").replace("\n", " · ")
        if val:
            lines.append(f"{emoji} **{label}:** {val}")
    if not lines and (prof.get("price_ru") or prof.get("price_en")):
        lines.append(prof.get("price_ru") or prof.get("price_en"))
    return "\n".join(lines)


def _queue_line(member):
    """Строка «Очередь: N / лимит» для карточек мастера."""
    lim = get_limit(member.id)
    try:
        import utils
        n = utils.worker_open_count(member.guild, member.id)
    except Exception:
        n = None
    if n is None:
        return f"Лимит очереди: **{lim or '∞'}**"
    if lim:
        full = "  ·  заполнена" if n >= lim else ""
        return f"Очередь: **{n} / {lim}**{full}"
    return f"Очередь: **{n}** (лимит не задан)"


def is_active(uid):
    return bool(_load()["profiles"].get(str(int(uid)), {}).get("active", True))


def set_active(uid, active):
    d = _load()
    p = d["profiles"].setdefault(str(int(uid)), {})
    p["active"] = bool(active)
    _save(d)
    return p["active"]


def toggle_active(uid):
    return set_active(uid, not is_active(uid))


def active_workers_for_prefix(prefix):
    """Только те исполнители группы, кто сейчас принимает заказы."""
    return [w for w in workers_for_prefix(prefix) if is_active(w)]


def is_worker(uid):
    d = _load()
    uid = int(uid)
    if str(uid) in d["profiles"]:
        return True
    return any(uid in [int(x) for x in ids] for ids in d["groups"].values())


def all_worker_ids():
    """Все назначенные работники (уникальные id по всем группам)."""
    d = _load()
    s = set()
    for ids in d["groups"].values():
        s.update(int(x) for x in ids)
    return s


async def apply_worker_access(guild, uid, group, allow):
    """Дать/забрать доступ работнику ко всем ОТКРЫТЫМ тикетам его группы."""
    member = guild.get_member(int(uid))
    if member is None:
        return
    try:
        data = config.SHEET.get_all_values()
    except Exception:
        return
    names = set()
    for i, row in enumerate(data):
        if i == 0 or len(row) < 4:
            continue
        if group_of(row[0]) == group:
            names.add(row[3])
    for ch in guild.text_channels:
        cat = ch.category.id if ch.category else None
        if cat == CATEGORY_ARCHIVE or ch.name not in names:
            continue
        try:
            if allow:
                await ch.set_permissions(member, view_channel=True,
                                         send_messages=True, read_message_history=True)
            else:
                await ch.set_permissions(member, overwrite=None)
        except discord.HTTPException:
            pass


def _air(c, big=True):
    sp = discord.SeparatorSpacing.large if big else discord.SeparatorSpacing.small
    c.add_item(discord.ui.Separator(spacing=sp, visible=False))


class WorkersEntry(discord.ui.LayoutView):
    """Карточка управления работниками (в админ-канале, персистентная)."""
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Работники"))
        _air(c, big=False)
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Выбери человека — откроется меню, где галочками отмечаешь, по каким "
            "категориям он работает. Работники получают доступ к тикетам своих категорий "
            "(без пинга). Число выполненных заказов считается автоматически."))
        _air(c)
        sel = discord.ui.UserSelect(placeholder="Выбрать работника…",
                                    custom_id="workers_pick", min_values=1, max_values=1)
        sel.callback = self._pick
        c.add_item(discord.ui.ActionRow(sel))
        _air(c)
        b_stats = discord.ui.Button(label="📊 Статистика", style=discord.ButtonStyle.secondary,
                                    custom_id="workers_stats")
        b_stats.callback = self._stats
        b_list = discord.ui.Button(label="📋 Список", style=discord.ButtonStyle.secondary,
                                   custom_id="workers_list")
        b_list.callback = self._list
        c.add_item(discord.ui.ActionRow(b_stats, b_list))
        self.add_item(c)

    async def _check(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return False
        return True

    async def _pick(self, interaction):
        if not await self._check(interaction):
            return
        uid = int(interaction.data["values"][0])
        member = interaction.guild.get_member(uid)
        if member is None:
            await interaction.response.send_message("Не удалось найти участника.", ephemeral=True)
            return
        await interaction.response.send_message(view=WorkerEditView(member), ephemeral=True)

    async def _stats(self, interaction):
        if not await self._check(interaction):
            return
        d = all_stats()
        rows = sorted(d.items(), key=lambda x: -int(x[1]))
        lines = []
        for uid, cnt in rows:
            m = interaction.guild.get_member(int(uid))
            name = m.display_name if m else f"ID {uid}"
            lines.append(f"**{cnt}** — {name}")
        text = "## Выполнено заказов\n\n" + ("\n".join(lines) if lines else "Пока нет данных.")
        await interaction.response.send_message(view=_text_view(text), ephemeral=True)

    async def _list(self, interaction):
        if not await self._check(interaction):
            return
        parts = ["## 📋 Работники по категориям", ""]
        for g, (emoji, label) in GROUPS.items():
            ids = workers_for_group(g)
            names = []
            for uid in ids:
                m = interaction.guild.get_member(int(uid))
                nm = m.mention if m else f"ID {uid}"
                if not is_active(uid):
                    nm += " ⏸"
                names.append(nm)
            parts.append(f"{emoji} **{label}:** " + (", ".join(names) if names else "—"))
        await interaction.response.send_message(view=_text_view("\n".join(parts)), ephemeral=True)


class WorkerEditView(discord.ui.LayoutView):
    """Эфемерное меню: категории, стиль и пауза конкретного работника."""
    def __init__(self, member):
        super().__init__(timeout=300)
        self.member = member
        prof = get_profile(member.id)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## {member.display_name}"))
        _air(c, big=False)
        status = "принимает заказы" if prof["active"] else "на паузе"
        c.add_item(discord.ui.TextDisplay(
            f"Выполнено заказов: **{stat_of(member.id)}**\nСтатус: **{status}**\n"
            f"{_queue_line(member)}"))
        summ = _style_summary(prof)
        if summ:
            c.add_item(discord.ui.TextDisplay(summ))
        psumm = _price_summary(prof)
        if psumm:
            c.add_item(discord.ui.TextDisplay(psumm))
        if prof["pay"]:
            c.add_item(discord.ui.TextDisplay(f"Реквизиты:\n{prof['pay']}"))
        _air(c, big=False)
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Нажми на категорию, чтобы добавить или убрать работника:"))
        _air(c, big=False)
        assigned = groups_of_user(member.id)
        btns = []
        for g, (emoji, label) in GROUPS.items():
            on = g in assigned
            b = discord.ui.Button(
                label=label, emoji=emoji,
                style=discord.ButtonStyle.success if on else discord.ButtonStyle.secondary)
            b.callback = self._make_toggle(g)
            btns.append(b)
        for i in range(0, len(btns), 5):
            c.add_item(discord.ui.ActionRow(*btns[i:i + 5]))
        _air(c, big=False)
        b_style = discord.ui.Button(label="Стиль", emoji="🎨", style=discord.ButtonStyle.primary)
        b_style.callback = self._edit_style
        b_images = discord.ui.Button(label="Картинки", emoji="🖼", style=discord.ButtonStyle.primary)
        b_images.callback = self._edit_images
        b_price = discord.ui.Button(label="Прайс", emoji="🏷", style=discord.ButtonStyle.primary)
        b_price.callback = self._edit_price
        b_pay = discord.ui.Button(label="Реквизиты", emoji="💳", style=discord.ButtonStyle.primary)
        b_pay.callback = self._edit_pay
        b_limit = discord.ui.Button(label="Лимит очереди", emoji="📊", style=discord.ButtonStyle.primary)
        b_limit.callback = self._edit_limit
        b_ticket = discord.ui.Button(label="Текст тикета", emoji="🎟", style=discord.ButtonStyle.primary)
        b_ticket.callback = self._edit_ticket
        b_earn = discord.ui.Button(label="Заработок", emoji="💰", style=discord.ButtonStyle.primary)
        b_earn.callback = self._open_earnings
        b_pause = discord.ui.Button(
            label="Снять с паузы" if not prof["active"] else "Поставить на паузу",
            emoji="▶️" if not prof["active"] else "⏸",
            style=discord.ButtonStyle.success if not prof["active"] else discord.ButtonStyle.secondary)
        b_pause.callback = self._toggle_pause
        c.add_item(discord.ui.ActionRow(b_style, b_images, b_price, b_pay, b_limit))
        c.add_item(discord.ui.ActionRow(b_ticket, b_earn, b_pause))
        self.add_item(c)

    def _make_toggle(self, group):
        async def cb(interaction):
            added = toggle(group, self.member.id)
            try:
                role = discord.utils.get(interaction.guild.roles, name="🎨 Мастер")
                if role:
                    has_any = bool(groups_of_user(self.member.id))
                    if has_any and role not in self.member.roles:
                        await self.member.add_roles(role, reason="назначен мастером")
                    elif not has_any and role in self.member.roles:
                        await self.member.remove_roles(role, reason="снят с мастеров")
            except Exception:
                pass
            await interaction.response.edit_message(view=WorkerEditView(self.member))
            try:
                await apply_worker_access(interaction.guild, self.member.id, group, added)
            except Exception:
                pass
            try:
                import embeds
                await embeds.repost_order_menus(interaction.client)
            except Exception:
                pass
            try:
                import prices
                await prices.refresh_channels(interaction.client)
            except Exception:
                pass
        return cb

    async def _edit_style(self, interaction):
        await interaction.response.send_modal(_StyleModal(self.member, back=True))

    async def _edit_price(self, interaction):
        await interaction.response.edit_message(view=WorkerPricesView(self.member, self_mode=False))

    async def _edit_ticket(self, interaction):
        await interaction.response.edit_message(view=WorkerTicketTextView(self.member, self_mode=False))

    async def _edit_pay(self, interaction):
        await interaction.response.send_modal(_PayModal(self.member, back=True))

    async def _edit_limit(self, interaction):
        await interaction.response.send_modal(_LimitModal(self.member, back=True))

    async def _edit_images(self, interaction):
        view = WorkerImagesView(self.member, self_mode=False)
        await interaction.response.edit_message(view=view, attachments=getattr(view, "_files", []))

    async def _open_earnings(self, interaction):
        import earnings
        await interaction.response.send_message(
            view=earnings.EarningsUserView(self.member, can_edit=True), ephemeral=True)

    async def _toggle_pause(self, interaction):
        toggle_active(self.member.id)
        await interaction.response.edit_message(view=WorkerEditView(self.member))
        try:
            import embeds
            await embeds.repost_order_menus(interaction.client)
        except Exception:
            pass


class _StyleModal(discord.ui.Modal):
    """Стиль мастера на двух языках."""
    def __init__(self, member, back=False):
        super().__init__(title=f"Стиль · {member.display_name}"[:45])
        self.member = member
        self.back = back
        prof = get_profile(member.id)
        self._style_ru = discord.ui.TextInput(
            label="Стиль — русский", style=discord.TextStyle.paragraph, required=False,
            max_length=300, default=prof["style_ru"],
            placeholder="напр. аниме, мягкий лайн, яркие цвета")
        self._style_en = discord.ui.TextInput(
            label="Style — English", style=discord.TextStyle.paragraph, required=False,
            max_length=300, default=prof["style_en"],
            placeholder="e.g. anime, soft lines, vivid colors")
        self.add_item(self._style_ru)
        self.add_item(self._style_en)

    async def on_submit(self, interaction):
        set_style(self.member.id, str(self._style_ru.value).strip(),
                  str(self._style_en.value).strip())
        view = WorkerEditView(self.member) if self.back else WorkerSelfView(self.member)
        await interaction.response.edit_message(view=view)


class _PayModal(discord.ui.Modal):
    """Реквизиты мастера - одно свободное поле (Sber / Tinkoff / PayPal / крипта - что угодно)."""
    def __init__(self, member, back=False):
        super().__init__(title=f"Реквизиты · {member.display_name}"[:45])
        self.member = member
        self.back = back
        self._pay = discord.ui.TextInput(
            label="Ваши реквизиты", style=discord.TextStyle.paragraph, required=False,
            max_length=800, default=get_pay(member.id),
            placeholder="напр.\nСбер 2202 2000 0000 0000\nTinkoff 5536 ...\nPayPal you@mail.com")
        self.add_item(self._pay)

    async def on_submit(self, interaction):
        set_pay(self.member.id, str(self._pay.value).strip())
        view = WorkerEditView(self.member) if self.back else WorkerSelfView(self.member)
        await interaction.response.edit_message(view=view)


class _LimitModal(discord.ui.Modal):
    """Лимит очереди мастера: сколько заказов он одновременно берёт (0 = без лимита)."""
    def __init__(self, member, back=False):
        super().__init__(title=f"Лимит очереди · {member.display_name}"[:45])
        self.member = member
        self.back = back
        self._lim = discord.ui.TextInput(
            label="Лимит очереди (0 = без лимита)", required=False, max_length=4,
            default=str(get_limit(member.id) or ""), placeholder="напр. 5")
        self.add_item(self._lim)

    async def on_submit(self, interaction):
        raw = str(self._lim.value).strip()
        set_limit(self.member.id, raw if raw else 0)
        view = WorkerEditView(self.member) if self.back else WorkerSelfView(self.member)
        await interaction.response.edit_message(view=view)
        try:
            import embeds
            await embeds.repost_order_menus(interaction.client)
        except Exception:
            pass


class _PriceModal(discord.ui.Modal):
    """Прайс мастера для ОДНОЙ категории на двух языках (₽ для RU, $ для EN)."""
    def __init__(self, member, prefix, self_mode):
        self.member = member
        self.prefix = prefix
        self.self_mode = self_mode
        label = unit_label(prefix)
        super().__init__(title=f"Цена · {label}"[:45])
        entry = get_profile(member.id)["prices"].get(prefix, {})
        self._price_ru = discord.ui.TextInput(
            label="Цена — RU (₽)", style=discord.TextStyle.paragraph, required=False,
            max_length=400, default=entry.get("ru", ""),
            placeholder="Короткая цена для канала, напр. Скин: 750₽ · Ears-mod: 850₽")
        self._price_en = discord.ui.TextInput(
            label="Цена — EN ($)", style=discord.TextStyle.paragraph, required=False,
            max_length=400, default=entry.get("en", ""),
            placeholder="Skin: $20 · Ears-mod: $25")
        self.add_item(self._price_ru)
        self.add_item(self._price_en)

    async def on_submit(self, interaction):
        set_price(self.member.id, self.prefix, str(self._price_ru.value).strip(),
                  str(self._price_en.value).strip())
        await interaction.response.edit_message(
            view=WorkerPricesView(self.member, self.self_mode))
        try:
            import prices
            await prices.refresh_channels(interaction.client)
        except Exception:
            pass
        try:
            import utils
            await utils.update_master_tickets(interaction.client, self.member.id)
        except Exception:
            pass


class WorkerPricesView(discord.ui.LayoutView):
    """Раздел прайса: своя цена на каждый размер/услугу, на двух языках.
    Арты и Figura разбиты по размерам."""
    def __init__(self, member, self_mode=False):
        super().__init__(timeout=300)
        self.member = member
        self.self_mode = self_mode
        prices = get_profile(member.id)["prices"]
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## Прайс · {member.display_name}"))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Своя цена под каждый размер/услугу, на двух языках (₽ / $). ✓ — цена задана. "
            "Арты и Figura — по размерам отдельно."))
        _air(c, big=False)
        btns = []
        for prefix, emoji, _label in PRICE_UNITS:
            has = "  ✓" if prices.get(prefix) else ""
            b = discord.ui.Button(
                label=f"{unit_short(prefix, 'ru')}{has}", emoji=emoji,
                style=discord.ButtonStyle.success if prices.get(prefix) else discord.ButtonStyle.secondary)
            b.callback = self._make_edit(prefix)
            btns.append(b)
        for i in range(0, len(btns), 5):
            c.add_item(discord.ui.ActionRow(*btns[i:i + 5]))
        _air(c, big=False)
        back = discord.ui.Button(label="Назад", emoji="⬅️", style=discord.ButtonStyle.primary)
        back.callback = self._back
        c.add_item(discord.ui.ActionRow(back))
        self.add_item(c)

    def _make_edit(self, prefix):
        async def cb(interaction):
            if self.self_mode and interaction.user.id != self.member.id:
                await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
                return
            await interaction.response.send_modal(_PriceModal(self.member, prefix, self.self_mode))
        return cb

    async def _back(self, interaction):
        if self.self_mode and interaction.user.id != self.member.id:
            await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
            return
        view = WorkerSelfView(self.member) if self.self_mode else WorkerEditView(self.member)
        await interaction.response.edit_message(view=view)


class _TicketTextModal(discord.ui.Modal):
    """Текст ТИКЕТА мастера по размеру: Расценка (RU/EN) + Дополнительно (RU/EN).
    Короткую цену канала не меняет."""
    def __init__(self, member, prefix, self_mode):
        self.member = member
        self.prefix = prefix
        self.self_mode = self_mode
        label = unit_label(prefix)
        super().__init__(title=f"Тикет · {label}"[:45])
        e = get_profile(member.id)["prices"].get(prefix, {})
        self._tru = discord.ui.TextInput(
            label="Расценка (в тикете) — RU", style=discord.TextStyle.paragraph, required=False,
            max_length=800, default=e.get("tru", "") or e.get("ru", ""),
            placeholder="напр.\nПолный скин — 750₽\nС Ears-mod — 850₽")
        self._ten = discord.ui.TextInput(
            label="Расценка (в тикете) — EN", style=discord.TextStyle.paragraph, required=False,
            max_length=800, default=e.get("ten", "") or e.get("en", ""),
            placeholder="e.g. Full skin — $20")
        self._xru = discord.ui.TextInput(
            label="Дополнительно — RU", style=discord.TextStyle.paragraph, required=False,
            max_length=800, default=e.get("xru", ""),
            placeholder="Текст под расценкой. Пусто = без блока «Дополнительно».")
        self._xen = discord.ui.TextInput(
            label="Дополнительно — EN", style=discord.TextStyle.paragraph, required=False,
            max_length=800, default=e.get("xen", ""), placeholder="Empty = no block.")
        self.add_item(self._tru)
        self.add_item(self._ten)
        self.add_item(self._xru)
        self.add_item(self._xen)

    async def on_submit(self, interaction):
        set_ticket_text(self.member.id, self.prefix, str(self._tru.value).strip(),
                        str(self._ten.value).strip(), str(self._xru.value).strip(),
                        str(self._xen.value).strip())
        await interaction.response.edit_message(
            view=WorkerTicketTextView(self.member, self.self_mode))
        try:
            import utils
            await utils.update_master_tickets(interaction.client, self.member.id)
        except Exception:
            pass


class WorkerTicketTextView(discord.ui.LayoutView):
    """Текст тикета по размеру: Расценка + Дополнительно (отдельно от цены канала)."""
    def __init__(self, member, self_mode=False):
        super().__init__(timeout=300)
        self.member = member
        self.self_mode = self_mode
        prices = get_profile(member.id)["prices"]
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## Текст тикета · {member.display_name}"))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Расценка и «Дополнительно» так, как они видны В ТИКЕТЕ, по каждому размеру. "
            "Правишь тут — короткая цена в канале НЕ меняется. ✓ — задано."))
        _air(c, big=False)
        btns = []
        for prefix, emoji, _label in PRICE_UNITS:
            e = prices.get(prefix, {})
            has = "  ✓" if (e.get("tru") or e.get("ten") or e.get("xru") or e.get("xen")) else ""
            b = discord.ui.Button(
                label=f"{unit_short(prefix, 'ru')}{has}", emoji=emoji,
                style=discord.ButtonStyle.success if has else discord.ButtonStyle.secondary)
            b.callback = self._make_edit(prefix)
            btns.append(b)
        for i in range(0, len(btns), 5):
            c.add_item(discord.ui.ActionRow(*btns[i:i + 5]))
        _air(c, big=False)
        back = discord.ui.Button(label="Назад", emoji="⬅️", style=discord.ButtonStyle.primary)
        back.callback = self._back
        c.add_item(discord.ui.ActionRow(back))
        self.add_item(c)

    def _make_edit(self, prefix):
        async def cb(interaction):
            if self.self_mode and interaction.user.id != self.member.id:
                await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
                return
            await interaction.response.send_modal(_TicketTextModal(self.member, prefix, self.self_mode))
        return cb

    async def _back(self, interaction):
        if self.self_mode and interaction.user.id != self.member.id:
            await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
            return
        view = WorkerSelfView(self.member) if self.self_mode else WorkerEditView(self.member)
        await interaction.response.edit_message(view=view)


class WorkerImagesView(discord.ui.LayoutView):
    """Раздел картинок: своя картинка-пример под каждую услугу (группу)."""
    def __init__(self, member, self_mode=False):
        super().__init__(timeout=300)
        self.member = member
        self.self_mode = self_mode
        prof = get_profile(member.id)
        imgs = prof["images"]
        self._files = []
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## Картинки · {member.display_name}"))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Своя картинка-пример под каждую услугу. ✓ — картинка задана."))
        _air(c, big=False)
        shown = False
        for g, (emoji, label) in GROUPS.items():
            ref = imgs.get(g)
            if ref and imagestore.add_gallery(c, ref, self._files):
                c.add_item(discord.ui.TextDisplay(f"-# {emoji} {label}"))
                shown = True
        if shown:
            _air(c, big=False)
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
            _air(c, big=False)
        btns = []
        for g, (emoji, label) in GROUPS.items():
            has = "  ✓" if imgs.get(g) else ""
            b = discord.ui.Button(
                label=f"{label}{has}", emoji=emoji,
                style=discord.ButtonStyle.success if imgs.get(g) else discord.ButtonStyle.secondary)
            b.callback = self._make_edit(g)
            btns.append(b)
        for i in range(0, len(btns), 5):
            c.add_item(discord.ui.ActionRow(*btns[i:i + 5]))
        _air(c, big=False)
        back = discord.ui.Button(label="Назад", emoji="⬅️", style=discord.ButtonStyle.primary)
        back.callback = self._back
        c.add_item(discord.ui.ActionRow(back))
        self.add_item(c)

    def _make_edit(self, group):
        async def cb(interaction):
            if self.self_mode and interaction.user.id != self.member.id:
                await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
                return
            await interaction.response.send_modal(_ImageModal(self.member, group, self.self_mode))
        return cb

    async def _back(self, interaction):
        if self.self_mode and interaction.user.id != self.member.id:
            await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
            return
        view = WorkerSelfView(self.member) if self.self_mode else WorkerEditView(self.member)
        await interaction.response.edit_message(view=view)


class _ImageModal(discord.ui.Modal):
    def __init__(self, member, group, self_mode):
        self.member = member
        self.group = group
        self.self_mode = self_mode
        label = GROUPS[group][1]
        super().__init__(title=f"Картинка · {label}"[:45])
        self.image = discord.ui.TextInput(
            label="Ссылка на картинку", required=False, max_length=400,
            default=get_profile(member.id)["images"].get(group, ""), placeholder="https://…")
        self.add_item(self.image)

    async def on_submit(self, interaction):
        ref = await imagestore.persist(str(self.image.value).strip(), "worker_examples")
        set_image(self.member.id, self.group, ref)
        view = WorkerImagesView(self.member, self.self_mode)
        await interaction.response.edit_message(view=view, attachments=getattr(view, "_files", []))


class WorkerSelfView(discord.ui.LayoutView):
    """Личная карточка мастера: пауза и свой стиль (кнопки только для него самого)."""
    def __init__(self, member):
        super().__init__(timeout=600)
        self.member = member
        prof = get_profile(member.id)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## 🎨 Ваш профиль мастера"))
        _air(c, big=False)
        status = "принимаю заказы" if prof["active"] else "на паузе"
        c.add_item(discord.ui.TextDisplay(
            f"Статус: **{status}**\nВыполнено заказов: **{stat_of(member.id)}**\n"
            f"{_queue_line(member)}"))
        summ = _style_summary(prof)
        if summ:
            c.add_item(discord.ui.TextDisplay(summ))
        psumm = _price_summary(prof)
        if psumm:
            c.add_item(discord.ui.TextDisplay(psumm))
        if prof["pay"]:
            c.add_item(discord.ui.TextDisplay(f"Ваши реквизиты:\n{prof['pay']}"))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Пауза убирает вас из выбора мастеров у клиентов, не трогая остальных. "
            "Лимит очереди — сколько заказов берёте одновременно; при заполнении вас "
            "не предлагают новым клиентам."))
        _air(c, big=False)
        b_pause = discord.ui.Button(
            label="Снять с паузы" if not prof["active"] else "Поставить на паузу",
            emoji="▶️" if not prof["active"] else "⏸",
            style=discord.ButtonStyle.success if not prof["active"] else discord.ButtonStyle.secondary)
        b_pause.callback = self._toggle_pause
        b_style = discord.ui.Button(label="Мой стиль", emoji="🎨", style=discord.ButtonStyle.primary)
        b_style.callback = self._edit_style
        b_images = discord.ui.Button(label="Мои картинки", emoji="🖼", style=discord.ButtonStyle.primary)
        b_images.callback = self._edit_images
        b_price = discord.ui.Button(label="Мой прайс", emoji="🏷", style=discord.ButtonStyle.primary)
        b_price.callback = self._edit_price
        b_pay = discord.ui.Button(label="Мои реквизиты", emoji="💳", style=discord.ButtonStyle.primary)
        b_pay.callback = self._edit_pay
        b_limit = discord.ui.Button(label="Мой лимит", emoji="📊", style=discord.ButtonStyle.primary)
        b_limit.callback = self._edit_limit
        b_earn = discord.ui.Button(label="Мой заработок", emoji="💰", style=discord.ButtonStyle.primary)
        b_earn.callback = self._my_earnings
        b_ticket = discord.ui.Button(label="Текст тикета", emoji="🎟", style=discord.ButtonStyle.primary)
        b_ticket.callback = self._edit_ticket
        c.add_item(discord.ui.ActionRow(b_pause, b_style, b_images, b_earn))
        c.add_item(discord.ui.ActionRow(b_price, b_pay, b_limit, b_ticket))
        self.add_item(c)

    async def _guard(self, interaction):
        if interaction.user.id != self.member.id:
            await interaction.response.send_message("Это не ваша карточка.", ephemeral=True)
            return False
        return True

    async def _toggle_pause(self, interaction):
        if not await self._guard(interaction):
            return
        toggle_active(self.member.id)
        await interaction.response.edit_message(view=WorkerSelfView(self.member))
        try:
            import embeds
            await embeds.repost_order_menus(interaction.client)
        except Exception:
            pass

    async def _edit_style(self, interaction):
        if not await self._guard(interaction):
            return
        await interaction.response.send_modal(_StyleModal(self.member, back=False))

    async def _edit_price(self, interaction):
        if not await self._guard(interaction):
            return
        await interaction.response.edit_message(view=WorkerPricesView(self.member, self_mode=True))

    async def _edit_ticket(self, interaction):
        if not await self._guard(interaction):
            return
        await interaction.response.edit_message(view=WorkerTicketTextView(self.member, self_mode=True))

    async def _edit_pay(self, interaction):
        if not await self._guard(interaction):
            return
        await interaction.response.send_modal(_PayModal(self.member, back=False))

    async def _edit_limit(self, interaction):
        if not await self._guard(interaction):
            return
        await interaction.response.send_modal(_LimitModal(self.member, back=False))

    async def _edit_images(self, interaction):
        if not await self._guard(interaction):
            return
        view = WorkerImagesView(self.member, self_mode=True)
        await interaction.response.edit_message(view=view, attachments=getattr(view, "_files", []))

    async def _my_earnings(self, interaction):
        if not await self._guard(interaction):
            return
        import earnings
        await interaction.response.send_message(
            view=earnings.EarningsUserView(self.member, can_edit=True), ephemeral=True)


async def send_self(channel, member):
    await channel.send(view=WorkerSelfView(member))


def _text_view(text):
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    c.add_item(discord.ui.TextDisplay(text))
    v.add_item(c)
    return v


async def send_entry(channel):
    await channel.send(view=WorkersEntry())

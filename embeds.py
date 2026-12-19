import os
import discord
import time
import utils
import menu_tree
import state
import config
import workers
import imagestore
from config import CATEGORY_FIGURA_ID, CATEGORY_SKIN_ID, CATEGORY_ITEM_ID


def _orders_banner_name(lang):
    return "orders_ru" if lang == "ru" else "orders"


def orders_banner_file(lang="ru"):
    fn = f"banner_{_orders_banner_name(lang)}.png"
    p = os.path.join("assets", fn)
    return discord.File(p, filename=fn) if os.path.exists(p) else None


def _air(c, big=True):
    sp = discord.SeparatorSpacing.large if big else discord.SeparatorSpacing.small
    c.add_item(discord.ui.Separator(spacing=sp, visible=False))


async def _sync_order_menu(ch, lang, s):
    """Одно меню заказов в канале: редактируем существующее сообщение бота (на месте,
    не прыгает), лишние копии удаляем по одной (работает и для старых >14 дней -
    массовый purge их не берёт). Если меню нет - отправляем новое."""
    me = ch.guild.me
    view = build_order_view(s, lang, ch.guild)
    f = orders_banner_file(lang)
    target, extras = None, []
    try:
        async for m in ch.history(limit=50, oldest_first=True):
            if me and m.author.id == me.id:
                if target is None:
                    target = m
                else:
                    extras.append(m)
    except discord.HTTPException:
        pass
    for m in extras:
        try:
            await m.delete()
        except discord.HTTPException:
            pass
    if target is not None:
        try:
            await target.edit(view=view, attachments=[f] if f else [])
            return
        except discord.HTTPException:
            pass
    kwargs = {"view": view}
    if f:
        kwargs["file"] = f
    try:
        await ch.send(**kwargs)
    except discord.HTTPException:
        pass


async def repost_order_menus(client):
    """Обновить меню заказов в обоих каналах (RU/EN): правит существующее, чистит дубли."""
    s = state.load()
    for cid, lang in ((config.COMMISSIONS_CHANNEL_ID, "ru"),
                      (config.COMMISSIONS_EN_CHANNEL_ID, "en")):
        if not cid:
            continue
        ch = client.get_channel(cid)
        if ch is None:
            continue
        await _sync_order_menu(ch, lang, s)


async def refresh_order_menus(client):
    """Обновить загруженность/статусы в меню (создание/закрытие/реопен тикета) -
    то же, что repost: правит на месте, без перепоста и без дублей."""
    await repost_order_menus(client)


def _masters_section(guild, lang):
    """Список мастеров по ВИЗУАЛЬНЫМ кластерам со статусом (текстом), каждый с новой строки."""
    if guild is None:
        return None
    ru = lang == "ru"
    counts = utils.worker_open_counts(guild)
    blocks = []
    for ck, (ru_label, en_label, groups) in workers.CLUSTERS.items():
        label = ru_label if ru else en_label
        seen = set()
        rows = []
        for g in groups:
            for uid in workers.workers_for_group(g):
                if uid in seen:
                    continue
                seen.add(uid)
                m = guild.get_member(int(uid))
                if not m:
                    continue
                active = workers.is_active(uid)
                lim = workers.get_limit(uid)
                n = counts.get(int(uid), 0)
                if not active:
                    st = "на паузе" if ru else "on a break"
                elif lim and n >= lim:
                    st = "очередь заполнена" if ru else "queue full"
                else:
                    st = "работает" if ru else "available"
                if not active:
                    load = ""
                elif lim:
                    load = f"  ·  {n}/{lim}"
                elif n:
                    load = f"  ·  {n} в очереди" if ru else f"  ·  {n} in queue"
                else:
                    load = ""
                rows.append(f"{m.display_name} — {st}{load}")
        if rows:
            blocks.append(f"**{label}**\n" + "\n".join(rows))
    if not blocks:
        return None
    head = "**МАСТЕРА**" if ru else "**OUR MAKERS**"
    return head + "\n\n" + "\n\n".join(blocks)


def build_order_view(s, lang="ru", guild=None):
    """Меню заказов конкретного языка (Components V2) - оформление как в правилах."""
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    fn = f"banner_{_orders_banner_name(lang)}.png"
    if os.path.exists(os.path.join("assets", fn)):
        c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{fn}")))

    _air(c)
    if s.get("closed"):
        reason = s.get(f"reason_{lang}") or s.get("reason")
        if not reason:
            reason = ("Сейчас мы не принимаем новые заказы. Следите за новостями!" if lang == "ru"
                      else "We are not accepting new orders right now. Stay tuned — we'll be back soon!")
        head = "**🔴  ПРИЁМ ЗАКАЗОВ ЗАКРЫТ**" if lang == "ru" else "**🔴  COMMISSIONS CLOSED**"
        c.add_item(discord.ui.TextDisplay(f"{head}\n{reason}"))
        _air(c)
    else:
        if lang == "ru":
            c.add_item(discord.ui.TextDisplay(
                "**🟢  ПРИЁМ ЗАКАЗОВ ОТКРЫТ**\n"
                "Нажмите кнопку ниже, выберите услугу — и бот откроет для вас личный тикет."))
            lbl = "🎫 Сделать заказ"
        else:
            c.add_item(discord.ui.TextDisplay(
                "**🟢  COMMISSIONS ARE OPEN**\n"
                "Press the button below, pick a service — and the bot opens a private ticket for you."))
            lbl = "🎫 Create order"
        if s.get("closed_types"):
            _air(c, big=False)
            c.add_item(discord.ui.TextDisplay(
                "*⚠️ Некоторые категории временно закрыты — бот сообщит при выборе.*" if lang == "ru"
                else "*⚠️ Some categories are temporarily closed — they'll tell you on selection.*"))
        _air(c)
        c.add_item(discord.ui.ActionRow(
            LanguageButton(label=lbl, language=lang, style=discord.ButtonStyle.primary)))
        _air(c)

        masters = _masters_section(guild, lang)
        if masters:
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
            _air(c, big=False)
            c.add_item(discord.ui.TextDisplay(masters))
            _air(c)

    c.add_item(discord.ui.TextDisplay(f"-# {config.BRAND_FOOTER or 'Cmetanochka Creations'}"))
    v.add_item(c)
    return v

class LanguageView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

        self.add_item(LanguageButton(label="English", language="en", style=discord.ButtonStyle.primary))
        self.add_item(LanguageButton(label="Русский", language="ru", style=discord.ButtonStyle.danger))


class LanguageButton(discord.ui.Button):
    def __init__(self, label, language, style):
        super().__init__(label=label, style=style)
        self.language = language

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            view=build_selection_view(self.language, menu_tree.root, interaction.guild),
            ephemeral=True
        )


class SelectionView(discord.ui.View):
    def __init__(self, language, language_selection_tree):
        super().__init__(timeout=None)
        self.language = language
        self.tree = language_selection_tree[language]
        for button in self.tree['buttons']:
            self.add_item(SelectionViewButton(button['label'],language,button))


class SelectionViewButton(discord.ui.Button):
    def __init__(self, label, language, button_definition): 
        super().__init__(label=button_definition['label'], style=discord.ButtonStyle.primary)
        self.language = language
        self.button_definition = button_definition
    

    async def callback(self, interaction: discord.Interaction):
        if self.button_definition['type'] == 'menu':
            await updateSelectionMessage(self.button_definition['next_tree'], self.language, interaction)

        elif self.button_definition['type'] == 'commission':
            if not state.is_open(self.button_definition['commission_prefix']):
                s = state.load()
                ru = self.language == "ru"
                reason = s.get(f"reason_{self.language}") or s.get("reason") or ""
                txt = ("🔴  **Приём заказов сейчас закрыт.**" if ru
                       else "🔴  **Commissions are currently closed.**")
                if reason:
                    txt += "\n" + reason
                cv = discord.ui.LayoutView(timeout=None)
                cc = discord.ui.Container()
                cc.add_item(discord.ui.TextDisplay(txt))
                cv.add_item(cc)
                await interaction.response.send_message(view=cv, ephemeral=True)
                return
            prefix = self.button_definition['commission_prefix']
            guild = interaction.guild
            ru = self.language == "ru"
            present = [int(w) for w in workers.workers_for_prefix(prefix)
                       if guild.get_member(int(w))]
            if present:
                cv = build_worker_choice_view(self.language, self.button_definition, present, guild)
                await interaction.response.edit_message(
                    view=cv, attachments=getattr(cv, "_files", []))
                return
            worker_id = None
            await interaction.response.defer(ephemeral=True)
            channel = await utils.create_commision_channel(
                interaction, self.button_definition['cat_id'], prefix, self.language, worker_id)
            done = discord.ui.LayoutView(timeout=None)
            dc = discord.ui.Container()
            dc.add_item(discord.ui.TextDisplay(
                f"{self.button_definition['content']}\n{channel.jump_url}"))
            done.add_item(dc)
            await interaction.edit_original_response(view=done)


async def updateSelectionMessage(selectionTree, language, interaction):
    await interaction.response.edit_message(
        view=build_selection_view(language, selectionTree, interaction.guild))


def build_selection_view(language, tree, guild=None):
    """Меню выбора услуги в стиле Components V2 (контейнер + кнопки в рядах)."""
    node = tree[language]
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    e = discord.utils.get(guild.emojis, name="order") if guild else None
    raw = node["content"]
    if "{PAYMENTS}" in raw:
        try:
            import payments
            raw = raw.replace("{PAYMENTS}", payments.get(language))
        except Exception:
            raw = raw.replace("{PAYMENTS}", "")
    content = f"{e}  {raw}" if e else raw
    c.add_item(discord.ui.TextDisplay(content))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    btns = [SelectionViewButton(b["label"], language, b) for b in node["buttons"]]
    for i in range(0, len(btns), 5):
        c.add_item(discord.ui.ActionRow(*btns[i:i + 5]))
    v.add_item(c)
    return v


class WorkerPickButton(discord.ui.Button):
    """Кнопка выбора конкретного исполнителя - создаёт тикет, закреплённый за ним."""
    def __init__(self, name, worker_id, button_definition, language):
        super().__init__(label=name, style=discord.ButtonStyle.primary)
        self.worker_id = worker_id
        self.button_definition = button_definition
        self.language = language

    async def callback(self, interaction: discord.Interaction):
        ru = self.language == "ru"
        full, _, _ = _is_full(interaction.guild, self.worker_id)
        if full or not workers.is_active(self.worker_id):
            cv = discord.ui.LayoutView(timeout=None)
            cc = discord.ui.Container()
            cc.add_item(discord.ui.TextDisplay(
                "Этот мастер только что стал недоступен (очередь заполнена или пауза). "
                "Выберите другого." if ru else
                "This maker just became unavailable (queue full or on a break). Please pick another."))
            cv.add_item(cc)
            await interaction.response.edit_message(view=cv, attachments=[])
            return
        await interaction.response.defer(ephemeral=True)
        channel = await utils.create_commision_channel(
            interaction, self.button_definition['cat_id'],
            self.button_definition['commission_prefix'], self.language, self.worker_id)
        done = discord.ui.LayoutView(timeout=None)
        dc = discord.ui.Container()
        dc.add_item(discord.ui.TextDisplay(
            f"{self.button_definition['content']}\n{channel.jump_url}"))
        done.add_item(dc)
        await interaction.edit_original_response(view=done)


def _is_full(guild, wid):
    """Мастер набрал свой лимит очереди? (одиночная проверка - читает таблицу)."""
    lim = workers.get_limit(int(wid))
    if not lim:
        return False, 0, 0
    n = utils.worker_open_count(guild, int(wid))
    return n >= lim, n, lim


def build_worker_choice_view(language, button_definition, worker_ids, guild):
    """Меню выбора исполнителя со стилем и картинкой-примером каждого мастера."""
    ru = language == "ru"
    v = discord.ui.LayoutView(timeout=None)
    v._files = []
    c = discord.ui.Container()
    e = discord.utils.get(guild.emojis, name="order")
    head = "ВЫБЕРИТЕ ИСПОЛНИТЕЛЯ" if ru else "CHOOSE YOUR MAKER"
    c.add_item(discord.ui.TextDisplay((f"{e}  " if e else "") + f"**{head}**"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    prefix = button_definition['commission_prefix']
    counts = utils.worker_open_counts(guild)

    def _full(wid):
        lim = workers.get_limit(int(wid))
        return bool(lim) and counts.get(int(wid), 0) >= lim

    any_available = any(
        workers.is_active(int(w)) and not _full(int(w))
        for w in worker_ids if guild.get_member(int(w)))
    intro = ("У каждого мастера свой стиль — выберите, у кого хотите заказать."
             if any_available else
             "Сейчас все мастера этой категории заняты или на паузе — загляните позже.") if ru else \
            ("Each maker has their own style — pick who you'd like to order from."
             if any_available else
             "All makers here are busy or on a break right now — please check back later.")
    c.add_item(discord.ui.TextDisplay(intro))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    for wid in worker_ids:
        m = guild.get_member(int(wid))
        if not m:
            continue
        active = workers.is_active(int(wid))
        full = _full(int(wid))
        img = workers.image_for(int(wid), prefix)
        if img:
            try:
                imagestore.add_gallery(c, img, v._files)
            except Exception:
                pass
        style = workers.style_for(int(wid), language) or (
            "Стиль не указан" if ru else "Style not specified")
        lim = workers.get_limit(int(wid))
        n = counts.get(int(wid), 0)
        load = f"{n}/{lim}" if lim else ((f"{n} в очереди" if ru else f"{n} in queue") if n else "")
        if not active:
            status = "на паузе" if ru else "on a break"
        elif full:
            status = (f"очередь заполнена · {load}" if ru else f"queue full · {load}")
        else:
            status = (f"очередь: {load}" if ru else f"queue: {load}") if load else ""
        head_line = f"**{m.display_name}**"
        if status:
            head_line += f"  ·  {status}"
        block = f"{head_line}\n{style}"
        price = workers.price_for(int(wid), prefix, language)
        if price:
            block += ("\n\n**Прайс:**\n" if ru else "\n\n**Price:**\n") + price
        c.add_item(discord.ui.TextDisplay(block))
        if active and not full:
            c.add_item(discord.ui.ActionRow(
                WorkerPickButton(("Выбрать" if ru else "Choose"), int(wid),
                                 button_definition, language)))
        elif not active:
            paused_btn = discord.ui.Button(
                label="На паузе" if ru else "On a break", emoji="⏸",
                style=discord.ButtonStyle.secondary, disabled=True)
            c.add_item(discord.ui.ActionRow(paused_btn))
        else:
            full_btn = discord.ui.Button(
                label="Очередь заполнена" if ru else "Queue full", emoji="⛔",
                style=discord.ButtonStyle.secondary, disabled=True)
            c.add_item(discord.ui.ActionRow(full_btn))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    v.add_item(c)
    return v


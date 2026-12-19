"""
Панели бота на Discord Components V2 (как у Rift Realms):
контейнер с серой полосой слева, баннер сверху, нативные линии-разделители
(Separator), заголовки секций с кастомными эмодзи, кнопки внизу.
"""
import os
import discord
import config

CLIENT_ROLE_NAME = "✅ Клиент"
CLIENT_RU_ROLE = "✅ Клиент RU"
CLIENT_EN_ROLE = "✅ Клиент EN"

RULES_EN_INTRO = "A few simple rules to keep the server comfortable for everyone."
RULES_EN = [
    ("respect", "RESPECT", "No toxicity, insults, harassment, bullying or trolling — direct or hidden."),
    ("content", "CONTENT", "No NSFW/shock content, doxing, politics, extremism or promoting harm."),
    ("order", "ORDER", "No flood, spam or caps abuse. Don't spam-ping the administration or use alt accounts to bypass limits."),
    ("advertising", "ADVERTISING", "No ads, invites or self-promo without approval. No gambling or get-rich-quick schemes."),
    ("voice", "VOICE", "Don't disrupt voice chats or spam the soundboard."),
    ("access", "NOTE", "*Admins may update rules anytime; penalties depend on severity.*"),
]

RULES_RU_INTRO = "Пара простых правил, чтобы всем на сервере было комфортно."
RULES_RU = [
    ("respect", "УВАЖЕНИЕ", "Без токсичности, оскорблений, травли и троллинга — прямых или скрытых."),
    ("content", "КОНТЕНТ", "Без NSFW/шок-контента, доксинга, политики, экстремизма и пропаганды вреда."),
    ("order", "ПОРЯДОК", "Без флуда, спама и капса. Не пингуйте администрацию без повода и не используйте альт-аккаунты."),
    ("advertising", "РЕКЛАМА", "Без рекламы, инвайтов и пиара без согласования. Без азартных игр и схем обогащения."),
    ("voice", "ГОЛОСОВЫЕ", "Не мешайте общению в войсах и не спамьте саунд-панелью."),
    ("access", "ПРИМЕЧАНИЕ", "*Правила могут обновляться; наказание зависит от тяжести нарушения.*"),
]

WELCOME_EN_INTRO = "Welcome! Here you can order Minecraft skins, Figura models, art, stickers, scripts and more."
WELCOME_EN = [
    ("rules", "RULES", "Read & accept the rules to get access."),
    ("commissions", "COMMISSIONS", "Pick a language and service — the bot opens a private ticket."),
    ("price", "PRICE", "Up-to-date price list for every service."),
]

WELCOME_RU_INTRO = "Добро пожаловать! Здесь можно заказать скины, модели Figura, арты, стикеры, скрипты и не только."
WELCOME_RU = [
    ("rules", "ПРАВИЛА", "Прочитайте и примите правила, чтобы получить доступ."),
    ("commissions", "ЗАКАЗЫ", "Выберите язык и услугу — бот откроет личный тикет."),
    ("price", "ЦЕНЫ", "Актуальный прайс на все услуги."),
]

PRICES_INTRO = (
    "Final price depends on complexity and is discussed in your ticket.\n"
    "*Итоговая цена зависит от сложности и обсуждается в тикете.*"
)
PRICES = [
    ("skins", "SKINS", "Full skin — 20 $ / 750 ₽\nWith Ears-mod — 25 $ / 850 ₽"),
    ("figura", "FIGURA MODELS", "Small — 40 $ / 1650 ₽\nMedium — 45 $ / 1950 ₽\nLarge — 50 $ / 2250 ₽"),
    ("art", "ART", "Bust — 20 $ / 1500 ₽\nHalf-body — 40 $ / 2000 ₽\nFull-body — 100 $ / 2500 ₽"),
    ("other", "OTHER", "Stickers — from 5 $ / 350 ₽\nScripts — from 5 $ / 300 ₽\nItems/textures — from 3 $ / 100 ₽"),
    ("payment", "PAYMENT", "PayPal · SberBank · Tinkoff"),
]


def _accent():
    return discord.Colour(config.BRAND_COLOR)


def _file(banner_name):
    fname = f"banner_{banner_name}.png"
    path = os.path.join("assets", fname)
    return discord.File(path, filename=fname) if os.path.exists(path) else None


def _resolve(guild, fields):
    """Подставляет кастомный эмодзи сервера перед заголовком; при наличии ID канала
    делает САМО СЛОВО-заголовок кликабельной ссылкой на этот канал."""
    out = []
    gid = guild.id if guild else None
    for f in fields:
        emoji_name, header, text = f[0], f[1], f[2]
        cid = f[3] if len(f) > 3 else None
        e = discord.utils.get(guild.emojis, name=emoji_name) if (guild and emoji_name) else None
        label = header
        if cid and gid:
            label = f"[{header}](https://discord.com/channels/{gid}/{cid})"
        head = f"{e}  {label}" if e else label
        out.append((head, text))
    return out


def _air(container, big=True):
    """Пустой отступ между секциями (без видимой линии)."""
    sp = discord.SeparatorSpacing.large if big else discord.SeparatorSpacing.small
    container.add_item(discord.ui.Separator(spacing=sp, visible=False))


def _fill(container, banner_name, intro, disp_fields, divide_last=False, line_after_intro=False):
    fname = f"banner_{banner_name}.png"
    if os.path.exists(os.path.join("assets", fname)):
        container.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{fname}")))
    container.add_item(discord.ui.TextDisplay(intro))
    if line_after_intro:
        _air(container, big=False)
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        _air(container, big=False)
    last = len(disp_fields) - 1
    for i, (head, text) in enumerate(disp_fields):
        if divide_last and i == last:
            _air(container, big=False); _air(container, big=False)
            container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
            _air(container, big=False); _air(container, big=False)
            container.add_item(discord.ui.TextDisplay(f"**{head}**\n{text}"))
        else:
            _air(container)
            container.add_item(discord.ui.TextDisplay(f"**{head}**\n{text}"))


def _files(banner_name):
    b = _file(banner_name)
    return [b] if b else []


class AcceptRulesButton(discord.ui.Button):
    def __init__(self, label="Accept"):
        super().__init__(
            label=label,
            style=discord.ButtonStyle.success,
            custom_id="accept_rules_btn",
        )

    async def callback(self, interaction: discord.Interaction):
        g = interaction.guild
        u = interaction.user
        rus = discord.utils.get(g.roles, name="Rus")
        eng = discord.utils.get(g.roles, name="Eng")
        cru = discord.utils.get(g.roles, name=CLIENT_RU_ROLE)
        cen = discord.utils.get(g.roles, name=CLIENT_EN_ROLE)

        want = []
        if rus and rus in u.roles and cru:
            want.append(cru)
        if eng and eng in u.roles and cen:
            want.append(cen)

        if not want:
            await interaction.response.send_message(
                "Сначала выберите язык в Адаптации, затем примите правила.\n"
                "*Please pick a language in onboarding first, then accept the rules.*",
                ephemeral=True)
            return

        new = [r for r in want if r not in u.roles]
        if not new:
            await interaction.response.send_message(
                "Вы уже приняли правила ✅ • You already accepted the rules.", ephemeral=True)
            return
        try:
            await u.add_roles(*new, reason="Принял правила")
            await interaction.response.send_message(
                "Спасибо! Правила приняты, доступ открыт 🎉\n"
                "*Thanks! Rules accepted, access granted.*", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message(
                "⚠️ У бота нет прав выдать роль. Поднимите роль бота выше клиент-ролей.",
                ephemeral=True)


class RulesPanel(discord.ui.LayoutView):
    def __init__(self, lang="en", guild=None):
        super().__init__(timeout=None)
        if lang == "ru":
            intro, fields, banner = RULES_RU_INTRO, RULES_RU, "rules_ru"
            accept_label, drules_label = "Принять", "Правила Discord"
        else:
            intro, fields, banner = RULES_EN_INTRO, RULES_EN, "rules_en"
            accept_label, drules_label = "Accept", "Discord Rules"
        c = discord.ui.Container()
        _fill(c, banner, intro, _resolve(guild, fields), divide_last=True)
        _air(c)
        c.add_item(discord.ui.ActionRow(
            discord.ui.Button(
                style=discord.ButtonStyle.link,
                url="https://discord.com/guidelines",
                label=drules_label,
            ),
        ))
        self.add_item(c)


def _info_panel(banner, intro, fields, guild, footer=None, line_after_intro=False):
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    _fill(c, banner, intro, _resolve(guild, fields), line_after_intro=line_after_intro)
    if footer:
        _air(c)
        c.add_item(discord.ui.TextDisplay(footer))
    v.add_item(c)
    return v


async def _post(channel, view, files):
    if channel is None:
        return
    try:
        await channel.purge(limit=20)
    except discord.HTTPException:
        pass
    await channel.send(view=view, files=files)


async def post_rules_en(channel):
    await _post(channel, RulesPanel("en", channel.guild), _files("rules_en"))


async def post_rules_ru(channel):
    await _post(channel, RulesPanel("ru", channel.guild), _files("rules_ru"))


_CH_RULES_EN = 1410777857545867367
_CH_RULES_RU = 1524137831117881567
_CH_COMM_EN = 1407778671493648535
_CH_COMM_RU = 1524135885958938624
_CH_PRICE_EN = 1524135887372554401
_CH_PRICE_RU = 1524135888722985202
_CH_BIRDS = 1517988082886905919

_WELCOME_EN_FIELDS = [
    ("rules", "RULES", "Read & accept the rules to get access.", _CH_RULES_EN),
    ("commissions", "COMMISSIONS", "Pick a service — the bot opens a private ticket.", _CH_COMM_EN),
    ("price", "PRICE", "Up-to-date price list for every service.", _CH_PRICE_EN),
    ("ambientbirds", "AMBIENT BIRDS", "Atmospheric birds mod for Minecraft.\n*Unlocked by a role — grab it in **Channels & Roles**.*", _CH_BIRDS),
]
_WELCOME_RU_FIELDS = [
    ("rules", "ПРАВИЛА", "Прочитайте и примите правила, чтобы получить доступ.", _CH_RULES_RU),
    ("commissions", "ЗАКАЗЫ", "Выберите услугу — бот откроет личный тикет.", _CH_COMM_RU),
    ("price", "ЦЕНЫ", "Актуальный прайс на все услуги.", _CH_PRICE_RU),
    ("ambientbirds", "AMBIENT BIRDS", "Мод атмосферных птиц для Minecraft.\n*Доступ по роли — возьмите её в **Каналы и роли**.*", _CH_BIRDS),
]


def welcome_view(lang, g):
    if lang == "ru":
        return _info_panel("welcome_ru", WELCOME_RU_INTRO, _WELCOME_RU_FIELDS, g,
                           line_after_intro=True)
    return _info_panel("welcome", WELCOME_EN_INTRO, _WELCOME_EN_FIELDS, g,
                       line_after_intro=True)


def _welcome_files(lang):
    return _files("welcome_ru" if lang == "ru" else "welcome")


async def post_welcome_one(channel, lang):
    """Приветствие одного языка в свой канал."""
    if channel is None:
        return
    try:
        await channel.purge(limit=20)
    except discord.HTTPException:
        pass
    await channel.send(view=welcome_view(lang, channel.guild), files=_welcome_files(lang))


async def post_welcome(channel):
    """Оба языка в один канал (legacy)."""
    if channel is None:
        return
    try:
        await channel.purge(limit=20)
    except discord.HTTPException:
        pass
    g = channel.guild
    await channel.send(view=welcome_view("ru", g), files=_welcome_files("ru"))
    await channel.send(view=welcome_view("en", g), files=_welcome_files("en"))


async def post_prices(channel):
    await _post(channel, _info_panel("prices", PRICES_INTRO, PRICES, channel.guild), _files("prices"))

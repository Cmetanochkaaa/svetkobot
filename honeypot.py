"""
Honeypot-канал (ловушка для спам-ботов).

Любое сообщение в этом канале от НЕ-стаффа = мгновенный СОФТБАН
(бан с удалением сообщений + сразу разбан = кик + чистка). Спам-боты,
которые пишут во все каналы подряд, ловятся автоматически.

Счётчик пойманных обновляется прямо в карточке-предупреждении.
"""
import os
import json
import discord
import config
import make_banners

HP_FILE = "honeypot_state.json"
BANNER = "banner_honeypot.png"


def _banner_path():
    path = os.path.join("assets", BANNER)
    if not os.path.exists(path):
        try:
            make_banners.generate_plashka("HONEYPOT", "Trap for spam bots", path,
                                          echo="right", nav_lang="en",
                                          honey=(250, 214, 120))
        except Exception:
            return None
    return path if os.path.exists(path) else None


def _banner_file():
    p = _banner_path()
    return discord.File(p, filename=BANNER) if p else None


def _load():
    try:
        with open(HP_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"count": 0, "message_id": None, "channel_id": None}


def _save(d):
    try:
        with open(HP_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _air(c, big=True):
    sp = discord.SeparatorSpacing.large if big else discord.SeparatorSpacing.small
    c.add_item(discord.ui.Separator(spacing=sp, visible=False))


def _card(count):
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    if os.path.exists(os.path.join("assets", BANNER)):
        c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{BANNER}")))

    _air(c)
    c.add_item(discord.ui.TextDisplay("**🍯 DO NOT POST HERE**\n"
                                      "Trap channel for spam bots. Any message here results in an "
                                      "instant **softban** (kick + message wipe)."))
    _air(c)
    c.add_item(discord.ui.TextDisplay("**🍯 НЕ ПИШИТЕ СЮДА**\n"
                                      "Канал-ловушка для спам-ботов. Любое сообщение здесь = "
                                      "мгновенный **софтбан** (кик + удаление сообщений)."))
    _air(c)
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    _air(c, big=False)
    foot = config.BRAND_FOOTER or "Cmetanochka Creations"
    c.add_item(discord.ui.TextDisplay(f"-# {foot}  ·  🐻 Поймано · Caught: {count}"))
    v.add_item(c)
    return v


async def send_warning(channel):
    """Опубликовать (или обновить) карточку-предупреждение в honeypot-канале."""
    st = _load()
    try:
        await channel.purge(limit=10)
    except discord.HTTPException:
        pass
    f = _banner_file()
    kwargs = {"view": _card(st.get("count", 0))}
    if f:
        kwargs["file"] = f
    msg = await channel.send(**kwargs)
    st["message_id"] = msg.id
    st["channel_id"] = channel.id
    _save(st)


async def handle(message):
    """Софтбан автора сообщения в honeypot-канале + обновить счётчик."""
    guild = message.guild
    member = message.author
    try:
        await guild.ban(member, reason="Honeypot: сообщение в trap-канале",
                        delete_message_seconds=86400)
        await guild.unban(member, reason="Honeypot softban (кик + чистка)")
    except discord.HTTPException:
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        return

    st = _load()
    st["count"] = st.get("count", 0) + 1
    _save(st)

    mid = st.get("message_id")
    if mid:
        try:
            m = await message.channel.fetch_message(mid)
            f = _banner_file()
            await m.edit(view=_card(st["count"]), attachments=[f] if f else [])
        except discord.HTTPException:
            pass

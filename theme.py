"""
Единый стиль всех эмбедов бота.
Меняешь цвет/футер/картинки в .env - и весь визуал бота обновляется.
"""
import os
import discord
import config


def brand_embed(title=None, description=None, color=None, banner=False, thumbnail=True):
    """
    Создаёт эмбед в фирменном стиле.

    :param color:     переопределить цвет (например красный для предупреждений)
    :param banner:    показать широкий баннер сверху (config.BRAND_BANNER)
    :param thumbnail: показать маленькую картинку справа (config.BRAND_THUMBNAIL)
    """
    embed = discord.Embed(
        title=title,
        description=description,
        color=color if color is not None else config.BRAND_COLOR,
    )

    if thumbnail and config.BRAND_THUMBNAIL:
        embed.set_thumbnail(url=config.BRAND_THUMBNAIL)

    if banner and config.BRAND_BANNER:
        embed.set_image(url=config.BRAND_BANNER)

    if config.BRAND_FOOTER:
        embed.set_footer(
            text=config.BRAND_FOOTER,
            icon_url=config.BRAND_ICON or None,
        )

    return embed


def banner_embed(banner_name, title=None, description=None, color=None, fields=None):
    """
    Панель с широкой шапкой-баннером СВЕРХУ (из assets/banner_<name>.png).
    Баннер идёт отдельным эмбедом первым, текст - вторым; Discord склеивает их
    в одно сообщение (картинка сверху, контент под ней).

    fields - список (name, value): каждая секция становится полем; под каждой
    (кроме последней) - сплошная линия-разделитель ▬ и немного воздуха.

    Возвращает (embeds, file): embeds передать в channel.send(embeds=embeds, file=file).
    """
    col = color if color is not None else config.BRAND_COLOR
    ZW = "​"
    DIVIDER = "▬" * 16

    desc = description or ""
    if description and fields:
        desc = f"{desc}\n{ZW}"

    embed = discord.Embed(description=desc, color=col)
    if config.BRAND_FOOTER:
        embed.set_footer(text=config.BRAND_FOOTER, icon_url=config.BRAND_ICON or None)

    flds = fields or []
    for i, (name, value) in enumerate(flds):
        if i != len(flds) - 1:
            value = f"{value}\n{DIVIDER}\n{ZW}"
        embed.add_field(name=name, value=value, inline=False)

    file = None
    path = os.path.join("assets", f"banner_{banner_name}.png")
    if os.path.exists(path):
        fname = f"banner_{banner_name}.png"
        file = discord.File(path, filename=fname)
        embed.set_image(url=f"attachment://{fname}")

    return [embed], file

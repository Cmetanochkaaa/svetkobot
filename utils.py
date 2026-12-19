import os
import re
import json
import discord
from discord.ext import commands
import time
import theme
import config
import make_banners
import workers
from config import SHEET, ARCHIVE_SHEET, CATEGORY_ARCHIVE, ROLE_OWNER_ID

_TICKET_WORD = {
    "skin": ("СКИН", "SKIN"),
    "figura-s": ("FIGURA", "FIGURA"), "figura-m": ("FIGURA", "FIGURA"), "figura-l": ("FIGURA", "FIGURA"),
    "scr": ("СКРИПТ", "SCRIPT"),
    "item": ("ПРЕДМЕТ", "ITEM"),
    "bust": ("АРТ", "ART"), "h-body": ("АРТ", "ART"), "f-body": ("АРТ", "ART"),
    "sti": ("СТИКЕРЫ", "STICKERS"),
    "sale": ("ПРОДАЖА", "FOR SALE"),
}


def _prefix_category(prefix):
    """Категория раздела по префиксу услуги - чтобы вернуть тикет туда при реопене."""
    return {
        "skin": config.CATEGORY_SKIN_ID,
        "figura-s": config.CATEGORY_FIGURA_ID, "figura-m": config.CATEGORY_FIGURA_ID,
        "figura-l": config.CATEGORY_FIGURA_ID,
        "scr": config.CATEGORY_SCRIPTS,
        "item": config.CATEGORY_ITEM_ID,
        "bust": config.CATEGORY_ARTS, "h-body": config.CATEGORY_ARTS, "f-body": config.CATEGORY_ARTS,
        "sti": config.CATEGORY_STICKERS,
        "sale": config.CATEGORY_SALE_ID,
    }.get(prefix)


def ticket_banner(prefix, lang):
    """Плашка тикета с названием услуги - генерится и кэшируется."""
    ru, en = _TICKET_WORD.get(prefix, ("ЗАКАЗ", "ORDER"))
    word = ru if lang == "ru" else en
    fn = f"ticket_{prefix}_{lang}.png"
    path = os.path.join("assets", fn)
    if not os.path.exists(path):
        sub = "Ваш заказ" if lang == "ru" else "Your order"
        dx = 0
        if prefix == "skin":
            dx = -420 if lang == "en" else -340
        elif prefix == "item" and lang == "en":
            dx = -360
        elif prefix in ("bust", "h-body", "f-body"):
            dx = -580
        try:
            make_banners.generate_plashka(word, sub, path, echo="right",
                                          echo_ratio=1.4, echo_dx=dx, nav_lang=lang)
        except Exception:
            return None, None
    return (fn, path) if os.path.exists(path) else (None, None)


def _clean_desc(text):
    """Причесать текст тикета под стиль каналов: убрать неподходящие смайлики,
    заголовки КАПСОМ жирным, точки-маркеры -> тире, приватный диалог -> курсив."""
    text = text.replace("💵 ", "").replace("💵", "").replace("🔗 ", "").replace("🔗", "").replace("💰", "")
    caps = {
        "Расценка:": "**РАСЦЕНКА**",
        "Дополнительные услуги:": "**ДОПОЛНИТЕЛЬНЫЕ УСЛУГИ**",
        "Дополнительно:": "**ДОПОЛНИТЕЛЬНО**",
        "Pricing:": "**PRICING**",
        "Additional services:": "**ADDITIONAL SERVICES**",
        "Additional Services:": "**ADDITIONAL SERVICES**",
    }
    for k, v in caps.items():
        text = text.replace(k, v)
    text = text.replace("\n* ", "\n").replace("\n- ", "\n").replace("\n— ", "\n")
    for line in ("Это ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
                 "This is your private conversation! Please provide all details related to your order."):
        text = text.replace(line, f"*{line}*")
    text = re.sub(r'(?m)^[ \t]+', '', text)
    text = re.sub(r'(\*\*[^*\n]+\*\*)\n+', r'\1\n', text)
    return text.strip()


def _ticket_parts(raw, lang):
    """Разобрать хардкод-описание услуги на (intro, price_block, extra, closing):
    intro - описание до «Расценки», price_block - цены, extra - блок «Дополнительно»
    и условия/правки, closing - фраза про приватный диалог."""
    close = ""
    for cm in ("Это ваш приватный диалог", "This is your private conversation"):
        i = raw.find(cm)
        if i != -1:
            close = raw[i:].strip()
            raw = raw[:i].rstrip()
            break
    pm = "Расценка:" if lang == "ru" else "Pricing:"
    pi = raw.find(pm)
    if pi == -1:
        return raw.strip(), "", "", close
    emoji_i = raw.rfind("💵", 0, pi)
    intro = raw[:(emoji_i if emoji_i != -1 else pi)].strip()
    after = pi + len(pm)
    ai = raw.find("🔗", after)
    if ai == -1:
        return intro, raw[after:].strip(), "", close
    return intro, raw[after:ai].strip(), raw[ai:].strip(), close


def build_ticket_desc(prefix, lang, base_descs, master_price="", master_extra=None):
    """Собрать текст тикета: описание + РАСЦЕНКА (цена мастера или базовая) +
    ДОПОЛНИТЕЛЬНО (текст мастера - можно убрать; иначе базовый) + фраза о приватном диалоге.
    master_extra: None - мастер не трогал (берём базовый), '' - убрал, текст - свой."""
    raw = base_descs[lang][prefix]
    intro, price_block, extra_default, close = _ticket_parts(raw, lang)
    price = master_price if master_price else price_block
    extra = master_extra if master_extra is not None else extra_default
    label = "💵 Расценка:" if lang == "ru" else "💵 Pricing:"
    parts = []
    if intro:
        parts.append(intro)
    if price:
        parts.append(f"{label}\n{price}")
    if extra:
        first = extra.lstrip().split("\n", 1)[0]
        has_header = any(x in first for x in ("**", "Дополнительно", "Additional", "🔗"))
        if not has_header:
            hdr = "**ДОПОЛНИТЕЛЬНО**" if lang == "ru" else "**ADDITIONAL**"
            extra = f"{hdr}\n{extra}"
        parts.append(extra)
    if close:
        parts.append(close)
    return "\n\n".join(parts)


def _split_private(text):
    """Отделить финальную фразу-курсив о приватном диалоге (для линии перед ней)."""
    for ph in ("*Это ваш приватный диалог", "*This is your private conversation"):
        i = text.find(ph)
        if i != -1:
            return text[:i].rstrip(), text[i:].strip()
    return text, None

async def clear_channel(bot, channel_id):
    channel = bot.get_channel(channel_id)
    try:
        await channel.purge(limit=None)
    except discord.Forbidden:
        print("❌ Bot doesn't have permission to manage messages.")
    except discord.HTTPException as e:
        print(f"⚠️ Failed to purge messages: {e}")

def build_ticket_card(guild, prefix, lang, worker_id):
    """Собрать карточку тикета (View + баннер). Используется и при создании,
    и при обновлении уже открытых тикетов мастера."""
    titles = {
        "en":"You've made an order!",
        "ru":"Вы создали заказ!"
    }

    descs = {
        "en":{
            "skin":"💵 Pricing:\n* Full skin - $20\n* Skin with Ears-mod - $25\n* Skin shadow update - $15\n\n🔗 Additional services:\n* Adding Ears-mod to a skin - $5\n\nThis is your private conversation! Please provide all details related to your order.",
            "figura-s":"Small model - adding accessories for a vanilla Minecraft character, as well as animating small details.\n\n💵 Pricing:\n\n* Small Figura mod model (model + skin) - $40\n* Adding a Figura mod (including simple scripts such as blinking, hair/clothing physics, etc.) - $25\n* Movement/emotion animation - $6\n* Adding an item (weapon, shield, etc.) - $8\n\nSome additions and features should be discussed with the operator. (or they will inform you)\n\nThis is your private conversation! Please provide all details related to your order.",
            "figura-m":"Medium model - modernization of a Minecraft model, increasing the standard size, animating movements, as well as animating details.\n\n💵 Pricing:\n\n* Medium Figura mod model (model + skin) - $45\n* Adding a Figura mod (including simple scripts such as blinking, hair/clothing physics, etc.) - $30\n* Movement/emotion animation - $6\n* Adding an item (weapon, shield, etc.) - $10\n\nSome additions and features should be discussed with the operator. (or they will inform you)\n\nThis is your private conversation! Please provide all details related to your order.",
            "figura-l":"Large model - modernization of a Minecraft model, significant increase from the standard size, animation of movements, as well as animation of details. Larger size - larger texture.\n\n💵 Pricing:\n\n* Large Figura mod model (model + skin) - $50\n* Adding a Figura mod (including simple scripts such as blinking, hair/clothing physics, etc.) - $35\n* Movement/emotion animation - $6\n* Adding an item (weapon, shield, etc.) - $11\n\nSome additions and features should be discussed with the operator. (or they will inform you)\n\nThis is your private conversation! Please provide all details related to your order.",
            "item":"💵 Pricing:\n\n* Custom item - $10\n* Icon - $3\n* Texture - $4\n* Graphical User Interface - $10\n\nThis is your private conversation! Please provide all details related to your order.",
            "sale":"Describe what item you want to purchase.",
            "bust": "Bust - An image of your character/object from the shoulders/chest up.\n\n💵 Pricing:\n\n* Art (Bust) - $20\n\n🔗  Additional Services:\n* Abstract/blurred simple background: Free\n* Complex background: +100% of the base price\n* Additional character: +100% of the base price\n* Additional outfit/additional emotion: +50% of the base price\n* For commercial use: +100% of the full price\n* Sketch (drawing without clean line art and complex coloring): -50% of the base price\n\nUnlimited edits at the sketch stage. Subsequent edits (line art + coloring, finished work) are available within reasonable limits (color correction, my own mistakes in depicting your character/object).\n\nIn the worst case, the work may take up to 3 weeks, but usually I complete everything quickly!\n\n*To begin our work, please describe your idea in detail and specify all the particulars (emotions, pose, text, etc.). You can also attach references. During and before the start of work, I will clarify all the details to meet your wishes exactly.*\n\nThis is your private conversation! Please provide all details related to your order.",
            "h-body": "Half-Body - An image of your character/object from the waist/hips up.\n\n💵 Pricing:\n\n* Art (Half-Body) - $40\n\n🔗  Additional Services:\n* Abstract/blurred simple background: Free\n* Complex background: +100% of the base price\n* Additional character: +100% of the base price\n* Additional outfit/additional emotion: +50% of the base price\n* For commercial use: +100% of the full price\n* Sketch (drawing without clean line art and complex coloring): -50% of the base price\n\nUnlimited edits at the sketch stage. Subsequent edits (line art + coloring, finished work) are available within reasonable limits (color correction, my own mistakes in depicting your character/object).\n\nIn the worst case, the work may take up to 3 weeks, but usually I complete everything quickly!\n\n*To begin our work, please describe your idea in detail and specify all the particulars (emotions, pose, text, etc.). You can also attach references. During and before the start of work, I will clarify all the details to meet your wishes exactly.*\n\nThis is your private conversation! Please provide all details related to your order.",
            "f-body":  "Full-Body - An image of your character/object in full.\n\n💵 Pricing:\n\n* Art (Full-Body) - $100\n\n🔗  Additional Services:\n* Abstract/blurred simple background: Free\n* Complex background: +100% of the base price\n* Additional character: +100% of the base price\n* Additional outfit/additional emotion: +50% of the base price\n* For commercial use: +100% of the full price\n* Sketch (drawing without clean line art and complex coloring): -50% of the base price\n\nUnlimited edits at the sketch stage. Subsequent edits (line art + coloring, finished work) are available within reasonable limits (color correction, my own mistakes in depicting your character/object).\n\nIn the worst case, the work may take up to 3 weeks, but usually I complete everything quickly!\n\n*To begin our work, please describe your idea in detail and specify all the particulars (emotions, pose, text, etc.). You can also attach references. During and before the start of work, I will clarify all the details to meet your wishes exactly.*\n\nThis is your private conversation! Please provide all details related to your order.",
            "sti" : "A sticker is a PNG image with a transparent background, often used to express emotions in messengers and social media\n\n💵 Pricing:\n\n* 1 Sticker (1 character): $5\n\nUnlimited edits at the sketch stage. Subsequent edits (line art + coloring, finished work) within reasonable limits (color correction, my own mistakes in depicting your character).\n\nIn the worst case, the work may take up to 3 weeks, but usually I get everything done quickly!\n\n*To begin our work, please describe your idea in detail, describe each sticker and specify all the details (Emotions, poses, text, and so on). You can also attach references. During and before the start of work, I will clarify all the details to meet all your wishes.*\n\nThis is your private conversation! Please provide all details related to your order.",
            "scr": "A script is a piece of code written in Lua that controls the behavior, animation, or reactions of your Minecraft avatar in the game. A script can do almost anything, from a simple key press to interacting with Minecraft's internal code.\n\n💵 Pricing:\n\n* Starting from $5\n\nDon't hesitate to ask questions!\nUnlimited revisions, within reasonable limits.\nWorst-case scenario, the work might take up to 2 weeks.\n\n*To start our work, please describe your idea in detail and specify all the particulars. You can also attach references (similar works or images). During and before the start of work, I will clarify all the details to meet all your wishes.*\n\nThis is your private conversation! Please provide all details related to your order."   
        },
        "ru":{
            "skin":"💵  Расценка:\n\n* Полноценный скин - 750₽\n* Скин с Ears-mod - 850₽\n* Обновление теней скина - 550₽\n\n🔗 Дополнительно:\n* Добавление Ears-mod на скин - 500₽\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "figura-s":"Маленькая модель - добавление аксессуаров для ванильного майнкрафт персонажа, а также анимирование мелких деталей.\n\n💵  Расценка:\n\n* Маленькая модель фигура мод (модель + скин) - 1650₽\n* Добавление фигура мод (включая простые скрипты, такие как мигание, физика волос/одежды и т.д.) - 1300₽\n* Анимация движения/эмоции - 250₽\n* Добавление предмета (оружие, щит и т.д) - 400₽\n\nНекоторые добавления и функции обсуждайте с оператором. (или он вам скажет)\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "figura-m":"Средняя модель - модернизация майнкрафт модели, увеличение стандартного размера, анимирование движений, а также анимирование деталей.\n\n💵  Расценка:\n\n* Средняя модель фигура мод (модель + скин) - 1950₽\n* Добавление фигура мод (включая простые скрипты, такие как мигание, физика волос/одежды и т.д.) - 1600₽\n* Анимация движения/эмоции - 250₽\n* Добавление предмета (оружие, щит и т.д) - 500₽\n\nНекоторые добавления и функции обсуждайте с оператором. (или он вам скажет)\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "figura-l":"Большая модель - модернизация майнкрафт модели, сильное увеличение стандартного размера, анимирование движений, а также анимирование деталей. Больше размер - больше текстура.\n\n💵  Расценка:\n\n* Большая модель фигура мод (модель + скин) - 2250₽\n* Добавление фигура мод (включая простые скрипты, такие как мигание, физика волос/одежды и т.д.) - 1900₽\n* Анимация движения/эмоции - 250₽\n* Добавление предмета (оружие, щит и т.д) - 600₽\n\nНекоторые добавления и функции обсуждайте с оператором. (или он вам скажет)\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "item":"💵  Расценка:\n\n* Кастомный предмет- 400₽\n* Иконка - 100₽\n* Текстура - 150₽\n* Графический интерфейс пользователя - 600₽\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "sale":"Опишите, какой товар вас заинтересовал.",
            "bust": "Бюст - Изображение вашего персонажа/объекта по плечи/грудь.\n\n💵 Расценка:\n\n* Арт (Бюст) - 1500₽\n\n🔗 Дополнительные услуги:\n* Абстрактный/размытый простой фон: бесплатно\n* Сложный фон: +100% к стоимости\n* Дополнительный персонаж: +100% к стоимости\n* Дополнительная одежда/дополнительные эмоции +50% от стоимости\n* Для коммерческого использования +100% от полной стоимости\n* Скетч (набросок без ровного лайна и сложной покраски): -50% от стоимости\n\nНеограниченное количество правок на этапе скетча. Дальнейшие (лайн + заливка, готовая работа) правки в разумных пределах (цветокоррекция, мои собственные ошибки в изображении вашего персонажа/объекта).\n\nВ худшем случае работа может продлиться - 3 недели, но обычно я делаю все быстренько!\n\n*Для начала нашей работы, пожалуйста, подробно опишите ваш замысел, опишите каждую деталь (Эмоции, позы, надписи и так далее). Вы также можете прикрепить референсы. Во время и до начала работы, я уточню все детали дабы попасть во все ваши пожелания.*\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "h-body": "Половина тела - Изображение вашего персонажа/объекта по таз/бедрам.\n\n💵 Расценка:\n\n* Арт (Половина тела) - 2000₽\n\n🔗 Дополнительные услуги:\n* Абстрактный/размытый простой фон: бесплатно\n* Сложный фон: +100% к стоимости\n* Дополнительный персонаж: +100% к стоимости\n* Дополнительная одежда/дополнительные эмоции +50% от стоимости\n* Для коммерческого использования +100% от полной стоимости\n* Скетч (набросок без ровного лайна и сложной покраски): -50% от стоимости\n\nНеограниченное количество правок на этапе скетча. Дальнейшие (лайн + заливка, готовая работа) правки в разумных пределах (цветокоррекция, мои собственные ошибки в изображении вашего персонажа/объекта).\n\nВ худшем случае работа может продлиться - 3 недели, но обычно я делаю все быстренько!\n\n*Для начала нашей работы, пожалуйста, подробно опишите ваш замысел, опишите каждую деталь (Эмоции, позы, надписи и так далее). Вы также можете прикрепить референсы. Во время и до начала работы, я уточню все детали дабы попасть во все ваши пожелания.*\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "f-body": "Полный персонаж - Изображение вашего персонажа/объекта полностью.\n\n💵 Расценка:\n\n* Арт (Полный персонаж) - 2500₽\n\n🔗 Дополнительные услуги:\n* Абстрактный/размытый простой фон: бесплатно\n* Сложный фон: +100% к стоимости\n* Дополнительный персонаж: +100% к стоимости\n* Дополнительная одежда/дополнительные эмоции +50% от стоимости\n* Для коммерческого использования +100% от полной стоимости\n* Скетч (набросок без ровного лайна и сложной покраски): -50% от стоимости\n\nНеограниченное количество правок на этапе скетча. Дальнейшие (лайн + заливка, готовая работа) правки в разумных пределах (цветокоррекция, мои собственные ошибки в изображении вашего персонажа/объекта).\n\nВ худшем случае работа может продлиться - 3 недели, но обычно я делаю все быстренько!\n\n*Для начала нашей работы, пожалуйста, подробно опишите ваш замысел, опишите каждую деталь (Эмоции, позы, надписи и так далее). Вы также можете прикрепить референсы. Во время и до начала работы, я уточню все детали дабы попасть во все ваши пожелания.*\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "sti" : "Стикер -  это Пнг наклейка с изображением, часто используемая для выражения эмоций в мессенджерах и соцсетях.\n\n💵 Расценка:\n\n* 1 Стикер (1 персонаж): 350₽\n\nНеограниченное количество правок на этапе скетча. Дальнейшие (лайн + заливка, готовая работа) правки в разумных пределах (цветокоррекция, мои собственные ошибки в изображении вашего персонажа).\n\nВ худшем случае работа может продлиться - 3 недели, но обычно я делаю все быстренько!\n\n*Для начала нашей работы, пожалуйста, подробно опишите ваш замысел, опишите каждый стикер и уточните все детали (Эмоции, позы, надписи и так далее). Вы также можете прикрепить референсы. Во время и до начала работы, я уточню все детали дабы попасть во все ваши пожелания.*\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом.",
            "scr": "Скрипт - это фрагмент кода, написанный на Lua, который управляет поведением, анимацией или реакцией вашего аватара Minecraft в игре. Скрипт может сделать практически все что угодно, начиная от обычного нажатия клавиши, до внутреннего кода майкнрафта. \n\n💵 Расценка:\n\n* От 300₽\n\nНе стесняйтесь задавать вопросы!\nПравки неограниченные, но в разумных пределах.\nВ худшем случае работа может продлиться - 2 недели.\n\n*Для начала нашей работы, пожалуйста, подробно опишите ваш замысел и уточните все детали. Вы также можете прикрепить референсы (похожие работы, или изображения). Во время и до начала работы, я уточню все детали дабы попасть во все ваши пожелания.*\n\nЭто ваш приватный диалог! Пожалуйста, распишите все детали, связанные с вашим заказом."
        }
    }

    labels = {"en": "Check position in queue", "ru": "Посмотреть место в очереди"}
    labels_c = {"en": "Close Ticket", "ru": "Закрыть тикет"}
    labels_p = {"en": "Payment details", "ru": "Реквизиты"}
    fn, bpath = ticket_banner(prefix, lang)

    oe = discord.utils.get(guild.emojis, name="order")
    head_e = str(oe) if oe else "🎟️"

    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    if fn:
        c.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{fn}")))
    c.add_item(discord.ui.TextDisplay(f"## {head_e}  {titles[lang]}"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large, visible=False))
    mp = workers.ticket_price_for(int(worker_id), prefix, lang) if worker_id else ""
    mextra = workers.extra_for(int(worker_id), prefix, lang) if worker_id else None
    composed = build_ticket_desc(prefix, lang, descs, mp, mextra)
    main_txt, tail_txt = _split_private(_clean_desc(composed))
    c.add_item(discord.ui.TextDisplay(main_txt))
    if tail_txt:
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(tail_txt))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large, visible=False))
    c.add_item(discord.ui.ActionRow(
        ControlButton(labels[lang], lang, custom_id="ticket_position"),
        PaymentButton(labels_p[lang], lang, custom_id="ticket_payment"),
        CloseTicketButton(labels_c[lang], lang, custom_id="ticket_close"),
    ))
    v.add_item(c)

    return v, fn, bpath


async def update_master_tickets(client, worker_id):
    """Обновить карточку в уже ОТКРЫТЫХ тикетах мастера (после правки текста тикета/цены),
    чтобы не пересоздавать тикет. Правит первое сообщение-карточку на месте."""
    try:
        data = SHEET.get_all_values()
    except Exception:
        return
    wid = str(int(worker_id))
    for guild in client.guilds:
        me = guild.me
        open_by_name = {c.name: c for c in guild.text_channels
                        if not (c.category and c.category.id == CATEGORY_ARCHIVE)}
        for idx, row in enumerate(data):
            if idx == 0 or len(row) <= 5 or _row_wid(row) != wid:
                continue
            ch = open_by_name.get(row[3])
            if ch is None:
                continue
            prefix = row[0]
            lang = row[4] if len(row) > 4 and row[4] in ("ru", "en") else "ru"
            try:
                v, _fn, _bpath = build_ticket_card(guild, prefix, lang, int(worker_id))
                async for m in ch.history(limit=10, oldest_first=True):
                    if me and m.author.id == me.id:
                        await m.edit(view=v)
                        break
            except discord.HTTPException:
                pass


async def create_commision_channel(interaction, CATEGORY_ID, prefix, lang, worker_id=None):
    category = interaction.guild.get_channel(CATEGORY_ID)
    username = interaction.user.name
    timestamp = int(time.time())
    channel = await interaction.guild.create_text_channel(f"{prefix}-{username}-{timestamp}-{lang}", category=category)


    await channel.set_permissions(interaction.user,
        send_messages=True,
        view_channel=True,
        read_message_history=True
    )

    if worker_id:
        wm = interaction.guild.get_member(int(worker_id))
        if wm:
            try:
                await channel.set_permissions(wm, send_messages=True,
                                              view_channel=True, read_message_history=True)
            except discord.HTTPException:
                pass

    v, fn, bpath = build_ticket_card(interaction.guild, prefix, lang, worker_id)

    kwargs = {"view": v}
    if bpath:
        kwargs["file"] = discord.File(bpath, filename=fn)
    await channel.send(**kwargs)

    if worker_id:
        wm = interaction.guild.get_member(int(worker_id))
        if wm:
            ping_txt = {
                "ru": f"{wm.mention}, вам новый заказ — загляните сюда.",
                "en": f"{wm.mention}, you've got a new order — please take a look.",
            }
            try:
                await channel.send(
                    ping_txt.get(lang, ping_txt["en"]),
                    allowed_mentions=discord.AllowedMentions(users=[wm]),
                )
            except discord.HTTPException:
                pass

    data = SHEET.get_all_values()
    last_row = len(data) + 1
    SHEET.insert_row([
                prefix,
                str(interaction.user),
                channel.jump_url,
                channel.name,
                lang,
                str(worker_id) if worker_id else ""
            ],last_row)
    try:
        import embeds
        await embeds.refresh_order_menus(interaction.client)
    except Exception:
        pass
    return channel


def _prefix_for_channel(name):
    """Префикс услуги по имени канала тикета (из таблицы очереди)."""
    try:
        data = SHEET.get_all_values()
    except Exception:
        return None
    for i, row in enumerate(data):
        if i != 0 and len(row) > 3 and row[3] == name:
            return row[0]
    return None


def _worker_for_channel(name):
    """ID закреплённого исполнителя по имени канала тикета (из таблицы)."""
    try:
        data = SHEET.get_all_values()
    except Exception:
        return None
    for i, row in enumerate(data):
        if i != 0 and len(row) > 3 and row[3] == name:
            wid = row[5] if len(row) > 5 else ""
            return int(wid) if str(wid).strip().isdigit() else None
    return None


def _row_wid(row):
    return str(row[5]).strip() if len(row) > 5 else ""


def worker_open_count(guild, uid):
    """Сколько ОТКРЫТЫХ (не в архиве) тикетов закреплено за мастером - его очередь."""
    try:
        data = SHEET.get_all_values()
    except Exception:
        return 0
    open_names = {c.name for c in guild.text_channels
                  if not (c.category and c.category.id == CATEGORY_ARCHIVE)}
    uid = str(int(uid))
    n = 0
    for i, row in enumerate(data):
        if i == 0 or len(row) <= 3:
            continue
        if row[3] in open_names and _row_wid(row) == uid:
            n += 1
    return n


def worker_open_counts(guild):
    """Очереди всех мастеров одним чтением таблицы: {uid(int): count}.
    Дешевле, чем звать worker_open_count по каждому мастеру в цикле рендера."""
    try:
        data = SHEET.get_all_values()
    except Exception:
        return {}
    open_names = {c.name for c in guild.text_channels
                  if not (c.category and c.category.id == CATEGORY_ARCHIVE)}
    out = {}
    for i, row in enumerate(data):
        if i == 0 or len(row) <= 3:
            continue
        w = _row_wid(row)
        if w.isdigit() and row[3] in open_names:
            out[int(w)] = out.get(int(w), 0) + 1
    return out


async def get_commision_poisiton(channel):
    """Место в очереди СРЕДИ тикетов того же мастера (у каждого мастера своя очередь,
    в порядке создания). Если исполнитель не закреплён - среди тикетов без исполнителя.
    1 = ваш заказ следующий/в работе."""
    data = SHEET.get_all_values()
    open_names = {c.name for c in channel.guild.text_channels}
    my_wid = None
    for i, row in enumerate(data):
        if i != 0 and len(row) > 3 and row[3] == channel.name:
            my_wid = _row_wid(row)
            break
    if my_wid is None:
        return None
    queue = [row for i, row in enumerate(data)
             if i != 0 and len(row) > 3 and row[3] in open_names and _row_wid(row) == my_wid]
    for pos, row in enumerate(queue, start=1):
        if row[3] == channel.name:
            return pos
    return None


async def repair_queue(guild):
    """Синхронизировать таблицу очереди с реальностью: убрать строки, чей канал
    удалён или уже уехал в архив (из-за таких строк ломался счёт).
    Возвращает (removed, kept)."""
    active_names = set()
    for ch in guild.text_channels:
        cat_id = ch.category.id if ch.category else None
        if cat_id != CATEGORY_ARCHIVE:
            active_names.add(ch.name)
    data = SHEET.get_all_values()
    to_delete = []
    kept = 0
    for i, row in enumerate(data):
        if i == 0:
            continue
        name = row[3] if len(row) > 3 else None
        if name and name in active_names:
            kept += 1
        else:
            to_delete.append(i + 1)
    for rownum in sorted(to_delete, reverse=True):
        SHEET.delete_rows(rownum)
    return len(to_delete), kept



async def close_commision(channel, closer=None):
    category_c = channel.guild.get_channel(CATEGORY_ARCHIVE)
    category_id = channel.category.id if channel.category else None

    if category_id == CATEGORY_ARCHIVE:
        try:
            data = ARCHIVE_SHEET.get_all_values()
            for index, row in enumerate(data):
                if index != 0 and len(row) > 3 and str(channel.name) in row[3]:
                    ARCHIVE_SHEET.delete_rows(index + 1)
                    break
        except Exception:
            pass
        await channel.delete(reason="Closed commision")
        return

    try:
        data = SHEET.get_all_values()
        adata = ARCHIVE_SHEET.get_all_values()
        last_row = len(adata) + 1
        for index, row in enumerate(data):
            if index != 0 and len(row) > 3 and str(channel.name) in row[3]:
                ARCHIVE_SHEET.insert_row(data[index], last_row)
                SHEET.delete_rows(index + 1)
                break
    except Exception:
        pass

    if closer is not None:
        try:
            await channel.send(view=ClosedByView(getattr(closer, "display_name", str(closer))))
        except discord.HTTPException:
            pass
    if category_c is not None:
        try:
            await channel.edit(category=category_c, sync_permissions=True)
        except discord.HTTPException:
            pass


async def reopen_commision(channel, opener):
    """Вернуть тикет из архива: строку - обратно в основную таблицу, канал - в его
    категорию, доступ - закреплённому мастеру и создателю. True если получилось."""
    try:
        adata = ARCHIVE_SHEET.get_all_values()
    except Exception:
        return False
    rowvals = None
    for i, row in enumerate(adata):
        if i != 0 and len(row) > 3 and str(channel.name) in row[3]:
            rowvals = row
            ARCHIVE_SHEET.delete_rows(i + 1)
            break
    if rowvals is None:
        return False
    try:
        main = SHEET.get_all_values()
        SHEET.insert_row(rowvals, len(main) + 1)
    except Exception:
        pass
    prefix = rowvals[0] if rowvals else None
    cat_id = _prefix_category(prefix) if prefix else None
    cat = channel.guild.get_channel(cat_id) if cat_id else None
    if cat is not None:
        try:
            await channel.edit(category=cat, sync_permissions=True)
        except discord.HTTPException:
            pass
    for who in (rowvals[5] if len(rowvals) > 5 else "", rowvals[1] if len(rowvals) > 1 else ""):
        who = str(who).strip()
        if not who:
            continue
        m = channel.guild.get_member(int(who)) if who.isdigit() else channel.guild.get_member_named(who)
        if m:
            try:
                await channel.set_permissions(m, view_channel=True, send_messages=True,
                                              read_message_history=True)
            except discord.HTTPException:
                pass
    return True


class ClosedByView(discord.ui.LayoutView):
    """Карточка «тикет закрыл X» с кнопкой «Открыть снова» (персистентная, двуязычная)."""
    def __init__(self, closer_name=None):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        if closer_name:
            c.add_item(discord.ui.TextDisplay(
                f"🔒 Тикет закрыл · Ticket closed by: **{closer_name}**"))
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        b = discord.ui.Button(label="Открыть снова · Reopen", emoji="🔓",
                              style=discord.ButtonStyle.success, custom_id="ticket_reopen")
        b.callback = self._reopen
        c.add_item(discord.ui.ActionRow(b))
        self.add_item(c)

    async def _reopen(self, interaction):
        is_staff = interaction.user.guild_permissions.manage_messages
        is_owner_master = _worker_for_channel(interaction.channel.name) == interaction.user.id
        if not (is_staff or is_owner_master):
            await interaction.response.send_message(
                "⚠️ Открыть снова может админ или мастер этого заказа.\n"
                "*Only an admin or this order's maker can reopen it.*", ephemeral=True)
            return
        await interaction.response.defer()
        ok = await reopen_commision(interaction.channel, interaction.user)
        if ok:
            done = discord.ui.LayoutView(timeout=None)
            cc = discord.ui.Container()
            cc.add_item(discord.ui.TextDisplay(
                f"🔓 Тикет открыт снова · Reopened by: **{interaction.user.display_name}**"))
            done.add_item(cc)
            try:
                await interaction.message.edit(view=done)
            except discord.HTTPException:
                pass
            try:
                import embeds
                await embeds.refresh_order_menus(interaction.client)
            except Exception:
                pass
        else:
            await interaction.followup.send(
                "Не удалось открыть снова (тикет не найден в архиве).\n"
                "*Couldn't reopen — the ticket wasn't found in the archive.*", ephemeral=True)



class ControlView(discord.ui.View):
    def __init__(self, language):
        super().__init__(timeout=None)
        self.language = language
        labels = {
            "en": "Check position in queue",
            "ru": "Посмотреть место в очереди"
        }
        labels_c = {
            "en": "Close Ticket",
            "ru": "Закрыть тикет"
        }
        self.add_item(ControlButton(labels[self.language], self.language))
        self.add_item(CloseTicketButton(labels_c[self.language]))

def _simple_view(text):
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    c.add_item(discord.ui.TextDisplay(text))
    v.add_item(c)
    return v


def _ticket_lang(channel):
    """Язык тикета по имени канала (…-en / …-ru)."""
    return "en" if str(getattr(channel, "name", "")).endswith("-en") else "ru"


class ControlButton(discord.ui.Button):
    def __init__(self, label, language, custom_id=None):
        super().__init__(label=label, style=discord.ButtonStyle.primary, custom_id=custom_id)
        self.language = language

    async def callback(self, interaction: discord.Interaction):
        pos = await get_commision_poisiton(interaction.channel)
        ru = _ticket_lang(interaction.channel) == "ru"
        v = discord.ui.LayoutView(timeout=None)
        c = discord.ui.Container()
        if pos is None:
            c.add_item(discord.ui.TextDisplay(
                "**Не удалось определить место в очереди.**" if ru
                else "**Couldn't determine your position in queue.**"))
        elif pos <= 1:
            c.add_item(discord.ui.TextDisplay(
                "## Ваш заказ следующий в очереди!" if ru
                else "## Your order is next in queue!"))
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
            c.add_item(discord.ui.TextDisplay(
                "Совсем скоро им займутся." if ru else "It'll be picked up very soon."))
        else:
            c.add_item(discord.ui.TextDisplay(
                "## Место в очереди" if ru else "## Position in queue"))
            c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
            c.add_item(discord.ui.TextDisplay(
                f"Ваш заказ **# {pos}** — перед вами ещё **{pos - 1}**." if ru
                else f"Your order is **# {pos}** — **{pos - 1}** ahead of you."))
        v.add_item(c)
        await interaction.response.send_message(view=v, ephemeral=True)


class PaymentButton(discord.ui.Button):
    def __init__(self, label, language="ru", custom_id=None):
        super().__init__(label=label, style=discord.ButtonStyle.secondary, custom_id=custom_id)
        self.language = language

    async def callback(self, interaction: discord.Interaction):
        ru = _ticket_lang(interaction.channel) == "ru"
        v = discord.ui.LayoutView(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Оплата · Payment"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        wid = _worker_for_channel(interaction.channel.name)
        pay = workers.get_pay(wid) if wid else ""
        if pay:
            m = interaction.guild.get_member(int(wid)) if wid else None
            if m:
                c.add_item(discord.ui.TextDisplay(
                    (f"Реквизиты мастера **{m.display_name}**:" if ru
                     else f"Payment details — **{m.display_name}**:")))
            c.add_item(discord.ui.TextDisplay(pay))
        else:
            lines = []
            if config.PAYPAL_INFO:
                lines.append(f"**PayPal**\n{config.PAYPAL_INFO}")
            if config.SBER_INFO:
                lines.append(f"**SberBank**\n{config.SBER_INFO}")
            if config.TINKOFF_INFO:
                lines.append(f"**Tinkoff**\n{config.TINKOFF_INFO}")
            body = "\n\n".join(lines) if lines else (
                "Реквизиты уточните у администрации." if ru else "Ask the staff for payment details.")
            c.add_item(discord.ui.TextDisplay(body))
        v.add_item(c)
        await interaction.response.send_message(view=v, ephemeral=True)


class CloseTicketButton(discord.ui.Button):
    def __init__(self, label, language="ru", custom_id=None):
        super().__init__(label=label, style=discord.ButtonStyle.danger, custom_id=custom_id)
        self.language = language

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            view=ConfirmCloseView(interaction.channel, _ticket_lang(interaction.channel)),
            ephemeral=True)


class TicketControls(discord.ui.LayoutView):
    """Персистентные кнопки тикета - работают и после рестарта бота.
    Регистрируется в on_ready через bot.add_view; язык берётся из имени канала."""
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.ActionRow(
            ControlButton("Посмотреть место в очереди", "ru", custom_id="ticket_position"),
            PaymentButton("Реквизиты", "ru", custom_id="ticket_payment"),
            CloseTicketButton("Закрыть тикет", "ru", custom_id="ticket_close"),
        ))
        self.add_item(c)


class ConfirmCloseView(discord.ui.LayoutView):
    def __init__(self, channel, language="ru"):
        super().__init__(timeout=120)
        self.channel = channel
        self.language = language
        ru = language == "ru"
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Закрыть тикет?" if ru else "## Close the ticket?"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(
            "Ты уверен? После закрытия тикет уйдёт в архив, и доступ к нему пропадёт."
            if ru else
            "Are you sure? After closing, the ticket is archived and you'll lose access to it."))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        yes = discord.ui.Button(label="✅ Да, закрыть" if ru else "✅ Yes, close",
                                style=discord.ButtonStyle.danger)
        yes.callback = self.confirm
        no = discord.ui.Button(label="❌ Отмена" if ru else "❌ Cancel",
                               style=discord.ButtonStyle.secondary)
        no.callback = self.cancel
        c.add_item(discord.ui.ActionRow(yes, no))
        self.add_item(c)

    async def confirm(self, interaction: discord.Interaction):
        ru = self.language == "ru"
        ae = discord.utils.get(interaction.guild.emojis, name="access")
        pre = f"{ae}  " if ae else "🔒  "
        await interaction.response.edit_message(
            view=_simple_view(pre + ("Тикет закрывается…" if ru else "Closing the ticket…")))
        try:
            wid = _worker_for_channel(self.channel.name)
            if wid:
                workers.bump_stat(wid)
            else:
                pref = _prefix_for_channel(self.channel.name)
                grp = workers.group_of(pref) if pref else None
                if grp and workers.is_assigned(grp, interaction.user.id):
                    workers.bump_stat(interaction.user.id)
        except Exception:
            pass
        try:
            await close_commision(self.channel, closer=interaction.user)
        except Exception:
            pass
        try:
            import embeds
            await embeds.refresh_order_menus(interaction.client)
        except Exception:
            pass

    async def cancel(self, interaction: discord.Interaction):
        ru = self.language == "ru"
        await interaction.response.edit_message(
            view=_simple_view("Отменено. Тикет остаётся открыт." if ru else "Cancelled. The ticket stays open."))
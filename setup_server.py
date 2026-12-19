"""
==========================================================================
  АВТО-НАСТРОЙКА СЕРВЕРА ДЛЯ БОТА  (запускать ОДИН раз)
==========================================================================

Что делает:
  1. Создаёт роли (Владелец / Модератор / Художник / Клиент / Muted).
  2. Создаёт категории и каналы с правильными правами.
  3. Делает нужные каналы "только для чтения" (guard).
  4. Сам вписывает все полученные ID в файл .env.

Как запускать:
  1. В Discord создай ПУСТОЙ сервер (Добавить сервер -> Создать свой).
  2. Пригласи туда бота с правом "Администратор".
  3. Скопируй ID сервера (ПКМ по названию -> Копировать ID сервера)
     и впиши в .env строку  GUILD_ID=...
  4. Запусти:   python setup_server.py
  5. После "ГОТОВО" перезапусти бота:   python main.py

Скрипт безопасный: если категория/канал/роль с таким именем уже есть -
он её переиспользует, а не создаёт дубликат.
==========================================================================
"""
import sys
import re
import discord
import config

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ENV_PATH = ".env"

C_OWNER = discord.Colour(0xE91E63)
C_MOD = discord.Colour(0x5865F2)
C_ARTIST = discord.Colour(0x1ABC9C)
C_CLIENT = discord.Colour(0x2ECC71)
C_MUTED = discord.Colour(0x607D8B)

ROLES = [
    ("👑 Владелец", C_OWNER, True, True),
    ("🛡️ Модератор", C_MOD, True, False),
    ("🎨 Художник", C_ARTIST, True, False),
    ("✅ Клиент", C_CLIENT, False, False),
    ("🔇 Muted", C_MUTED, False, False),
]


STRUCTURE = [
    ("📢 ИНФОРМАЦИЯ", [
        ("👋-добро-пожаловать", "readonly", None),
        ("📜-правила", "readonly", None),
        ("📢-объявления", "readonly", None),
    ]),
    ("🛒 ЗАКАЗЫ", [
        ("🎫-сделать-заказ", "order", "COMMISSIONS_CHANNEL_ID"),
        ("💳-цены", "readonly", None),
        ("⭐-отзывы", "readonly", None),
    ]),
    ("💬 ОБЩЕНИЕ", [
        ("🌐-общий-чат", "public", None),
        ("🖼️-галерея-работ", "public", None),
        ("🤖-команды-бота", "public", None),
    ]),
    ("🎨 СКИНЫ", [], "CATEGORY_SKIN_ID", "ticket"),
    ("🧍 FIGURA", [], "CATEGORY_FIGURA_ID", "ticket"),
    ("📦 ПРЕДМЕТЫ", [], "CATEGORY_ITEM_ID", "ticket"),
    ("🖼️ АРТЫ", [], "CATEGORY_ARTS", "ticket"),
    ("🏷️ СТИКЕРЫ", [], "CATEGORY_STICKERS", "ticket"),
    ("📜 СКРИПТЫ", [], "CATEGORY_SCRIPTS", "ticket"),
    ("🏪 ПРОДАЖА", [], "CATEGORY_SALE_ID", "ticket"),
    ("📁 АРХИВ", [], "CATEGORY_ARCHIVE", "ticket"),
    ("🔒 СТАФФ", [
        ("staff-чат", "staff", None),
        ("логи", "staff", None),
    ]),
]

GUARD_TYPES = {"readonly", "order"}


intents = discord.Intents.default()
bot = discord.Client(intents=intents)

created_ids = {}
guard_channel_ids = []


async def get_or_create_role(guild, name, colour, hoist, admin):
    existing = discord.utils.get(guild.roles, name=name)
    if existing:
        print(f"   • роль уже есть: {name}")
        return existing
    perms = discord.Permissions.all() if admin else discord.Permissions.none()
    role = await guild.create_role(name=name, colour=colour, hoist=hoist, permissions=perms)
    print(f"   ✅ роль создана: {name}")
    return role


async def get_or_create_category(guild, name, overwrites):
    existing = discord.utils.get(guild.categories, name=name)
    if existing:
        await existing.edit(overwrites=overwrites)
        print(f"   • категория уже есть: {name}")
        return existing
    cat = await guild.create_category(name=name, overwrites=overwrites)
    print(f"   ✅ категория: {name}")
    return cat


async def get_or_create_channel(guild, category, name, overwrites):
    existing = discord.utils.get(category.text_channels, name=name.lower().replace(" ", "-"))
    if existing:
        await existing.edit(overwrites=overwrites)
        print(f"      • канал уже есть: {name}")
        return existing
    ch = await category.create_text_channel(name=name, overwrites=overwrites)
    print(f"      ✅ канал: {name}")
    return ch


def update_env():
    """Вписывает собранные ID в .env, заменяя значения существующих строк."""
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    to_set = dict(created_ids)
    to_set["GUARD_CHANNEL_IDS"] = ",".join(str(i) for i in guard_channel_ids)

    for i, line in enumerate(lines):
        m = re.match(r"^(\w+)=", line)
        if m and m.group(1) in to_set:
            key = m.group(1)
            lines[i] = f"{key}={to_set.pop(key)}\n"

    for key, val in to_set.items():
        lines.append(f"{key}={val}\n")

    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)


@bot.event
async def on_ready():
    print(f"✅ Вошёл как {bot.user}\n")

    guild = None
    if config._int("GUILD_ID"):
        guild = bot.get_guild(config._int("GUILD_ID"))
    if guild is None:
        if len(bot.guilds) == 1:
            guild = bot.guilds[0]
        else:
            print("❌ Укажи GUILD_ID в .env (ID тестового сервера). "
                  f"Бот сейчас на серверах: {[g.name for g in bot.guilds]}")
            await bot.close()
            return

    print(f"🏗️  Настраиваю сервер: {guild.name}\n")
    everyone = guild.default_role

    print("Роли:")
    roles = {}
    for name, colour, hoist, admin in ROLES:
        roles[name] = await get_or_create_role(guild, name, colour, hoist, admin)
    r_owner = roles["👑 Владелец"]
    r_mod = roles["🛡️ Модератор"]
    r_artist = roles["🎨 Художник"]
    r_muted = roles["🔇 Muted"]
    staff = [r_owner, r_mod, r_artist]
    created_ids["ROLE_OWNER_ID"] = r_owner.id

    def readonly_overwrites():
        ow = {
            everyone: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
            r_muted: discord.PermissionOverwrite(view_channel=True, send_messages=False),
        }
        for r in staff:
            ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        return ow

    def public_overwrites():
        return {
            everyone: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            r_muted: discord.PermissionOverwrite(send_messages=False, add_reactions=False),
        }

    def ticket_overwrites():
        ow = {everyone: discord.PermissionOverwrite(view_channel=False)}
        for r in staff:
            ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        return ow

    def staff_overwrites():
        ow = {everyone: discord.PermissionOverwrite(view_channel=False)}
        for r in staff:
            ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        return ow

    ow_for = {
        "readonly": readonly_overwrites,
        "order": readonly_overwrites,
        "public": public_overwrites,
        "ticket": ticket_overwrites,
        "staff": staff_overwrites,
    }

    print("\nКатегории и каналы:")
    for entry in STRUCTURE:
        cat_name = entry[0]
        channels = entry[1]
        cat_env_key = entry[2] if len(entry) > 2 else None
        cat_type = entry[3] if len(entry) > 3 else None

        if cat_type == "ticket":
            cat_ow = ticket_overwrites()
        elif cat_name.startswith("🔒"):
            cat_ow = staff_overwrites()
        else:
            cat_ow = {everyone: discord.PermissionOverwrite(view_channel=True)}

        category = await get_or_create_category(guild, cat_name, cat_ow)
        if cat_env_key:
            created_ids[cat_env_key] = category.id

        for ch_name, ch_type, ch_env_key in channels:
            channel = await get_or_create_channel(guild, category, ch_name, ow_for[ch_type]())
            if ch_env_key:
                created_ids[ch_env_key] = channel.id
            if ch_type in GUARD_TYPES:
                guard_channel_ids.append(channel.id)

    update_env()

    print("\n==================== ГОТОВО ✅ ====================")
    print("Все ID записаны в .env. Итог:")
    for k, v in created_ids.items():
        print(f"   {k} = {v}")
    print(f"   GUARD_CHANNEL_IDS = {','.join(str(i) for i in guard_channel_ids)}")
    print("\nТеперь просто запусти бота:  python main.py")
    print("===================================================")

    await bot.close()


if __name__ == "__main__":
    bot.run(config.PRIVATE_TOKEN)

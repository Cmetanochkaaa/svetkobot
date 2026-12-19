"""
==========================================================================
  СОЗДАНИЕ 2 КАНАЛОВ ОБЪЯВЛЕНИЙ  (RU + EN)   - запускать один раз
==========================================================================

Что делает:
  1. Находит (или создаёт) категорию «📢 ИНФОРМАЦИЯ».
  2. Создаёт два канала «только для чтения»:
        📢-объявления      -> NEWS_RU_CHANNEL_ID
        📢-announcements   -> NEWS_EN_CHANNEL_ID
     (если канал с таким именем уже есть - переиспользует его).
  3. Вписывает их ID в .env и добавляет в GUARD_CHANNEL_IDS.

Как запускать:
  1. В .env должен быть GUILD_ID нужного сервера и токен бота (Администратор).
  2. python create_news.py
  3. После «ГОТОВО» перезапусти бота:  python main.py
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
CATEGORY_NAME = "📢 ИНФОРМАЦИЯ"

NEWS_CHANNELS = [
    ("📢-объявления", "NEWS_RU_CHANNEL_ID"),
    ("📢-announcements", "NEWS_EN_CHANNEL_ID"),
]

intents = discord.Intents.default()
bot = discord.Client(intents=intents)

created_ids = {}
new_guard_ids = []


def readonly_overwrites(guild):
    """Все видят, писать могут только стафф/админы (и бот)."""
    everyone = guild.default_role
    ow = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                add_reactions=True)}
    for r in guild.roles:
        if r.permissions.administrator or r.permissions.manage_messages:
            ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
    return ow


def update_env():
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    to_set = dict(created_ids)

    cur = []
    for line in lines:
        m = re.match(r"^GUARD_CHANNEL_IDS=(.*)$", line.strip())
        if m:
            cur = [x for x in m.group(1).replace(" ", "").split(",") if x]
    for gid in new_guard_ids:
        if str(gid) not in cur:
            cur.append(str(gid))
    to_set["GUARD_CHANNEL_IDS"] = ",".join(cur)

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
    if guild is None and len(bot.guilds) == 1:
        guild = bot.guilds[0]
    if guild is None:
        print(f"❌ Укажи GUILD_ID в .env. Бот на серверах: {[g.name for g in bot.guilds]}")
        await bot.close()
        return

    print(f"🏗️  Сервер: {guild.name}\n")

    category = discord.utils.get(guild.categories, name=CATEGORY_NAME)
    if category is None:
        category = await guild.create_category(name=CATEGORY_NAME)
        print(f"✅ категория создана: {CATEGORY_NAME}")
    else:
        print(f"• категория уже есть: {CATEGORY_NAME}")

    ow = readonly_overwrites(guild)
    for ch_name, env_key in NEWS_CHANNELS:
        slug = ch_name.lower().replace(" ", "-")
        existing = discord.utils.get(guild.text_channels, name=slug)
        if existing:
            await existing.edit(overwrites=ow, category=category)
            ch = existing
            print(f"• канал уже есть: {ch_name}")
        else:
            ch = await category.create_text_channel(name=ch_name, overwrites=ow)
            print(f"✅ канал создан: {ch_name}")
        created_ids[env_key] = ch.id
        new_guard_ids.append(ch.id)

    update_env()

    print("\n==================== ГОТОВО ✅ ====================")
    for k, v in created_ids.items():
        print(f"   {k} = {v}")
    print("   (оба добавлены в GUARD_CHANNEL_IDS — только чтение)")
    print("Перезапусти бота:  python main.py")
    print("===================================================")
    await bot.close()


if __name__ == "__main__":
    bot.run(config.PRIVATE_TOKEN)

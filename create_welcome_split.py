"""
Разделить приветствие на 2 канала (RU/EN) - запускать один раз.
Создаёт «👋-добро-пожаловать» (RU) и «👋-welcome» (EN), делает их read-only,
пишет ID в .env (+ в GUARD_CHANNEL_IDS) и постит приветствие по языку.
"""
import sys
import re
import discord
import config
import panels

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ENV_PATH = ".env"
RU_NAME = "👋-добро-пожаловать"
EN_NAME = "👋-welcome"

intents = discord.Intents.default()
bot = discord.Client(intents=intents)


def _set_env(key, val):
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()
    done = False
    for i, line in enumerate(lines):
        if re.match(rf"^{key}=", line):
            lines[i] = f"{key}={val}\n"
            done = True
    if not done:
        lines.append(f"{key}={val}\n")
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)


def _add_guard(*cids):
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()
    cur = ""
    idx = None
    for i, line in enumerate(lines):
        if line.startswith("GUARD_CHANNEL_IDS="):
            cur = line.split("=", 1)[1].strip()
            idx = i
    ids = [x for x in re.split(r"[,\s]+", cur) if x]
    for c in cids:
        if str(c) not in ids:
            ids.append(str(c))
    newline = f"GUARD_CHANNEL_IDS={','.join(ids)}\n"
    if idx is None:
        lines.append(newline)
    else:
        lines[idx] = newline
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)


async def _make(guild, name, category):
    everyone = guild.default_role
    slug = name.lower().replace(" ", "-")
    ch = discord.utils.get(guild.text_channels, name=slug)
    ow = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                add_reactions=False)}
    if ch is None:
        ch = await guild.create_text_channel(name=name, overwrites=ow, category=category)
        print(f"✅ создан: {name}")
    else:
        await ch.edit(overwrites=ow)
        print(f"• уже есть: {name}")
    return ch


@bot.event
async def on_ready():
    print(f"✅ Вошёл как {bot.user}\n")
    guild = bot.get_guild(config._int("GUILD_ID"))
    if guild is None and len(bot.guilds) == 1:
        guild = bot.guilds[0]
    if guild is None:
        print("❌ Укажи GUILD_ID в .env"); await bot.close(); return

    old = None
    for c in guild.text_channels:
        if any(w in c.name.lower() for w in ("добро", "welcome", "привет")):
            old = c
            break
    category = old.category if old else None

    ru = await _make(guild, RU_NAME, category)
    en = await _make(guild, EN_NAME, category)

    await panels.post_welcome_one(ru, "ru")
    await panels.post_welcome_one(en, "en")
    print("✅ приветствие разложено по каналам")

    _set_env("WELCOME_RU_CHANNEL_ID", ru.id)
    _set_env("WELCOME_EN_CHANNEL_ID", en.id)
    _add_guard(ru.id, en.id)

    print("\n==================== ГОТОВО ✅ ====================")
    print(f"   WELCOME_RU_CHANNEL_ID = {ru.id}")
    print(f"   WELCOME_EN_CHANNEL_ID = {en.id}")
    print("===================================================")
    await bot.close()


if __name__ == "__main__":
    bot.run(config.PRIVATE_TOKEN)

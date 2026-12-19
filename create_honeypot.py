"""
==========================================================================
  СОЗДАНИЕ HONEYPOT-КАНАЛА (ловушка для спам-ботов) - запускать один раз
==========================================================================

Создаёт канал «🍯-honeypot», где @everyone МОГУТ писать (это и есть ловушка),
вписывает HONEYPOT_CHANNEL_ID в .env и постит карточку-предупреждение.
Любое сообщение туда от не-стаффа бот софтбанит (см. honeypot.py + main.py).

Запуск:  python create_honeypot.py
После:   перезапусти бота  python main.py
==========================================================================
"""
import sys
import re
import asyncio
import discord
import config
import honeypot

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ENV_PATH = ".env"
CH_NAME = "🍯-honeypot"

intents = discord.Intents.default()
bot = discord.Client(intents=intents)


def update_env(cid):
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()
    done = False
    for i, line in enumerate(lines):
        if re.match(r"^HONEYPOT_CHANNEL_ID=", line):
            lines[i] = f"HONEYPOT_CHANNEL_ID={cid}\n"
            done = True
    if not done:
        lines.append(f"HONEYPOT_CHANNEL_ID={cid}\n")
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)


@bot.event
async def on_ready():
    print(f"✅ Вошёл как {bot.user}\n")
    guild = bot.get_guild(config._int("GUILD_ID"))
    if guild is None and len(bot.guilds) == 1:
        guild = bot.guilds[0]
    if guild is None:
        print("❌ Укажи GUILD_ID в .env"); await bot.close(); return

    everyone = guild.default_role
    slug = CH_NAME.lower().replace(" ", "-")
    ch = discord.utils.get(guild.text_channels, name=slug)
    ow = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                add_reactions=False)}
    if ch is None:
        ch = await guild.create_text_channel(name=CH_NAME, overwrites=ow)
        print(f"✅ канал создан: {CH_NAME}")
    else:
        await ch.edit(overwrites=ow)
        print(f"• канал уже есть: {CH_NAME}")

    update_env(ch.id)
    await honeypot.send_warning(ch)
    print("✅ карточка-предупреждение отправлена")
    print("\n==================== ГОТОВО ✅ ====================")
    print(f"   HONEYPOT_CHANNEL_ID = {ch.id}")
    print("Перезапусти бота:  python main.py")
    print("===================================================")
    await bot.close()


if __name__ == "__main__":
    bot.run(config.PRIVATE_TOKEN)

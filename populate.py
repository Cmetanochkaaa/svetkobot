"""
Разовое заполнение каналов оформленными панелями (Правила / Приветствие / Цены).
Запуск:  python populate.py
Каналы ищет по названию (по подстроке), ID в .env не требуются.
"""
import sys
import discord
import config
import panels

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

intents = discord.Intents.default()
bot = discord.Client(intents=intents)


def find_channel(guild, *keywords, exclude=None):
    for ch in guild.text_channels:
        if exclude and ch.id == exclude.id:
            continue
        low = ch.name.lower()
        if any(k in low for k in keywords):
            return ch
    return None


@bot.event
async def on_ready():
    print(f"✅ Вошёл как {bot.user}")
    guild = bot.get_guild(config._int("GUILD_ID")) or (bot.guilds[0] if bot.guilds else None)
    if guild is None:
        print("❌ Не найден сервер (проверь GUILD_ID в .env)")
        await bot.close()
        return

    print(f"🎨 Заполняю каналы на сервере: {guild.name}")

    want = ["respect", "content", "order", "advertising", "voice", "access", "skins",
            "figura", "art", "other", "payment", "rules", "commissions", "price"]
    have = {e.name for e in guild.emojis}
    found = [n for n in want if n in have]
    missing = [n for n in want if n not in have]
    print(f"   😃 Эмодзи найдено: {len(found)}/14" + (f" | нет: {', '.join(missing)}" if missing else " (все)"))

    welcome_ch = find_channel(guild, "добро", "welcome", "привет")
    prices_ch = find_channel(guild, "цены", "price", "прайс")

    if welcome_ch:
        await panels.post_welcome(welcome_ch)
        print(f"   ✅ Приветствие -> #{welcome_ch.name}")
    else:
        print("   ⚠️ Канал приветствия не найден")

    ru_rules = find_channel(guild, "правила")
    en_rules = find_channel(guild, "rules", exclude=ru_rules)

    if en_rules is None and ru_rules is not None:
        try:
            en_rules = await ru_rules.category.create_text_channel(
                "📜-rules", overwrites=dict(ru_rules.overwrites)
            )
            print(f"   ✅ Создан канал #{en_rules.name} (ID: {en_rules.id}) — добавь его в GUARD_CHANNEL_IDS")
        except discord.HTTPException as e:
            print(f"   ⚠️ Не удалось создать англ. канал правил: {e}")

    if en_rules:
        await panels.post_rules_en(en_rules)
        print(f"   ✅ Rules (EN) -> #{en_rules.name}")
    if ru_rules:
        await panels.post_rules_ru(ru_rules)
        print(f"   ✅ Правила (RU) -> #{ru_rules.name}")
    if not (en_rules or ru_rules):
        print("   ⚠️ Каналы правил не найдены")

    if prices_ch:
        await panels.post_prices(prices_ch)
        print(f"   ✅ Цены -> #{prices_ch.name}")
    else:
        print("   ⚠️ Канал цен не найден")

    if en_rules:
        print(f"\n📌 ID нового англ. канала правил: {en_rules.id}")

    print("Готово ✅")
    await bot.close()


if __name__ == "__main__":
    bot.run(config.PRIVATE_TOKEN)

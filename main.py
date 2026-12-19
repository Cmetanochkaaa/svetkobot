import sys
import discord
from discord.ext import commands
import utils
import embeds
import config
import theme
import panels
import announce
import honeypot
import prices
import adminpanel
import workers
import earnings
import state
import payments

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")
    if config.GUARD_CHANNEL_IDS:
        print(f"🛡️  Guard-каналы (только чтение): {config.GUARD_CHANNEL_IDS}")
    bot.add_view(announce.AnnounceEntry())
    bot.add_view(prices.PricesEntry())
    bot.add_view(adminpanel.OrdersControl())
    bot.add_view(workers.WorkersEntry())
    bot.add_view(earnings.EarningsEntry())
    bot.add_view(utils.ClosedByView())
    bot.add_view(utils.TicketControls())
    bot.add_view(payments.PaymentsEntry())
    try:
        gid = config._int("GUILD_ID")
        if gid:
            gobj = discord.Object(id=gid)
            bot.tree.copy_global_to(guild=gobj)
            await bot.tree.sync(guild=gobj)
            print("🔧 слэш-команды синхронизированы")
    except Exception as e:
        print("⚠️ slash sync:", e)
    try:
        import imagestore
        pc, wc = imagestore.migrate_all()
        if pc or wc:
            print(f"🖼 картинки переведены на локальные: прайс {pc}, мастера {wc}")
    except Exception as e:
        print("⚠️ image migrate:", e)
    await send_commision_start()
    print("successfully finished startup", flush=True)


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if (message.guild and config.HONEYPOT_CHANNEL_ID
            and message.channel.id == config.HONEYPOT_CHANNEL_ID):
        perms = message.author.guild_permissions
        if not (perms.administrator or perms.manage_messages or perms.ban_members):
            await honeypot.handle(message)
        return

    if message.guild and message.channel.id in config.GUARD_CHANNEL_IDS:
        perms = message.author.guild_permissions
        if not (perms.administrator or perms.manage_messages):
            try:
                await message.delete()
            except discord.HTTPException:
                pass

            warn = theme.brand_embed(
                title="🚫 Здесь нельзя писать • This channel is read-only",
                description=(
                    f"{message.author.mention}, в этом канале запрещено писать — "
                    f"сообщения автоматически удаляются.\n"
                    f"{message.author.mention}, posting here is not allowed — "
                    f"messages are removed automatically."
                ),
                color=discord.Color.red(),
                thumbnail=False,
            )
            try:
                await message.channel.send(
                    embed=warn, delete_after=config.WARN_DELETE_AFTER
                )
            except discord.HTTPException:
                pass
            return

    await bot.process_commands(message)


async def send_commision_start():
    await embeds.repost_order_menus(bot)


async def _notice(ctx, text, seconds=8):
    """Короткое фирменное уведомление (Components V2) - само исчезает через N секунд."""
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    c.add_item(discord.ui.TextDisplay(text))
    v.add_item(c)
    try:
        await ctx.send(view=v, delete_after=seconds)
    except discord.HTTPException:
        pass


@bot.command(name='announce')
@commands.has_permissions(manage_messages=True)
async def announce_command(ctx):
    """Открыть конструктор объявлений (кнопка -> приватный редактор с превью)."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await announce.send_entry(ctx.channel)


@bot.command(name='prices')
@commands.has_permissions(manage_messages=True)
async def prices_command(ctx):
    """Поставить кнопку-редактор цен в текущий канал."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await prices.send_entry(ctx.channel)


@bot.command(name='panel')
@commands.has_permissions(administrator=True)
async def panel_command(ctx):
    """Перепостить панель управления заказами в текущий канал."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await adminpanel.send_control(ctx.channel)


@bot.command(name='workers')
@commands.has_permissions(manage_messages=True)
async def workers_command(ctx):
    """Поставить карточку «Работники» в текущий канал."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await workers.send_entry(ctx.channel)


@bot.command(name='earnings')
@commands.has_permissions(manage_messages=True)
async def earnings_command(ctx):
    """Поставить карточку «Заработок» в текущий канал."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await earnings.send_entry(ctx.channel)


@bot.tree.command(name="me", description="Ваш профиль мастера: заработок, стиль, пауза (видно только вам)")
async def me_slash(interaction: discord.Interaction):
    """Приватная (эфемерная) карточка мастера - ничего не постится в канал."""
    if not workers.is_worker(interaction.user.id):
        await interaction.response.send_message("Вы не отмечены как мастер.", ephemeral=True)
        return
    await interaction.response.send_message(
        view=workers.WorkerSelfView(interaction.user), ephemeral=True)


@bot.tree.command(name="pay", description="Показать ВАШИ реквизиты в этом тикете (видно клиенту)")
@discord.app_commands.describe(amount="Сумма к оплате (необязательно)")
async def pay_slash(interaction: discord.Interaction, amount: str = None):
    """Мастер пишет /pay - его личные реквизиты постятся в канал тикета."""
    uid = interaction.user.id
    if not workers.is_worker(uid):
        await interaction.response.send_message(
            "Команда только для мастеров.\n*This command is for makers only.*", ephemeral=True)
        return
    pay = workers.get_pay(uid)
    if not pay:
        await interaction.response.send_message(
            "У вас не заданы реквизиты. Задайте их в **/me → «Мои реквизиты»**.\n"
            "*You have no payment details yet. Set them in /me → “My payment details”.*",
            ephemeral=True)
        return
    ru = not str(getattr(interaction.channel, "name", "")).endswith("-en")
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    c.add_item(discord.ui.TextDisplay("## Оплата · Payment"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.TextDisplay(
        (f"Реквизиты мастера **{interaction.user.display_name}**:" if ru
         else f"Payment details — **{interaction.user.display_name}**:")))
    c.add_item(discord.ui.TextDisplay(pay))
    if amount:
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
        c.add_item(discord.ui.TextDisplay(f"### Сумма · Amount:  {amount}"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.TextDisplay(f"-# {config.BRAND_FOOTER or 'Cmetanochka Creations'}"))
    v.add_item(c)
    await interaction.channel.send(view=v)
    await interaction.response.send_message(
        "✅ Реквизиты отправлены в канал. · Sent to the channel.", ephemeral=True)


@bot.command(name='fiximages')
@commands.has_permissions(manage_messages=True)
async def fix_images(ctx):
    """Аккуратно починить УЖЕ опубликованные посты цен: отредактировать их на месте,
    чтобы картинки подхватились (ничего не удаляя и не постя заново)."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    data = prices.load_data()
    report = []
    for cid, lang in ((config.PRICES_CHANNEL_ID, "ru"), (config.PRICES_EN_CHANNEL_ID, "en")):
        if not cid:
            continue
        ch = bot.get_channel(cid)
        if ch is None:
            report.append(f"{lang.upper()}: канал не найден")
            continue
        fixed, got, need = await prices.repair_all(ch, data, lang)
        report.append(f"{lang.upper()}: отредактировано {fixed} (сообщений {got}, блоков {need})")
    await _notice(ctx, "## 🛠 Прайс починен на месте\n" + "\n".join(report), 10)


@bot.command(name='welcome')
@commands.has_permissions(administrator=True)
async def welcome_command(ctx):
    """Перепостить приветствие в оба канала (RU/EN)."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    ru = bot.get_channel(config.WELCOME_RU_CHANNEL_ID)
    en = bot.get_channel(config.WELCOME_EN_CHANNEL_ID)
    await panels.post_welcome_one(ru, "ru")
    await panels.post_welcome_one(en, "en")
    await _notice(ctx, "👋 Приветствие обновлено в обоих каналах.", 6)


@bot.command(name='payments')
@commands.has_permissions(manage_messages=True)
async def payments_command(ctx):
    """Поставить карточку-редактор способов оплаты (меню заказа)."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await payments.send_entry(ctx.channel)


@bot.command(name='honeypot')
@commands.has_permissions(administrator=True)
async def honeypot_command(ctx):
    """Обновить карточку-ловушку в НАСТРОЕННОМ honeypot-канале (не в текущем!)."""
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    ch = bot.get_channel(config.HONEYPOT_CHANNEL_ID) if config.HONEYPOT_CHANNEL_ID else None
    if ch is None:
        await _notice(ctx, "⚠️ HONEYPOT_CHANNEL_ID не задан в .env — не знаю, в какой канал ставить ловушку.", 12)
        return
    await honeypot.send_warning(ch)
    await _notice(ctx, f"🍯 Карточка-ловушка обновлена в {ch.mention}")


@bot.command(name='close')
@commands.has_permissions(administrator=True)
async def close_commision_command(ctx):
    await utils.close_commision(ctx.channel, closer=ctx.author)
    try:
        await embeds.refresh_order_menus(bot)
    except Exception:
        pass


@bot.command(name='position')
async def send_position_command(ctx):
    pos = await utils.get_commision_poisiton(ctx.channel)
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    if pos is None:
        txt = "Не удалось определить место в очереди."
    elif pos <= 1:
        txt = "## Ваш заказ следующий в очереди!\nСовсем скоро им займутся."
    else:
        txt = f"## Место в очереди\nВаш заказ **# {pos}** — перед вами ещё **{pos - 1}**."
    await _notice(ctx, txt, 12)


@bot.command(name='pay')
@commands.has_permissions(administrator=True)
async def send_payment_info(ctx, amount):
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container()
    c.add_item(discord.ui.TextDisplay("## Оплата · Payment"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.TextDisplay(
        f"**PayPal**\n{config.PAYPAL_INFO}\n\n"
        f"**SberBank**\n{config.SBER_INFO}\n\n"
        f"**Tinkoff**\n{config.TINKOFF_INFO}"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.TextDisplay(f"### Сумма · Amount:  {amount}"))
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=False))
    c.add_item(discord.ui.TextDisplay(f"-# {config.BRAND_FOOTER or 'Cmetanochka Creations'}"))
    v.add_item(c)
    await ctx.send(view=v)


@bot.command(name='closeorders')
@commands.has_permissions(administrator=True)
async def close_orders(ctx, *, reason=""):
    s = state.load()
    s["closed"] = True
    s["reason"] = reason
    state.save(s)
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await send_commision_start()
    await _notice(ctx, "🔴 Приём заказов **закрыт**. Меню обновлено.", 6)


@bot.command(name='openorders')
@commands.has_permissions(administrator=True)
async def open_orders(ctx):
    s = state.load()
    s["closed"] = False
    s["reason"] = ""
    s["closed_types"] = []
    state.save(s)
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await send_commision_start()
    await _notice(ctx, "🟢 Приём заказов **открыт**. Меню обновлено.", 6)


@bot.command(name='closetype')
@commands.has_permissions(administrator=True)
async def close_type(ctx, *prefixes):
    s = state.load()
    for p in prefixes:
        if p not in s["closed_types"]:
            s["closed_types"].append(p)
    state.save(s)
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await send_commision_start()
    await _notice(ctx, f"🔒 Закрыты категории: {', '.join(prefixes) or '—'}", 6)


@bot.command(name='opentype')
@commands.has_permissions(administrator=True)
async def open_type(ctx, *prefixes):
    s = state.load()
    s["closed_types"] = [p for p in s["closed_types"] if p not in prefixes]
    state.save(s)
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await send_commision_start()
    await _notice(ctx, f"🔓 Открыты категории: {', '.join(prefixes) or '—'}", 6)


@bot.command(name='ordersstatus')
@commands.has_permissions(administrator=True)
async def orders_status(ctx):
    s = state.load()
    status = "🔴 ЗАКРЫТ" if s["closed"] else "🟢 ОТКРЫТ"
    txt = f"Приём заказов: **{status}**"
    if s.get("reason"):
        txt += f"\nПричина: {s['reason']}"
    if s.get("closed_types"):
        txt += f"\nЗакрытые категории: {', '.join(s['closed_types'])}"
    await _notice(ctx, txt, 15)


bot.run(config.PRIVATE_TOKEN)

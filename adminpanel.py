"""
Управление заказами из админ-панели (Components V2).

Кнопки открыть/закрыть приём заказов. При закрытии в обоих каналах заказов
показывается «Приём закрыт» и новые тикеты создавать нельзя (state.is_open).
"""
import discord
import state
import embeds
import utils


def _air(c, big=True):
    sp = discord.SeparatorSpacing.large if big else discord.SeparatorSpacing.small
    c.add_item(discord.ui.Separator(spacing=sp, visible=False))


class _CloseModal(discord.ui.Modal, title="Закрыть приём заказов"):
    reason_ru = discord.ui.TextInput(
        label="Текст закрытия — русский канал", style=discord.TextStyle.paragraph, required=False,
        max_length=500, placeholder="Напр.: Приём закрыт до конца месяца. Следите за новостями!")
    reason_en = discord.ui.TextInput(
        label="Closed text — English channel", style=discord.TextStyle.paragraph, required=False,
        max_length=500, placeholder="e.g.: Commissions are closed until next month. Stay tuned!")

    def __init__(self):
        super().__init__()
        s = state.load()
        self.reason_ru.default = s.get("reason_ru", "")
        self.reason_en.default = s.get("reason_en", "")

    async def on_submit(self, interaction):
        s = state.load()
        s["closed"] = True
        s["reason_ru"] = str(self.reason_ru.value).strip()
        s["reason_en"] = str(self.reason_en.value).strip()
        s["reason"] = ""
        state.save(s)
        await interaction.response.send_message(
            "🔴 Приём заказов **закрыт**. Обновляю меню в каналах…", ephemeral=True)
        await embeds.repost_order_menus(interaction.client)


class OrdersControl(discord.ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Управление заказами"))
        _air(c, big=False)
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "Открой или закрой приём заказов. При закрытии в каналах заказов покажется "
            "сообщение «Приём закрыт» и новые тикеты создавать нельзя.\n"
            "Если сломался счётчик места в очереди — нажми «Пересчитать очередь»."))
        _air(c)
        b_open = discord.ui.Button(label="🟢 Открыть заказы", style=discord.ButtonStyle.success,
                                   custom_id="orders_open")
        b_open.callback = self.open_orders
        b_close = discord.ui.Button(label="🔴 Закрыть заказы", style=discord.ButtonStyle.danger,
                                    custom_id="orders_close")
        b_close.callback = self.close_orders
        b_fix = discord.ui.Button(label="🔧 Пересчитать очередь", style=discord.ButtonStyle.secondary,
                                  custom_id="orders_fix_queue")
        b_fix.callback = self.fix_queue
        c.add_item(discord.ui.ActionRow(b_open, b_close))
        c.add_item(discord.ui.ActionRow(b_fix))
        self.add_item(c)

    async def open_orders(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return
        s = state.load()
        s["closed"] = False
        s["reason"] = ""
        s["reason_ru"] = ""
        s["reason_en"] = ""
        s["closed_types"] = []
        state.save(s)
        await interaction.response.send_message(
            "🟢 Приём заказов **открыт**. Обновляю меню в каналах…", ephemeral=True)
        await embeds.repost_order_menus(interaction.client)

    async def close_orders(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return
        await interaction.response.send_modal(_CloseModal())

    async def fix_queue(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        removed, kept = await utils.repair_queue(interaction.guild)
        await interaction.followup.send(
            f"🔧 Очередь пересчитана.\n"
            f"Убрано лишних записей: **{removed}**\n"
            f"Активных заказов в очереди: **{kept}**",
            ephemeral=True)


class HelpCard(discord.ui.LayoutView):
    """Шпаргалка со всеми командами (статичная карточка)."""
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## 📖  Команды бота"))
        _air(c, big=False)
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        _air(c, big=False)
        c.add_item(discord.ui.TextDisplay(
            "**Приём заказов**\n"
            "`!openorders` — открыть приём\n"
            "`!closeorders [причина]` — закрыть приём\n"
            "`!closetype <категории>` — закрыть отдельные (напр. `skin item bust`)\n"
            "`!opentype <категории>` — открыть отдельные\n"
            "`!ordersstatus` — статус приёма\n\n"
            "**Карточки и каналы**\n"
            "`!panel` — перепостить эту панель\n"
            "`!workers` — карточка «Работники»\n"
            "`!earnings` — карточка «Заработок»\n"
            "`!prices` — редактор цен (текст категорий, картинки, кнопка 💰 — цены мастеров)\n"
            "`!fiximages` — починить картинки в уже опубликованных ценах (правит на месте)\n"
            "`!announce` — конструктор объявлений\n"
            "`!payments` — редактор способов оплаты (в меню заказа)\n"
            "`!honeypot` — обновить honeypot-ловушку (в настроенном канале)\n"
            "`!welcome` — перепостить приветствие (оба языка)\n\n"
            "**Тикеты**\n"
            "`!close` — закрыть тикет (кто закрыл + кнопка «Открыть снова»)\n"
            "`!position` — место в очереди (у каждого мастера своя)\n"
            "`!pay <сумма>` — общие реквизиты из настроек (админ)\n\n"
            "**Слэш-команды (мастера)**\n"
            "`/me` — личная карточка мастера (приватно)\n"
            "`/pay [сумма]` — мастер постит СВОИ реквизиты в тикет (видно клиенту)\n\n"
            "**Что мастер настраивает в `/me`** (или ты через «Работники»)\n"
            "• **Мой прайс** — короткая цена по размеру → в канал цен\n"
            "• **Текст тикета** — Расценка + Дополнительно по размеру → в тикет (отдельно от канала; правка обновляет и уже открытые тикеты)\n"
            "• **Реквизиты** · **Лимит очереди** · **Картинки** · **Стиль** · **Пауза** · **Заработок**\n\n"
            "*Размеры/услуги:* `skin` `figura-s` `figura-m` `figura-l` "
            "`bust` `h-body` `f-body` `item` `scr` `sti` `sale`"))
        self.add_item(c)


async def send_control(channel):
    await channel.send(view=OrdersControl())
    await channel.send(view=HelpCard())

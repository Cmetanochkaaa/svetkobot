"""
Редактируемые способы оплаты в меню выбора услуги («Способы оплаты: …»).
Хранятся в payments.json (двуязычно). Правятся командой !payments -> кнопка -> модалка.
"""
import os
import json
import discord

_FILE = "payments.json"
_DEFAULT = {
    "ru": "Способы оплаты:\n* Paypal\n* Сбербанк\n* Тинькофф",
    "en": "Payment methods:\n* Paypal\n* Sberbank\n* Tinkoff",
}


def load():
    try:
        with open(_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return {"ru": d.get("ru") or _DEFAULT["ru"], "en": d.get("en") or _DEFAULT["en"]}
    except Exception:
        return dict(_DEFAULT)


def get(lang):
    return load().get(lang, _DEFAULT.get(lang, ""))


def set_texts(ru, en):
    try:
        with open(_FILE, "w", encoding="utf-8") as f:
            json.dump({"ru": ru, "en": en}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class _PaymentsModal(discord.ui.Modal, title="Способы оплаты"):
    def __init__(self):
        super().__init__()
        cur = load()
        self._ru = discord.ui.TextInput(
            label="Способы оплаты — RU", style=discord.TextStyle.paragraph, required=False,
            max_length=600, default=cur["ru"],
            placeholder="Способы оплаты:\n* Paypal\n* Сбербанк\n* Тинькофф\n* Крипта")
        self._en = discord.ui.TextInput(
            label="Payment methods — EN", style=discord.TextStyle.paragraph, required=False,
            max_length=600, default=cur["en"],
            placeholder="Payment methods:\n* Paypal\n* Sberbank\n* Tinkoff\n* Crypto")
        self.add_item(self._ru)
        self.add_item(self._en)

    async def on_submit(self, interaction):
        set_texts(str(self._ru.value).strip() or _DEFAULT["ru"],
                  str(self._en.value).strip() or _DEFAULT["en"])
        v = discord.ui.LayoutView(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(
            "✅ Способы оплаты обновлены. Видно в меню заказа при следующем открытии."))
        v.add_item(c)
        await interaction.response.send_message(view=v, ephemeral=True)


class PaymentsEntry(discord.ui.LayoutView):
    """Карточка-кнопка для правки способов оплаты (персистентная)."""
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Способы оплаты"))
        c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
        c.add_item(discord.ui.TextDisplay(
            "Список способов оплаты, который виден клиенту в меню заказа "
            "(«Способы оплаты: …»). Двуязычно."))
        b = discord.ui.Button(label="Редактировать", emoji="💳",
                              style=discord.ButtonStyle.primary, custom_id="payments_edit")
        b.callback = self._edit
        c.add_item(discord.ui.ActionRow(b))
        self.add_item(c)

    async def _edit(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return
        await interaction.response.send_modal(_PaymentsModal())


async def send_entry(channel):
    await channel.send(view=PaymentsEntry())

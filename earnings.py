"""
Учёт заработка ПО КАЖДОМУ работнику в двух валютах ($ и ₽) с отметкой выводов.

- У каждого работника свой счётчик: заработок / вывод / остаток.
- Работник ведёт свой учёт кнопкой «Мой заработок» в !me.
- Админ мониторит всех через карточку «Заработок работников» (сводка + открыть любого).

Данные - earnings.json:
  { "users": { "<uid>": {usd_in, usd_out, rub_in, rub_out, log:[{cur,kind,amount,note,by,ts}]} } }
"""
import os
import json
import time
import discord

_FILE = "earnings.json"

CUR = {
    "usd": ("$", "Доллары"),
    "rub": ("₽", "Рубли"),
}


def _load():
    d = {}
    if os.path.exists(_FILE):
        try:
            with open(_FILE, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            d = {}
    d.setdefault("users", {})
    if any(k in d for k in ("usd_in", "usd_out", "rub_in", "rub_out", "log")):
        u = d["users"].setdefault("_shared", {})
        for k in ("usd_in", "usd_out", "rub_in", "rub_out"):
            u[k] = d.pop(k, u.get(k, 0))
        u.setdefault("log", d.pop("log", []))
    return d


def _save(d):
    with open(_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def _user(d, uid):
    u = d["users"].setdefault(str(uid), {})
    for k in ("usd_in", "usd_out", "rub_in", "rub_out"):
        u.setdefault(k, 0)
    u.setdefault("log", [])
    return u


def _fmt(n):
    n = round(float(n), 2)
    if n == int(n):
        return f"{int(n):,}".replace(",", " ")
    return f"{n:,.2f}".replace(",", " ")


def balances(uid):
    u = _user(_load(), uid)
    return {"usd": (u["usd_in"], u["usd_out"]), "rub": (u["rub_in"], u["rub_out"])}


def add(uid, cur, amount, kind="in", note="", by=None):
    d = _load()
    u = _user(d, uid)
    key = f"{cur}_{'in' if kind == 'in' else 'out'}"
    u[key] = round(float(u[key]) + float(amount), 2)
    u["log"].append({"cur": cur, "kind": kind, "amount": float(amount),
                     "note": note, "by": by, "ts": int(time.time())})
    _save(d)


def undo_last(uid):
    d = _load()
    u = _user(d, uid)
    if not u["log"]:
        return None
    last = u["log"].pop()
    key = f"{last['cur']}_{'in' if last.get('kind', 'in') == 'in' else 'out'}"
    u[key] = round(float(u[key]) - float(last["amount"]), 2)
    _save(d)
    return last


def history(uid, limit=15):
    return list(reversed(_user(_load(), uid)["log"]))[:limit]


def ledger_ids():
    return [k for k in _load()["users"].keys()]


def _air(c, big=True):
    sp = discord.SeparatorSpacing.large if big else discord.SeparatorSpacing.small
    c.add_item(discord.ui.Separator(spacing=sp, visible=False))


def _line(c):
    _air(c, big=False)
    c.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True))
    _air(c, big=False)


def _totals_text(uid):
    b = balances(uid)
    ui, uo = b["usd"]
    ri, ro = b["rub"]
    return (
        f"### Доллары\n"
        f"Заработано **${_fmt(ui)}** · Выведено **${_fmt(uo)}**\n"
        f"Остаток: **${_fmt(ui - uo)}**\n\n"
        f"### Рубли\n"
        f"Заработано **{_fmt(ri)} ₽** · Выведено **{_fmt(ro)} ₽**\n"
        f"Остаток: **{_fmt(ri - ro)} ₽**"
    )


class EarningsUserView(discord.ui.LayoutView):
    """Карточка учёта одного работника (эфемерная)."""
    def __init__(self, member, can_edit=True):
        super().__init__(timeout=400)
        self.member = member
        self.can_edit = can_edit
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay(f"## Заработок · {member.display_name}"))
        _line(c)
        c.add_item(discord.ui.TextDisplay(_totals_text(member.id)))
        _air(c)
        if can_edit:
            b_usd = discord.ui.Button(label="Доллары", style=discord.ButtonStyle.success)
            b_usd.callback = self._add_usd
            b_rub = discord.ui.Button(label="Рубли", style=discord.ButtonStyle.success)
            b_rub.callback = self._add_rub
            o_usd = discord.ui.Button(label="Вывод $", style=discord.ButtonStyle.danger)
            o_usd.callback = self._out_usd
            o_rub = discord.ui.Button(label="Вывод ₽", style=discord.ButtonStyle.danger)
            o_rub.callback = self._out_rub
            b_undo = discord.ui.Button(label="Отменить последнее", emoji="↩️",
                                       style=discord.ButtonStyle.secondary)
            b_undo.callback = self._undo
            b_hist = discord.ui.Button(label="История", emoji="📜",
                                       style=discord.ButtonStyle.secondary)
            b_hist.callback = self._hist
            c.add_item(discord.ui.ActionRow(b_usd, b_rub))
            c.add_item(discord.ui.ActionRow(o_usd, o_rub))
            c.add_item(discord.ui.ActionRow(b_undo, b_hist))
        else:
            b_hist = discord.ui.Button(label="История", emoji="📜",
                                       style=discord.ButtonStyle.secondary)
            b_hist.callback = self._hist
            c.add_item(discord.ui.ActionRow(b_hist))
        self.add_item(c)

    async def _guard(self, interaction):
        if interaction.user.id == self.member.id or interaction.user.guild_permissions.manage_messages:
            return True
        await interaction.response.send_message("Это не ваш учёт.", ephemeral=True)
        return False

    async def _add_usd(self, interaction):
        if await self._guard(interaction):
            await interaction.response.send_modal(_AddModal(self.member, "usd", "in", self.can_edit))

    async def _add_rub(self, interaction):
        if await self._guard(interaction):
            await interaction.response.send_modal(_AddModal(self.member, "rub", "in", self.can_edit))

    async def _out_usd(self, interaction):
        if await self._guard(interaction):
            await interaction.response.send_modal(_AddModal(self.member, "usd", "out", self.can_edit))

    async def _out_rub(self, interaction):
        if await self._guard(interaction):
            await interaction.response.send_modal(_AddModal(self.member, "rub", "out", self.can_edit))

    async def _undo(self, interaction):
        if not await self._guard(interaction):
            return
        undo_last(self.member.id)
        await interaction.response.edit_message(view=EarningsUserView(self.member, self.can_edit))

    async def _hist(self, interaction):
        rows = history(self.member.id, 15)
        if not rows:
            await interaction.response.send_message("История пуста.", ephemeral=True)
            return
        lines = [f"## История · {self.member.display_name}", ""]
        for r in rows:
            sym = CUR[r["cur"]][0]
            sign = "＋" if r.get("kind", "in") == "in" else "－"
            note = f" — {r['note']}" if r.get("note") else ""
            lines.append(f"{sign} **{sym}{_fmt(r['amount'])}**{note}")
        v = discord.ui.LayoutView(timeout=None)
        cc = discord.ui.Container()
        cc.add_item(discord.ui.TextDisplay("\n".join(lines)))
        v.add_item(cc)
        await interaction.response.send_message(view=v, ephemeral=True)


class _AddModal(discord.ui.Modal):
    amount = discord.ui.TextInput(label="Сумма", placeholder="напр. 500",
                                  required=True, max_length=20)
    note = discord.ui.TextInput(label="Заметка (необязательно)", required=False,
                                max_length=100, placeholder="напр. скин для @user")

    def __init__(self, member, cur, kind, can_edit):
        self.member = member
        self.cur = cur
        self.kind = kind
        self.can_edit = can_edit
        sym, name = CUR[cur]
        verb = "Добавить заработок" if kind == "in" else "Отметить вывод"
        super().__init__(title=f"{verb} · {name} {sym}")

    async def on_submit(self, interaction):
        raw = str(self.amount.value).strip().replace(" ", "").replace(",", ".")
        try:
            val = float(raw)
        except ValueError:
            await interaction.response.send_message(
                "⚠️ Не удалось распознать сумму. Введите число, напр. 500.", ephemeral=True)
            return
        add(self.member.id, self.cur, val, kind=self.kind,
            note=str(self.note.value).strip(), by=interaction.user.id)
        await interaction.response.edit_message(
            view=EarningsUserView(self.member, self.can_edit))


class EarningsEntry(discord.ui.LayoutView):
    """Карточка мониторинга: сводка по всем + открыть учёт конкретного работника."""
    def __init__(self):
        super().__init__(timeout=None)
        c = discord.ui.Container()
        c.add_item(discord.ui.TextDisplay("## Заработок работников"))
        _line(c)
        c.add_item(discord.ui.TextDisplay(
            "Каждый работник ведёт свой заработок сам (кнопка «Мой заработок» в `!me`). "
            "Здесь ты можешь посмотреть сводку по всем и открыть учёт любого работника."))
        _air(c)
        sel = discord.ui.UserSelect(placeholder="Открыть учёт работника…",
                                    custom_id="earn_pick", min_values=1, max_values=1)
        sel.callback = self._pick
        c.add_item(discord.ui.ActionRow(sel))
        _air(c)
        b = discord.ui.Button(label="Сводка по всем", emoji="📊",
                              style=discord.ButtonStyle.secondary, custom_id="earn_summary")
        b.callback = self._summary
        c.add_item(discord.ui.ActionRow(b))
        self.add_item(c)

    async def _check(self, interaction):
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message("⚠️ Только для администрации.", ephemeral=True)
            return False
        return True

    async def _pick(self, interaction):
        if not await self._check(interaction):
            return
        uid = int(interaction.data["values"][0])
        member = interaction.guild.get_member(uid)
        if member is None:
            await interaction.response.send_message("Не удалось найти участника.", ephemeral=True)
            return
        await interaction.response.send_message(
            view=EarningsUserView(member, can_edit=True), ephemeral=True)

    async def _summary(self, interaction):
        if not await self._check(interaction):
            return
        import workers
        ids = set(workers.all_worker_ids())
        for k in ledger_ids():
            if str(k).lstrip("-").isdigit():
                ids.add(int(k))
        lines = ["## Сводка заработка", ""]
        shown = False
        for uid in ids:
            m = interaction.guild.get_member(int(uid))
            name = m.display_name if m else f"ID {uid}"
            b = balances(uid)
            ui, uo = b["usd"]
            ri, ro = b["rub"]
            if not any((ui, uo, ri, ro)):
                continue
            shown = True
            lines.append(f"**{name}** — остаток ${_fmt(ui - uo)} · {_fmt(ri - ro)} ₽")
        shb = balances("_shared")
        if any((shb["usd"][0], shb["usd"][1], shb["rub"][0], shb["rub"][1])):
            shown = True
            lines.append(f"**Общая касса** — остаток ${_fmt(shb['usd'][0] - shb['usd'][1])} · "
                         f"{_fmt(shb['rub'][0] - shb['rub'][1])} ₽")
        if not shown:
            lines.append("Пока нет данных.")
        v = discord.ui.LayoutView(timeout=None)
        cc = discord.ui.Container()
        cc.add_item(discord.ui.TextDisplay("\n".join(lines)))
        v.add_item(cc)
        await interaction.response.send_message(view=v, ephemeral=True)


async def send_entry(channel):
    await channel.send(view=EarningsEntry())

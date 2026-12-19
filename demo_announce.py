"""Разовый постинг демо-объявления в оба канала - показать шаблон."""
import sys
import discord
import config
import announce

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

intents = discord.Intents.default()
client = discord.Client(intents=intents)

SAMPLES = {
    "ru": ("📌 Пример объявления",
           "Так выглядит **шаблон**. Здесь основной текст новости — можно "
           "*курсив*, **жирный**, списки и [ссылки](https://discord.com).\n\n"
           "Если добавишь медиа (картинку или гифку) — она появится прямо здесь."),
    "en": ("📌 Sample announcement",
           "This is how the **template** looks. Main news text goes here — "
           "*italic*, **bold**, lists and [links](https://discord.com) all work.\n\n"
           "Add media (image or gif) and it shows up right here."),
}


@client.event
async def on_ready():
    print(f"✅ Вошёл как {client.user}")
    targets = [("ru", config.NEWS_RU_CHANNEL_ID), ("en", config.NEWS_EN_CHANNEL_ID)]
    for lang, cid in targets:
        ch = client.get_channel(cid)
        if ch is None:
            print(f"⚠️ канал {lang} ({cid}) не найден")
            continue
        title, body = SAMPLES[lang]
        draft = {"lang": lang, "title": title, "body": body, "media": "", "ping": "off"}
        f = announce._banner_file(lang)
        kwargs = {"view": announce.build_published_view(draft)}
        if f:
            kwargs["file"] = f
        await ch.send(**kwargs)
        print(f"✅ демо отправлено в #{ch.name}")
    await client.close()


if __name__ == "__main__":
    client.run(config.PRIVATE_TOKEN)

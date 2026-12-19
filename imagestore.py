"""
Надёжное хранение картинок.

Проблема: ссылки Discord CDN (cdn.discordapp.com / media.discordapp.net) с
подписью ?ex=..&is=..&hm=.. протухают примерно за сутки - после этого картинка
отдаёт 404 и у людей в постах «Не удалось загрузить изображение».

Решение: любую добавленную картинку бот СРАЗУ скачивает себе в assets/<subdir>/
и дальше отдаёт файлом через attachment://имя. Такие вложения живут вечно -
как баннеры. Внешний URL остаётся поддержан как запасной вариант.

Формат хранимой ссылки:
  - локальная  -> "examples/ab12cd34ef.png"  (путь внутри assets/)
  - внешняя    -> "https://..."               (фолбэк, если скачать не удалось)
"""
import os
import asyncio
import hashlib
import urllib.request
import discord

ASSETS = "assets"
_EXT_OK = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".apng")


def _is_url(ref):
    return isinstance(ref, str) and ref.lower().startswith(("http://", "https://"))


def is_local(ref):
    return bool(ref) and not _is_url(ref)


def local_path(ref):
    return os.path.join(ASSETS, ref.replace("/", os.sep))


def _ext_from(url, ctype):
    base = url.lower().split("?")[0]
    for e in _EXT_OK:
        if base.endswith(e):
            return e
    ct = (ctype or "").lower()
    if "png" in ct:
        return ".png"
    if "gif" in ct:
        return ".gif"
    if "webp" in ct:
        return ".webp"
    if "jpeg" in ct or "jpg" in ct:
        return ".jpg"
    return ".png"


def _download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
        ctype = r.headers.get("Content-Type", "")
    return data, ctype


async def persist(url, subdir="examples"):
    """Скачать картинку по ссылке в assets/<subdir>/ и вернуть локальную ссылку.
    Если это уже локальная ссылка - вернуть как есть.
    При любой ошибке - вернуть исходный url (чтобы ничего не потерять)."""
    if not url:
        return ""
    url = url.strip()
    if is_local(url):
        return url
    try:
        loop = asyncio.get_event_loop()
        data, ctype = await loop.run_in_executor(None, _download, url)
        if not data:
            return url
        ext = _ext_from(url, ctype)
        h = hashlib.sha1(data).hexdigest()[:16]
        d = os.path.join(ASSETS, subdir)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f"{h}{ext}")
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(data)
        return f"{subdir}/{h}{ext}"
    except Exception:
        return url


def gallery_item(ref, files):
    """MediaGalleryItem для ref. Если локальная - приложить discord.File в files
    (без дублей по имени) и сослаться через attachment://. Вернёт None, если
    локальный файл пропал."""
    if not ref:
        return None
    if is_local(ref):
        p = local_path(ref)
        if not os.path.exists(p):
            return None
        fn = os.path.basename(ref)
        if not any(getattr(f, "filename", None) == fn for f in files):
            files.append(discord.File(p, filename=fn))
        return discord.MediaGalleryItem(f"attachment://{fn}")
    return discord.MediaGalleryItem(ref)


def add_gallery(container, ref, files):
    """Добавить картинку ref в container отдельной галереей. Вернёт True, если добавлена."""
    item = gallery_item(ref, files)
    if item is None:
        return False
    container.add_item(discord.ui.MediaGallery(item))
    return True


def _basename(url):
    import urllib.parse
    return os.path.basename(urllib.parse.urlparse(url).path)


def relocalize(ref, subdir):
    """Внешний URL -> локальная ссылка, если файл с таким именем уже лежит в assets/<subdir>/.
    Иначе вернуть ref без изменений (в т.ч. если он уже локальный)."""
    if not ref or is_local(ref):
        return ref
    b = _basename(ref)
    if b and os.path.exists(os.path.join(ASSETS, subdir, b)):
        return f"{subdir}/{b}"
    return ref


def _load_json(path):
    import json
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_json(path, data):
    import json
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def migrate_prices(path="prices_data.json"):
    try:
        d = _load_json(path)
    except Exception:
        return 0
    changed = 0
    for cat in d.get("cats", []):
        new = relocalize(cat.get("image", ""), "examples")
        if new != cat.get("image", ""):
            cat["image"] = new
            changed += 1
        for e in cat.get("examples", []):
            new = relocalize(e.get("image", ""), "examples")
            if new != e.get("image", ""):
                e["image"] = new
                changed += 1
    if changed:
        _save_json(path, d)
    return changed


def migrate_workers(path="workers.json"):
    try:
        d = _load_json(path)
    except Exception:
        return 0
    changed = 0
    for _uid, p in d.get("profiles", {}).items():
        imgs = p.get("images", {})
        for g in list(imgs.keys()):
            new = relocalize(imgs[g], "worker_examples")
            if new != imgs[g]:
                imgs[g] = new
                changed += 1
        if p.get("image"):
            new = relocalize(p["image"], "worker_examples")
            if new != p["image"]:
                p["image"] = new
                changed += 1
    if changed:
        _save_json(path, d)
    return changed


def migrate_all():
    """Починить протухшие ссылки в данных (идемпотентно). Возвращает (prices, workers)."""
    return migrate_prices(), migrate_workers()

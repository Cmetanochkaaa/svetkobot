import os
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from dotenv import load_dotenv

load_dotenv()


def _int(name, default=0):
    """Читает целое число из .env; если пусто - берёт значение по умолчанию."""
    val = os.getenv(name)
    return int(val) if val else default


def _id_list(name):
    """Читает список ID через запятую: '123, 456' -> [123, 456]."""
    raw = os.getenv(name, "")
    return [int(x) for x in raw.replace(" ", "").split(",") if x]


PRIVATE_TOKEN = os.getenv("DISCORD_TOKEN", "")
GOOGLE_KEY_FILE = os.getenv("GOOGLE_KEY_FILE", "google_key.json")
SPREADSHEET_KEY = os.getenv("SPREADSHEET_KEY", "")

PAYPAL_INFO = os.getenv("PAYPAL_INFO", "")
SBER_INFO = os.getenv("SBER_INFO", "")
TINKOFF_INFO = os.getenv("TINKOFF_INFO", "")

COMMISSIONS_CHANNEL_ID = _int("COMMISSIONS_CHANNEL_ID")
COMMISSIONS_EN_CHANNEL_ID = _int("COMMISSIONS_EN_CHANNEL_ID")

NEWS_RU_CHANNEL_ID = _int("NEWS_RU_CHANNEL_ID")
NEWS_EN_CHANNEL_ID = _int("NEWS_EN_CHANNEL_ID")

WELCOME_RU_CHANNEL_ID = _int("WELCOME_RU_CHANNEL_ID")
WELCOME_EN_CHANNEL_ID = _int("WELCOME_EN_CHANNEL_ID")

BIRDS_NEWS_CHANNEL_ID = _int("BIRDS_NEWS_CHANNEL_ID")
FOR_SALE_CHANNEL_ID = _int("FOR_SALE_CHANNEL_ID")

HONEYPOT_CHANNEL_ID = _int("HONEYPOT_CHANNEL_ID")

PRICES_CHANNEL_ID = _int("PRICES_CHANNEL_ID")
PRICES_EN_CHANNEL_ID = _int("PRICES_EN_CHANNEL_ID")

CATEGORY_SKIN_ID = _int("CATEGORY_SKIN_ID")
CATEGORY_FIGURA_ID = _int("CATEGORY_FIGURA_ID")
CATEGORY_ITEM_ID = _int("CATEGORY_ITEM_ID")
CATEGORY_SALE_ID = _int("CATEGORY_SALE_ID")
CATEGORY_ARTS = _int("CATEGORY_ARTS")
CATEGORY_STICKERS = _int("CATEGORY_STICKERS")
CATEGORY_SCRIPTS = _int("CATEGORY_SCRIPTS")
CATEGORY_ARCHIVE = _int("CATEGORY_ARCHIVE")

ROLE_OWNER_ID = _int("ROLE_OWNER_ID")

GUARD_CHANNEL_IDS = _id_list("GUARD_CHANNEL_IDS")
WARN_DELETE_AFTER = _int("WARN_DELETE_AFTER", 8)

BRAND_COLOR = int(os.getenv("BRAND_COLOR", "5865F2").replace("0x", ""), 16)
BRAND_FOOTER = os.getenv("BRAND_FOOTER", "")
BRAND_ICON = os.getenv("BRAND_ICON", "")
BRAND_THUMBNAIL = os.getenv("BRAND_THUMBNAIL", "")
BRAND_BANNER = os.getenv("BRAND_BANNER", "")

SCOPE = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
CREDS = ServiceAccountCredentials.from_json_keyfile_name(GOOGLE_KEY_FILE, SCOPE)
CLIENT = gspread.authorize(CREDS)

SPREADSHEET = CLIENT.open_by_key(SPREADSHEET_KEY)
SHEET = SPREADSHEET.sheet1
ARCHIVE_SHEET = SPREADSHEET.worksheet("Archive")


if not PRIVATE_TOKEN:
    raise RuntimeError(
        "❌ DISCORD_TOKEN не задан. Создайте файл .env (см. .env.example) "
        "и впишите туда токен бота."
    )

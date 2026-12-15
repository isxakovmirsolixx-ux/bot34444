import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {
    int(part)
    for part in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",")
    if part
}
BRAND_NAME = (os.getenv("BRAND_NAME", "SafeDeal").strip() or "SafeDeal")[:64]
DB_PATH = ROOT / "data" / "safedeal.db"
COMMISSION_LABEL = "1%"

CURRENCIES = ("RUB", "UAH", "EUR", "KZT", "STARS", "CRYPTO")
SYMBOLS = {
    "RUB": "₽",
    "UAH": "₴",
    "EUR": "€",
    "KZT": "₸",
    "STARS": "⭐",
    "CRYPTO": "₿",
}

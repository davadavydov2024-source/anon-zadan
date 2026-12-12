import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = int(os.getenv("OWNER_ID", "7040863301"))
DB_PATH = os.getenv("DB_PATH", "shop.db")
CURRENCY = os.getenv("CURRENCY", "₽")
PER_PAGE = 8

CATEGORIES = [
    "💨 Одноразки",
    "🔋 Поды / устройства",
    "🧪 Жидкости",
    "🔧 Расходники",
    "📦 Другое",
]

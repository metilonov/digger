import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_PATH = os.getenv("DB_PATH", "miner_bot.db")

MAX_TOP = 10
ENERGY_FULL_REGEN_SECONDS = 6 * 60 * 60

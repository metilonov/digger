import html
import random
from game_data import ORES

def profile_link(user_id: int, username: str | None, name: str | None):
    if username:
        title = "@" + html.escape(username)
    else:
        title = html.escape(name or "Игрок")
    return f'<a href="tg://user?id={user_id}">{title}</a>'

def choose_ore():
    names = list(ORES.keys())
    weights = [ORES[name]["chance"] for name in names]
    return random.choices(names, weights=weights, k=1)[0]

def format_seconds(seconds: int):
    seconds = max(0, int(seconds))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h} ч. {m} мин."
    if m > 0:
        return f"{m} мин. {s} сек."
    return f"{s} сек."

import asyncio
import logging
import random
import time
import aiosqlite
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Message
from aiogram.filters import Command

from config import BOT_TOKEN, MAX_TOP, DB_PATH
from database import (
    init_db,
    register_user,
    get_user,
    add_ore,
    get_inventory,
    clear_inventory,
    add_coins,
    add_exp_and_dig,
    update_energy,
    spend_energy,
    get_seconds_to_next_energy,
    get_global_top,
    get_chat_top,
)
from game_data import ORES, PICKAXES, JOBS, CHESTS
from utils import profile_link, choose_ore, format_seconds

if not BOT_TOKEN:
    raise RuntimeError("Укажи BOT_TOKEN в файле .env")

bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

async def ensure_user(message: Message):
    await register_user(
        user_id=message.from_user.id,
        username=message.from_user.username,
        name=message.from_user.full_name,
    )

@dp.message(Command("start"))
async def start(message: Message):
    await ensure_user(message)
    await message.answer(
        "⛏ <b>Бот-копатель запущен!</b>\n\n"
        "Копай руду, продавай ресурсы, покупай кирки и попадай в рейтинг.\n\n"
        "🔋 Энергия полностью восстанавливается за <b>6 часов</b>.\n\n"
        "Основные команды:\n"
        "/dig — копать\n"
        "/sell — продать руду\n"
        "/profile — профиль\n"
        "/top — глобальный рейтинг\n"
        "/chat_top — рейтинг беседы\n"
        "/help — все команды"
    )

@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "📜 <b>Команды бота-копателя</b>\n\n"
        "1. /start — запустить бота\n"
        "2. /help — список команд\n"
        "3. /dig — копать руду\n"
        "4. /mine — копать руду\n"
        "5. /kopat — старый алиас команды /dig\n"
        "6. /inventory — инвентарь\n"
        "7. /inv — коротко инвентарь\n"
        "8. /sell — продать всю руду\n"
        "9. /prices — цены на руду\n"
        "10. /ores — список руды\n"
        "11. /profile — профиль\n"
        "12. /balance — баланс\n"
        "13. /top — глобальный рейтинг\n"
        "14. /chat_top — рейтинг беседы\n"
        "15. /pickaxe — твоя кирка\n"
        "16. /shop — магазин кирок\n"
        "17. /buy_pickaxe — купить следующую кирку\n"
        "18. /energy — энергия\n"
        "19. /rest — восстановить энергию за монеты\n"
        "20. /work — подработка\n"
        "21. /bonus — ежедневный бонус\n"
        "22. /chest — купить случайный сундук\n"
        "23. /about — информация о боте"
    )

@dp.message(Command("dig", "mine", "kopat"))
async def dig(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    chat_id = message.chat.id
    await update_energy(user_id)

    if not await spend_energy(user_id, 1):
        seconds = await get_seconds_to_next_energy(user_id)
        await message.answer(
            "🔋 <b>Энергия закончилась.</b>\n\n"
            f"Следующая энергия через: <b>{format_seconds(seconds)}</b>\n"
            "Можно восстановиться командой /rest."
        )
        return

    user = await get_user(user_id)
    pickaxe = PICKAXES[user["pickaxe"]]
    ore = choose_ore()
    data = ORES[ore]
    amount = random.randint(data["min"], data["max"]) * pickaxe["bonus"]
    exp = amount * data["price"]

    await add_ore(user_id, ore, amount)
    await add_exp_and_dig(user_id, chat_id, exp)
    user_after = await get_user(user_id)

    rare_note = ""
    if ore in ["золото", "изумруд", "алмаз"]:
        rare_note = "\n🔥 Редкая находка!"

    await message.answer(
        f"⛏ <b>Раскопка завершена!</b>\n\n"
        f"{data['emoji']} Руда: <b>{ore.capitalize()}</b>\n"
        f"📦 Количество: <b>{amount}</b>\n"
        f"⭐ Опыт: <b>+{exp}</b>\n"
        f"🛠 Кирка: {pickaxe['emoji']} {pickaxe['name']}\n"
        f"🔋 Энергия: <b>{user_after['energy']}/{user_after['max_energy']}</b>"
        f"{rare_note}"
    )

@dp.message(Command("inventory", "inv"))
async def inventory(message: Message):
    await ensure_user(message)
    rows = await get_inventory(message.from_user.id)
    if not rows:
        await message.answer("🎒 Инвентарь пуст. Используй /dig.")
        return

    text = "🎒 <b>Твой инвентарь:</b>\n\n"
    total = 0
    for ore, amount in rows:
        data = ORES.get(ore)
        if not data:
            continue
        cost = amount * data["price"]
        total += cost
        text += f"{data['emoji']} {ore.capitalize()}: <b>{amount}</b> шт. — {cost} монет\n"

    text += f"\n💰 Если продать всё: <b>{total}</b> монет"
    await message.answer(text)

@dp.message(Command("sell"))
async def sell(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    rows = await get_inventory(user_id)
    if not rows:
        await message.answer("❌ У тебя нет руды для продажи.")
        return

    total = 0
    sold_lines = []
    for ore, amount in rows:
        data = ORES.get(ore)
        if not data:
            continue
        cost = amount * data["price"]
        total += cost
        sold_lines.append(f"{data['emoji']} {ore.capitalize()}: {amount} шт. — {cost}")

    await add_coins(user_id, total)
    await clear_inventory(user_id)
    await message.answer(
        "💰 <b>Продажа завершена!</b>\n\n"
        + "\n".join(sold_lines)
        + f"\n\n🪙 Получено: <b>{total}</b> монет"
    )

@dp.message(Command("prices", "ores"))
async def prices(message: Message):
    text = "⛏ <b>Руда и цены продажи:</b>\n\n"
    for ore, data in ORES.items():
        text += f"{data['emoji']} {ore.capitalize()} — <b>{data['price']}</b> монет за 1 шт.\n"
    await message.answer(text)

@dp.message(Command("profile"))
async def profile(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    await update_energy(user_id)
    user = await get_user(user_id)
    pickaxe = PICKAXES[user["pickaxe"]]
    need_exp = user["level"] * 1000
    progress = min(100, int(user["exp"] / need_exp * 100)) if need_exp else 0

    await message.answer(
        "👤 <b>Профиль копателя</b>\n\n"
        f"Игрок: {profile_link(user['user_id'], user['username'], user['name'])}\n"
        f"🧬 Уровень: <b>{user['level']}</b>\n"
        f"⭐ Опыт: <b>{user['exp']}</b> / {need_exp} ({progress}%)\n"
        f"💰 Монеты: <b>{user['coins']}</b>\n"
        f"⛏ Раскопок: <b>{user['digs']}</b>\n"
        f"🛠 Кирка: {pickaxe['emoji']} <b>{pickaxe['name']}</b> x{pickaxe['bonus']}\n"
        f"🔋 Энергия: <b>{user['energy']}/{user['max_energy']}</b>"
    )

@dp.message(Command("balance"))
async def balance(message: Message):
    await ensure_user(message)
    user = await get_user(message.from_user.id)
    await message.answer(f"💰 Баланс: <b>{user['coins']}</b> монет.")

@dp.message(Command("top"))
async def top(message: Message):
    rows = await get_global_top(MAX_TOP)
    if not rows:
        await message.answer("🏆 Глобальный рейтинг пока пуст.")
        return

    text = "🏆 <b>Глобальный рейтинг лучших копателей:</b>\n\n"
    for i, row in enumerate(rows, start=1):
        user_id, username, name, exp, digs, level = row
        text += f"{i}. {profile_link(user_id, username, name)} — ⭐ {exp}, 🧬 {level} ур., ⛏ {digs}\n"
    await message.answer(text)

@dp.message(Command("chat_top"))
async def chat_top(message: Message):
    rows = await get_chat_top(message.chat.id, MAX_TOP)
    if not rows:
        await message.answer("🏆 В этой беседе ещё нет копателей.")
        return

    text = "🏆 <b>Рейтинг копателей беседы:</b>\n\n"
    for i, row in enumerate(rows, start=1):
        user_id, username, name, exp, digs, level = row
        text += f"{i}. {profile_link(user_id, username, name)} — ⭐ {exp}, 🧬 {level} ур., ⛏ {digs}\n"
    await message.answer(text)

@dp.message(Command("pickaxe"))
async def pickaxe(message: Message):
    await ensure_user(message)
    user = await get_user(message.from_user.id)
    p = PICKAXES[user["pickaxe"]]
    await message.answer(
        "🛠 <b>Твоя кирка</b>\n\n"
        f"{p['emoji']} {p['name']}\n"
        f"Бонус добычи: <b>x{p['bonus']}</b>"
    )

@dp.message(Command("shop"))
async def shop(message: Message):
    text = "🏪 <b>Магазин кирок</b>\n\n"
    for level, p in PICKAXES.items():
        text += (
            f"{level}. {p['emoji']} <b>{p['name']}</b>\n"
            f"   Бонус добычи: x{p['bonus']}\n"
            f"   Цена: {p['price']} монет\n\n"
        )
    text += "Купить следующую кирку: /buy_pickaxe"
    await message.answer(text)

@dp.message(Command("buy_pickaxe"))
async def buy_pickaxe(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    user = await get_user(user_id)
    current = user["pickaxe"]
    next_level = current + 1

    if next_level not in PICKAXES:
        await message.answer("✅ У тебя уже лучшая кирка.")
        return

    next_pickaxe = PICKAXES[next_level]
    if user["coins"] < next_pickaxe["price"]:
        await message.answer(
            "❌ Не хватает монет.\n\n"
            f"Нужно: <b>{next_pickaxe['price']}</b>\n"
            f"У тебя: <b>{user['coins']}</b>"
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET coins = coins - ?, pickaxe = ? WHERE user_id = ?",
            (next_pickaxe["price"], next_level, user_id)
        )
        await db.commit()

    await message.answer(
        "✅ <b>Кирка куплена!</b>\n\n"
        f"{next_pickaxe['emoji']} {next_pickaxe['name']}\n"
        f"Бонус добычи: <b>x{next_pickaxe['bonus']}</b>"
    )

@dp.message(Command("energy"))
async def energy(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    await update_energy(user_id)
    user = await get_user(user_id)
    seconds = await get_seconds_to_next_energy(user_id)
    next_text = "энергия полная" if seconds == 0 else f"следующая через {format_seconds(seconds)}"
    await message.answer(
        "🔋 <b>Энергия</b>\n\n"
        f"Текущая: <b>{user['energy']}/{user['max_energy']}</b>\n"
        f"⏳ {next_text}\n"
        "Полное восстановление: <b>до 6 часов</b>"
    )

@dp.message(Command("rest"))
async def rest(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    await update_energy(user_id)
    user = await get_user(user_id)

    if user["energy"] >= user["max_energy"]:
        await message.answer("🔋 Энергия уже полная.")
        return

    price = 50 * (user["max_energy"] - user["energy"])
    if user["coins"] < price:
        await message.answer(
            "❌ Не хватает монет для отдыха.\n\n"
            f"Нужно: <b>{price}</b>\n"
            f"У тебя: <b>{user['coins']}</b>"
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET coins = coins - ?, energy = max_energy, last_energy_update = ? WHERE user_id = ?",
            (price, int(time.time()), user_id)
        )
        await db.commit()

    await message.answer(f"🔋 Энергия восстановлена за <b>{price}</b> монет.")

@dp.message(Command("work"))
async def work(message: Message):
    await ensure_user(message)
    job, min_reward, max_reward = random.choice(JOBS)
    reward = random.randint(min_reward, max_reward)
    await add_coins(message.from_user.id, reward)
    await message.answer(
        "🧰 <b>Подработка завершена</b>\n\n"
        f"Ты {job}.\n"
        f"Получено: <b>{reward}</b> монет."
    )

@dp.message(Command("bonus"))
async def bonus(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    today = datetime.now(ZoneInfo("Europe/Warsaw")).strftime("%Y-%m-%d")
    user = await get_user(user_id)

    if user["last_bonus_day"] == today:
        await message.answer("🎁 Сегодня ты уже забирал ежедневный бонус.")
        return

    reward = random.randint(100, 300)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET coins = coins + ?, last_bonus_day = ? WHERE user_id = ?",
            (reward, today, user_id)
        )
        await db.commit()

    await message.answer(f"🎁 Ежедневный бонус: <b>{reward}</b> монет.")

@dp.message(Command("chest"))
async def chest(message: Message):
    await ensure_user(message)
    user_id = message.from_user.id
    user = await get_user(user_id)
    chest_name, price, max_reward = random.choice(CHESTS)

    if user["coins"] < price:
        await message.answer(
            f"❌ Не хватает монет на {chest_name}.\n"
            f"Цена: <b>{price}</b> монет."
        )
        return

    reward = random.randint(1, max_reward)
    profit = reward - price
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET coins = coins - ? + ? WHERE user_id = ?",
            (price, reward, user_id)
        )
        await db.commit()

    sign = "прибыль" if profit >= 0 else "убыток"
    await message.answer(
        f"📦 Ты открыл <b>{chest_name}</b>.\n\n"
        f"Цена: {price} монет\n"
        f"Выпало: <b>{reward}</b> монет\n"
        f"Итог: {sign} <b>{profit}</b>"
    )

@dp.message(Command("about"))
async def about(message: Message):
    await message.answer(
        "ℹ️ <b>Бот-копатель</b>\n\n"
        "Игровой бот для групп и личных сообщений.\n"
        "Копай руду, продавай её, улучшай кирку и соревнуйся с другими игроками.\n\n"
        "Рейтинги:\n"
        "/top — общий рейтинг всех игроков\n"
        "/chat_top — рейтинг текущей беседы"
    )

@dp.message(lambda message: message.text and message.text.startswith("/"))
async def unknown_command(message: Message):
    await message.answer(
        "❓ Команда не найдена.\n\n"
        "Используй /help для списка команд.\n"
        "Основная команда копания: /dig"
    )

async def main():
    logging.basicConfig(level=logging.INFO)
    await init_db()
    print("Miner Bot запущен. Команды: /start /help /dig")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

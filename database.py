import time
import aiosqlite
from config import DB_PATH, ENERGY_FULL_REGEN_SECONDS

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            name TEXT,
            coins INTEGER DEFAULT 0,
            exp INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            digs INTEGER DEFAULT 0,
            pickaxe INTEGER DEFAULT 1,
            energy INTEGER DEFAULT 10,
            max_energy INTEGER DEFAULT 10,
            last_energy_update INTEGER DEFAULT 0,
            last_bonus_day TEXT DEFAULT '',
            created_at INTEGER DEFAULT 0
        )
        ''')

        await db.execute('''
        CREATE TABLE IF NOT EXISTS inventory (
            user_id INTEGER,
            ore TEXT,
            amount INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, ore)
        )
        ''')

        await db.execute('''
        CREATE TABLE IF NOT EXISTS chat_stats (
            chat_id INTEGER,
            user_id INTEGER,
            digs INTEGER DEFAULT 0,
            exp INTEGER DEFAULT 0,
            coins_earned INTEGER DEFAULT 0,
            PRIMARY KEY (chat_id, user_id)
        )
        ''')

        await db.commit()

async def register_user(user_id: int, username: str | None, name: str | None):
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
        INSERT OR IGNORE INTO users(user_id, username, name, last_energy_update, created_at)
        VALUES (?, ?, ?, ?, ?)
        ''', (user_id, username, name, now, now))

        await db.execute('''
        UPDATE users SET username = ?, name = ? WHERE user_id = ?
        ''', (username, name, user_id))

        await db.commit()

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return await cur.fetchone()

async def add_ore(user_id: int, ore: str, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
        INSERT INTO inventory(user_id, ore, amount)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, ore)
        DO UPDATE SET amount = amount + excluded.amount
        ''', (user_id, ore, amount))
        await db.commit()

async def get_inventory(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT ore, amount FROM inventory WHERE user_id = ? AND amount > 0 ORDER BY amount DESC",
            (user_id,)
        )
        return await cur.fetchall()

async def clear_inventory(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM inventory WHERE user_id = ?", (user_id,))
        await db.commit()

async def add_coins(user_id: int, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, user_id))
        await db.commit()

async def add_exp_and_dig(user_id: int, chat_id: int, exp: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
        UPDATE users
        SET exp = exp + ?,
            digs = digs + 1,
            level = CASE
                WHEN (exp + ?) >= level * 1000 THEN level + 1
                ELSE level
            END
        WHERE user_id = ?
        ''', (exp, exp, user_id))

        await db.execute('''
        INSERT INTO chat_stats(chat_id, user_id, digs, exp)
        VALUES (?, ?, 1, ?)
        ON CONFLICT(chat_id, user_id)
        DO UPDATE SET digs = digs + 1, exp = exp + excluded.exp
        ''', (chat_id, user_id, exp))

        await db.commit()

async def update_energy(user_id: int):
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT energy, max_energy, last_energy_update FROM users WHERE user_id = ?",
            (user_id,)
        )
        row = await cur.fetchone()
        if not row:
            return 0

        energy, max_energy, last_update = row
        if last_update == 0:
            last_update = now

        if energy >= max_energy:
            await db.execute(
                "UPDATE users SET last_energy_update = ? WHERE user_id = ?",
                (now, user_id)
            )
            await db.commit()
            return energy

        regen_seconds = max(1, ENERGY_FULL_REGEN_SECONDS // max_energy)
        passed = now - last_update
        restored = passed // regen_seconds

        if restored <= 0:
            return energy

        new_energy = min(max_energy, energy + restored)
        new_last_update = last_update + restored * regen_seconds
        if new_energy >= max_energy:
            new_last_update = now

        await db.execute(
            "UPDATE users SET energy = ?, last_energy_update = ? WHERE user_id = ?",
            (new_energy, new_last_update, user_id)
        )
        await db.commit()
        return new_energy

async def spend_energy(user_id: int, amount: int = 1):
    await update_energy(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT energy FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if not row or row[0] < amount:
            return False

        await db.execute(
            "UPDATE users SET energy = energy - ? WHERE user_id = ?",
            (amount, user_id)
        )
        await db.commit()
        return True

async def get_seconds_to_next_energy(user_id: int):
    now = int(time.time())
    user = await get_user(user_id)
    if not user:
        return 0
    if user["energy"] >= user["max_energy"]:
        return 0

    regen_seconds = max(1, ENERGY_FULL_REGEN_SECONDS // user["max_energy"])
    passed = now - user["last_energy_update"]
    return max(0, regen_seconds - passed)

async def get_global_top(limit: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute('''
        SELECT user_id, username, name, exp, digs, level
        FROM users
        ORDER BY exp DESC, digs DESC
        LIMIT ?
        ''', (limit,))
        return await cur.fetchall()

async def get_chat_top(chat_id: int, limit: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute('''
        SELECT u.user_id, u.username, u.name, c.exp, c.digs, u.level
        FROM chat_stats c
        JOIN users u ON u.user_id = c.user_id
        WHERE c.chat_id = ?
        ORDER BY c.exp DESC, c.digs DESC
        LIMIT ?
        ''', (chat_id, limit))
        return await cur.fetchall()

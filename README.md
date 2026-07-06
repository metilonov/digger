# Бот-копатель для Telegram

Игровой бот-копатель на Python + aiogram 3 + SQLite.

## Запуск

```bash
pip install -r requirements.txt
```

Создай `.env`:

```env
BOT_TOKEN=твой_токен_бота
DB_PATH=miner_bot.db
```

Запуск:

```bash
python bot.py
```

## Основная команда

```text
/dig
```

Команда `/kopat` оставлена как запасной алиас, но в интерфейсе используется `/dig`.

## Если бот игнорирует команды

1. Проверь, что бот реально запущен. В консоли должно быть:

```text
Miner Bot запущен. Команды: /start /help /dig
```

2. Проверь `.env`:

```env
BOT_TOKEN=123456:ABC...
```

3. Если бот в группе, отключи Privacy Mode:

```text
BotFather → /mybots → твой бот → Bot Settings → Group Privacy → Turn off
```

После этого удали бота из группы и добавь снова.

4. В группе попробуй писать команду так:

```text
/dig@username_твоего_бота
```

5. Если бот раньше был на webhook, в коде уже добавлено:

```python
await bot.delete_webhook(drop_pending_updates=True)
```

## Команды

- `/start`
- `/help`
- `/dig`
- `/mine`
- `/kopat`
- `/inventory`
- `/inv`
- `/sell`
- `/prices`
- `/ores`
- `/profile`
- `/balance`
- `/top`
- `/chat_top`
- `/pickaxe`
- `/shop`
- `/buy_pickaxe`
- `/energy`
- `/rest`
- `/work`
- `/bonus`
- `/chest`
- `/about`

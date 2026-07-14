# -*- coding: utf-8 -*-
# 🐊 Крокодил — игра для чата класса. Водящий объясняет слово, остальные угадывают.
#    Слово водящему показывается во всплывающем окне (видит только он). Сделал Резо 😎
#    Стек тот же, что в Прикол-боте: aiogram 3 + токен из .env.

import asyncio
import html
import os
import random
import re
import sys

try:  # чтобы эмодзи в логах не роняли бота на Windows
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# ===== Слова по темам. «Простые» — бесплатный пак; остальные темы позже
#       можно сделать премиум-паками за Telegram Stars. =====
THEMES = {
    "simple": {"title": "🎲 Простые", "words": [
        "кошка", "собака", "солнце", "школа", "телефон", "пицца", "футбол", "гитара",
        "робот", "ракета", "мороженое", "дракон", "зеркало", "подушка", "компьютер",
        "радуга", "вулкан", "пингвин", "самолёт", "черепаха", "снеговик", "велосипед",
        "шоколад", "зонтик", "крокодил", "телевизор", "будильник", "кактус", "ноутбук",
        "пылесос", "чемодан", "фонарик", "барабан", "парашют", "аквариум", "светофор",
        "гамбургер", "скейтборд", "динозавр", "вертолёт", "пирамида", "осьминог",
        "магнит", "батут", "компас", "ёжик", "клоун", "качели", "маяк",
    ]},
    "animals": {"title": "🐾 Животные", "words": [
        "пингвин", "слон", "жираф", "крокодил", "черепаха", "осьминог", "ёжик",
        "кенгуру", "дельфин", "панда", "лев", "тигр", "обезьяна", "змея", "паук",
        "бабочка", "пчела", "лягушка", "белка", "волк", "лиса", "медведь", "заяц",
        "сова", "попугай", "улитка", "краб", "акула", "кит", "хомяк", "верблюд",
    ]},
    "movies": {"title": "🎬 Кино и мультики", "words": [
        "человек-паук", "бэтмен", "супермен", "халк", "железный человек", "шрек",
        "миньоны", "губка боб", "том и джерри", "гарри поттер", "смешарики",
        "маша и медведь", "лунтик", "фиксики", "три кота", "кунг-фу панда",
        "холодное сердце", "мадагаскар", "тачки", "зверополис", "король лев",
        "аладдин", "русалочка", "аватар",
    ]},
    "memes": {"title": "😎 Мемы и интернет", "words": [
        "скибиди туалет", "лайк", "подписка", "ютуб", "тикток", "селфи", "мем",
        "эмодзи", "стикер", "краш", "кринж", "рофл", "чиллить", "вайб", "гифка",
        "хайп", "блогер", "стрим", "донат", "аватарка", "смайлик", "подписчик",
    ]},
    "food": {"title": "🍔 Еда", "words": [
        "пицца", "бургер", "мороженое", "шоколад", "суши", "блины", "борщ",
        "картошка фри", "попкорн", "чипсы", "кола", "пельмени", "шаурма", "пончик",
        "макароны", "хот-дог", "вафли", "печенье", "сок", "конфета", "арбуз", "банан",
    ]},
}

# ===== Состояние игр: на каждый чат своя игра =====
# games[chat_id] = {"leader": uid|None, "word": str|None,
#                   "scores": {uid: очки}, "names": {uid: имя}, "last": слово}
games = {}


def norm(s: str) -> str:
    """Приводим слово к общему виду, чтобы «Кошка», «кошка», «кошкА» считались одним."""
    return s.strip().lower().replace("ё", "е")


def guessed(text: str, word: str) -> bool:
    """Засчитываем угадывание, если загаданное слово (или все его части
    для составных вроде «губка боб») есть в сообщении — даже с большой
    буквы, со знаками (?, !) или среди других слов.
    «Пингвин?», «это пингвин», «наверное губка боб!» — всё засчитается."""
    said = re.findall(r"[a-zа-я0-9-]+", norm(text))
    target = re.findall(r"[a-zа-я0-9-]+", norm(word))
    if not target:
        return False
    return all(part in said for part in target)


def new_word(chat_id: int) -> str:
    """Случайное слово из выбранной темы, стараясь не повторять предыдущее подряд."""
    g = games.get(chat_id, {})
    theme = g.get("theme", "simple")
    words = THEMES.get(theme, THEMES["simple"])["words"]
    last = g.get("last")
    word = random.choice(words)
    for _ in range(5):
        if word != last:
            break
        word = random.choice(words)
    return word


def esc(name) -> str:
    return html.escape(str(name or "Игрок"))


def make_hint(word: str) -> str:
    """Подсказка для всех: сколько букв и на какую начинается."""
    w = word.strip()
    letters = len(w.replace(" ", "").replace("-", ""))
    first = w[0].upper() if w else "?"
    return f"💡 <b>Подсказка:</b> слово из {letters} букв, начинается на «{first}»"


def round_kb() -> InlineKeyboardMarkup:
    """Кнопки раунда: слово и смена — только водящему, плюс подсказка всем."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔒 Показать слово", callback_data="word"),
            InlineKeyboardButton(text="⏭ Другое слово", callback_data="skip"),
        ],
        [
            InlineKeyboardButton(text="💡 Подсказка всем", callback_data="hint"),
            InlineKeyboardButton(text="🏳️ Сдаюсь", callback_data="surrender"),
        ],
    ])


def lead_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🙋 Я буду водить!", callback_data="lead"),
    ]])


def theme_kb() -> InlineKeyboardMarkup:
    """Кнопки выбора темы слов — по одной на строку."""
    rows = [
        [InlineKeyboardButton(text=data["title"], callback_data="theme:" + key)]
        for key, data in THEMES.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def ensure_game(chat_id: int) -> dict:
    return games.setdefault(
        chat_id,
        {"leader": None, "word": None, "scores": {}, "names": {}, "last": None,
         "theme": "simple", "surrendered": set(), "surr_word": None},
    )


RULES = (
    "🐊 <b>Крокодил</b> — игра на компанию!\n\n"
    "1. Кто-то жмёт «🙋 Я буду водить».\n"
    "2. Бот показывает ему слово (видит только он).\n"
    "3. Водящий объясняет слово словами, <b>не называя его</b>.\n"
    "4. Остальные пишут догадки в чат. Кто первый угадал — тому очко, "
    "и он водит дальше!\n\n"
    "Команды: /igra — начать, /schet — очки, /stop — закончить."
)

dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message):
    if message.chat.type == "private":
        await message.answer(
            "🐊 Привет! Я бот-<b>Крокодил</b> для игры в чате класса.\n\n"
            "Добавь меня в ваш групповой чат и напиши там /igra — и играем!\n\n" + RULES
        )
    else:
        await message.answer(RULES)


@dp.message(Command("pravila", "help"))
async def cmd_rules(message: Message):
    await message.answer(RULES)


@dp.message(Command("igra", "play", "krokodil"))
async def cmd_igra(message: Message):
    if message.chat.type == "private":
        await message.answer("Эта игра — для группового чата 🙂 Добавь меня в чат класса и напиши там /igra.")
        return
    ensure_game(message.chat.id)
    await message.answer(
        "🐊 <b>Начинаем Крокодил!</b>\nВыбери тему слов 👇",
        reply_markup=theme_kb(),
    )


@dp.callback_query(F.data.startswith("theme:"))
async def cb_theme(cb: CallbackQuery):
    key = cb.data.split(":", 1)[1]
    if key not in THEMES:
        key = "simple"
    g = ensure_game(cb.message.chat.id)
    g["theme"] = key
    await cb.message.edit_text(
        f"🐊 Тема: <b>{THEMES[key]['title']}</b>\nКто будет водить первым? Жми кнопку 👇",
        reply_markup=lead_kb(),
    )
    await cb.answer()


@dp.callback_query(F.data == "lead")
async def cb_lead(cb: CallbackQuery):
    g = ensure_game(cb.message.chat.id)
    uid = cb.from_user.id
    g["leader"] = uid
    g["names"][uid] = cb.from_user.first_name or "Игрок"
    word = new_word(cb.message.chat.id)
    g["word"] = word
    g["last"] = word
    await cb.message.edit_text(
        f"🎬 Водит <b>{esc(g['names'][uid])}</b>!\n\n"
        "Он объясняет слово, а вы пишите догадки в чат 👇",
        reply_markup=round_kb(),
    )
    # сразу показываем слово водящему во всплывающем окне (видит только он)
    await cb.answer(f"Твоё слово: {word}", show_alert=True)


@dp.callback_query(F.data == "word")
async def cb_word(cb: CallbackQuery):
    g = games.get(cb.message.chat.id)
    if not g or not g.get("word"):
        await cb.answer("Игра не идёт. Напиши /igra 🙂", show_alert=True)
        return
    if cb.from_user.id != g["leader"]:
        await cb.answer("Это слово только для водящего 🙈", show_alert=True)
        return
    await cb.answer(f"Твоё слово: {g['word']}", show_alert=True)


@dp.callback_query(F.data == "skip")
async def cb_skip(cb: CallbackQuery):
    g = games.get(cb.message.chat.id)
    if not g or not g.get("word"):
        await cb.answer("Игра не идёт. Напиши /igra 🙂", show_alert=True)
        return
    if cb.from_user.id != g["leader"]:
        await cb.answer("Менять слово может только водящий 🙈", show_alert=True)
        return
    word = new_word(cb.message.chat.id)
    g["word"] = word
    g["last"] = word
    await cb.answer(f"Новое слово: {word}", show_alert=True)


@dp.callback_query(F.data == "hint")
async def cb_hint(cb: CallbackQuery):
    g = games.get(cb.message.chat.id)
    if not g or not g.get("word"):
        await cb.answer("Игра не идёт. Напиши /igra 🙂", show_alert=True)
        return
    if cb.from_user.id != g["leader"]:
        await cb.answer("Подсказку даёт только водящий 🙈", show_alert=True)
        return
    await cb.answer()
    await cb.message.answer(make_hint(g["word"]))


@dp.callback_query(F.data == "surrender")
async def cb_surrender(cb: CallbackQuery):
    g = games.get(cb.message.chat.id)
    if not g or not g.get("word"):
        await cb.answer("Игра не идёт. Напиши /igra 🙂", show_alert=True)
        return
    uid = cb.from_user.id
    if uid == g["leader"]:
        await cb.answer("Ты водящий — ты и так знаешь слово 😄", show_alert=True)
        return
    # голоса «сдаюсь» привязаны к текущему слову: сменилось слово — считаем заново
    g.setdefault("surrendered", set())
    if g.get("surr_word") != g["word"]:
        g["surrendered"] = set()
        g["surr_word"] = g["word"]
    if uid in g["surrendered"]:
        await cb.answer("Ты уже сдался 🏳️", show_alert=True)
        return
    g["surrendered"].add(uid)
    g["names"][uid] = cb.from_user.first_name or "Игрок"
    # сколько всего угадывающих: все в чате минус наш бот и минус водящий
    try:
        total = await cb.bot.get_chat_member_count(cb.message.chat.id)
        need = max(1, total - 2)
    except Exception:
        need = max(1, len(g["names"]) - 1)
    surr = len(g["surrendered"])
    await cb.answer("Ты сдался 🏳️")
    if surr >= need:
        word = g["word"]
        await cb.message.answer(f"🏳️ Все сдались! Слово было: <b>{esc(word)}</b>")
        nword = new_word(cb.message.chat.id)
        g["word"] = nword
        g["last"] = nword
        g["surrendered"] = set()
        g["surr_word"] = nword
        await cb.message.answer(
            f"🎬 Водит по-прежнему <b>{esc(g['names'].get(g['leader'], 'Игрок'))}</b>!\n"
            "Жми «🔒 Показать слово» и объясняй новое 👇",
            reply_markup=round_kb(),
        )
    else:
        await cb.message.answer(
            f"🏳️ <b>{esc(g['names'][uid])}</b> сдался ({surr} из {need})"
        )


@dp.message(Command("schet", "score"))
async def cmd_schet(message: Message):
    g = games.get(message.chat.id)
    if not g or not g["scores"]:
        await message.answer("Пока никто не набрал очков. Напиши /igra и играйте! 🐊")
        return
    rows = sorted(g["scores"].items(), key=lambda kv: kv[1], reverse=True)
    medals = ["🥇", "🥈", "🥉"]
    lines = []
    for i, (uid, pts) in enumerate(rows):
        mark = medals[i] if i < 3 else "▫️"
        lines.append(f"{mark} {esc(g['names'].get(uid, 'Игрок'))} — {pts}")
    await message.answer("📊 <b>Счёт:</b>\n" + "\n".join(lines))


@dp.message(Command("stop"))
async def cmd_stop(message: Message):
    games.pop(message.chat.id, None)
    await message.answer("⏹ Игра окончена. Спасибо, было весело! Для новой — /igra 🐊")


@dp.message(F.text)
async def on_text(message: Message):
    # ловим только догадки в группе во время игры
    if message.chat.type not in ("group", "supergroup"):
        return
    g = games.get(message.chat.id)
    if not g or not g.get("word") or not g.get("leader"):
        return
    uid = message.from_user.id
    g["names"][uid] = message.from_user.first_name or "Игрок"
    if uid == g["leader"]:
        return  # водящий сам не угадывает
    if not guessed(message.text, g["word"]):
        return
    # угадал!
    word = g["word"]
    g["scores"][uid] = g["scores"].get(uid, 0) + 1
    name = esc(g["names"][uid])
    await message.answer(
        f"🎉 <b>{name}</b> угадал слово «<b>{esc(word)}</b>»! +1 очко 🏆\n"
        f"Очков у {name}: {g['scores'][uid]}"
    )
    # угадавший становится новым водящим
    g["leader"] = uid
    nword = new_word(message.chat.id)
    g["word"] = nword
    g["last"] = nword
    await message.answer(
        f"🎬 Теперь водит <b>{name}</b>!\n"
        "Жми «🔒 Показать слово» и объясняй, остальные угадывают 👇",
        reply_markup=round_kb(),
    )


async def main():
    if not TOKEN:
        print("❌ Нет токена. Создай бота у @BotFather и вставь токен в файл .env")
        return
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    print("✅ Крокодил запущен! Добавь бота в чат класса и напиши там /igra")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

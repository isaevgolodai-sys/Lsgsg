#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import asyncio
import sqlite3
import json
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, F
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage

# ============== КОНФИГ ==============
BOT_TOKEN = "8501847912:AAHK8EvMYWs6O4NQGncsrQXISVyXtP9TKLk"
ADMIN_ID = 5981327989
ADMIN_PASSWORD = "42304230"
REQUIRED_CHANNEL = "solomka_market_channel"
SUPPORT_USERNAME = "solomka_legends"

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ============== БАЗА ДАННЫХ ==============
def init_db():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        display_name TEXT,
        diamonds INTEGER DEFAULT 0,
        vip_until TIMESTAMP,
        last_bonus TIMESTAMP,
        last_vip_bonus TIMESTAMP,
        vip_watch_count INTEGER DEFAULT 0,
        vip_watch_date TIMESTAMP,
        is_banned INTEGER DEFAULT 0,
        ban_until TIMESTAMP,
        ban_reason TEXT,
        reg_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS content (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        file_id TEXT,
        is_vip INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS purchases (
        user_id INTEGER,
        content_id INTEGER,
        content_type TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS pending_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        diamonds INTEGER,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS support_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS appeals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS promo_codes (
        code TEXT PRIMARY KEY,
        diamonds INTEGER,
        uses_left INTEGER DEFAULT 1,
        expires TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS channel_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS screenshot_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        screenshots TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_10', '50')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_20', '90')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_50', '200')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_100', '350')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('vip_price', '279')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('vip_daily_bonus', '5')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('private_channel_price', '0')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('private_channel_link', '')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('admin_password', '42304230')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('card_number', '1234 5678 9012 3456')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('card_holder', 'John Doe')")
    
    for section in ['welcome', 'buy', 'vip', 'channel', 'support', 'profile']:
        c.execute(f"INSERT OR IGNORE INTO settings VALUES ('photo_{section}', '')")
    
    conn.commit()
    conn.close()
    print("✅ База данных готова")

init_db()

def get_setting(key, as_int=False):
    """Универсальная функция получения настроек"""
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    r = c.fetchone()
    conn.close()
    if not r:
        return None
    if as_int:
        try:
            return int(r[0])
        except ValueError:
            return None
    return r[0]

def set_setting(key, val):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, str(val)))
    conn.commit()
    conn.close()

def get_diamonds(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT diamonds FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    return r[0] if r else 0

def update_diamonds(uid, amt):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (uid,))
    c.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id=?", (amt, uid))
    conn.commit()
    conn.close()

def is_user_banned(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT is_banned, ban_until FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if r and r[0] == 1:
        if r[1] and datetime.fromisoformat(r[1]) > datetime.now():
            return True
        else:
            conn = sqlite3.connect('diamond_bot.db')
            c = conn.cursor()
            c.execute("UPDATE users SET is_banned=0, ban_until=NULL, ban_reason=NULL WHERE user_id=?", (uid,))
            conn.commit()
            conn.close()
    return False

def ban_user(uid, days, reason):
    if days == 0:
        ban_until = None
        duration_str = "навсегда"
    else:
        ban_until = (datetime.now() + timedelta(days=days)).isoformat()
        duration_str = f"{days} дней"
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET is_banned=1, ban_until=?, ban_reason=? WHERE user_id=?", (ban_until, reason, uid))
    conn.commit()
    conn.close()
    return duration_str

def unban_user(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET is_banned=0, ban_until=NULL, ban_reason=NULL WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()

def is_vip(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT vip_until FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if r and r[0]:
        return datetime.fromisoformat(r[0]) > datetime.now()
    return False

def set_vip(uid, days):
    until = (datetime.now() + timedelta(days=days)).isoformat()
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET vip_until = ? WHERE user_id=?", (until, uid))
    conn.commit()
    conn.close()

def can_get_daily_bonus(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT last_bonus FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return True
    last = datetime.fromisoformat(r[0])
    return datetime.now() - last > timedelta(days=2)

def set_daily_bonus_date(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET last_bonus = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    conn.commit()
    conn.close()

def can_get_vip_bonus(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT last_vip_bonus FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return True
    last = datetime.fromisoformat(r[0])
    return datetime.now() - last > timedelta(days=1)

def set_vip_bonus_date(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET last_vip_bonus = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    conn.commit()
    conn.close()

def can_watch_vip(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT vip_watch_date, vip_watch_count FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return 5
    last = datetime.fromisoformat(r[0])
    if datetime.now() - last > timedelta(days=1):
        return 5
    return 5 - (r[1] or 0)

def increment_vip_watch(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT vip_watch_date FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    if not r or not r[0] or datetime.now() - datetime.fromisoformat(r[0]) > timedelta(days=1):
        c.execute("UPDATE users SET vip_watch_count = 1, vip_watch_date = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    else:
        c.execute("UPDATE users SET vip_watch_count = vip_watch_count + 1 WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()

def get_unwatched_content(uid, content_type, vip_only=False):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    if vip_only:
        c.execute("""
            SELECT id, file_id FROM content 
            WHERE type = ? AND is_vip = 1 AND id NOT IN (
                SELECT content_id FROM purchases WHERE user_id = ? AND content_type = ?
            )
        """, (content_type, uid, content_type))
    else:
        c.execute("""
            SELECT id, file_id FROM content 
            WHERE type = ? AND is_vip = 0 AND id NOT IN (
                SELECT content_id FROM purchases WHERE user_id = ? AND content_type = ?
            )
        """, (content_type, uid, content_type))
    rows = c.fetchall()
    conn.close()
    return rows

def mark_purchased(uid, content_id, content_type):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO purchases (user_id, content_id, content_type) VALUES (?, ?, ?)", (uid, content_id, content_type))
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT user_id, username, display_name, diamonds, is_banned FROM users").fetchall()
    conn.close()
    return rows

def add_pending_payment(user_id, diamonds):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO pending_payments (user_id, diamonds) VALUES (?, ?)", (user_id, diamonds))
    conn.commit()
    conn.close()

def get_pending_payments():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, diamonds, created_at FROM pending_payments WHERE status = 'pending'").fetchall()
    conn.close()
    return rows

def add_promo_code(code, diamonds, uses_left, expires):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO promo_codes (code, diamonds, uses_left, expires) VALUES (?, ?, ?, ?)", (code, diamonds, uses_left, expires))
    conn.commit()
    conn.close()

def get_promo_code(code):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT code, diamonds, uses_left, expires FROM promo_codes WHERE code = ?", (code,))
    r = c.fetchone()
    conn.close()
    return r

def use_promo_code(code):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE promo_codes SET uses_left = uses_left - 1 WHERE code = ?", (code,))
    conn.commit()
    conn.close()

def get_all_promo_codes():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT code, diamonds, uses_left, expires, created_at FROM promo_codes").fetchall()
    conn.close()
    return rows

def get_unread_appeals():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, message, created_at FROM appeals WHERE is_read = 0").fetchall()
    conn.close()
    return rows

def mark_appeal_read(appeal_id):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE appeals SET is_read = 1 WHERE id = ?", (appeal_id,))
    conn.commit()
    conn.close()

def add_channel_request(user_id):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO channel_requests (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def get_channel_requests():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, created_at FROM channel_requests WHERE status = 'pending'").fetchall()
    conn.close()
    return rows

def approve_channel_request(request_id):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE channel_requests SET status = 'approved' WHERE id = ?", (request_id,))
    conn.commit()
    conn.close()

def save_screenshot_task(user_id, screenshots):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO screenshot_tasks (user_id, screenshots) VALUES (?, ?)", (user_id, json.dumps(screenshots)))
    conn.commit()
    conn.close()

def get_pending_tasks():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, screenshots, created_at FROM screenshot_tasks WHERE status = 'pending'").fetchall()
    conn.close()
    return rows

def approve_task(task_id):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE screenshot_tasks SET status = 'approved' WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

def reject_task(task_id):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE screenshot_tasks SET status = 'rejected' WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

def is_admin(user_id):
    if user_id == ADMIN_ID:
        return True
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (f'admin_{user_id}',))
    r = c.fetchone()
    conn.close()
    return r is not None

def add_admin(user_id):
    if user_id == ADMIN_ID:
        return False
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (f'admin_{user_id}', '1'))
    conn.commit()
    conn.close()
    return True

def remove_admin(user_id):
    if user_id == ADMIN_ID:
        return False
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("DELETE FROM settings WHERE key=?", (f'admin_{user_id}',))
    conn.commit()
    conn.close()
    return True

def get_all_admins():
    admins = [ADMIN_ID]
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT key FROM settings WHERE key LIKE 'admin_%' AND key != 'admin_password'").fetchall()
    conn.close()
    for row in rows:
        try:
            uid = int(row[0].replace('admin_', ''))
            if uid not in admins:
                admins.append(uid)
        except:
            pass
    return admins

temp_admin_sessions = {}

def add_temp_admin(user_id):
    temp_admin_sessions[user_id] = datetime.now() + timedelta(hours=24)

def is_temp_admin(user_id):
    if user_id in temp_admin_sessions:
        if temp_admin_sessions[user_id] > datetime.now():
            return True
        else:
            del temp_admin_sessions[user_id]
    return False

def remove_temp_admin(user_id):
    if user_id in temp_admin_sessions:
        del temp_admin_sessions[user_id]

# ============== КЛАВИАТУРЫ ==============
main_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="🎥 Смотреть видео"), KeyboardButton(text="📸 Смотреть фото")],
    [KeyboardButton(text="👑 VIP контент"), KeyboardButton(text="⭐ Купить VIP")],
    [KeyboardButton(text="💎 Купить алмазы"), KeyboardButton(text="🎁 Бонус")],
    [KeyboardButton(text="🔒 Приватный канал"), KeyboardButton(text="❓ Поддержка")],
    [KeyboardButton(text="🎁 Промокод"), KeyboardButton(text="👤 Профиль")],
    [KeyboardButton(text="📸 Задание TikTok"), KeyboardButton(text="👑 Админ панель")],
    [KeyboardButton(text="🔄 Обновить")]
], resize_keyboard=True)

admin_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="➕ Добавить видео"), KeyboardButton(text="➕ Добавить VIP видео")],
    [KeyboardButton(text="➕ Добавить фото"), KeyboardButton(text="➕ Добавить VIP фото")],
    [KeyboardButton(text="💰 Изменить цены"), KeyboardButton(text="💳 Реквизиты")],
    [KeyboardButton(text="💰 Запросы на оплату"), KeyboardButton(text="💎 Выдать алмазы")],
    [KeyboardButton(text="⭐ Выдать VIP"), KeyboardButton(text="🔒 Приватный канал (админ)")],
    [KeyboardButton(text="🖼️ Сменить фото"), KeyboardButton(text="📨 Рассылка")],
    [KeyboardButton(text="👥 Все пользователи"), KeyboardButton(text="📊 Статистика")],
    [KeyboardButton(text="📩 Сообщения"), KeyboardButton(text="🎁 Промокоды (админ)")],
    [KeyboardButton(text="📨 Апелляции"), KeyboardButton(text="📸 Проверить задания")],
    [KeyboardButton(text="👑 Управление админами"), KeyboardButton(text="🏠 Главное меню")]
], resize_keyboard=True)

# ============== СОСТОЯНИЯ ==============
class AddContentState(StatesGroup):
    waiting_file = State()

class ChangePriceState(StatesGroup):
    waiting_type = State()
    waiting_value = State()

class ChangeCardState(StatesGroup):
    waiting_number = State()
    waiting_holder = State()

class ChangePhotoState(StatesGroup):
    waiting_section = State()
    waiting_photo = State()

class AdminAuth(StatesGroup):
    waiting_password = State()

class AdminGiveDiamondsState(StatesGroup):
    waiting_input = State()

class AdminGiveVipState(StatesGroup):
    waiting_input = State()

class AdminBroadcastState(StatesGroup):
    waiting_message = State()

class AdminPrivateChannelState(StatesGroup):
    waiting_price = State()
    waiting_link = State()

class CreatePromoState(StatesGroup):
    waiting_code = State()
    waiting_diamonds = State()
    waiting_uses = State()
    waiting_days = State()

class ActivatePromoState(StatesGroup):
    waiting_code = State()

class SupportState(StatesGroup):
    waiting_message = State()

class AdminReplyState(StatesGroup):  # НОВОЕ СОСТОЯНИЕ ДЛЯ ОТВЕТОВ АДМИНА
    waiting_reply = State()

class AdminBanState(StatesGroup):
    waiting_appeal = State()

class AddAdminState(StatesGroup):
    waiting_id = State()

class RemoveAdminState(StatesGroup):
    waiting_id = State()

class ChangePasswordState(StatesGroup):
    waiting_new_password = State()

class ScreenshotTaskState(StatesGroup):
    waiting_screenshot = State()

# ============== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==============
async def send_main_menu(message: types.Message):
    """Отправляет главное меню (без проверки подписки, чтобы избежать рекурсии)"""
    uid = message.from_user.id
    photo = get_setting('photo_welcome')
    text = f"🏠 Главное меню\n\n💎 Алмазов: {get_diamonds(uid)}\n⭐ VIP: {'✅ Активна' if is_vip(uid) else '❌ Не активна'}"
    if photo:
        await message.answer_photo(photo=photo, caption=text, reply_markup=main_kb)
    else:
        await message.answer(text, reply_markup=main_kb)

# ============== ПРОВЕРКА ПОДПИСКИ ==============
async def is_subscribed(uid):
    try:
        member = await bot.get_chat_member(f"@{REQUIRED_CHANNEL}", uid)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

async def check_subscription(message):
    uid = message.from_user.id
    if not await is_subscribed(uid):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Подписаться", url=f"https://t.me/{REQUIRED_CHANNEL}")],
            [InlineKeyboardButton(text="✅ Я подписался", callback_data="check_sub")]
        ])
        await message.answer(
            f"🔒 Для доступа к боту подпишись на канал!\n\n👉 https://t.me/{REQUIRED_CHANNEL}",
            reply_markup=kb
        )
        return False
    return True

@dp.callback_query(lambda c: c.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        try:
            await callback.message.delete()
        except:
            pass
        await callback.message.answer("✅ Спасибо за подписку!", reply_markup=main_kb)
        await send_main_menu(callback.message)  # ИСПРАВЛЕНО: используем отдельную функцию
    else:
        await callback.answer("❌ Вы не подписаны на канал!", show_alert=True)

# ============== ОСНОВНЫЕ КОМАНДЫ ==============
@dp.message(Command("start"))
async def start(message: types.Message):
    if not await check_subscription(message):
        return
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    username = message.from_user.username or "нет"
    display_name = message.from_user.first_name
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username, display_name) VALUES (?, ?, ?)", (uid, username, display_name))
    conn.commit()
    conn.close()
    await send_main_menu(message)

@dp.message(lambda m: m.text == "🏠 Главное меню")
async def back_to_main(message: types.Message):
    await send_main_menu(message)

@dp.message(lambda m: m.text == "🔄 Обновить")
async def refresh_interface(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    await send_main_menu(message)

# ============== КНОПКИ ПОЛЬЗОВАТЕЛЯ ==============
@dp.message(lambda m: m.text == "🎁 Бонус")
async def daily_bonus(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    if can_get_daily_bonus(uid):
        update_diamonds(uid, 5)
        set_daily_bonus_date(uid)
        await message.answer(f"🎁 Вы получили 5 алмазов!\n💎 Всего: {get_diamonds(uid)}")
    else:
        await message.answer("⏰ Бонус можно получить раз в 2 дня")

@dp.message(lambda m: m.text == "👤 Профиль")
async def profile(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    vip_status = "✅ Активна" if is_vip(uid) else "❌ Не активна"
    photo = get_setting('photo_profile')
    text = f"👤 Профиль\n\n🆔 ID: {uid}\n💎 Алмазов: {get_diamonds(uid)}\n⭐ VIP: {vip_status}"
    if photo:
        await message.answer_photo(photo=photo, caption=text)
    else:
        await message.answer(text)

@dp.message(lambda m: m.text == "🎁 Промокод")
async def promo_code_start(message: types.Message, state: FSMContext):
    await message.answer("🎁 Введите промокод:")
    await state.set_state(ActivatePromoState.waiting_code)

@dp.message(ActivatePromoState.waiting_code)
async def promo_code_activate(message: types.Message, state: FSMContext):
    code = message.text.strip().upper()
    uid = message.from_user.id
    promo = get_promo_code(code)
    if not promo:
        await message.answer("❌ Промокод не найден!")
        await state.clear()
        return
    code, diamonds, uses_left, expires = promo
    if expires and datetime.fromisoformat(expires) < datetime.now():
        await message.answer("❌ Промокод просрочен!")
        await state.clear()
        return
    if uses_left <= 0:
        await message.answer("❌ Промокод уже использован!")
        await state.clear()
        return
    update_diamonds(uid, diamonds)
    use_promo_code(code)
    await message.answer(f"✅ Промокод активирован! Вы получили {diamonds} алмазов!\n💎 Всего: {get_diamonds(uid)}")
    await state.clear()

@dp.message(lambda m: m.text == "❓ Поддержка")
async def support(message: types.Message, state: FSMContext):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    photo = get_setting('photo_support')
    text = "📨 Напишите ваше сообщение. Администратор ответит сюда.\n\nТакже можете обратиться к @" + SUPPORT_USERNAME
    if photo:
        await message.answer_photo(photo=photo, caption=text)
    else:
        await message.answer(text)
    await state.set_state(SupportState.waiting_message)

@dp.message(SupportState.waiting_message)
async def handle_support(message: types.Message, state: FSMContext):
    uid = message.from_user.id
    msg = message.text
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO support_messages (user_id, message) VALUES (?, ?)", (uid, msg))
    conn.commit()
    conn.close()
    await message.answer("✅ Сообщение отправлено! Администратор ответит в ближайшее время.")
    await bot.send_message(ADMIN_ID, f"📨 Сообщение от {uid}:\n{msg}")
    await state.clear()

@dp.message(Command("reply"))
async def reply_to_user(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("❌ Формат: /reply ID текст")
        return
    try:
        user_id = int(parts[1])
        reply_text = parts[2]
        await bot.send_message(user_id, f"📨 Ответ от поддержки:\n{reply_text}")
        await message.answer(f"✅ Ответ отправлен пользователю {user_id}")
    except:
        await message.answer("❌ Ошибка! Проверьте ID")

# ============== VIP ==============
@dp.message(lambda m: m.text == "⭐ Купить VIP")
async def buy_vip(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    price = get_setting('vip_price', as_int=True)
    photo = get_setting('photo_vip')
    text = (
        f"🔥 VIP ПОДПИСКА\n\n"
        f"• 5 VIP видео каждый день БЕСПЛАТНО!\n"
        f"• Ежедневный бонус {get_setting('vip_daily_bonus', as_int=True)} алмазов\n"
        f"• Доступ к эксклюзивному контенту\n\n"
        f"💰 Цена: {price} ₽ (30 дней)\n\n"
        f"💳 Реквизиты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"После оплаты нажми «✅ Я оплатил VIP»"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил VIP", callback_data="buy_vip")]
    ])
    if photo:
        await message.answer_photo(photo=photo, caption=text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)

@dp.callback_query(lambda c: c.data == "buy_vip")
async def confirm_vip_payment(callback: types.CallbackQuery):
    uid = callback.from_user.id
    username = callback.from_user.username or "нет"
    price = get_setting('vip_price', as_int=True)
    add_pending_payment(uid, 0)
    await callback.message.answer("✅ Запрос на VIP отправлен админу!")
    await bot.send_message(ADMIN_ID, f"📨 НОВЫЙ ЗАПРОС НА VIP\n👤 ID: {uid}\n👤 Username: @{username}\n💰 Сумма: {price} ₽")
    await callback.answer()

@dp.message(lambda m: m.text == "👑 VIP контент")
async def vip_content(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    if not is_vip(uid):
        await message.answer("❌ VIP не активна. Купите VIP через кнопку «⭐ Купить VIP»")
        return
    if can_get_vip_bonus(uid):
        bonus = get_setting('vip_daily_bonus', as_int=True)
        update_diamonds(uid, bonus)
        set_vip_bonus_date(uid)
        await message.answer(f"🎁 VIP бонус: +{bonus} алмазов!\n💎 Всего: {get_diamonds(uid)}")
    remaining = can_watch_vip(uid)
    if remaining <= 0:
        await message.answer("⏰ Вы исчерпали лимит VIP просмотров на сегодня (5/5).")
        return
    videos = get_unwatched_content(uid, 'video', vip_only=True)
    if not videos:
        await message.answer("❌ Нет нового VIP контента.")
        return
    vid, file_id = videos[0]
    await message.answer_video(video=file_id, caption=f"🎬 VIP ВИДЕО\nОсталось: {remaining-1}/5")
    increment_vip_watch(uid)
    mark_purchased(uid, vid, 'video')

# ============== АЛМАЗЫ ==============
@dp.message(lambda m: m.text == "💎 Купить алмазы")
async def buy_diamonds(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    price_10 = get_setting('price_10', as_int=True)
    price_20 = get_setting('price_20', as_int=True)
    price_50 = get_setting('price_50', as_int=True)
    price_100 = get_setting('price_100', as_int=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"10 💎 - {price_10} ₽", callback_data="select_10")],
        [InlineKeyboardButton(text=f"20 💎 - {price_20} ₽", callback_data="select_20")],
        [InlineKeyboardButton(text=f"50 💎 - {price_50} ₽", callback_data="select_50")],
        [InlineKeyboardButton(text=f"100 💎 - {price_100} ₽", callback_data="select_100")]
    ])
    await message.answer("💰 Выберите количество алмазов:", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("select_"))
async def select_diamonds(callback: types.CallbackQuery):
    diamonds = int(callback.data.split("_")[1])
    await callback.message.delete()
    price_key = f"price_{diamonds}"
    price = get_setting(price_key, as_int=True)
    photo = get_setting('photo_buy')
    text = (
        f"💎 {diamonds} алмазов\n\n"
        f"💰 Сумма: {price} ₽\n\n"
        f"💳 Реквизиты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"После оплаты нажмите «✅ Я оплатил»"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"paid_{diamonds}")]
    ])
    if photo:
        await callback.message.answer_photo(photo=photo, caption=text, reply_markup=kb)
    else:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("paid_"))
async def confirm_payment(callback: types.CallbackQuery):
    diamonds = int(callback.data.split("_")[1])
    uid = callback.from_user.id
    username = callback.from_user.username or "нет"
    add_pending_payment(uid, diamonds)
    await callback.message.answer("✅ Запрос на алмазы отправлен админу!")
    await bot.send_message(ADMIN_ID, f"📨 НОВЫЙ ЗАПРОС НА ОПЛАТУ\n👤 ID: {uid}\n👤 Username: @{username}\n💎 Алмазов: {diamonds}")
    await callback.answer()

# ============== КОНТЕНТ ==============
@dp.message(lambda m: m.text == "🎥 Смотреть видео")
async def watch_video(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    diamonds = get_diamonds(uid)
    if diamonds < 2:
        await message.answer("❌ Не хватает алмазов! Нужно 2 алмаза.")
        return
    videos = get_unwatched_content(uid, 'video', vip_only=False)
    if not videos:
        await message.answer("❌ Нет новых видео.")
        return
    vid, file_id = videos[0]
    update_diamonds(uid, -2)
    mark_purchased(uid, vid, 'video')
    await message.answer_video(video=file_id, caption=f"🎬 ВИДЕО\nСписано 2💎\nОстаток: {get_diamonds(uid)}💎")

@dp.message(lambda m: m.text == "📸 Смотреть фото")
async def watch_photo(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    diamonds = get_diamonds(uid)
    if diamonds < 1:
        await message.answer("❌ Не хватает алмазов! Нужен 1 алмаз.")
        return
    photos = get_unwatched_content(uid, 'photo', vip_only=False)
    if not photos:
        await message.answer("❌ Нет новых фото.")
        return
    pid, file_id = photos[0]
    update_diamonds(uid, -1)
    mark_purchased(uid, pid, 'photo')
    await message.answer_photo(photo=file_id, caption=f"🖼️ ФОТО\nСписано 1💎\nОстаток: {get_diamonds(uid)}💎")

# ============== ПРИВАТНЫЙ КАНАЛ ==============
@dp.message(lambda m: m.text == "🔒 Приватный канал")
async def private_channel_user(message: types.Message):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    price = get_setting('private_channel_price', as_int=True)
    link = get_setting('private_channel_link')
    photo = get_setting('photo_channel')
    if not link or price == 0 or price is None:
        await message.answer("❌ Приватный канал временно недоступен.")
        return
    text = (
        f"🔒 ДОСТУП В ПРИВАТНЫЙ КАНАЛ\n\n"
        f"💰 Цена: {price} ₽\n\n"
        f"💳 Реквизиты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"После оплаты нажмите «✅ Я оплатил канал»"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил канал", callback_data="buy_channel")]
    ])
    if photo:
        await message.answer_photo(photo=photo, caption=text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)

@dp.callback_query(lambda c: c.data == "buy_channel")
async def confirm_channel_payment(callback: types.CallbackQuery):
    uid = callback.from_user.id
    username = callback.from_user.username or "нет"
    price = get_setting('private_channel_price', as_int=True)
    add_pending_payment(uid, 0)
    add_channel_request(uid)
    await callback.message.answer("✅ Запрос на канал отправлен админу!")
    await bot.send_message(ADMIN_ID, f"📨 НОВЫЙ ЗАПРОС НА КАНАЛ\n👤 ID: {uid}\n👤 Username: @{username}\n💰 Сумма: {price} ₽")
    await callback.answer()

# ============== ЗАДАНИЕ TIKTOK ==============
@dp.message(lambda m: m.text == "📸 Задание TikTok")
async def tiktok_task_start(message: types.Message, state: FSMContext):
    uid = message.from_user.id
    if is_user_banned(uid):
        await message.answer("❌ Вы забанены!")
        return
    text = (
        "🎬 **ЗАДАНИЕ: TikTok КОММЕНТАРИИ**\n\n"
        "📌 ТЕБЕ НУЖНО ОТПРАВИТЬ 15 СКРИНШОТОВ\n"
        "💰 НАГРАДА: 15💎\n\n"
        "📸 ОТПРАВЬ ПЕРВЫЙ СКРИНШОТ:"
    )
    await message.answer(text, parse_mode="Markdown")
    await state.update_data(screenshots=[])
    await state.set_state(ScreenshotTaskState.waiting_screenshot)

@dp.message(ScreenshotTaskState.waiting_screenshot, F.photo)
async def handle_screenshot(message: types.Message, state: FSMContext):
    data = await state.get_data()
    screenshots = data.get('screenshots', [])
    screenshots.append(message.photo[-1].file_id)
    await state.update_data(screenshots=screenshots)
    count = len(screenshots)
    if count < 15:
        await message.answer(f"✅ Скриншот {count}/15 принят!\n📸 Отправь следующий скриншот:")
    else:
        uid = message.from_user.id
        save_screenshot_task(uid, screenshots)
        await message.answer("✅ Все 15 скриншотов отправлены на проверку админу!\n⏱️ Ожидайте награду.")
        await bot.send_message(ADMIN_ID, f"📸 НОВОЕ ЗАДАНИЕ!\n👤 ID: {uid}\n👤 Username: @{message.from_user.username or 'нет'}")
        await state.clear()

@dp.message(ScreenshotTaskState.waiting_screenshot)
async def screenshot_not_photo(message: types.Message):
    await message.answer("❌ Отправьте фото (скриншот)!")

# ============== АДМИН ПАНЕЛЬ ==============
@dp.message(lambda m: m.text == "👑 Админ панель")
async def admin_panel(message: types.Message, state: FSMContext):
    uid = message.from_user.id
    if uid == ADMIN_ID or is_admin(uid) or is_temp_admin(uid):
        await message.answer("👑 Админ панель", reply_markup=admin_kb)
    else:
        await message.answer("🔐 Введите пароль:")
        await state.set_state(AdminAuth.waiting_password)

@dp.message(AdminAuth.waiting_password)
async def admin_auth(message: types.Message, state: FSMContext):
    correct_password = get_setting('admin_password')
    if message.text == correct_password:
        uid = message.from_user.id
        add_temp_admin(uid)
        await message.answer("✅ Доступ разрешён на 24 часа!", reply_markup=admin_kb)
    else:
        await message.answer("❌ Неверный пароль!")
    await state.clear()

# ============== АДМИН ФУНКЦИИ ==============
@dp.message(lambda m: m.text == "➕ Добавить видео" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_video_start(message: types.Message, state: FSMContext):
    await message.answer("📹 Отправьте видео:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='video', is_vip=0)

@dp.message(lambda m: m.text == "➕ Добавить VIP видео" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_vip_video_start(message: types.Message, state: FSMContext):
    await message.answer("📹 Отправьте VIP видео:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='video', is_vip=1)

@dp.message(lambda m: m.text == "➕ Добавить фото" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_photo_start(message: types.Message, state: FSMContext):
    await message.answer("🖼️ Отправьте фото:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='photo', is_vip=0)

@dp.message(lambda m: m.text == "➕ Добавить VIP фото" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_vip_photo_start(message: types.Message, state: FSMContext):
    await message.answer("🖼️ Отправьте VIP фото:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='photo', is_vip=1)

@dp.message(AddContentState.waiting_file, F.video | F.photo)
async def add_content_file(message: types.Message, state: FSMContext):
    if message.video:
        file_id = message.video.file_id
    else:
        file_id = message.photo[-1].file_id
    data = await state.get_data()
    ctype = data.get('type')
    is_vip = data.get('is_vip')
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO content (type, file_id, is_vip) VALUES (?, ?, ?)", (ctype, file_id, is_vip))
    conn.commit()
    conn.close()
    vip_text = " VIP" if is_vip else ""
    await message.answer(f"✅ {ctype}{vip_text} добавлено!", reply_markup=admin_kb)
    await state.clear()

@dp.message(lambda m: m.text == "💰 Изменить цены" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def change_prices_menu(message: types.Message, state: FSMContext):
    price_10 = get_setting('price_10', as_int=True)
    price_20 = get_setting('price_20', as_int=True)
    price_50 = get_setting('price_50', as_int=True)
    price_100 = get_setting('price_100', as_int=True)
    vip_price = get_setting('vip_price', as_int=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"10 💎 - {price_10} ₽", callback_data="price_10")],
        [InlineKeyboardButton(text=f"20 💎 - {price_20} ₽", callback_data="price_20")],
        [InlineKeyboardButton(text=f"50 💎 - {price_50} ₽", callback_data="price_50")],
        [InlineKeyboardButton(text=f"100 💎 - {price_100} ₽", callback_data="price_100")],
        [InlineKeyboardButton(text=f"VIP - {vip_price} ₽", callback_data="price_vip")]
    ])
    await message.answer("💰 Выберите позицию:", reply_markup=kb)
    await state.set_state(ChangePriceState.waiting_type)

@dp.callback_query(lambda c: c.data.startswith("price_"))
async def change_price_type(callback: types.CallbackQuery, state: FSMContext):
    price_type = callback.data
    await state.update_data(price_type=price_type)
    await callback.message.answer(f"📝 Введите новую цену:")
    await state.set_state(ChangePriceState.waiting_value)
    await callback.answer()

@dp.message(ChangePriceState.waiting_value)
async def change_price_value(message: types.Message, state: FSMContext):
    try:
        new_price = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    data = await state.get_data()
    price_type = data.get('price_type')
    set_setting(price_type, new_price)
    await message.answer(f"✅ Цена обновлена до {new_price} ₽", reply_markup=admin_kb)
    await state.clear()

@dp.message(lambda m: m.text == "💳 Реквизиты" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def card_menu(message: types.Message, state: FSMContext):
    await message.answer(
        f"💳 Текущие реквизиты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"Отправьте новый номер карты:"
    )
    await state.set_state(ChangeCardState.waiting_number)

@dp.message(ChangeCardState.waiting_number)
async def change_card_number(message: types.Message, state: FSMContext):
    card_number = message.text.strip()
    await state.update_data(card_number=card_number)
    await message.answer("📝 Введите владельца карты:")
    await state.set_state(ChangeCardState.waiting_holder)

@dp.message(ChangeCardState.waiting_holder)
async def change_card_holder(message: types.Message, state: FSMContext):
    card_holder = message.text.strip()
    data = await state.get_data()
    card_number = data.get('card_number')
    set_setting('card_number', card_number)
    set_setting('card_holder', card_holder)
    await message.answer(f"✅ Реквизиты обновлены!\nКарта: {card_number}\nВладелец: {card_holder}", reply_markup=admin_kb)
    await state.clear()

@dp.message(lambda m: m.text == "🖼️ Сменить фото" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def change_photo_menu(message: types.Message, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Приветствие", callback_data="photo_welcome")],
        [InlineKeyboardButton(text="💎 Покупка", callback_data="photo_buy")],
        [InlineKeyboardButton(text="⭐ VIP", callback_data="photo_vip")],
        [InlineKeyboardButton(text="🔒 Канал", callback_data="photo_channel")],
        [InlineKeyboardButton(text="❓ Поддержка", callback_data="photo_support")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="photo_profile")]
    ])
    await message.answer("🖼️ Выберите раздел:", reply_markup=kb)
    await state.set_state(ChangePhotoState.waiting_section)

@dp.callback_query(lambda c: c.data.startswith("photo_"))
async def change_photo_section(callback: types.CallbackQuery, state: FSMContext):
    section = callback.data.replace("photo_", "")
    await state.update_data(photo_section=section)
    await callback.message.edit_text(f"🖼️ Отправьте фото:")
    await state.set_state(ChangePhotoState.waiting_photo)
    await callback.answer()

@dp.message(ChangePhotoState.waiting_photo, F.photo)
async def save_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    section = data.get('photo_section')
    photo_id = message.photo[-1].file_id
    set_setting(f'photo_{section}', photo_id)
    await message.answer(f"✅ Фото сохранено!", reply_markup=admin_kb)
    await state.clear()

@dp.message(lambda m: m.text == "🔒 Приватный канал (админ)" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def private_channel_admin(message: types.Message, state: FSMContext):
    current_price = get_setting('private_channel_price', as_int=True)
    current_link = get_setting('private_channel_link') or "не установлена"
    
    requests = get_channel_requests()
    if requests:
        for req_id, user_id, created_at in requests:
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✅ Выдать ссылку", callback_data=f"give_channel_link_{req_id}_{user_id}")]
            ])
            await message.answer(f"📨 ЗАПРОС НА КАНАЛ\n👤 ID: {user_id}\n📅 {created_at[:16]}", reply_markup=kb)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Изменить цену", callback_data="set_channel_price")],
        [InlineKeyboardButton(text="🔗 Изменить ссылку", callback_data="set_channel_link")]
    ])
    await message.answer(
        f"🔒 НАСТРОЙКА ПРИВАТНОГО КАНАЛА\n\n"
        f"💰 Текущая цена: {current_price} ₽\n"
        f"🔗 Ссылка: {current_link}",
        reply_markup=kb
    )

@dp.callback_query(lambda c: c.data.startswith("give_channel_link_"))
async def give_channel_link(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    req_id = int(parts[3])
    user_id = int(parts[4])
    link = get_setting('private_channel_link')
    if link:
        await bot.send_message(user_id, f"🔓 ВАМ ВЫДАН ДОСТУП!\n🔗 Ссылка на приватный канал: {link}\n\n⚠️ Ссылка одноразовая, не передавайте её никому!")
        await callback.message.edit_text(f"✅ Ссылка выдана пользователю {user_id}")
        approve_channel_request(req_id)
    else:
        await callback.message.edit_text("❌ Сначала настройте ссылку на канал!")
    await callback.answer()

@dp.callback_query(lambda c: c.data == "set_channel_price")
async def set_channel_price(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("💰 Введите цену (только число):")
    await state.set_state(AdminPrivateChannelState.waiting_price)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "set_channel_link")
async def set_channel_link(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("🔗 Введите ссылку на приватный канал:")
    await state.set_state(AdminPrivateChannelState.waiting_link)
    await callback.answer()

@dp.message(AdminPrivateChannelState.waiting_price)
async def set_channel_price_value(message: types.Message, state: FSMContext):
    try:
        price = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    set_setting('private_channel_price', price)
    await message.answer(f"✅ Цена установлена: {price} ₽", reply_markup=admin_kb)
    await state.clear()

@dp.message(AdminPrivateChannelState.waiting_link)
async def set_channel_link_value(message: types.Message, state: FSMContext):
    link = message.text.strip()
    set_setting('private_channel_link', link)
    await message.answer(f"✅ Ссылка сохранена!", reply_markup=admin_kb)
    await state.clear()

@dp.message(lambda m: m.text == "💰 Запросы на оплату" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def pending_payments_list(message: types.Message):
    payments = get_pending_payments()
    if not payments:
        await message.answer("💰 Нет запросов")
        return
    for pid, uid, diamonds, created_at in payments:
        if diamonds == 0:
            text = f"🆔 #{pid} | 👤 {uid} | VIP/Канал | 📅 {created_at[:16]}"
        else:
            text = f"🆔 #{pid} | 👤 {uid} | 💎 {diamonds} | 📅 {created_at[:16]}"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_{pid}_{diamonds}")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{pid}")]
        ])
        await message.answer(text, reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("approve_"))
async def approve_payment(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    payment_id = int(parts[1])
    diamonds = int(parts[2])
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await callback.message.answer("❌ Запрос не найден")
        conn.close()
        return
    uid = row[0]
    if diamonds > 0:
        update_diamonds(uid, diamonds)
        await callback.message.edit_text(f"✅ +{diamonds}💎 пользователю {uid}")
        await bot.send_message(uid, f"✅ {diamonds} алмазов зачислены!")
    else:
        await callback.message.edit_text(f"✅ Запрос #{payment_id} подтверждён")
        await bot.send_message(uid, f"✅ Ваш запрос одобрен!")
    c.execute("UPDATE pending_payments SET status = 'approved' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("reject_"))
async def reject_payment(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await callback.message.answer("❌ Запрос не найден")
        conn.close()
        return
    uid = row[0]
    c.execute("UPDATE pending_payments SET status = 'rejected' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    await callback.message.edit_text(f"❌ Запрос #{payment_id} отклонён")
    await bot.send_message(uid, f"❌ Ваш запрос отклонён!")
    await callback.answer()

@dp.message(lambda m: m.text == "👥 Все пользователи" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def all_users(message: types.Message):
    users = get_all_users()
    if not users:
        await message.answer("👥 Нет пользователей")
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    for uid, username, display_name, diamonds, is_banned in users:
        status = "🚫" if is_banned else "✅"
        name = display_name or username or str(uid)
        kb.inline_keyboard.append([
            InlineKeyboardButton(text=f"{status} {name} | 💎{diamonds}", callback_data=f"user_{uid}")
        ])
    await message.answer("👥 Пользователи:", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("user_"))
async def user_actions(callback: types.CallbackQuery):
    uid = int(callback.data.split("_")[1])
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT display_name, username, diamonds, is_banned, vip_until FROM users WHERE user_id = ?", (uid,))
    user = c.fetchone()
    conn.close()
    if not user:
        await callback.answer("❌ Не найден")
        return
    display_name, username, diamonds, is_banned, vip_until = user
    name = display_name or username or str(uid)
    vip_status = "✅" if vip_until and datetime.fromisoformat(vip_until) > datetime.now() else "❌"
    text = f"👤 {name}\n🆔 {uid}\n💎 {diamonds}\n⭐ VIP: {vip_status}\n🚫 Бан: {'Да' if is_banned else 'Нет'}"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Забанить" if not is_banned else "🔓 Разбанить", callback_data=f"ban_{uid}_{0 if is_banned else 1}")],
        [InlineKeyboardButton(text="💎 Выдать алмазы", callback_data=f"give_diamonds_{uid}")],
        [InlineKeyboardButton(text="⭐ Выдать VIP", callback_data=f"give_vip_{uid}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_users")]
    ])
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("ban_"))
async def ban_from_users(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    uid = int(parts[1])
    action = int(parts[2])
    if action == 1:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1 день", callback_data=f"ban_days_{uid}_1")],
            [InlineKeyboardButton(text="7 дней", callback_data=f"ban_days_{uid}_7")],
            [InlineKeyboardButton(text="30 дней", callback_data=f"ban_days_{uid}_30")],
            [InlineKeyboardButton(text="Навсегда", callback_data=f"ban_days_{uid}_0")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"user_{uid}")]
        ])
        await callback.message.edit_text("⏱️ Выберите срок блокировки:", reply_markup=kb)
    else:
        unban_user(uid)
        await callback.message.edit_text(f"✅ Пользователь {uid} разблокирован")
        await bot.send_message(uid, "✅ Вы разблокированы!")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("ban_days_"))
async def ban_with_days(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    uid = int(parts[2])
    days = int(parts[3])
    reason = "Забанен через админ-панель"
    duration_str = ban_user(uid, days, reason)
    await callback.message.edit_text(f"✅ Пользователь {uid} забанен на {duration_str}")
    await bot.send_message(uid, f"❌ **ВЫ ЗАБАНЕНЫ!**\n⏱️ Срок: {duration_str}\n📝 Причина: {reason}\n\n📨 Кнопка для обжалования:", 
                           reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📨 Обжаловать", callback_data="appeal_start")]]))
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("give_diamonds_"))
async def give_diamonds_from_user(callback: types.CallbackQuery, state: FSMContext):
    uid = int(callback.data.split("_")[2])
    await callback.message.answer(f"📝 Введите количество алмазов для {uid}:")
    await state.update_data(give_diamonds_uid=uid)
    await state.set_state(AdminGiveDiamondsState.waiting_input)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("give_vip_"))
async def give_vip_from_user(callback: types.CallbackQuery, state: FSMContext):
    uid = int(callback.data.split("_")[2])
    await callback.message.answer(f"📝 Введите количество дней VIP для {uid}:")
    await state.update_data(give_vip_uid=uid)
    await state.set_state(AdminGiveVipState.waiting_input)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "back_to_users")
async def back_to_users(callback: types.CallbackQuery):
    await all_users(callback.message)

@dp.message(AdminGiveDiamondsState.waiting_input)
async def give_diamonds(message: types.Message, state: FSMContext):
    data = await state.get_data()
    uid = data.get('give_diamonds_uid')
    if not uid:
        parts = message.text.split()
        if len(parts) != 2:
            await message.answer("❌ Формат: id количество")
            return
        try:
            uid = int(parts[0])
            amt = int(parts[1])
        except:
            await message.answer("❌ Ошибка!")
            return
    else:
        try:
            amt = int(message.text.strip())
        except:
            await message.answer("❌ Введите число!")
            return
    update_diamonds(uid, amt)
    await message.answer(f"✅ {uid} +{amt} 💎", reply_markup=admin_kb)
    await bot.send_message(uid, f"💰 Вам начислено {amt} алмазов!")
    await state.clear()

@dp.message(AdminGiveVipState.waiting_input)
async def give_vip(message: types.Message, state: FSMContext):
    data = await state.get_data()
    uid = data.get('give_vip_uid')
    if not uid:
        parts = message.text.split()
        if len(parts) != 2:
            await message.answer("❌ Формат: id дни")
            return
        try:
            uid = int(parts[0])
            days = int(parts[1])
        except:
            await message.answer("❌ Ошибка!")
            return
    else:
        try:
            days = int(message.text.strip())
        except:
            await message.answer("❌ Введите число!")
            return
    set_vip(uid, days)
    await message.answer(f"✅ {uid} VIP на {days} дней", reply_markup=admin_kb)
    await bot.send_message(uid, f"⭐ Вам выдан VIP на {days} дней!")
    await state.clear()

@dp.message(lambda m: m.text == "📨 Рассылка" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def broadcast_start(message: types.Message, state: FSMContext):
    await message.answer("📨 Введите текст (можно с фото):")
    await state.set_state(AdminBroadcastState.waiting_message)

@dp.message(AdminBroadcastState.waiting_message)
async def broadcast_send(message: types.Message, state: FSMContext):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    users = c.fetchall()
    conn.close()
    ok = 0
    if message.photo:
        photo = message.photo[-1].file_id
        cap = message.caption or ""
        for u in users:
            try:
                await bot.send_photo(u[0], photo=photo, caption=f"📢 {cap}")
                ok += 1
                await asyncio.sleep(0.05)
            except:
                pass
    else:
        txt = message.text
        for u in users:
            try:
                await bot.send_message(u[0], f"📢 {txt}")
                ok += 1
                await asyncio.sleep(0.05)
            except:
                pass
    await message.answer(f"✅ Доставлено: {ok}", reply_markup=admin_kb)
    await state.clear()

@dp.message(lambda m: m.text == "🎁 Промокоды (админ)" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def promo_admin_menu(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать промокод", callback_data="create_promo")],
        [InlineKeyboardButton(text="📋 Список промокодов", callback_data="list_promos")]
    ])
    await message.answer("🎁 Управление промокодами", reply_markup=kb)

@dp.callback_query(lambda c: c.data == "create_promo")
async def create_promo_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("📝 Введите код промокода (латиницей, без пробелов):")
    await state.set_state(CreatePromoState.waiting_code)
    await callback.answer()

@dp.message(CreatePromoState.waiting_code)
async def create_promo_code(message: types.Message, state: FSMContext):
    code = message.text.strip().upper()
    await state.update_data(code=code)
    await message.answer("💰 Введите количество алмазов:")
    await state.set_state(CreatePromoState.waiting_diamonds)

@dp.message(CreatePromoState.waiting_diamonds)
async def create_promo_diamonds(message: types.Message, state: FSMContext):
    try:
        diamonds = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    await state.update_data(diamonds=diamonds)
    await message.answer("📊 Введите количество активаций (1-999):")
    await state.set_state(CreatePromoState.waiting_uses)

@dp.message(CreatePromoState.waiting_uses)
async def create_promo_uses(message: types.Message, state: FSMContext):
    try:
        uses = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    await state.update_data(uses=uses)
    await message.answer("📅 Введите срок действия в днях (0 - бессрочно):")
    await state.set_state(CreatePromoState.waiting_days)

@dp.message(CreatePromoState.waiting_days)
async def create_promo_days(message: types.Message, state: FSMContext):
    try:
        days = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    data = await state.get_data()
    code = data.get('code')
    diamonds = data.get('diamonds')
    uses = data.get('uses')
    expires = (datetime.now() + timedelta(days=days)).isoformat() if days > 0 else None
    add_promo_code(code, diamonds, uses, expires)
    await message.answer(f"✅ Промокод {code} создан!\n🎁 +{diamonds}💎 | {uses} активаций | {'бессрочно' if not expires else f'до {expires[:16]}'}")
    await state.clear()

@dp.callback_query(lambda c: c.data == "list_promos")
async def list_promos(callback: types.CallbackQuery):
    promos = get_all_promo_codes()
    if not promos:
        await callback.message.edit_text("📋 Нет промокодов")
        return
    text = "🎁 СПИСОК ПРОМОКОДОВ:\n\n"
    for code, diamonds, uses_left, expires, created_at in promos:
        expires_str = "бессрочно" if not expires else expires[:16]
        text += f"• {code} | +{diamonds}💎 | осталось: {uses_left} | до: {expires_str}\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_promo")]
    ])
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "back_to_promo")
async def back_to_promo(callback: types.CallbackQuery):
    # ИСПРАВЛЕНО: создаем новое сообщение вместо передачи None
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать промокод", callback_data="create_promo")],
        [InlineKeyboardButton(text="📋 Список промокодов", callback_data="list_promos")]
    ])
    await callback.message.edit_text("🎁 Управление промокодами", reply_markup=kb)
    await callback.answer()

@dp.message(lambda m: m.text == "📸 Проверить задания" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def check_tasks(message: types.Message):
    tasks = get_pending_tasks()
    if not tasks:
        await message.answer("📸 Нет заданий на проверку")
        return
    for task_id, user_id, screenshots_json, created_at in tasks:
        screenshots = json.loads(screenshots_json)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выдать 15💎", callback_data=f"approve_task_{task_id}_{user_id}")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_task_{task_id}")]
        ])
        await message.answer(f"📸 ЗАДАНИЕ #{task_id}\n👤 ID: {user_id}\n📅 {created_at[:16]}\n📸 Скриншотов: {len(screenshots)}", reply_markup=kb)
        for i, photo_id in enumerate(screenshots, 1):
            await bot.send_photo(message.from_user.id, photo=photo_id, caption=f"Скриншот {i}/{len(screenshots)}")
            await asyncio.sleep(0.3)

@dp.callback_query(lambda c: c.data.startswith("approve_task_"))
async def approve_task_callback(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    task_id = int(parts[2])
    user_id = int(parts[3])
    update_diamonds(user_id, 15)
    approve_task(task_id)
    await callback.message.edit_text(f"✅ Задание #{task_id} одобрено! Пользователю {user_id} начислено 15💎")
    await bot.send_message(user_id, "✅ Ваше задание проверено и одобрено!\n💰 Вы получили 15 алмазов!")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("reject_task_"))
async def reject_task_callback(callback: types.CallbackQuery):
    task_id = int(callback.data.split("_")[2])
    reject_task(task_id)
    await callback.message.edit_text(f"❌ Задание #{task_id} отклонено")
    await callback.answer()

@dp.message(lambda m: m.text == "📨 Апелляции" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def view_appeals(message: types.Message):
    appeals = get_unread_appeals()
    if not appeals:
        await message.answer("📨 Нет новых апелляций")
        return
    for appeal_id, user_id, appeal_text, created_at in appeals:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Снять бан", callback_data=f"unban_from_appeal_{user_id}")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_appeal_{appeal_id}")]
        ])
        await message.answer(
            f"📨 АПЕЛЛЯЦИЯ\n👤 ID: {user_id}\n📅 {created_at[:16]}\n\n{appeal_text}",
            reply_markup=kb
        )

@dp.callback_query(lambda c: c.data.startswith("unban_from_appeal_"))
async def unban_from_appeal(callback: types.CallbackQuery):
    user_id = int(callback.data.split("_")[3])
    unban_user(user_id)
    await callback.message.edit_text(f"✅ Пользователь {user_id} разбанен!")
    await bot.send_message(user_id, "✅ Апелляция одобрена! Вы разбанены.")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("reject_appeal_"))
async def reject_appeal(callback: types.CallbackQuery):
    appeal_id = int(callback.data.split("_")[2])
    mark_appeal_read(appeal_id)
    await callback.message.edit_text(f"❌ Апелляция отклонена")
    await callback.answer()

@dp.message(lambda m: m.text == "📩 Сообщения" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def support_messages(message: types.Message):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, message, created_at FROM support_messages WHERE is_read=0").fetchall()
    if not rows:
        await message.answer("📩 Нет новых сообщений")
        conn.close()
        return
    for msg_id, uid, msg, date in rows:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Ответить", callback_data=f"reply_to_{uid}")]
        ])
        await message.answer(f"📨 От {uid}\n📅 {date}\n\n{msg}", reply_markup=kb)
        c.execute("UPDATE support_messages SET is_read=1 WHERE id=?", (msg_id,))
    conn.commit()
    conn.close()

@dp.callback_query(lambda c: c.data.startswith("reply_to_"))
async def reply_to_support(callback: types.CallbackQuery, state: FSMContext):
    user_id = int(callback.data.split("_")[2])
    await state.update_data(reply_user_id=user_id)
    await callback.message.answer(f"📝 Введите ответ для пользователя {user_id}:")
    await state.set_state(AdminReplyState.waiting_reply)  # ИСПРАВЛЕНО: используем отдельное состояние
    await callback.answer()

# НОВЫЙ ХЕНДЛЕР ДЛЯ ОТВЕТОВ АДМИНА
@dp.message(AdminReplyState.waiting_reply)
async def send_admin_reply(message: types.Message, state: FSMContext):
    data = await state.get_data()
    user_id = data.get('reply_user_id')
    if not user_id:
        await message.answer("❌ Ошибка: не найден пользователь для ответа")
        await state.clear()
        return
    reply_text = message.text
    await bot.send_message(user_id, f"📨 Ответ от администратора:\n{reply_text}")
    await message.answer(f"✅ Ответ отправлен пользователю {user_id}")
    await state.clear()

@dp.message(lambda m: m.text == "📊 Статистика" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def stats(message: types.Message):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    videos = c.execute("SELECT COUNT(*) FROM content WHERE type='video'").fetchone()[0]
    photos = c.execute("SELECT COUNT(*) FROM content WHERE type='photo'").fetchone()[0]
    pending = c.execute("SELECT COUNT(*) FROM pending_payments WHERE status='pending'").fetchone()[0]
    vip_users = c.execute("SELECT COUNT(*) FROM users WHERE vip_until > datetime('now')").fetchone()[0]
    promos = c.execute("SELECT COUNT(*) FROM promo_codes").fetchone()[0]
    conn.close()
    await message.answer(
        f"📊 СТАТИСТИКА\n\n"
        f"👥 Пользователей: {users}\n"
        f"🎥 Видео: {videos}\n"
        f"🖼️ Фото: {photos}\n"
        f"⭐ VIP: {vip_users}\n"
        f"💰 Запросов: {pending}\n"
        f"🎁 Промокодов: {promos}"
    )

@dp.message(lambda m: m.text == "👑 Управление админами" and (m.from_user.id == ADMIN_ID or is_admin(m.from_user.id)))
async def manage_admins(message: types.Message):
    admins = get_all_admins()
    text = "👑 **СПИСОК АДМИНОВ:**\n\n"
    for uid in admins:
        if uid == ADMIN_ID:
            text += f"✅ {uid} (ГЛАВНЫЙ - нельзя удалить)\n"
        else:
            try:
                user = await bot.get_chat(uid)
                name = user.username or user.first_name or str(uid)
            except:
                name = str(uid)
            text += f"• {uid} (@{name if name != str(uid) else ''})\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить админа", callback_data="add_admin")],
        [InlineKeyboardButton(text="❌ Удалить админа", callback_data="remove_admin")],
        [InlineKeyboardButton(text="🔑 Сменить пароль", callback_data="change_password")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_admin_panel")]
    ])
    await message.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(lambda c: c.data == "add_admin")
async def add_admin_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("📝 Введите ID пользователя, которого хотите сделать админом:")
    await state.set_state(AddAdminState.waiting_id)
    await callback.answer()

@dp.message(AddAdminState.waiting_id)
async def add_admin_id(message: types.Message, state: FSMContext):
    try:
        user_id = int(message.text.strip())
    except:
        await message.answer("❌ Введите число (ID пользователя)!")
        return
    if add_admin(user_id):
        await message.answer(f"✅ Пользователь {user_id} добавлен в админы!")
        try:
            await bot.send_message(user_id, "👑 Вам выданы права администратора в боте!")
        except:
            pass
    else:
        await message.answer("❌ Нельзя добавить главного админа!")
    await state.clear()
    await manage_admins(message)

@dp.callback_query(lambda c: c.data == "remove_admin")
async def remove_admin_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("📝 Введите ID админа, которого хотите удалить:")
    await state.set_state(RemoveAdminState.waiting_id)
    await callback.answer()

@dp.message(RemoveAdminState.waiting_id)
async def remove_admin_id(message: types.Message, state: FSMContext):
    try:
        user_id = int(message.text.strip())
    except:
        await message.answer("❌ Введите число (ID пользователя)!")
        return
    if remove_admin(user_id):
        await message.answer(f"✅ Пользователь {user_id} удалён из админов!")
        try:
            await bot.send_message(user_id, "❌ Ваши права администратора отозваны!")
        except:
            pass
    else:
        await message.answer("❌ Нельзя удалить главного админа!")
    await state.clear()
    await manage_admins(message)

@dp.callback_query(lambda c: c.data == "change_password")
async def change_password_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("🔑 Введите новый пароль для входа в админку:")
    await state.set_state(ChangePasswordState.waiting_new_password)
    await callback.answer()

@dp.message(ChangePasswordState.waiting_new_password)
async def change_password_value(message: types.Message, state: FSMContext):
    new_password = message.text.strip()
    if len(new_password) < 4:
        await message.answer("❌ Пароль должен быть не менее 4 символов!")
        return
    set_setting('admin_password', new_password)
    await message.answer(f"✅ Пароль успешно изменён на: `{new_password}`", parse_mode="Markdown")
    await state.clear()
    await manage_admins(message)

@dp.callback_query(lambda c: c.data == "back_to_admin_panel")
async def back_to_admin_panel(callback: types.CallbackQuery):
    await callback.message.edit_text("👑 Админ панель", reply_markup=admin_kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "appeal_start")
async def appeal_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.answer("📨 Напишите текст обжалования:")
    await state.update_data(appeal_user_id=callback.from_user.id)
    await state.set_state(AdminBanState.waiting_appeal)

@dp.message(AdminBanState.waiting_appeal)
async def appeal_text(message: types.Message, state: FSMContext):
    uid = message.from_user.id
    appeal_msg = message.text.strip()
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO appeals (user_id, message) VALUES (?, ?)", (uid, appeal_msg))
    conn.commit()
    conn.close()
    await message.answer("✅ Обжалование отправлено!")
    await bot.send_message(ADMIN_ID, f"📨 АПЕЛЛЯЦИЯ\n👤 {uid}\n📝 {appeal_msg}")
    await state.clear()

@dp.message(Command("ban"))
async def ban_command(message: types.Message):
    if message.from_user.id != ADMIN_ID and not is_admin(message.from_user.id) and not is_temp_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("❌ Формат: /ban ID [срок] причина")
        return
    try:
        user_id = int(parts[1])
    except:
        await message.answer("❌ ID должен быть числом!")
        return
    duration = 0
    reason = "Без причины"
    if len(parts) == 3:
        if parts[2][0].isdigit():
            duration = int(parts[2][0])
            reason = parts[2][1:].strip() if len(parts[2]) > 1 else "Без причины"
        else:
            reason = parts[2]
    if duration == 1:
        duration_str = "1 день"
    elif duration == 7:
        duration_str = "7 дней"
    elif duration == 30:
        duration_str = "30 дней"
    else:
        duration = 0
        duration_str = "навсегда"
    duration_str = ban_user(user_id, duration, reason)
    await message.answer(f"✅ Пользователь {user_id} забанен на {duration_str}\n📝 Причина: {reason}")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📨 Обжаловать", callback_data="appeal_start")]])
    await bot.send_message(user_id, f"❌ ВЫ ЗАБАНЕНЫ!\n⏱️ Срок: {duration_str}\n📝 Причина: {reason}\n\n📨 Кнопка для обжалования:", reply_markup=kb)

@dp.message(Command("unban"))
async def unban_command(message: types.Message):
    if message.from_user.id != ADMIN_ID and not is_admin(message.from_user.id) and not is_temp_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("❌ Формат: /unban ID")
        return
    try:
        user_id = int(parts[1])
    except:
        await message.answer("❌ ID должен быть числом!")
        return
    unban_user(user_id)
    await message.answer(f"✅ Пользователь {user_id} разблокирован")
    await bot.send_message(user_id, f"✅ Вы разблокированы!")

@dp.message(Command("logout"))
async def logout_admin(message: types.Message):
    uid = message.from_user.id
    if is_temp_admin(uid):
        remove_temp_admin(uid)
        await message.answer("✅ Вы вышли из админ-панели!", reply_markup=main_kb)
    else:
        await message.answer("❌ У вас нет активной админ-сессии!")

# ============== ЗАПУСК ==============
async def main():
    print("🚀 БОТ ЗАПУЩЕН!")
    print(f"👑 Главный админ: {ADMIN_ID}")
    print(f"🔐 Пароль админки: {get_setting('admin_password')}")
    print(f"📢 Канал: @{REQUIRED_CHANNEL}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
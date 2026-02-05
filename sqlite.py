import os
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.constants import DiceEmoji
from telegram.ext import (
    Application, ContextTypes, CallbackQueryHandler, CommandHandler,
    ConversationHandler, MessageHandler, filters
)
from dotenv import load_dotenv

load_dotenv()

# Загружаем данные из .env
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

# Путь к базе данных
BASE_DIR = r"D:\koopteh"
DB_NAME = "k.db"

if not os.path.exists(BASE_DIR):
    os.makedirs(BASE_DIR, exist_ok=True)

# Инициализация БД
db_path = os.path.join(BASE_DIR, DB_NAME)
db_conn = sqlite3.connect(db_path, check_same_thread=False)
db_cursor = db_conn.cursor()

db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tg_id INTEGER UNIQUE,
        full_name TEXT,
        username TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
''')
db_conn.commit()

# Состояния
STATE_NAME, STATE_USER = range(2)

# ФУНКЦИЯ МЕНЮ (вынесена отдельно)
def get_main_menu(user_id):
    buttons = [[InlineKeyboardButton("📝 Регистрация", callback_data='reg_user')]]
    if user_id == ADMIN_ID:
        buttons.append([InlineKeyboardButton("📊 Список всех", callback_data='list_all')])   
    else:
        buttons.append([InlineKeyboardButton("⚙️ Изменить профиль", callback_data='update_me')])
    return InlineKeyboardMarkup(buttons)

# КОМАНДА START
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    await update.message.reply_text(
        "Привет! Я бот регистрации. Выбери действие:", 
        reply_markup=get_main_menu(user_id)
    )

# ОБРАБОТКА КНОПОК
async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    await query.answer()

    if query.data == 'reg_user':
        db_cursor.execute("SELECT 1 FROM members WHERE tg_id = ?", (uid,))
        if db_cursor.fetchone():
            await query.edit_message_text("Вы уже в базе!", reply_markup=get_main_menu(uid))
            return

        db_cursor.execute("INSERT INTO members (tg_id, full_name, username) VALUES (?, ?, ?)", 
                         (uid, query.from_user.first_name, query.from_user.username))
        db_conn.commit()
        await query.edit_message_text("✅ Регистрация успешна!", reply_markup=get_main_menu(uid))
            
    elif query.data == 'list_all':
        if uid != ADMIN_ID: return
        db_cursor.execute("SELECT tg_id, full_name, username FROM members")
        users = db_cursor.fetchall()
        msg = "📋 Пользователи:\n" + "\n".join([f"• {u[1]} (@{u[2]})" for u in users])
        await query.edit_message_text(msg[:4000], reply_markup=get_main_menu(uid))

    elif query.data == 'update_me':
        db_cursor.execute("SELECT 1 FROM members WHERE tg_id = ?", (uid,))
        if not db_cursor.fetchone():
            await query.edit_message_text("Сначала зарегайся!", reply_markup=get_main_menu(uid))
            return ConversationHandler.END
            
        await query.edit_message_text("Введите новое ФИО:")
        return STATE_NAME

# ДИАЛОГ ИЗМЕНЕНИЯ
async def process_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['tmp_name'] = update.message.text
    await update.message.reply_text("Введите новый ник (без @):")
    return STATE_USER

async def process_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    new_nick = update.message.text.lstrip('@')
    new_name = context.user_data.get('tmp_name')
    uid = update.message.from_user.id

    db_cursor.execute("UPDATE members SET full_name = ?, username = ? WHERE tg_id = ?", 
                     (new_name, new_nick, uid))
    db_conn.commit()
    
    await update.message.reply_text("✨ Готово!", reply_markup=get_main_menu(uid))
    return ConversationHandler.END

async def post_init(application: Application):
    """Эта функция настраивает синюю кнопку меню при запуске"""
    await application.bot.set_my_commands([
        BotCommand("start", "Показать меню"),
        BotCommand("help", "Помощь")
    ])

def main():
    application = (
    Application.builder()
    .token(TOKEN)
    .proxy_url("http://proxy.server:3128") # Прокси для PythonAnywhere
    .get_updates_proxy_url("http://proxy.server:3128")
    .post_init(post_init)
    .build()
)

    edit_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(handle_buttons, pattern='^update_me$')],
        states={
            STATE_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_name)],
            STATE_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_user)],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False
    )

    application.add_handler(edit_conv)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(handle_buttons))

    print("🚀 Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()

"""
Пример кода для добавления кнопки Mini App в Telegram бота.
Скопируйте этот код в ваш бот.
"""

from telebot import types

# Замените на ваш ngrok URL
MINIAPP_URL = "https://YOUR_NGROK_URL.ngrok-free.app"


def create_miniapp_keyboard():
    """Создание клавиатуры с кнопкой Mini App."""
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton(
        text="📋 Просмотр сообщений",
        web_app=types.WebAppInfo(url=MINIAPP_URL)
    ))
    return keyboard


# Пример использования в обработчике команды
@bot.message_handler(commands=['messages'])
def show_messages_command(message):
    """Показать кнопку для открытия Mini App."""
    bot.reply_to(
        message,
        "Нажмите на кнопку ниже, чтобы открыть список непроанализированных сообщений:",
        reply_markup=create_miniapp_keyboard()
    )


# Или добавить кнопку в меню бота через @BotFather:
# 1. Откройте @BotFather
# 2. Отправьте /mybots
# 3. Выберите вашего бота
# 4. Bot Settings → Menu Button → Configure menu button
# 5. Отправьте текст кнопки: "Просмотр сообщений"
# 6. Отправьте URL: https://YOUR_NGROK_URL.ngrok-free.app


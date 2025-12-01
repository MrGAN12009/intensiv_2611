"""
Основной Telegram бот для управления системой сбора и анализа сообщений.
"""

import telebot
import os
import logging
import sys
from pathlib import Path
from typing import Optional, Dict
from dotenv import load_dotenv

# Добавляем текущую директорию в путь для импортов
sys.path.insert(0, str(Path(__file__).parent))

try:
    from .db import Database
    from .gigachat_client import GigaChatClient
except ImportError:
    # Если относительные импорты не работают (прямой запуск)
    from db import Database
    from gigachat_client import GigaChatClient

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
log_dir = Path(__file__).parent
log_file = log_dir / 'bot.log'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Получение токена бота
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN должен быть установлен в переменных окружения или .env файле")

# Создание экземпляра бота
bot = telebot.TeleBot(BOT_TOKEN)

# Глобальные переменные
db = Database()

# Инициализация GigaChat клиента из .env
try:
    gigachat_client = GigaChatClient()
    logger.info("GigaChat клиент успешно инициализирован из .env")
except Exception as e:
    logger.warning(f"Не удалось инициализировать GigaChat клиент: {e}")
    logger.warning("Используйте /setup_gigachat для настройки вручную")
    gigachat_client = None

# Состояния пользователей для ввода данных
user_states: Dict[int, Dict] = {}


@bot.message_handler(commands=['start'])
def start_command(message):
    """Обработчик команды /start."""
    welcome_text = (
        "👋 Привет! Я бот для сбора и анализа сообщений из Telegram.\n\n"
        "Доступные команды:\n"
        "/setup_gigachat - Настроить GigaChat для анализа\n"
        "/status - Проверить статус системы\n"
        "/summ - Получить выжимку по новым сообщениям\n"
        "/help - Показать справку\n\n"
        "ℹ️ Telethon запускается отдельным скриптом (telethon/main.py)"
    )
    bot.reply_to(message, welcome_text)
    logger.info(f"Пользователь {message.from_user.id} запустил бота")


@bot.message_handler(commands=['help'])
def help_command(message):
    """Обработчик команды /help."""
    help_text = (
        "📚 Справка по командам:\n\n"
        "/setup_gigachat - Настройка GigaChat\n"
        "   Позволяет ввести CLIENT_ID и CLIENT_SECRET\n"
        "   для работы с API анализа текста\n"
        "   (по умолчанию берется из .env файла)\n\n"
        "/status - Показывает текущий статус:\n"
        "   - Настроен ли GigaChat\n"
        "   - Количество сообщений в базе\n\n"
        "/summ - Генерирует краткую выжимку по новым\n"
        "   непроанализированным сообщениям из базы данных\n\n"
        "ℹ️ Telethon запускается отдельным скриптом:\n"
        "   python telethon/main.py"
    )
    bot.reply_to(message, help_text)


@bot.message_handler(commands=['setup_gigachat'])
def setup_gigachat_command(message):
    """Обработчик команды /setup_gigachat."""
    user_id = message.from_user.id
    user_states[user_id] = {'step': 'gigachat_client_id', 'data': {}}
    
    bot.reply_to(
        message,
        "🤖 Настройка GigaChat\n\n"
        "Введите CLIENT_ID:"
    )
    logger.info(f"Пользователь {user_id} начал настройку GigaChat")


@bot.message_handler(commands=['status'])
def status_command(message):
    """Обработчик команды /status."""
    gigachat_status = "✅ Настроен" if gigachat_client else "❌ Не настроен"
    
    total_messages = db.get_message_count()
    unanalyzed_messages = db.get_message_count(analyzed=False)
    analyzed_messages = db.get_message_count(analyzed=True)
    
    status_text = (
        "📊 Статус системы:\n\n"
        f"GigaChat: {gigachat_status}\n\n"
        f"Всего сообщений: {total_messages}\n"
        f"Непроанализированных: {unanalyzed_messages}\n"
        f"Проанализированных: {analyzed_messages}\n\n"
        "ℹ️ Telethon запускается отдельным скриптом"
    )
    
    bot.reply_to(message, status_text)


@bot.message_handler(commands=['summ'])
def summ_command(message):
    """Обработчик команды /summ - генерация выжимки."""
    global gigachat_client
    
    if not gigachat_client:
        bot.reply_to(
            message,
            "❌ GigaChat не настроен. Используйте /setup_gigachat для настройки.\n"
            "Или добавьте CLIENT_ID и CLIENT_SECRET в .env файл."
        )
        return
    
    # Получаем непроанализированные сообщения
    unanalyzed = db.get_unanalyzed_messages(limit=100)  # Берем последние 100
    
    if not unanalyzed:
        bot.reply_to(message, "📭 Нет новых непроанализированных сообщений.")
        return
    
    bot.reply_to(message, "⏳ Генерирую выжимку... Это может занять некоторое время.")
    
    try:
        # Формируем текст из сообщений
        messages_text = []
        message_ids = []
        
        for msg_id, chat_id, sender, text, date in unanalyzed:
            messages_text.append(f"[{date}] {sender}: {text}")
            message_ids.append(msg_id)
        
        combined_text = "\n".join(messages_text)
        
        # Генерируем выжимку
        summary = gigachat_client.generate_summary(combined_text)
        
        # Отмечаем сообщения как проанализированные
        db.mark_as_analyzed(message_ids)
        
        # Отправляем результат
        result_text = f"📝 Выжимка по {len(message_ids)} сообщениям:\n\n{summary}"
        
        # Разбиваем на части, если слишком длинное
        if len(result_text) > 4096:
            parts = [result_text[i:i+4096] for i in range(0, len(result_text), 4096)]
            for part in parts:
                bot.send_message(message.chat.id, part)
        else:
            bot.reply_to(message, result_text)
        
        logger.info(f"Выжимка сгенерирована для {len(message_ids)} сообщений")
        
    except Exception as e:
        error_msg = f"❌ Ошибка при генерации выжимки: {str(e)}"
        bot.reply_to(message, error_msg)
        logger.error(f"Ошибка при генерации выжимки: {e}")


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    """Обработчик всех остальных сообщений - для ввода данных настройки."""
    global gigachat_client
    user_id = message.from_user.id
    
    if user_id not in user_states:
        bot.reply_to(message, "Не понимаю. Используйте /help для справки.")
        return
    
    state = user_states[user_id]
    step = state['step']
    data = state['data']
    text = message.text.strip()
    
    if step == 'gigachat_client_id':
        data['client_id'] = text
        state['step'] = 'gigachat_client_secret'
        bot.reply_to(message, "✅ CLIENT_ID сохранен.\n\nВведите CLIENT_SECRET:")
    
    elif step == 'gigachat_client_secret':
        data['client_secret'] = text
        gigachat_client = GigaChatClient(data['client_id'], data['client_secret'])
        del user_states[user_id]
        bot.reply_to(message, "✅ GigaChat настроен успешно! Теперь можно использовать /summ для генерации выжимок.")
        logger.info(f"GigaChat настроен пользователем {user_id}")


def main():
    """Основная функция для запуска бота."""
    try:
        print("\n" + "="*60)
        print("ЗАПУСК TELEGRAM BOT")
        print("="*60)
        
        if gigachat_client:
            print("✅ GigaChat клиент готов к работе")
        else:
            print("⚠️ GigaChat не настроен. Используйте /setup_gigachat для настройки")
            print("   Или добавьте CLIENT_ID и CLIENT_SECRET в .env файл")
        
        print("\n" + "="*60)
        print("БОТ ЗАПУЩЕН")
        print("="*60)
        print("ℹ️ Telethon запускается отдельным скриптом: python telethon/main.py")
        print("Нажмите Ctrl+C для остановки.\n")
        
        logger.info("Запуск бота...")
        logger.info("Бот готов к работе! Нажмите Ctrl+C для остановки.")
        
        # Запуск бота в режиме polling
        bot.polling(none_stop=True, interval=0)
        
    except KeyboardInterrupt:
        print("\n\nОстановка бота...")
        logger.info("Остановка бота...")
        db.close()
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        raise


if __name__ == '__main__':
    main()


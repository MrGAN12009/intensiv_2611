"""
Основной скрипт для запуска сбора сообщений из Telegram.
Работает 24/7, собирая все входящие сообщения и сохраняя их в БД.
"""

import asyncio
import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Добавляем текущую директорию в путь для импортов
sys.path.insert(0, str(Path(__file__).parent))

try:
    from .client import TelethonMessageCollector
    from .db import Database
except ImportError:
    # Если относительные импорты не работают (прямой запуск)
    from client import TelethonMessageCollector
    from db import Database

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
log_dir = Path(__file__).parent
log_file = log_dir / 'telethon.log'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def check_session_file(session_name: str = 'telethon_session') -> bool:
    """
    Проверка наличия файла сессии.
    
    Args:
        session_name: Имя файла сессии (без расширения)
        
    Returns:
        bool: True если файл сессии существует
    """
    session_path = Path(__file__).parent / f"{session_name}.session"
    return session_path.exists()


async def authorize_client(collector: TelethonMessageCollector):
    """
    Авторизация клиента через консоль.
    
    Args:
        collector: Экземпляр TelethonMessageCollector
    """
    print("\n" + "="*60)
    print("АВТОРИЗАЦИЯ В TELEGRAM")
    print("="*60)
    print("Получите API_ID и API_HASH на https://my.telegram.org/apps\n")
    
    try:
        api_id = os.getenv('TELEGRAM_API_ID')
        api_hash = os.getenv('TELEGRAM_API_HASH')
        
        if not api_id or not api_hash:
            api_id = input("API_ID: ").strip()
            api_hash = input("API_HASH: ").strip()
        
        # Валидация номера телефона
        while True:
            phone = input("Номер телефона (в международном формате, например +79991234567): ").strip()
            if phone.startswith('+') and phone[1:].isdigit() and len(phone) >= 10:
                break
            else:
                print("❌ Неверный формат номера. Используйте формат: +79991234567")
        
        # Запрашиваем код
        print("\n📱 Отправляю запрос на код...")
        await collector.client.connect()
        
        if not await collector.client.is_user_authorized():
            await collector.client.send_code_request(phone)
            print("✅ Код отправлен! Проверьте Telegram приложение.")
            code = input("Введите код подтверждения из Telegram: ").strip()
            
            try:
                await collector.client.sign_in(phone, code)
            except SessionPasswordNeededError:
                password = input("Введите пароль двухфакторной аутентификации: ").strip()
                await collector.client.sign_in(password=password)
        
        if await collector.client.is_user_authorized():
            print("✅ Авторизация успешна!")
            await collector.client.disconnect()
            return True
        else:
            print("❌ Не удалось авторизоваться.")
            return False
            
    except Exception as e:
        logger.error(f"Ошибка при авторизации: {e}", exc_info=True)
        print(f"❌ Ошибка при авторизации: {e}")
        return False


async def main():
    """Основная функция для запуска сбора сообщений."""
    print("\n" + "="*60)
    print("TELEGRAM MESSAGE COLLECTOR")
    print("Сбор сообщений 24/7")
    print("="*60 + "\n")
    
    # Получаем учетные данные из переменных окружения или запрашиваем
    api_id = os.getenv('TELEGRAM_API_ID')
    api_hash = os.getenv('TELEGRAM_API_HASH')
    
    if not api_id or not api_hash:
        print("⚠️  Переменные окружения TELEGRAM_API_ID и TELEGRAM_API_HASH не найдены.")
        print("Создайте файл .env или введите данные вручную.\n")
        api_id = input("API_ID: ").strip()
        api_hash = input("API_HASH: ").strip()
    
    try:
        api_id = int(api_id)
    except ValueError:
        logger.error("API_ID должен быть числом")
        print("❌ API_ID должен быть числом")
        return
    
    # Инициализация базы данных
    db = Database()
    
    # Инициализация клиента
    collector = TelethonMessageCollector(api_id, api_hash, db=db)
    
    # Проверяем наличие файла сессии
    session_exists = check_session_file()
    
    if session_exists:
        logger.info("Найдена сохраненная сессия Telethon")
        print("✅ Найдена сохраненная сессия Telethon")
        
        # Пытаемся подключиться с существующей сессией
        try:
            await collector.client.connect()
            if await collector.client.is_user_authorized():
                logger.info("Сессия действительна, используем существующую авторизацию")
                print("✅ Сессия действительна!")
                await collector.client.disconnect()
            else:
                logger.warning("Сессия недействительна, требуется авторизация")
                print("⚠️  Сессия недействительна, требуется авторизация")
                if not await authorize_client(collector):
                    return
        except Exception as e:
            logger.error(f"Ошибка при проверке сессии: {e}")
            print(f"⚠️  Ошибка при проверке сессии: {e}")
            if not await authorize_client(collector):
                return
    else:
        logger.info("Файл сессии не найден, требуется авторизация")
        print("⚠️  Файл сессии не найден, требуется авторизация")
        if not await authorize_client(collector):
            return
    
    # Запускаем сбор сообщений
    try:
        print("\n" + "="*60)
        print("🚀 ЗАПУСК СБОРА СООБЩЕНИЙ")
        print("="*60)
        print("Сервис работает 24/7 и собирает все входящие сообщения.")
        print("Нажмите Ctrl+C для остановки.\n")
        
        await collector.start_collecting()
        
    except KeyboardInterrupt:
        logger.info("Получен сигнал остановки от пользователя")
        print("\n\n⏹️  Остановка сбора сообщений...")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        print(f"\n❌ Критическая ошибка: {e}")
    finally:
        await collector.disconnect()
        db.close()
        logger.info("Сервис остановлен")
        print("✅ Сервис остановлен")


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 До свидания!")
    except Exception as e:
        logger.error(f"Необработанная ошибка: {e}", exc_info=True)
        print(f"\n❌ Необработанная ошибка: {e}")


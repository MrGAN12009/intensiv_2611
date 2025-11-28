"""
Модуль для планирования и отправки уведомлений с выжимками сообщений.
"""

import threading
import schedule
import time
import logging
from datetime import datetime
from typing import Optional
import requests

from db import Database
from gigachat_client import GigaChatClient

logger = logging.getLogger(__name__)


class NotificationScheduler:
    """Класс для планирования и отправки уведомлений."""
    
    def __init__(self, db: Database, bot_token: Optional[str] = None):
        """
        Инициализация планировщика уведомлений.
        
        Args:
            db: Экземпляр базы данных
            bot_token: Токен Telegram бота для отправки уведомлений
        """
        self.db = db
        self.bot_token = bot_token
        self.scheduler_thread: Optional[threading.Thread] = None
        self.running = False
        self.gigachat_client: Optional[GigaChatClient] = None
        
        # Инициализируем GigaChat клиент, если доступен
        try:
            self.gigachat_client = GigaChatClient()
            logger.info("GigaChat клиент инициализирован для уведомлений")
        except Exception as e:
            logger.warning(f"Не удалось инициализировать GigaChat клиент: {e}")
    
    def _get_chat_id_from_username(self, token: str, username: str) -> Optional[str]:
        """
        Получить числовой chat_id из username через getUpdates.
        
        Args:
            token: Токен бота
            username: Username пользователя (без @)
            
        Returns:
            Optional[str]: Числовой chat_id или None
        """
        try:
            # Получаем последние обновления от бота (до 100 последних сообщений)
            url = f"https://api.telegram.org/bot{token}/getUpdates?limit=100"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                updates_count = len(data.get('result', []))
                logger.info(f"Получено {updates_count} обновлений от бота для поиска username {username}")
                
                if data.get('ok') and data.get('result'):
                    # Ищем пользователя с нужным username в обновлениях (идем с конца - самые свежие)
                    for update in reversed(data['result']):
                        if 'message' in update:
                            message = update['message']
                            if 'from' in message:
                                user = message['from']
                                user_username = user.get('username', '').lower()
                                # Проверяем совпадение username (без учета регистра)
                                if user_username == username.lower():
                                    # Используем chat.id из сообщения (это ID чата с ботом) - это правильный ID для отправки
                                    if 'chat' in message and message['chat'].get('id'):
                                        chat_id = str(message['chat']['id'])
                                        logger.info(f"✅ Найден chat_id {chat_id} для username {username} из chat.id сообщения")
                                        return chat_id
                                    # Если chat.id нет, используем ID отправителя
                                    if user.get('id'):
                                        chat_id = str(user.get('id'))
                                        logger.info(f"✅ Найден chat_id {chat_id} для username {username} из ID отправителя")
                                        return chat_id
                    logger.warning(f"Username {username} не найден в {updates_count} обновлениях бота")
            
            # Пробуем через getChat
            get_chat_url = f"https://api.telegram.org/bot{token}/getChat"
            chat_response = requests.post(get_chat_url, json={"chat_id": f"@{username}"}, timeout=10)
            if chat_response.status_code == 200:
                chat_data = chat_response.json()
                if chat_data.get('ok') and chat_data.get('result'):
                    chat_id = str(chat_data['result'].get('id'))
                    logger.info(f"Найден chat_id {chat_id} через getChat для @{username}")
                    return chat_id
            
            logger.warning(f"Не удалось найти chat_id для username {username} через getChat")
            return None
        except Exception as e:
            logger.error(f"Ошибка при получении chat_id из username: {e}", exc_info=True)
            return None
    
    def send_telegram_notification(self, chat_id: str, text: str) -> bool:
        """
        Отправить уведомление через Telegram бота.
        
        Args:
            chat_id: ID чата для отправки (может быть числовым ID или username)
            text: Текст уведомления
            
        Returns:
            bool: True если успешно отправлено
        """
        # Получаем токен из БД или используем сохраненный
        token = self.bot_token
        if not token:
            # Пробуем получить из БД
            settings = self.db.get_notification_settings()
            if settings and settings.get('bot_token'):
                token = settings['bot_token']
                self.bot_token = token  # Сохраняем для будущего использования
        
        if not token:
            logger.warning("Токен бота не установлен, уведомление не отправлено")
            return False
        
        # Логируем полученный chat_id
        logger.info(f"📥 [send_telegram_notification] Получен chat_id: '{chat_id}' (тип: {type(chat_id).__name__})")
        
        # Обрабатываем chat_id - убираем пробелы и @
        processed_chat_id = str(chat_id).strip()  # Явно преобразуем в строку
        if processed_chat_id.startswith('@'):
            processed_chat_id = processed_chat_id[1:]
        
        # Проверяем, что это числовой ID (обязательное требование)
        if not processed_chat_id.isdigit():
            logger.error(f"❌ Chat ID должен быть числом! Получено: {chat_id} (после обработки: {processed_chat_id})")
            logger.error(f"Используйте числовой ID из @userinfobot, а не username!")
            return False
        
        logger.info(f"✅ [send_telegram_notification] Chat ID валиден: {processed_chat_id}")
        
        try:
            # Формируем URL с chat_id в параметрах запроса (как в примере)
            url = f"https://api.telegram.org/bot{token}/sendMessage?chat_id={processed_chat_id}"
            logger.info(f"📤 Отправка уведомления в чат {processed_chat_id} (числовой ID)...")
            logger.info(f"🔗 URL: {url}")
            
            # Отправляем POST запрос с данными в формате form-data (data=, а не json=)
            payload = {
                "text": text,
                "parse_mode": "HTML"  # Можно добавить для форматирования
            }
            logger.info(f"📦 Payload: {payload}")
            response = requests.post(url, data=payload, timeout=10)
            logger.info(f"📡 Response status: {response.status_code}")
            logger.info(f"📡 Response text: {response.text[:200] if response.text else 'No response'}")
            
            if response.status_code == 200:
                logger.info(f"✅ Уведомление успешно отправлено в чат")
                return True
            else:
                error_data = response.json() if response.text else {}
                error_desc = error_data.get('description', 'Unknown error')
                logger.error(f"❌ Ошибка отправки уведомления: {response.status_code} - {error_desc}")
                
                if "chat not found" in error_desc.lower():
                    logger.error(f"Чат не найден. Убедитесь, что:")
                    logger.error(f"1. Вы начали диалог с ботом (написали /start)")
                    logger.error(f"2. Используете правильный числовой ID (не username)")
                    logger.error(f"3. Бот имеет права на отправку сообщений")
                
                return False
        except ValueError as e:
            logger.error(f"Ошибка: chat_id должен быть числом или валидным username. Получено: {chat_id}")
            return False
        except Exception as e:
            logger.error(f"Ошибка при отправке уведомления: {e}", exc_info=True)
            return False
    
    def generate_summary_and_send(self):
        """Сгенерировать выжимку по непроанализированным сообщениям и отправить уведомление."""
        try:
            logger.info("Запуск генерации выжимки для уведомления...")
            
            # Получаем непроанализированные сообщения
            messages = self.db.get_unanalyzed_messages(limit=100)  # Берем последние 100
            
            if not messages:
                logger.info("Нет непроанализированных сообщений для уведомления")
                return
            
            # Формируем текст из сообщений
            text_parts = []
            for msg_id, chat_id, sender, text, date in messages[:50]:  # Берем первые 50 для выжимки
                text_parts.append(f"[{sender}]: {text}")
            
            combined_text = "\n".join(text_parts)
            
            if not combined_text.strip():
                logger.warning("Текст для выжимки пуст")
                return
            
            # Генерируем выжимку через GigaChat
            if not self.gigachat_client:
                logger.error("GigaChat клиент не доступен, уведомление не отправлено")
                return
            
            summary = self.gigachat_client.generate_summary(combined_text)
            
            # Получаем настройки уведомлений
            settings = self.db.get_notification_settings()
            if not settings or not settings.get('enabled') or not settings.get('bot_chat_id'):
                logger.warning("Уведомления отключены или chat_id не установлен")
                return
            
            # Формируем сообщение уведомления
            notification_text = f"📊 <b>Ежедневная выжимка сообщений</b>\n\n"
            notification_text += f"📝 <b>Выжимка:</b>\n{summary}\n\n"
            notification_text += f"📈 Всего непроанализированных сообщений: {len(messages)}"
            
            # Отправляем уведомление
            success = self.send_telegram_notification(settings['bot_chat_id'], notification_text)
            
            if success:
                # Обновляем дату последнего уведомления
                self.db.update_last_notification_date(datetime.now().strftime('%Y-%m-%d'))
                logger.info("Уведомление успешно отправлено")
            else:
                logger.error("Не удалось отправить уведомление")
                
        except Exception as e:
            logger.error(f"Ошибка при генерации и отправке уведомления: {e}", exc_info=True)
    
    def _convert_msk_to_utc(self, msk_time_str: str) -> str:
        """
        Конвертировать время из МСК (UTC+3) в UTC для планировщика.
        
        Args:
            msk_time_str: Время в формате "HH:MM" по МСК
            
        Returns:
            str: Время в формате "HH:MM" по UTC
        """
        try:
            # Парсим время МСК
            hour, minute = map(int, msk_time_str.split(':'))
            
            # МСК = UTC+3, поэтому вычитаем 3 часа
            utc_hour = (hour - 3) % 24
            
            utc_time_str = f"{utc_hour:02d}:{minute:02d}"
            logger.info(f"Время МСК {msk_time_str} конвертировано в UTC {utc_time_str}")
            return utc_time_str
        except Exception as e:
            logger.error(f"Ошибка при конвертации времени: {e}")
            return msk_time_str
    
    def schedule_notification(self, time_str: str, timezone_msk: bool = True):
        """
        Запланировать уведомление на указанное время.
        
        Args:
            time_str: Время в формате "HH:MM" (например, "09:00")
            timezone_msk: Если True, время считается по МСК и конвертируется в UTC
        """
        try:
            # Очищаем предыдущие задачи
            schedule.clear()
            
            # Конвертируем время из МСК в UTC, если нужно
            if timezone_msk:
                utc_time_str = self._convert_msk_to_utc(time_str)
            else:
                utc_time_str = time_str
            
            # Добавляем новую задачу (schedule использует локальное время системы)
            # Но мы работаем в UTC, поэтому нужно учесть разницу
            schedule.every().day.at(utc_time_str).do(self.generate_summary_and_send)
            logger.info(f"Уведомление запланировано на {time_str} МСК (UTC: {utc_time_str})")
        except Exception as e:
            logger.error(f"Ошибка при планировании уведомления: {e}")
    
    def send_test_notification(self, chat_id: str = None) -> bool:
        """
        Отправить тестовое уведомление для проверки.
        
        Args:
            chat_id: Chat ID для отправки (если не указан, берется из настроек БД)
        
        Returns:
            bool: True если успешно отправлено
        """
        try:
            logger.info("="*60)
            logger.info("🧪 НАЧАЛО ОТПРАВКИ ТЕСТОВОГО УВЕДОМЛЕНИЯ")
            logger.info("="*60)
            
            # Используем chat_id из параметра или из настроек БД
            if chat_id:
                bot_chat_id = chat_id
                logger.info(f"📤 [send_test_notification] Используем chat_id из параметра: '{bot_chat_id}'")
            else:
                # Получаем настройки уведомлений
                settings = self.db.get_notification_settings()
                logger.info(f"📋 Получены настройки из БД: {settings}")
                
                if not settings or not settings.get('bot_chat_id'):
                    logger.warning("❌ Chat ID не установлен для тестового уведомления")
                    return False
                
                bot_chat_id = settings['bot_chat_id']
                logger.info(f"📤 [send_test_notification] Используем bot_chat_id из БД: '{bot_chat_id}' (тип: {type(bot_chat_id).__name__})")
            
            # Формируем тестовое сообщение
            test_text = "🧪 <b>Тестовое уведомление</b>\n\n"
            test_text += "Это тестовое сообщение для проверки работы системы уведомлений.\n\n"
            test_text += f"⏰ Время отправки: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            test_text += f"✅ Если вы получили это сообщение, значит уведомления работают корректно!"
            
            logger.info(f"📝 Текст тестового сообщения подготовлен (длина: {len(test_text)} символов)")
            
            # Отправляем уведомление
            logger.info("🚀 Вызов send_telegram_notification...")
            success = self.send_telegram_notification(bot_chat_id, test_text)
            
            if success:
                logger.info("✅ Тестовое уведомление успешно отправлено")
            else:
                logger.error("❌ Не удалось отправить тестовое уведомление")
            
            logger.info("="*60)
            return success
            
        except Exception as e:
            logger.error(f"❌ Ошибка при отправке тестового уведомления: {e}", exc_info=True)
            return False
    
    def start_scheduler(self):
        """Запустить планировщик в отдельном потоке."""
        if self.running:
            logger.warning("Планировщик уже запущен")
            return
        
        self.running = True
        
        def run_scheduler():
            logger.info("Планировщик уведомлений запущен")
            while self.running:
                schedule.run_pending()
                time.sleep(60)  # Проверяем каждую минуту
            logger.info("Планировщик уведомлений остановлен")
        
        self.scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
        self.scheduler_thread.start()
        logger.info("Поток планировщика уведомлений запущен")
    
    def stop_scheduler(self):
        """Остановить планировщик."""
        self.running = False
        schedule.clear()
        logger.info("Планировщик уведомлений остановлен")
    
    def update_schedule(self, enabled: bool, time_str: str, timezone_msk: bool = True):
        """
        Обновить расписание уведомлений.
        
        Args:
            enabled: Включены ли уведомления
            time_str: Время уведомления в формате "HH:MM"
            timezone_msk: Если True, время считается по МСК и конвертируется в UTC
        """
        if enabled:
            self.schedule_notification(time_str, timezone_msk)
            if not self.running:
                self.start_scheduler()
        else:
            self.stop_scheduler()


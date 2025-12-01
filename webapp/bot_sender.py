"""
Модуль для отправки уведомлений через Telegram бота.
"""

import os
import logging
import requests
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class TelegramBotSender:
    """Класс для отправки сообщений через Telegram Bot API."""
    
    def __init__(self, bot_token: Optional[str] = None):
        """
        Инициализация отправителя сообщений.
        
        Args:
            bot_token: Токен Telegram бота (если None, берется из переменных окружения)
        """
        self.bot_token = bot_token or os.getenv('BOT_TOKEN')
        if not self.bot_token:
            logger.warning("BOT_TOKEN не установлен. Отправка сообщений будет недоступна.")
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}"
    
    def send_message(self, chat_id: int, text: str) -> bool:
        """
        Отправка сообщения в чат.
        
        Args:
            chat_id: ID чата для отправки
            text: Текст сообщения
            
        Returns:
            bool: True если сообщение отправлено успешно
        """
        if not self.bot_token:
            logger.error("BOT_TOKEN не установлен. Невозможно отправить сообщение.")
            return False
        
        try:
            url = f"{self.api_url}/sendMessage"
            payload = {
                'chat_id': chat_id,
                'text': text,
                'parse_mode': 'HTML'
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code != 200:
                error_data = response.json() if response.text else {}
                error_description = error_data.get('description', response.text)
                logger.error(f"Ошибка при отправке сообщения в чат {chat_id}: {response.status_code} - {error_description}")
                return False
            
            logger.info(f"Сообщение отправлено в чат {chat_id}")
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка при отправке сообщения в чат {chat_id}: {e}")
            return False
        except Exception as e:
            logger.error(f"Неожиданная ошибка при отправке сообщения в чат {chat_id}: {e}")
            return False
    
    def send_test_notification(self, chat_id: int) -> bool:
        """
        Отправка тестового уведомления.
        
        Args:
            chat_id: ID чата для отправки
            
        Returns:
            bool: True если сообщение отправлено успешно
        """
        text = (
            "✅ <b>Тестовое уведомление</b>\n\n"
            "Вы успешно подключены к системе уведомлений!\n"
            "Теперь вы будете получать регулярные отчеты по расписанию."
        )
        return self.send_message(chat_id, text)
    
    def send_subscription_confirmation(self, chat_id: int, schedule_time: str) -> bool:
        """
        Отправка подтверждения о подключении к рассылке.
        
        Args:
            chat_id: ID чата для отправки
            schedule_time: Время расписания
            
        Returns:
            bool: True если сообщение отправлено успешно
        """
        text = (
            "🎉 <b>Подключение к рассылке</b>\n\n"
            f"Вы успешно подключены к системе уведомлений!\n"
            f"Время отправки: <b>{schedule_time}</b>\n\n"
            "Вы будете получать регулярные отчеты по расписанию."
        )
        return self.send_message(chat_id, text)


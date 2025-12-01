"""
Модуль для работы с Telethon - сбор сообщений из Telegram.
Работает 24/7, собирая все входящие сообщения.
"""

import asyncio
import logging
import os
from datetime import datetime
from typing import Optional

from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError, FloodWaitError
from telethon.tl.types import User, Chat, Channel

try:
    from .db import Database
except ImportError:
    # Если относительные импорты не работают (прямой запуск)
    from db import Database

logger = logging.getLogger(__name__)


class TelethonMessageCollector:
    """Класс для сбора сообщений из Telegram через Telethon."""
    
    def __init__(self, api_id: int, api_hash: str, session_name: str = 'telethon_session', db: Optional[Database] = None):
        """
        Инициализация клиента Telegram.
        
        Args:
            api_id: API ID из my.telegram.org
            api_hash: API Hash из my.telegram.org
            session_name: Имя файла сессии (без расширения .session)
            db: Экземпляр базы данных (если None, создастся новый)
        """
        # Сохраняем файл сессии в директории telethon
        session_path = os.path.join(os.path.dirname(__file__), session_name)
        self.client = TelegramClient(session_path, api_id, api_hash)
        self.db = db or Database()
        self.is_running = False
        self._reconnect_delay = 5  # Задержка перед переподключением в секундах
    
    async def connect(self, phone: Optional[str] = None, code: Optional[str] = None, password: Optional[str] = None):
        """
        Подключение к Telegram с обработкой ошибок.
        
        Args:
            phone: Номер телефона (для первой авторизации)
            code: Код подтверждения (для первой авторизации)
            password: Пароль 2FA (если требуется)
        """
        try:
            await self.client.connect()
            
            if not await self.client.is_user_authorized():
                if not phone:
                    raise ValueError("Требуется номер телефона для авторизации")
                
                logger.info("Сессия не авторизована. Запрашиваю код...")
                await self.client.send_code_request(phone)
                
                if not code:
                    raise ValueError("Требуется код подтверждения")
                
                try:
                    await self.client.sign_in(phone, code)
                except SessionPasswordNeededError:
                    if not password:
                        raise ValueError("Требуется пароль двухфакторной аутентификации")
                    await self.client.sign_in(password=password)
            
            logger.info("✅ Успешно подключен к Telegram")
            return True
            
        except FloodWaitError as e:
            logger.error(f"Превышен лимит запросов. Ожидание {e.seconds} секунд...")
            await asyncio.sleep(e.seconds)
            return await self.connect(phone, code, password)
        except Exception as e:
            logger.error(f"Ошибка при подключении: {e}")
            raise
    
    def _get_chat_title(self, entity) -> str:
        """Получение названия чата из entity."""
        if isinstance(entity, User):
            first_name = getattr(entity, 'first_name', None) or ""
            last_name = getattr(entity, 'last_name', None) or ""
            name = f"{first_name} {last_name}".strip()
            return name if name else "Без имени"
        elif isinstance(entity, (Chat, Channel)):
            return getattr(entity, 'title', None) or "Без названия"
        return "Неизвестный чат"
    
    def _get_sender_name(self, message, chat_title: Optional[str] = None) -> str:
        """Получение имени отправителя сообщения."""
        if message.sender:
            if isinstance(message.sender, User):
                first_name = getattr(message.sender, 'first_name', None) or ""
                last_name = getattr(message.sender, 'last_name', None) or ""
                name = f"{first_name} {last_name}".strip()
                return name if name else "Без имени"
            elif isinstance(message.sender, (Chat, Channel)):
                return getattr(message.sender, 'title', None) or "Без названия"
        
        if chat_title:
            return chat_title
        
        return "Неизвестный отправитель"
    
    def _get_chat_id_from_message(self, message) -> int:
        """Получение ID чата из сообщения."""
        peer = message.peer_id
        if hasattr(peer, 'channel_id') and peer.channel_id:
            return peer.channel_id
        elif hasattr(peer, 'user_id') and peer.user_id:
            return peer.user_id
        elif hasattr(peer, 'chat_id') and peer.chat_id:
            return peer.chat_id
        return 0
    
    def _get_message_text(self, message) -> str:
        """Получение текста сообщения или описание медиа."""
        if message.text:
            return message.text
        
        # Обработка медиа-сообщений
        if message.media:
            media_type = type(message.media).__name__
            if 'Photo' in media_type:
                return "[Фото]"
            elif 'Video' in media_type:
                return "[Видео]"
            elif 'Audio' in media_type:
                return "[Аудио]"
            elif 'Document' in media_type:
                return "[Документ]"
            elif 'Sticker' in media_type:
                return "[Стикер]"
            elif 'Voice' in media_type:
                return "[Голосовое сообщение]"
            else:
                return f"[Медиа: {media_type}]"
        
        return "[Пустое сообщение]"
    
    def _is_channel_enabled(self, chat_id: int) -> bool:
        """Проверка, включен ли канал для анализа."""
        # Используем метод из Database для проверки настроек канала
        return self.db.is_channel_enabled(chat_id)
    
    async def setup_message_handler(self):
        """Настройка обработчика новых сообщений."""
        @self.client.on(events.NewMessage(incoming=True))
        async def handler(event):
            """Обработчик новых сообщений."""
            try:
                chat = await event.get_chat()
                chat_title = self._get_chat_title(chat)
                sender_name = self._get_sender_name(event.message, chat_title)
                text = self._get_message_text(event.message)
                chat_id = self._get_chat_id_from_message(event.message)
                
                # Проверяем, включен ли канал для анализа
                if not self._is_channel_enabled(chat_id):
                    logger.debug(f"Канал [{chat_title}] (ID: {chat_id}) отключен, пропускаем сообщение")
                    return
                
                # Сохранение в базу данных
                saved = self.db.save_message(
                    message_id=event.message.id,
                    chat_id=chat_id,
                    sender=sender_name,
                    text=text,
                    date=event.message.date
                )
                
                if saved:
                    logger.info(f"💬 [{chat_title}] {sender_name}: {text[:50]}...")
                else:
                    logger.debug(f"Пропущено дубликат сообщения из [{chat_title}]")
                
            except Exception as e:
                logger.error(f"Ошибка при обработке нового сообщения: {e}", exc_info=True)
        
        logger.info("✅ Обработчик новых сообщений настроен")
    
    async def start_collecting(self):
        """
        Запуск сбора сообщений 24/7.
        Автоматически переподключается при разрыве соединения.
        """
        while True:
            try:
                if not self.client.is_connected():
                    logger.info("Подключение к Telegram...")
                    await self.client.connect()
                    
                    if not await self.client.is_user_authorized():
                        logger.error("❌ Сессия не авторизована. Требуется авторизация.")
                        logger.info("Запустите скрипт авторизации или проверьте файл сессии.")
                        await asyncio.sleep(60)  # Ждем минуту перед повторной попыткой
                        continue
                
                if not self.is_running:
                    await self.setup_message_handler()
                    self.is_running = True
                    logger.info("🚀 Начато прослушивание новых сообщений 24/7...")
                    logger.info(f"📊 Всего сообщений в БД: {self.db.get_message_count()}")
                
                # Ожидаем до разрыва соединения
                await self.client.run_until_disconnected()
                
            except KeyboardInterrupt:
                logger.info("Получен сигнал остановки...")
                break
            except Exception as e:
                logger.error(f"Ошибка в цикле сбора сообщений: {e}", exc_info=True)
                self.is_running = False
                
                if self.client.is_connected():
                    try:
                        await self.client.disconnect()
                    except:
                        pass
                
                logger.info(f"Переподключение через {self._reconnect_delay} секунд...")
                await asyncio.sleep(self._reconnect_delay)
    
    async def disconnect(self):
        """Отключение от Telegram."""
        self.is_running = False
        if self.client.is_connected():
            await self.client.disconnect()
        logger.info("Отключен от Telegram")
    
    async def __aenter__(self):
        """Поддержка контекстного менеджера."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Поддержка контекстного менеджера."""
        await self.disconnect()


"""
Вспомогательный модуль для работы с Telethon клиентом.
Используется для получения списка каналов/чатов.
"""

import asyncio
import os
import logging
from typing import List, Dict, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class TelethonHelper:
    """Вспомогательный класс для работы с Telethon."""
    
    def __init__(self):
        """Инициализация помощника."""
        self.client = None
        self._loop = None
    
    async def _get_client(self):
        """Получение или создание Telethon клиента."""
        if self.client and self.client.is_connected():
            return self.client
        
        try:
            from telethon import TelegramClient
            
            # Получаем учетные данные
            api_id = os.getenv('TELEGRAM_API_ID')
            api_hash = os.getenv('TELEGRAM_API_HASH')
            
            if not api_id or not api_hash:
                logger.warning("TELEGRAM_API_ID или TELEGRAM_API_HASH не установлены")
                return None
            
            api_id = int(api_id)
            
            # Путь к файлу сессии
            current_dir = Path(__file__).parent.absolute()
            project_root = current_dir.parent
            telethon_dir = project_root / 'telethon'
            session_path = telethon_dir / 'telethon_session'
            
            self.client = TelegramClient(str(session_path), api_id, api_hash)
            
            if not self.client.is_connected():
                await self.client.connect()
            
            if not await self.client.is_user_authorized():
                logger.warning("Telethon клиент не авторизован")
                return None
            
            return self.client
            
        except Exception as e:
            logger.error(f"Ошибка при создании Telethon клиента: {e}")
            return None
    
    async def get_dialogs(self) -> List[Dict]:
        """
        Получение списка всех диалогов (чатов/каналов).
        
        Returns:
            List[Dict]: Список словарей с информацией о диалогах
        """
        try:
            client = await self._get_client()
            if not client:
                return []
            
            dialogs = []
            async for dialog in client.iter_dialogs():
                try:
                    entity = dialog.entity
                    chat_info = {
                        'chat_id': entity.id,
                        'chat_title': getattr(entity, 'title', None) or \
                                     (getattr(entity, 'first_name', '') + ' ' + \
                                      getattr(entity, 'last_name', '')).strip() or 'Без названия',
                        'chat_username': getattr(entity, 'username', None),
                        'is_channel': hasattr(entity, 'broadcast') and entity.broadcast,
                        'is_group': hasattr(entity, 'megagroup') and entity.megagroup,
                        'is_user': hasattr(entity, 'first_name'),
                        'unread_count': dialog.unread_count,
                        'last_message_date': dialog.date.isoformat() if dialog.date else None
                    }
                    dialogs.append(chat_info)
                except Exception as e:
                    logger.error(f"Ошибка при обработке диалога: {e}")
                    continue
            
            return dialogs
            
        except Exception as e:
            logger.error(f"Ошибка при получении диалогов: {e}")
            return []
    
    def get_dialogs_sync(self) -> List[Dict]:
        """
        Синхронная обертка для получения диалогов.
        
        Returns:
            List[Dict]: Список словарей с информацией о диалогах
        """
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(self.get_dialogs())
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"Ошибка при синхронном получении диалогов: {e}")
            return []
    
    async def disconnect(self):
        """Отключение клиента."""
        if self.client and self.client.is_connected():
            await self.client.disconnect()


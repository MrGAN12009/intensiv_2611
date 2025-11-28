"""
Модуль для работы с Telethon - сбор сообщений из Telegram.
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional, List, Tuple

from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError, FloodWaitError, InviteHashExpiredError, InviteHashInvalidError
from telethon.tl.types import User, Chat, Channel
from telethon.tl.functions.messages import ImportChatInviteRequest, CheckChatInviteRequest
from telethon.tl.functions.channels import JoinChannelRequest

from db import Database

logger = logging.getLogger(__name__)


class TelethonClient:
    """Класс для работы с Telegram через Telethon."""
    
    def __init__(self, api_id: int, api_hash: str, session_name: str, db: Database):
        """
        Инициализация клиента Telegram.
        
        Args:
            api_id: API ID из my.telegram.org
            api_hash: API Hash из my.telegram.org
            session_name: Имя файла сессии
            db: Экземпляр базы данных
        """
        self.client = TelegramClient(session_name, api_id, api_hash)
        self.db = db
        self.is_running = False
    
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
            
            logger.info("Успешно подключен к Telegram")
            return True
            
        except FloodWaitError as e:
            logger.error(f"Превышен лимит запросов. Ожидание {e.seconds} секунд...")
            await asyncio.sleep(e.seconds)
            return await self.connect(phone, code, password)
        except Exception as e:
            logger.error(f"Ошибка при подключении: {e}")
            raise
    
    async def get_dialogs(self) -> List[Tuple]:
        """
        Получение списка всех диалогов (чатов и каналов).
        
        Returns:
            List[Tuple]: Список кортежей (chat_id, chat_title, chat_type)
        """
        try:
            dialogs = []
            async for dialog in self.client.iter_dialogs():
                chat_id = dialog.entity.id
                chat_title = dialog.name
                chat_type = "Канал" if isinstance(dialog.entity, Channel) else "Чат"
                dialogs.append((chat_id, chat_title, chat_type))
            return dialogs
        except Exception as e:
            logger.error(f"Ошибка при получении списка диалогов: {e}")
            return []
    
    def _get_chat_title(self, entity) -> str:
        """Получение названия чата из entity."""
        if isinstance(entity, User):
            return entity.first_name or "Без имени"
        elif isinstance(entity, (Chat, Channel)):
            return entity.title or "Без названия"
        return "Неизвестный чат"
    
    def _get_sender_name(self, message, chat_title: Optional[str] = None) -> str:
        """Получение имени отправителя сообщения."""
        if message.sender:
            if isinstance(message.sender, User):
                return message.sender.first_name or "Без имени"
            elif isinstance(message.sender, (Chat, Channel)):
                return message.sender.title or "Без названия"
        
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
    
    async def setup_message_handler(self):
        """Настройка обработчика новых сообщений."""
        logger.info("="*60)
        logger.info("НАСТРОЙКА ОБРАБОТЧИКА СООБЩЕНИЙ")
        logger.info("="*60)
        
        @self.client.on(events.NewMessage)
        async def handler(event):
            """Обработчик новых сообщений."""
            logger.info("="*60)
            logger.info("🔔 ПОЛУЧЕНО НОВОЕ СООБЩЕНИЕ ОТ TELEGRAM")
            logger.info("="*60)
            logger.info(f"Message ID: {event.message.id}")
            logger.info(f"Message Date: {event.message.date}")
            logger.info(f"Message Text (первые 100 символов): {str(event.message.text)[:100] if event.message.text else '[Медиа-сообщение]'}")
            logger.info(f"Message Peer: {event.message.peer_id}")
            logger.info(f"Message Sender: {event.message.sender_id}")
            
            try:
                logger.info("Получение информации о чате...")
                chat = await event.get_chat()
                logger.info(f"Chat object: {chat}")
                logger.info(f"Chat type: {type(chat)}")
                logger.info(f"Chat has 'id': {hasattr(chat, 'id')}")
                if hasattr(chat, 'id'):
                    logger.info(f"Chat.id: {chat.id}")
                
                chat_title = self._get_chat_title(chat)
                logger.info(f"Chat Title: {chat_title}")
                
                sender_name = self._get_sender_name(event.message, chat_title)
                logger.info(f"Sender Name: {sender_name}")
                
                text = event.message.text or "[Медиа-сообщение]"
                logger.info(f"Message Text (полный): {text[:200]}")
                
                # Получаем chat_id разными способами
                logger.info("Определение chat_id...")
                chat_id = self._get_chat_id_from_message(event.message)
                logger.info(f"Chat ID из _get_chat_id_from_message: {chat_id}")
                
                if chat_id == 0:
                    # Пробуем получить через chat
                    if hasattr(chat, 'id'):
                        chat_id = chat.id
                        logger.info(f"Chat ID из chat.id: {chat_id}")
                    else:
                        logger.warning("Не удалось определить chat_id!")
                
                logger.info(f"Финальный Chat ID: {chat_id}")
                
                # Сохранение в базу данных
                logger.info("Попытка сохранения в БД...")
                result = self.db.save_message(
                    message_id=event.message.id,
                    chat_id=chat_id,
                    sender=sender_name,
                    text=text,
                    date=event.message.date
                )
                
                if result:
                    logger.info("="*60)
                    logger.info(f"✅ УСПЕШНО: Сообщение {event.message.id} из чата [{chat_title}] (ID: {chat_id}) сохранено в БД")
                    logger.info("="*60)
                else:
                    logger.warning("="*60)
                    logger.warning(f"⚠️ Сообщение {event.message.id} из чата [{chat_title}] (ID: {chat_id}) НЕ сохранено")
                    logger.warning("Возможные причины: дубликат или чат неактивен")
                    logger.warning("="*60)
                
            except Exception as e:
                logger.error("="*60)
                logger.error(f"❌ КРИТИЧЕСКАЯ ОШИБКА при обработке нового сообщения:")
                logger.error(f"Ошибка: {e}")
                logger.error(f"Тип ошибки: {type(e)}")
                logger.error("="*60, exc_info=True)
        
        logger.info("="*60)
        logger.info("✅ Обработчик новых сообщений успешно настроен и зарегистрирован")
        logger.info("="*60)
    
    async def start_listening(self):
        """Запуск прослушивания новых сообщений."""
        logger.info("="*60)
        logger.info("ЗАПУСК ПРОСЛУШИВАНИЯ СООБЩЕНИЙ")
        logger.info("="*60)
        
        await self.setup_message_handler()
        
        self.is_running = True
        logger.info("="*60)
        logger.info("✅ Начато прослушивание новых сообщений...")
        logger.info("Ожидание сообщений от Telegram...")
        logger.info("="*60)
        
        try:
            await self.client.run_until_disconnected()
        except Exception as e:
            logger.error("="*60)
            logger.error(f"❌ Ошибка при прослушивании: {e}")
            logger.error("="*60, exc_info=True)
            raise
    
    async def join_channel_by_invite(self, invite_link: str) -> Optional[Tuple[int, str]]:
        """
        Подписаться на канал по ссылке-приглашению.
        
        Args:
            invite_link: Ссылка-приглашение на канал (например, "https://t.me/joinchat/...")
            
        Returns:
            Optional[Tuple[int, str]]: Кортеж (chat_id, chat_title) если успешно, None если ошибка
        """
        try:
            logger.info(f"Попытка подписки на канал по ссылке: {invite_link}")
            
            invite_hash = None
            
            # Извлекаем хеш из ссылки
            if invite_link.startswith('@'):
                # Формат: @channel_username
                username = invite_link.lstrip('@')
                try:
                    entity = await self.client.get_entity(username)
                    if isinstance(entity, Channel):
                        await self.client(JoinChannelRequest(entity))
                        return (entity.id, entity.title)
                except Exception as e:
                    logger.error(f"Ошибка при подписке на канал по username: {e}")
                    return None
            elif 't.me/' in invite_link:
                # Обрабатываем ссылки формата t.me/...
                path_part = invite_link.split('t.me/')[-1].split('?')[0]
                
                if path_part.startswith('+'):
                    # Формат: https://t.me/+HASH
                    invite_hash = path_part.lstrip('+')
                    logger.info(f"Обнаружен формат ссылки с +, хеш: {invite_hash}")
                elif path_part.startswith('joinchat/'):
                    # Формат: https://t.me/joinchat/HASH
                    invite_hash = path_part.split('joinchat/')[-1]
                    logger.info(f"Обнаружен формат joinchat, хеш: {invite_hash}")
                else:
                    # Пробуем как username канала
                    username = path_part.split('/')[0].lstrip('@')
                    try:
                        entity = await self.client.get_entity(username)
                        if isinstance(entity, Channel):
                            await self.client(JoinChannelRequest(entity))
                            return (entity.id, entity.title)
                    except Exception as e:
                        logger.error(f"Ошибка при подписке на канал по username: {e}")
                        return None
            else:
                # Пробуем как чистый хеш
                invite_hash = invite_link
            
            if not invite_hash:
                logger.error("Не удалось извлечь хеш из ссылки")
                return None
            
            # Проверяем приглашение
            try:
                invite_info = await self.client(CheckChatInviteRequest(invite_hash))
                logger.info(f"Информация о приглашении: {invite_info}")
            except Exception as e:
                logger.error(f"Ошибка при проверке приглашения: {e}")
                # Пробуем импортировать напрямую
            
            # Импортируем приглашение
            try:
                updates = await self.client(ImportChatInviteRequest(invite_hash))
                logger.info(f"Результат импорта: {updates}")
                
                # Извлекаем информацию о чате из updates
                for update in updates.chats:
                    if isinstance(update, Channel):
                        chat_id = update.id
                        chat_title = update.title
                        logger.info(f"Успешно подписан на канал: {chat_title} (ID: {chat_id})")
                        return (chat_id, chat_title)
                
                # Если не нашли в updates.chats, пробуем через updates.updates
                for update in updates.updates:
                    if hasattr(update, 'chat_id'):
                        try:
                            chat = await self.client.get_entity(update.chat_id)
                            if isinstance(chat, Channel):
                                return (chat.id, chat.title)
                        except:
                            pass
                
            except InviteHashExpiredError:
                logger.error("Ссылка-приглашение истекла")
                raise ValueError("Ссылка-приглашение истекла")
            except InviteHashInvalidError:
                logger.error("Неверная ссылка-приглашение")
                raise ValueError("Неверная ссылка-приглашение")
            except Exception as e:
                logger.error(f"Ошибка при импорте приглашения: {e}")
                raise
            
            return None
            
        except Exception as e:
            logger.error(f"Ошибка при подписке на канал: {e}", exc_info=True)
            raise
    
    async def disconnect(self):
        """Отключение от Telegram."""
        self.is_running = False
        await self.client.disconnect()
        logger.info("Отключен от Telegram")


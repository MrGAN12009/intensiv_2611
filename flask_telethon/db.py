"""
Модуль для работы с локальной базой данных SQLite.
Хранит сообщения из Telegram чатов с отслеживанием анализа.
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional, List, Tuple

logger = logging.getLogger(__name__)


class Database:
    """Класс для работы с базой данных SQLite."""
    
    def __init__(self, db_name: str = None):
        """
        Инициализация подключения к базе данных.
        
        Args:
            db_name: Имя файла базы данных (если None, используется путь в текущей директории)
        """
        import os
        if db_name is None:
            # Используем путь к БД в текущей директории (flask_telethon)
            db_name = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'telegram_messages.db')
        self.db_name = db_name
        self.conn: Optional[sqlite3.Connection] = None
        logger.info(f"Использование базы данных: {os.path.abspath(self.db_name)}")
        self._init_database()
    
    def _init_database(self):
        """Создание таблиц, если они не существуют."""
        try:
            self.conn = sqlite3.connect(self.db_name, check_same_thread=False)
            cursor = self.conn.cursor()
            
            # Создаем таблицу с полем analyzed
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    sender TEXT,
                    text TEXT,
                    date TEXT NOT NULL,
                    analyzed INTEGER DEFAULT 0,
                    UNIQUE(id, chat_id)
                )
            ''')
            
            # Таблица для отслеживания активных чатов для прослушивания
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS active_chats (
                    chat_id INTEGER PRIMARY KEY,
                    chat_title TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1
                )
            ''')
            
            # Таблица для настроек уведомлений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS notification_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    enabled INTEGER DEFAULT 0,
                    notification_time TEXT NOT NULL,
                    bot_chat_id TEXT,
                    bot_token TEXT,
                    last_notification_date TEXT,
                    UNIQUE(id)
                )
            ''')
            
            # Добавляем колонку bot_token, если её нет (для существующих БД)
            try:
                cursor.execute('ALTER TABLE notification_settings ADD COLUMN bot_token TEXT')
                self.conn.commit()
            except sqlite3.OperationalError:
                # Колонка уже существует
                pass
            
            # Добавляем колонку analyzed, если её нет (для существующих БД)
            try:
                cursor.execute('ALTER TABLE messages ADD COLUMN analyzed INTEGER DEFAULT 0')
                self.conn.commit()
            except sqlite3.OperationalError:
                # Колонка уже существует
                pass
            
            self.conn.commit()
            logger.info(f"База данных {self.db_name} инициализирована")
        except Exception as e:
            logger.error(f"Ошибка при инициализации базы данных: {e}")
            raise
    
    def save_message(self, message_id: int, chat_id: int, sender: str, text: str, date: datetime):
        """
        Сохранение сообщения в базу данных с проверкой на дубликаты.
        
        Args:
            message_id: ID сообщения в Telegram
            chat_id: ID чата
            sender: Имя отправителя
            text: Текст сообщения
            date: Дата и время сообщения
            
        Returns:
            bool: True если сообщение сохранено, False если уже существует
        """
        logger.info(f"[save_message] Начало сохранения: message_id={message_id}, chat_id={chat_id}, sender={sender}")
        try:
            if chat_id == 0:
                logger.warning(f"❌ [save_message] Не удалось определить chat_id для сообщения {message_id}")
                return False
            
            # Проверяем, активен ли чат для прослушивания
            logger.info(f"[save_message] Проверка активности чата {chat_id}...")
            is_active = self.is_chat_active(chat_id)
            logger.info(f"[save_message] Чат {chat_id} активен: {is_active}")
            
            if not is_active:
                logger.warning(f"⚠️ [save_message] Чат {chat_id} неактивен, сообщение не сохраняется")
                return False
            
            cursor = self.conn.cursor()
            
            # Проверка на дубликат перед вставкой
            logger.info(f"[save_message] Проверка на дубликат: message_id={message_id}, chat_id={chat_id}")
            cursor.execute('''
                SELECT id FROM messages 
                WHERE id = ? AND chat_id = ?
            ''', (message_id, chat_id))
            
            duplicate = cursor.fetchone()
            if duplicate:
                logger.info(f"ℹ️ [save_message] Сообщение {message_id} из чата {chat_id} уже существует в базе (дубликат)")
                return False
            
            # Вставка нового сообщения
            logger.info(f"[save_message] Вставка нового сообщения в БД...")
            date_str = date.strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                INSERT INTO messages (id, chat_id, sender, text, date, analyzed)
                VALUES (?, ?, ?, ?, ?, 0)
            ''', (message_id, chat_id, sender, text, date_str))
            
            self.conn.commit()
            logger.info(f"✅ [save_message] Сообщение {message_id} из чата {chat_id} успешно сохранено в БД")
            logger.info(f"   Текст: {text[:50]}...")
            return True
            
        except sqlite3.IntegrityError as e:
            # Дубликат был обнаружен на уровне БД
            logger.info(f"ℹ️ [save_message] Сообщение {message_id} из чата {chat_id} уже существует (IntegrityError): {e}")
            return False
        except Exception as e:
            logger.error(f"❌ [save_message] КРИТИЧЕСКАЯ ОШИБКА при сохранении сообщения {message_id}: {e}")
            logger.error(f"   Тип ошибки: {type(e)}")
            logger.error(f"   Параметры: message_id={message_id}, chat_id={chat_id}, sender={sender}")
            logger.error("", exc_info=True)
            return False
    
    def get_unanalyzed_messages(self, limit: Optional[int] = None) -> List[Tuple]:
        """
        Получение непроанализированных сообщений.
        
        Args:
            limit: Максимальное количество сообщений (None = все)
            
        Returns:
            List[Tuple]: Список кортежей (id, chat_id, sender, text, date)
        """
        try:
            cursor = self.conn.cursor()
            if limit:
                cursor.execute('''
                    SELECT id, chat_id, sender, text, date 
                    FROM messages 
                    WHERE analyzed = 0 
                    ORDER BY date DESC 
                    LIMIT ?
                ''', (limit,))
            else:
                cursor.execute('''
                    SELECT id, chat_id, sender, text, date 
                    FROM messages 
                    WHERE analyzed = 0 
                    ORDER BY date DESC
                ''')
            return cursor.fetchall()
        except Exception as e:
            logger.error(f"Ошибка при получении непроанализированных сообщений: {e}")
            return []
    
    def mark_as_analyzed(self, message_ids: List[int]):
        """
        Отметить сообщения как проанализированные.
        
        Args:
            message_ids: Список ID сообщений для отметки
        """
        try:
            cursor = self.conn.cursor()
            placeholders = ','.join('?' * len(message_ids))
            cursor.execute(f'''
                UPDATE messages 
                SET analyzed = 1 
                WHERE id IN ({placeholders})
            ''', message_ids)
            self.conn.commit()
            logger.info(f"Отмечено {len(message_ids)} сообщений как проанализированные")
        except Exception as e:
            logger.error(f"Ошибка при отметке сообщений как проанализированных: {e}")
    
    def get_message_count(self, chat_id: Optional[int] = None, analyzed: Optional[bool] = None) -> int:
        """
        Получение количества сообщений в базе данных.
        
        Args:
            chat_id: Опциональный ID чата для фильтрации
            analyzed: Опциональный фильтр по статусу анализа (True/False/None)
            
        Returns:
            int: Количество сообщений
        """
        try:
            cursor = self.conn.cursor()
            query = 'SELECT COUNT(*) FROM messages WHERE 1=1'
            params = []
            
            if chat_id:
                query += ' AND chat_id = ?'
                params.append(chat_id)
            
            if analyzed is not None:
                query += ' AND analyzed = ?'
                params.append(1 if analyzed else 0)
            
            cursor.execute(query, params)
            return cursor.fetchone()[0]
        except Exception as e:
            logger.error(f"Ошибка при получении количества сообщений: {e}")
            return 0
    
    def add_chat(self, chat_id: int, chat_title: str, is_active: bool = True):
        """Добавить чат в список отслеживаемых."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO active_chats (chat_id, chat_title, is_active)
                VALUES (?, ?, ?)
            ''', (chat_id, chat_title, 1 if is_active else 0))
            self.conn.commit()
            logger.info(f"Чат {chat_id} ({chat_title}) добавлен в список отслеживаемых")
        except Exception as e:
            logger.error(f"Ошибка при добавлении чата: {e}")
    
    def set_chat_active(self, chat_id: int, is_active: bool):
        """Установить статус активности чата."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                UPDATE active_chats 
                SET is_active = ? 
                WHERE chat_id = ?
            ''', (1 if is_active else 0, chat_id))
            self.conn.commit()
            logger.info(f"Статус чата {chat_id} изменен на {'активен' if is_active else 'неактивен'}")
        except Exception as e:
            logger.error(f"Ошибка при изменении статуса чата: {e}")
    
    def is_chat_active(self, chat_id: int) -> bool:
        """Проверить, активен ли чат для прослушивания."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT is_active FROM active_chats 
                WHERE chat_id = ?
            ''', (chat_id,))
            result = cursor.fetchone()
            if result is None:
                # Если чат не в списке, добавляем его как активный по умолчанию
                logger.info(f"Чат {chat_id} не найден в списке активных, добавляем как активный")
                # Пытаемся получить название чата из сообщений
                cursor.execute('''
                    SELECT DISTINCT sender FROM messages 
                    WHERE chat_id = ? 
                    LIMIT 1
                ''', (chat_id,))
                sender_result = cursor.fetchone()
                chat_title = sender_result[0] if sender_result else f"Чат {chat_id}"
                self.add_chat(chat_id, chat_title, is_active=True)
                return True
            is_active = bool(result[0])
            logger.debug(f"Чат {chat_id} имеет статус активности: {is_active}")
            return is_active
        except Exception as e:
            logger.error(f"Ошибка при проверке статуса чата: {e}", exc_info=True)
            # В случае ошибки считаем чат активным, чтобы не потерять сообщения
            return True
    
    def get_all_chats(self) -> List[Tuple]:
        """Получить список всех отслеживаемых чатов."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT chat_id, chat_title, is_active 
                FROM active_chats 
                ORDER BY chat_title
            ''')
            return cursor.fetchall()
        except Exception as e:
            logger.error(f"Ошибка при получении списка чатов: {e}")
            return []
    
    def get_notification_settings(self) -> Optional[dict]:
        """Получить настройки уведомлений."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT enabled, notification_time, bot_chat_id, bot_token, last_notification_date
                FROM notification_settings
                ORDER BY id DESC
                LIMIT 1
            ''')
            result = cursor.fetchone()
            if result:
                bot_chat_id_value = result[2] if result[2] else ''
                logger.info(f"📖 [DB] Получен bot_chat_id из БД: '{bot_chat_id_value}' (тип: {type(bot_chat_id_value).__name__})")
                return {
                    'enabled': bool(result[0]),
                    'notification_time': result[1] if result[1] else '',
                    'bot_chat_id': bot_chat_id_value,
                    'bot_token': result[3] if result[3] else '',
                    'last_notification_date': result[4] if result[4] else None
                }
            return None
        except Exception as e:
            logger.error(f"Ошибка при получении настроек уведомлений: {e}")
            return None
    
    def save_notification_settings(self, enabled: bool, notification_time: str, bot_chat_id: str = None, bot_token: str = None):
        """Сохранить настройки уведомлений."""
        try:
            cursor = self.conn.cursor()
            # Удаляем старые настройки и создаем новые
            cursor.execute('DELETE FROM notification_settings')
            # Сохраняем bot_chat_id как строку (но это должен быть числовой ID)
            logger.info(f"💾 [DB] Сохранение bot_chat_id в БД: '{bot_chat_id}' (тип: {type(bot_chat_id).__name__})")
            cursor.execute('''
                INSERT INTO notification_settings (enabled, notification_time, bot_chat_id, bot_token)
                VALUES (?, ?, ?, ?)
            ''', (1 if enabled else 0, notification_time, str(bot_chat_id) if bot_chat_id else None, bot_token))
            self.conn.commit()
            logger.info(f"✅ [DB] Настройки уведомлений сохранены: enabled={enabled}, time={notification_time}, bot_chat_id={bot_chat_id}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении настроек уведомлений: {e}")
    
    def update_last_notification_date(self, date: str):
        """Обновить дату последнего уведомления."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                UPDATE notification_settings
                SET last_notification_date = ?
                WHERE id = (SELECT id FROM notification_settings ORDER BY id DESC LIMIT 1)
            ''', (date,))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Ошибка при обновлении даты последнего уведомления: {e}")
    
    def close(self):
        """Закрытие подключения к базе данных."""
        if self.conn:
            self.conn.close()
            logger.info("Подключение к базе данных закрыто")


"""
Модуль для работы с локальной базой данных SQLite.
Хранит сообщения из Telegram чатов.
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional, List, Tuple
import os

logger = logging.getLogger(__name__)


class Database:
    """Класс для работы с базой данных SQLite."""
    
    def __init__(self, db_name: str = 'telegram_messages.db'):
        """
        Инициализация подключения к базе данных.
        
        Args:
            db_name: Имя файла базы данных
        """
        # Сохраняем БД в директории telethon
        db_path = os.path.join(os.path.dirname(__file__), db_name)
        self.db_name = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self._init_database()
    
    def _init_database(self):
        """Создание таблиц, если они не существуют."""
        try:
            self.conn = sqlite3.connect(self.db_name, check_same_thread=False)
            cursor = self.conn.cursor()
            
            # Создаем таблицу с полем analyzed
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    sender TEXT,
                    text TEXT,
                    date TEXT NOT NULL,
                    analyzed INTEGER DEFAULT 0,
                    UNIQUE(id, chat_id)
                )
            ''')
            
            # Добавляем колонку analyzed, если её нет (для существующих БД)
            try:
                cursor.execute('ALTER TABLE messages ADD COLUMN analyzed INTEGER DEFAULT 0')
                self.conn.commit()
            except sqlite3.OperationalError:
                # Колонка уже существует
                pass
            
            # Создаем таблицу для настроек каналов (если её нет)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS channel_settings (
                    chat_id INTEGER PRIMARY KEY,
                    chat_title TEXT NOT NULL,
                    chat_username TEXT,
                    enabled INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')
            
            # Создаем таблицу для расписания уведомлений (если её нет)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS notification_schedules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    schedule_time TEXT NOT NULL,
                    enabled INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')
            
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
        try:
            cursor = self.conn.cursor()
            
            # Проверка на дубликат перед вставкой
            cursor.execute('''
                SELECT id FROM messages 
                WHERE id = ? AND chat_id = ?
            ''', (message_id, chat_id))
            
            if cursor.fetchone():
                logger.debug(f"Сообщение {message_id} из чата {chat_id} уже существует в базе")
                return False
            
            # Вставка нового сообщения
            date_str = date.strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute('''
                INSERT INTO messages (id, chat_id, sender, text, date, analyzed)
                VALUES (?, ?, ?, ?, ?, 0)
            ''', (message_id, chat_id, sender, text, date_str))
            
            self.conn.commit()
            logger.debug(f"Сообщение {message_id} сохранено в базу данных")
            return True
            
        except sqlite3.IntegrityError:
            # Дубликат был обнаружен на уровне БД
            logger.debug(f"Сообщение {message_id} из чата {chat_id} уже существует (IntegrityError)")
            return False
        except Exception as e:
            logger.error(f"Ошибка при сохранении сообщения {message_id}: {e}")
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
    
    def is_channel_enabled(self, chat_id: int) -> bool:
        """
        Проверка, включен ли канал для анализа.
        Читает настройки из таблицы channel_settings.
        
        Args:
            chat_id: ID канала/чата
            
        Returns:
            bool: True если канал включен, False если выключен.
                 Если канала нет в настройках, возвращает True (по умолчанию включен).
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT enabled FROM channel_settings WHERE chat_id = ?
            ''', (chat_id,))
            
            result = cursor.fetchone()
            if result is None:
                # Если канала нет в настройках, по умолчанию включен
                return True
            return bool(result[0])
        except Exception as e:
            logger.error(f"Ошибка при проверке статуса канала {chat_id}: {e}")
            # В случае ошибки возвращаем True, чтобы не блокировать сбор сообщений
            return True
    
    def close(self):
        """Закрытие подключения к базе данных."""
        if self.conn:
            self.conn.close()
            logger.info("Подключение к базе данных закрыто")


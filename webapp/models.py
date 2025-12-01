"""
Модели базы данных для веб-приложения.
Расширяет функциональность базы данных для управления каналами и уведомлениями.
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional, List, Dict, Tuple
import os

logger = logging.getLogger(__name__)


class WebDatabase:
    """Расширенный класс для работы с базой данных веб-приложения."""
    
    def __init__(self, db_name: str = 'telegram_messages.db'):
        """
        Инициализация подключения к базе данных.
        
        Args:
            db_name: Имя файла базы данных
        """
        # Используем БД из директории telethon
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir)
        telethon_dir = os.path.join(project_root, 'telethon')
        db_path = os.path.join(telethon_dir, db_name)
        self.db_name = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self._init_database()
    
    def _init_database(self):
        """Создание таблиц, если они не существуют."""
        try:
            self.conn = sqlite3.connect(self.db_name, check_same_thread=False)
            cursor = self.conn.cursor()
            
            # Таблица messages (уже существует, но проверяем)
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
            
            # Таблица для настроек каналов (какие анализировать, какие нет)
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
            
            # Таблица для расписания уведомлений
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
    
    # Методы для работы с каналами
    def add_channel(self, chat_id: int, chat_title: str, chat_username: Optional[str] = None, enabled: bool = True):
        """Добавление или обновление настроек канала."""
        try:
            cursor = self.conn.cursor()
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            cursor.execute('''
                INSERT OR REPLACE INTO channel_settings 
                (chat_id, chat_title, chat_username, enabled, created_at, updated_at)
                VALUES (?, ?, ?, ?, 
                    COALESCE((SELECT created_at FROM channel_settings WHERE chat_id = ?), ?),
                    ?)
            ''', (chat_id, chat_title, chat_username, 1 if enabled else 0, chat_id, now, now))
            
            self.conn.commit()
            logger.info(f"Канал {chat_title} (ID: {chat_id}) добавлен/обновлен")
            return True
        except Exception as e:
            logger.error(f"Ошибка при добавлении канала: {e}")
            return False
    
    def get_channels(self) -> List[Dict]:
        """Получение списка всех каналов с настройками."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT chat_id, chat_title, chat_username, enabled, created_at, updated_at
                FROM channel_settings
                ORDER BY chat_title
            ''')
            
            rows = cursor.fetchall()
            return [
                {
                    'chat_id': row[0],
                    'chat_title': row[1],
                    'chat_username': row[2],
                    'enabled': bool(row[3]),
                    'created_at': row[4],
                    'updated_at': row[5]
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Ошибка при получении каналов: {e}")
            return []
    
    def update_channel_enabled(self, chat_id: int, enabled: bool):
        """Обновление статуса канала (включен/выключен)."""
        try:
            cursor = self.conn.cursor()
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            cursor.execute('''
                UPDATE channel_settings
                SET enabled = ?, updated_at = ?
                WHERE chat_id = ?
            ''', (1 if enabled else 0, now, chat_id))
            
            self.conn.commit()
            logger.info(f"Статус канала {chat_id} обновлен: enabled={enabled}")
            return True
        except Exception as e:
            logger.error(f"Ошибка при обновлении статуса канала: {e}")
            return False
    
    def delete_channel(self, chat_id: int):
        """Удаление канала из настроек."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('DELETE FROM channel_settings WHERE chat_id = ?', (chat_id,))
            self.conn.commit()
            logger.info(f"Канал {chat_id} удален")
            return True
        except Exception as e:
            logger.error(f"Ошибка при удалении канала: {e}")
            return False
    
    def is_channel_enabled(self, chat_id: int) -> bool:
        """Проверка, включен ли канал для анализа."""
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
            logger.error(f"Ошибка при проверке статуса канала: {e}")
            return True
    
    # Методы для работы с расписанием уведомлений
    def add_notification_schedule(self, chat_id: int, schedule_time: str) -> Optional[int]:
        """Добавление расписания уведомлений."""
        try:
            cursor = self.conn.cursor()
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            cursor.execute('''
                INSERT INTO notification_schedules 
                (chat_id, schedule_time, enabled, created_at, updated_at)
                VALUES (?, ?, 1, ?, ?)
            ''', (chat_id, schedule_time, now, now))
            
            self.conn.commit()
            schedule_id = cursor.lastrowid
            logger.info(f"Расписание добавлено: ID={schedule_id}, chat_id={chat_id}, time={schedule_time}")
            return schedule_id
        except Exception as e:
            logger.error(f"Ошибка при добавлении расписания: {e}")
            return None
    
    def get_notification_schedules(self) -> List[Dict]:
        """Получение всех расписаний уведомлений."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT id, chat_id, schedule_time, enabled, created_at, updated_at
                FROM notification_schedules
                ORDER BY schedule_time
            ''')
            
            rows = cursor.fetchall()
            return [
                {
                    'id': row[0],
                    'chat_id': row[1],
                    'schedule_time': row[2],
                    'enabled': bool(row[3]),
                    'created_at': row[4],
                    'updated_at': row[5]
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Ошибка при получении расписаний: {e}")
            return []
    
    def update_schedule_enabled(self, schedule_id: int, enabled: bool):
        """Обновление статуса расписания."""
        try:
            cursor = self.conn.cursor()
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            cursor.execute('''
                UPDATE notification_schedules
                SET enabled = ?, updated_at = ?
                WHERE id = ?
            ''', (1 if enabled else 0, now, schedule_id))
            
            self.conn.commit()
            logger.info(f"Статус расписания {schedule_id} обновлен: enabled={enabled}")
            return True
        except Exception as e:
            logger.error(f"Ошибка при обновлении расписания: {e}")
            return False
    
    def delete_schedule(self, schedule_id: int):
        """Удаление расписания."""
        try:
            cursor = self.conn.cursor()
            cursor.execute('DELETE FROM notification_schedules WHERE id = ?', (schedule_id,))
            self.conn.commit()
            logger.info(f"Расписание {schedule_id} удалено")
            return True
        except Exception as e:
            logger.error(f"Ошибка при удалении расписания: {e}")
            return False
    
    def get_message_count(self, chat_id: Optional[int] = None, analyzed: Optional[bool] = None) -> int:
        """Получение количества сообщений."""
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
    
    def close(self):
        """Закрытие подключения к базе данных."""
        if self.conn:
            self.conn.close()
            logger.info("Подключение к базе данных закрыто")


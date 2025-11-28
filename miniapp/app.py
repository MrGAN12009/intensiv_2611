"""
Telegram Mini App для отображения статистики по сообщениям.
Простой Flask приложение для показа статистики из БД.
"""
from flask import Flask, render_template, jsonify
import os
import sqlite3
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Путь к БД (используем ту же БД, что и основное приложение)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'flask_telethon', 'telegram_messages.db')


def get_db_connection():
    """Получить подключение к БД."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_statistics():
    """Получить статистику по сообщениям."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Общее количество сообщений
        cursor.execute('SELECT COUNT(*) as total FROM messages')
        total_messages = cursor.fetchone()['total']
        
        # Количество проанализированных сообщений
        cursor.execute('SELECT COUNT(*) as analyzed FROM messages WHERE analyzed = 1')
        analyzed_messages = cursor.fetchone()['analyzed']
        
        # Количество непроанализированных сообщений
        cursor.execute('SELECT COUNT(*) as unanalyzed FROM messages WHERE analyzed = 0')
        unanalyzed_messages = cursor.fetchone()['unanalyzed']
        
        # Количество активных чатов
        cursor.execute('SELECT COUNT(*) as active_chats FROM active_chats WHERE is_active = 1')
        active_chats = cursor.fetchone()['active_chats']
        
        # Последние сообщения (для примера)
        cursor.execute('''
            SELECT m.id, m.chat_id, m.sender, m.text, m.date, m.analyzed,
                   ac.chat_title
            FROM messages m
            LEFT JOIN active_chats ac ON m.chat_id = ac.chat_id
            ORDER BY m.date DESC
            LIMIT 10
        ''')
        recent_messages = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return {
            'total_messages': total_messages,
            'analyzed_messages': analyzed_messages,
            'unanalyzed_messages': unanalyzed_messages,
            'active_chats': active_chats,
            'recent_messages': recent_messages
        }
    except Exception as e:
        logger.error(f"Ошибка при получении статистики: {e}", exc_info=True)
        return {
            'total_messages': 0,
            'analyzed_messages': 0,
            'unanalyzed_messages': 0,
            'active_chats': 0,
            'recent_messages': []
        }


@app.route('/')
def index():
    """Главная страница со статистикой."""
    stats = get_statistics()
    return render_template('index.html', stats=stats)


@app.route('/api/stats')
def api_stats():
    """API endpoint для получения статистики в JSON формате."""
    stats = get_statistics()
    return jsonify(stats)


if __name__ == '__main__':
    print("\n" + "="*60)
    print("ЗАПУСК TELEGRAM MINI APP")
    print("="*60)
    print(f"База данных: {DB_PATH}")
    print("Откройте браузер и перейдите по адресу: http://127.0.0.1:5001")
    print("Для использования в Telegram Mini App:")
    print("1. Запустите ngrok: ngrok http 5001")
    print("2. Используйте HTTPS URL из ngrok в настройках бота")
    print("Нажмите Ctrl+C для остановки.\n")
    
    app.run(debug=True, host='0.0.0.0', port=5001)


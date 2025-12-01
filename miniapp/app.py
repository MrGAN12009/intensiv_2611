"""
Telegram Mini App для просмотра непроанализированных сообщений.
"""

import os
import sys
import logging
from pathlib import Path
from flask import Flask, render_template, jsonify, request
from dotenv import load_dotenv

# Настройка логирования (до использования logger)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

try:
    from flask_cors import CORS
    cors_available = True
except ImportError:
    cors_available = False
    logger.warning("flask-cors не установлен. Установите: pip install flask-cors")

# Добавляем путь к webapp для использования моделей
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from webapp.models import WebDatabase
except ImportError:
    # Альтернативный путь
    current_dir = Path(__file__).parent.absolute()
    project_root = current_dir.parent
    sys.path.insert(0, str(project_root / 'webapp'))
    from models import WebDatabase

# Загрузка переменных окружения
load_dotenv()

# Создание Flask приложения
app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'miniapp-secret-key')

# Включаем CORS для работы с Telegram Mini App
if cors_available:
    CORS(app)
else:
    # Простая настройка CORS вручную
    @app.after_request
    def after_request(response):
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
        return response

# Инициализация базы данных
db = WebDatabase()


@app.route('/')
def index():
    """Главная страница Mini App."""
    return render_template('index.html')


@app.route('/api/messages/unanalyzed')
def api_get_unanalyzed_messages():
    """API: Получение непроанализированных сообщений."""
    try:
        limit = request.args.get('limit', default=50, type=int)
        offset = request.args.get('offset', default=0, type=int)
        
        # Получаем сообщения из БД
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT id, chat_id, sender, text, date 
            FROM messages 
            WHERE analyzed = 0 
            ORDER BY date DESC 
            LIMIT ? OFFSET ?
        ''', (limit, offset))
        
        rows = cursor.fetchall()
        messages = [
            {
                'id': row[0],
                'chat_id': row[1],
                'sender': row[2],
                'text': row[3],
                'date': row[4]
            }
            for row in rows
        ]
        
        # Получаем общее количество
        cursor.execute('SELECT COUNT(*) FROM messages WHERE analyzed = 0')
        total = cursor.fetchone()[0]
        
        return jsonify({
            'success': True,
            'messages': messages,
            'total': total,
            'limit': limit,
            'offset': offset
        })
    except Exception as e:
        logger.error(f"Ошибка при получении сообщений: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/messages/<int:message_id>/mark-analyzed', methods=['POST'])
def api_mark_analyzed(message_id):
    """API: Отметить сообщение как проанализированное."""
    try:
        cursor = db.conn.cursor()
        cursor.execute('''
            UPDATE messages 
            SET analyzed = 1 
            WHERE id = ?
        ''', (message_id,))
        
        db.conn.commit()
        
        if cursor.rowcount > 0:
            logger.info(f"Сообщение {message_id} отмечено как проанализированное")
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Сообщение не найдено'}), 404
    except Exception as e:
        logger.error(f"Ошибка при отметке сообщения: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stats')
def api_get_stats():
    """API: Получение статистики."""
    try:
        total = db.get_message_count()
        unanalyzed = db.get_message_count(analyzed=False)
        analyzed = db.get_message_count(analyzed=True)
        
        return jsonify({
            'success': True,
            'stats': {
                'total': total,
                'unanalyzed': unanalyzed,
                'analyzed': analyzed
            }
        })
    except Exception as e:
        logger.error(f"Ошибка при получении статистики: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


if __name__ == '__main__':
    port = int(os.getenv('MINIAPP_PORT', 5001))
    app.run(debug=True, host='0.0.0.0', port=port)


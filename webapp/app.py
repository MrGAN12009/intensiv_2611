"""
Основное Flask-приложение для управления проектом.
"""

import os
import logging
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from datetime import datetime
from dotenv import load_dotenv

import sys
from pathlib import Path

# Добавляем текущую директорию в путь для импортов
sys.path.insert(0, str(Path(__file__).parent))

try:
    from .models import WebDatabase
    from .bot_sender import TelegramBotSender
except ImportError:
    # Если относительные импорты не работают (прямой запуск)
    from models import WebDatabase
    from bot_sender import TelegramBotSender

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Создание Flask приложения
app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')

# Инициализация компонентов
db = WebDatabase()
bot_sender = TelegramBotSender()


@app.route('/')
def index():
    """Главная страница."""
    stats = {
        'total_messages': db.get_message_count(),
        'analyzed_messages': db.get_message_count(analyzed=True),
        'unanalyzed_messages': db.get_message_count(analyzed=False),
        'total_channels': len(db.get_channels()),
        'enabled_channels': len([c for c in db.get_channels() if c['enabled']]),
        'total_schedules': len(db.get_notification_schedules()),
        'enabled_schedules': len([s for s in db.get_notification_schedules() if s['enabled']])
    }
    return render_template('index.html', stats=stats)


@app.route('/channels')
def channels():
    """Страница управления каналами."""
    channels_list = db.get_channels()
    logger.info(f"Загрузка страницы каналов. Найдено каналов: {len(channels_list)}")
    return render_template('channels.html', channels=channels_list)


@app.route('/api/channels', methods=['GET'])
def api_get_channels():
    """API: Получение списка каналов."""
    try:
        channels_list = db.get_channels()
        return jsonify({'success': True, 'channels': channels_list})
    except Exception as e:
        logger.error(f"Ошибка при получении каналов: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/channels', methods=['POST'])
def api_add_channel():
    """API: Добавление нового канала."""
    try:
        data = request.get_json()
        chat_id = data.get('chat_id')
        chat_title = data.get('chat_title')
        chat_username = data.get('chat_username')
        enabled = data.get('enabled', True)
        
        if not chat_id or not chat_title:
            return jsonify({'success': False, 'error': 'Не указаны обязательные поля (chat_id, chat_title)'}), 400
        
        success = db.add_channel(
            chat_id=int(chat_id),
            chat_title=chat_title,
            chat_username=chat_username,
            enabled=enabled
        )
        
        if success:
            channels_list = db.get_channels()
            return jsonify({'success': True, 'channels': channels_list})
        else:
            return jsonify({'success': False, 'error': 'Не удалось добавить канал'}), 500
    except Exception as e:
        logger.error(f"Ошибка при добавлении канала: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/channels/<int:chat_id>/toggle', methods=['POST'])
def api_toggle_channel(chat_id):
    """API: Переключение статуса канала."""
    try:
        data = request.get_json()
        enabled = data.get('enabled', True)
        
        success = db.update_channel_enabled(chat_id, enabled)
        if success:
            return jsonify({'success': True, 'enabled': enabled})
        else:
            return jsonify({'success': False, 'error': 'Не удалось обновить статус'}), 500
    except Exception as e:
        logger.error(f"Ошибка при переключении канала: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/channels/<int:chat_id>', methods=['DELETE'])
def api_delete_channel(chat_id):
    """API: Удаление канала."""
    try:
        success = db.delete_channel(chat_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Не удалось удалить канал'}), 500
    except Exception as e:
        logger.error(f"Ошибка при удалении канала: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/notifications')
def notifications():
    """Страница управления уведомлениями."""
    schedules = db.get_notification_schedules()
    return render_template('notifications.html', schedules=schedules)


@app.route('/api/notifications', methods=['GET'])
def api_get_notifications():
    """API: Получение списка расписаний."""
    try:
        schedules = db.get_notification_schedules()
        return jsonify({'success': True, 'schedules': schedules})
    except Exception as e:
        logger.error(f"Ошибка при получении расписаний: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/notifications', methods=['POST'])
def api_add_notification():
    """API: Добавление нового расписания."""
    try:
        data = request.get_json()
        chat_id = data.get('chat_id')
        schedule_time = data.get('schedule_time')
        
        if not chat_id or not schedule_time:
            return jsonify({'success': False, 'error': 'Не указаны обязательные поля'}), 400
        
        schedule_id = db.add_notification_schedule(int(chat_id), schedule_time)
        
        if schedule_id:
            # Отправляем подтверждение о подключении к рассылке
            try:
                bot_sender.send_subscription_confirmation(int(chat_id), schedule_time)
                logger.info(f"Отправлено подтверждение о подключении к рассылке в чат {chat_id}")
            except Exception as e:
                logger.warning(f"Не удалось отправить подтверждение в чат {chat_id}: {e}")
            
            schedule = {
                'id': schedule_id,
                'chat_id': int(chat_id),
                'schedule_time': schedule_time,
                'enabled': True
            }
            return jsonify({'success': True, 'schedule': schedule})
        else:
            return jsonify({'success': False, 'error': 'Не удалось добавить расписание'}), 500
    except Exception as e:
        logger.error(f"Ошибка при добавлении расписания: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/notifications/<int:schedule_id>/toggle', methods=['POST'])
def api_toggle_notification(schedule_id):
    """API: Переключение статуса расписания."""
    try:
        data = request.get_json()
        enabled = data.get('enabled', True)
        
        success = db.update_schedule_enabled(schedule_id, enabled)
        if success:
            return jsonify({'success': True, 'enabled': enabled})
        else:
            return jsonify({'success': False, 'error': 'Не удалось обновить статус'}), 500
    except Exception as e:
        logger.error(f"Ошибка при переключении расписания: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/notifications/<int:schedule_id>', methods=['DELETE'])
def api_delete_notification(schedule_id):
    """API: Удаление расписания."""
    try:
        success = db.delete_schedule(schedule_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Не удалось удалить расписание'}), 500
    except Exception as e:
        logger.error(f"Ошибка при удалении расписания: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/notifications/test', methods=['POST'])
def api_test_notification():
    """API: Отправка тестового уведомления."""
    try:
        data = request.get_json()
        chat_id = data.get('chat_id')
        
        if not chat_id:
            return jsonify({'success': False, 'error': 'Не указан chat_id'}), 400
        
        success = bot_sender.send_test_notification(int(chat_id))
        
        if success:
            return jsonify({'success': True, 'message': 'Тестовое уведомление отправлено'})
        else:
            return jsonify({'success': False, 'error': 'Не удалось отправить уведомление. Проверьте BOT_TOKEN в .env'}), 500
    except Exception as e:
        logger.error(f"Ошибка при отправке тестового уведомления: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500




if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)


"""
Flask веб-приложение для управления Telethon и просмотра статистики сообщений.
"""

import os
import asyncio
import logging
import threading
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from dotenv import load_dotenv
from telethon.errors import SessionPasswordNeededError

from db import Database
from telethon_client import TelethonClient
from notification_scheduler import NotificationScheduler

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('flask_app.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')

# Глобальные переменные
db = Database()
telethon_client: TelethonClient = None
telethon_thread: threading.Thread = None
telethon_config: dict = {}  # Сохраняем конфигурацию для создания нового клиента в потоке
notification_scheduler = None  # NotificationScheduler instance


def run_telethon_listening():
    """Запуск прослушивания Telethon в отдельном потоке."""
    global telethon_config
    
    logger.info("="*80)
    logger.info("ФУНКЦИЯ run_telethon_listening ЗАПУЩЕНА")
    logger.info(f"Поток: {threading.current_thread().name}")
    logger.info(f"Конфигурация: {telethon_config}")
    logger.info("="*80)
    
    if not telethon_config:
        logger.error("❌ Конфигурация Telethon не найдена!")
        logger.error("telethon_config пуст или не содержит необходимых данных")
        return
    
    # Создаем новый event loop для этого потока
    logger.info("Создание нового event loop для потока...")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    logger.info("✅ Event loop создан и установлен")
    
    try:
        logger.info("="*80)
        logger.info("Создание Telethon клиента в отдельном потоке...")
        logger.info(f"API ID: {telethon_config.get('api_id')}")
        logger.info(f"Session Name: {telethon_config.get('session_name')}")
        logger.info("="*80)
        
        # Создаем новый клиент в этом потоке с его собственным event loop
        client = TelethonClient(
            telethon_config['api_id'],
            telethon_config['api_hash'],
            telethon_config['session_name'],
            db
        )
        logger.info("✅ Telethon клиент создан")
        
        # Подключаемся и запускаем прослушивание
        async def start():
            logger.info("="*80)
            logger.info("ШАГ 1: Подключение к Telegram...")
            logger.info("="*80)
            await client.client.connect()
            logger.info("✅ Подключение установлено")
            
            logger.info("="*80)
            logger.info("ШАГ 2: Проверка авторизации...")
            logger.info("="*80)
            is_authorized = await client.client.is_user_authorized()
            logger.info(f"Статус авторизации: {is_authorized}")
            
            if is_authorized:
                logger.info("="*80)
                logger.info("ШАГ 3: Клиент авторизован, запускаем прослушивание сообщений...")
                logger.info("="*80)
                
                # Получаем информацию о себе для проверки
                try:
                    me = await client.client.get_me()
                    logger.info(f"✅ Подключен как: {me.first_name} (@{me.username})")
                except Exception as e:
                    logger.warning(f"Не удалось получить информацию о пользователе: {e}")
                
                logger.info("="*80)
                logger.info("ЗАПУСК ПРОСЛУШИВАНИЯ СООБЩЕНИЙ...")
                logger.info("Ожидание новых сообщений...")
                logger.info("="*80)
                await client.start_listening()
            else:
                logger.error("="*80)
                logger.error("❌ КЛИЕНТ НЕ АВТОРИЗОВАН, ПРОСЛУШИВАНИЕ НЕ ЗАПУЩЕНО")
                logger.error("="*80)
        
        logger.info("="*80)
        logger.info("Запуск event loop для прослушивания...")
        logger.info("="*80)
        loop.run_until_complete(start())
    except Exception as e:
        logger.error("="*80)
        logger.error(f"❌ КРИТИЧЕСКАЯ ОШИБКА при прослушивании: {e}")
        logger.error("="*80, exc_info=True)
    finally:
        try:
            logger.info("Закрытие event loop...")
            loop.close()
            logger.info("✅ Event loop закрыт")
        except Exception as e:
            logger.error(f"Ошибка при закрытии loop: {e}")


@app.route('/')
def index():
    """Главная страница - редирект на логин или статистику."""
    # При перезапуске всегда проверяем авторизацию заново
    # Очищаем session и telethon_config, чтобы пользователь заново авторизовался
    if 'telethon_connected' in session and session['telethon_connected']:
        # Проверяем наличие конфигурации
        if not telethon_config or not telethon_config.get('session_name'):
            # Нет конфигурации, отправляем на логин
            session.clear()
            telethon_config.clear()
            return redirect(url_for('login'))
        
        # Проверяем, запущен ли поток прослушивания
        global telethon_thread
        if telethon_config and (telethon_thread is None or not telethon_thread.is_alive()):
            logger.warning("Поток прослушивания не запущен, запускаем...")
            telethon_thread = threading.Thread(target=run_telethon_listening, daemon=True, name="TelethonListener")
            telethon_thread.start()
            logger.info(f"✅ Поток прослушивания запущен: {telethon_thread.name}")
        return redirect(url_for('statistics'))
    
    # Очищаем session при перезапуске, если нет авторизации
    session.clear()
    telethon_config.clear()
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Страница входа - авторизация Telethon."""
    global telethon_client, telethon_thread
    
    if request.method == 'POST':
        try:
            api_id = int(request.form.get('api_id'))
            api_hash = request.form.get('api_hash')
            phone = request.form.get('phone')
            session_name = request.form.get('session_name', 'telethon_session')
            code = request.form.get('code')
            password = request.form.get('password')
            
            if not all([api_id, api_hash, phone]):
                flash('Заполните все обязательные поля', 'error')
                return render_template('login.html')
            
            # Создаем клиент Telethon
            telethon_client = TelethonClient(api_id, api_hash, session_name, db)
            
            # Подключаемся к Telegram
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                # Подключение
                try:
                    loop.run_until_complete(telethon_client.connect(phone=phone, code=code, password=password))
                except ValueError as ve:
                    # Если требуется код подтверждения
                    if "код подтверждения" in str(ve).lower() or "code" in str(ve).lower():
                        flash('Введите код подтверждения из Telegram', 'info')
                        return render_template('login.html', phone=phone, api_id=api_id, api_hash=api_hash, session_name=session_name, need_code=True)
                    # Если требуется пароль 2FA
                    elif "пароль" in str(ve).lower() or "password" in str(ve).lower():
                        flash('Требуется пароль двухфакторной аутентификации', 'error')
                        return render_template('login.html', phone=phone, api_id=api_id, api_hash=api_hash, session_name=session_name, need_code=True)
                    else:
                        raise
                
                # Проверяем авторизацию
                is_authorized = loop.run_until_complete(telethon_client.client.is_user_authorized())
                
                if not is_authorized:
                    flash('Не удалось авторизоваться. Проверьте данные', 'error')
                    return render_template('login.html', phone=phone, api_id=api_id, api_hash=api_hash, session_name=session_name, need_code=True)
                
                # Получаем список чатов
                dialogs = loop.run_until_complete(telethon_client.get_dialogs())
                
                # Сохраняем чаты в БД
                for chat_id, chat_title, chat_type in dialogs:
                    db.add_chat(chat_id, chat_title)
                
                # Сохраняем конфигурацию для создания клиента в отдельном потоке
                telethon_config['api_id'] = api_id
                telethon_config['api_hash'] = api_hash
                telethon_config['session_name'] = session_name
                
                # Отключаем клиент из основного потока
                try:
                    loop.run_until_complete(telethon_client.client.disconnect())
                except:
                    pass
                finally:
                    loop.close()
                
                session['telethon_connected'] = True
                session['dialogs'] = dialogs
                
                # Запускаем прослушивание в отдельном потоке (если еще не запущен)
                logger.info("="*60)
                logger.info("ПРОВЕРКА И ЗАПУСК ПОТОКА ПРОСЛУШИВАНИЯ")
                logger.info("="*60)
                logger.info(f"Текущий поток: {telethon_thread}")
                logger.info(f"Поток жив: {telethon_thread.is_alive() if telethon_thread else 'None'}")
                
                if telethon_thread is None or not telethon_thread.is_alive():
                    logger.info("Запуск нового потока прослушивания...")
                    telethon_thread = threading.Thread(target=run_telethon_listening, daemon=True, name="TelethonListener")
                    telethon_thread.start()
                    logger.info(f"✅ Поток прослушивания Telethon запущен: {telethon_thread.name} (ID: {telethon_thread.ident})")
                    logger.info(f"Поток активен: {telethon_thread.is_alive()}")
                else:
                    logger.info("⚠️ Поток прослушивания уже запущен, пропускаем")
                
                flash('Успешно подключено к Telegram!', 'success')
                return redirect(url_for('chats'))
                
            except ValueError as e:
                flash(str(e), 'error')
                if code:
                    return render_template('login.html', phone=phone, api_id=api_id, api_hash=api_hash, session_name=session_name, need_code=True)
                return render_template('login.html', phone=phone, api_id=api_id, api_hash=api_hash, session_name=session_name)
            except Exception as e:
                flash(f'Ошибка подключения: {str(e)}', 'error')
                logger.error(f"Ошибка подключения: {e}")
                if code:
                    return render_template('login.html', phone=phone, api_id=api_id, api_hash=api_hash, session_name=session_name, need_code=True)
                return render_template('login.html')
            finally:
                loop.close()
                
        except ValueError:
            flash('API ID должен быть числом', 'error')
        except Exception as e:
            flash(f'Ошибка: {str(e)}', 'error')
            logger.error(f"Ошибка: {e}")
    
    return render_template('login.html')


@app.route('/chats', methods=['GET', 'POST'])
def chats():
    """Страница выбора чатов для прослушивания."""
    if 'telethon_connected' not in session or not session['telethon_connected']:
        flash('Сначала войдите в систему', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        # Обновляем статусы чатов
        active_chats = request.form.getlist('active_chats')
        all_chats = db.get_all_chats()
        
        for chat_id, chat_title, _ in all_chats:
            is_active = str(chat_id) in active_chats
            db.set_chat_active(chat_id, is_active)
        
        flash('Настройки сохранены!', 'success')
        return redirect(url_for('chats'))
    
    # Получаем список всех чатов
    all_chats = db.get_all_chats()
    return render_template('chats.html', chats=all_chats)


@app.route('/statistics')
def statistics():
    """Страница статистики сообщений."""
    if 'telethon_connected' not in session or not session['telethon_connected']:
        flash('Сначала войдите в систему', 'error')
        return redirect(url_for('login'))
    
    total_messages = db.get_message_count()
    analyzed_messages = db.get_message_count(analyzed=True)
    unanalyzed_messages = db.get_message_count(analyzed=False)
    
    return render_template('statistics.html', 
                         total=total_messages,
                         analyzed=analyzed_messages,
                         unanalyzed=unanalyzed_messages)


@app.route('/notifications', methods=['GET', 'POST'])
def notifications():
    """Страница настроек уведомлений."""
    global notification_scheduler
    
    if 'telethon_connected' not in session or not session['telethon_connected']:
        flash('Сначала войдите в систему', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        enabled = request.form.get('enabled') == 'on'
        notification_time = request.form.get('notification_time')
        bot_token = request.form.get('bot_token')
        bot_chat_id = request.form.get('bot_chat_id')
        
        if enabled and not notification_time:
            flash('Укажите время уведомления', 'error')
            return redirect(url_for('notifications'))
        
        if enabled and not bot_chat_id:
            flash('Укажите ID чата для получения уведомлений', 'error')
            return redirect(url_for('notifications'))
        
        # Валидация chat_id - должен быть числовым ID
        bot_chat_id_cleaned = bot_chat_id.strip()
        if bot_chat_id_cleaned.startswith('@'):
            bot_chat_id_cleaned = bot_chat_id_cleaned[1:]
        
        # Проверяем, что это числовой ID
        if not bot_chat_id_cleaned.isdigit():
            flash('❌ Chat ID должен быть числом (например: 6888968647), а не username! Узнайте ваш ID у бота @userinfobot', 'error')
            return redirect(url_for('notifications'))
        
        # Логируем что сохраняем
        logger.info(f"💾 Сохранение настроек: bot_chat_id={bot_chat_id_cleaned} (тип: {type(bot_chat_id_cleaned).__name__})")
        
        # Используем токен из формы или из переменных окружения
        if not bot_token:
            bot_token = os.getenv('BOT_TOKEN')
        
        # Если токен все еще не указан, проверяем сохраненный в БД
        if not bot_token:
            existing_settings = db.get_notification_settings()
            if existing_settings and existing_settings.get('bot_token'):
                bot_token = existing_settings['bot_token']
        
        if enabled and not bot_token:
            flash('Укажите токен бота для отправки уведомлений', 'error')
            return redirect(url_for('notifications'))
        
        # Сохраняем настройки в БД (включая токен и очищенный числовой ID)
        db.save_notification_settings(enabled, notification_time, bot_chat_id_cleaned, bot_token)
        logger.info(f"✅ Настройки сохранены в БД: bot_chat_id={bot_chat_id_cleaned}")
        
        # Инициализируем или обновляем планировщик
        if not notification_scheduler:
            notification_scheduler = NotificationScheduler(db, bot_token)
        else:
            # Обновляем токен бота в планировщике
            notification_scheduler.bot_token = bot_token
        
        if enabled:
            notification_scheduler.update_schedule(enabled, notification_time, timezone_msk=True)
        else:
            notification_scheduler.stop_scheduler()
        
        flash('Настройки уведомлений сохранены!', 'success')
        return redirect(url_for('notifications'))
    
    # Получаем текущие настройки
    settings = db.get_notification_settings()
    return render_template('notifications.html', settings=settings)


@app.route('/notifications/test', methods=['POST'])
def test_notification():
    """Отправка тестового уведомления."""
    global notification_scheduler
    
    logger.info("="*60)
    logger.info("🔔 ПОЛУЧЕН ЗАПРОС НА ТЕСТОВОЕ УВЕДОМЛЕНИЕ")
    logger.info("="*60)
    
    if 'telethon_connected' not in session or not session['telethon_connected']:
        logger.warning("❌ Пользователь не авторизован")
        flash('Сначала войдите в систему', 'error')
        return redirect(url_for('login'))
    
    if not notification_scheduler:
        logger.warning("❌ Планировщик уведомлений не инициализирован")
        flash('Планировщик уведомлений не инициализирован', 'error')
        return redirect(url_for('notifications'))
    
    # Получаем chat_id из запроса (из формы)
    # Проверяем все возможные источники данных
    logger.info(f"📥 Request method: {request.method}")
    logger.info(f"📥 Request form: {request.form}")
    logger.info(f"📥 Request args: {request.args}")
    logger.info(f"📥 Request data: {request.data}")
    logger.info(f"📥 Request content_type: {request.content_type}")
    
    test_chat_id = request.form.get('chat_id')
    if not test_chat_id:
        # Пробуем получить из JSON, если это JSON запрос
        if request.is_json and request.json:
            test_chat_id = request.json.get('chat_id')
    
    logger.info(f"📥 Извлеченный chat_id из запроса: '{test_chat_id}'")
    
    # Если chat_id не в запросе, пробуем взять из настроек БД
    if not test_chat_id:
        settings = db.get_notification_settings()
        if settings and settings.get('bot_chat_id'):
            test_chat_id = settings['bot_chat_id']
            logger.info(f"📋 Chat ID взят из настроек БД: {test_chat_id}")
        else:
            logger.warning("❌ Chat ID не указан ни в запросе, ни в настройках")
            flash('Укажите Chat ID для тестового уведомления', 'error')
            return redirect(url_for('notifications'))
    else:
        logger.info(f"📋 Chat ID взят из запроса: {test_chat_id}")
    
    # Валидация chat_id - должен быть числом
    test_chat_id_cleaned = str(test_chat_id).strip()
    if test_chat_id_cleaned.startswith('@'):
        test_chat_id_cleaned = test_chat_id_cleaned[1:]
    
    if not test_chat_id_cleaned.isdigit():
        logger.warning(f"❌ Chat ID должен быть числом! Получено: {test_chat_id}")
        flash('Chat ID должен быть числом (например: 6888968647)', 'error')
        return redirect(url_for('notifications'))
    
    logger.info(f"✅ Все проверки пройдены, запускаем отправку тестового уведомления в chat_id={test_chat_id_cleaned}...")
    
    # Отправляем тестовое уведомление с указанным chat_id
    success = notification_scheduler.send_test_notification(test_chat_id_cleaned)
    
    if success:
        flash('✅ Тестовое уведомление отправлено! Проверьте Telegram.', 'success')
    else:
        # Получаем более детальную информацию об ошибке из логов
        error_msg = '❌ Не удалось отправить тестовое уведомление.\n\n'
        error_msg += 'Возможные причины:\n'
        error_msg += '1. Токен бота указан неправильно\n'
        error_msg += '2. Chat ID указан неправильно - используйте числовой ID (например: 6888968647), а не username\n'
        error_msg += '3. Вы не начали диалог с ботом - напишите боту /start\n'
        error_msg += '4. Бот заблокирован или удален\n\n'
        error_msg += '💡 Совет: Используйте числовой ID из @userinfobot, а не username!'
        flash(error_msg, 'error')
    
    return redirect(url_for('notifications'))


@app.route('/add_channel', methods=['GET', 'POST'])
def add_channel():
    """Страница добавления канала по ссылке-приглашению."""
    if 'telethon_connected' not in session or not session['telethon_connected']:
        flash('Сначала войдите в систему', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        invite_link = request.form.get('invite_link', '').strip()
        
        if not invite_link:
            flash('Введите ссылку-приглашение', 'error')
            return render_template('add_channel.html')
        
        try:
            # Создаем временный клиент для подписки на канал
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            temp_client = TelethonClient(
                telethon_config['api_id'],
                telethon_config['api_hash'],
                telethon_config['session_name'],
                db
            )
            
            async def add_channel_async():
                try:
                    await temp_client.connect()
                    
                    # Подписываемся на канал по ссылке
                    result = await temp_client.join_channel_by_invite(invite_link)
                    
                    if result:
                        chat_id, chat_title = result
                        db.add_chat(chat_id, chat_title, is_active=True)
                        flash(f'Канал "{chat_title}" успешно добавлен!', 'success')
                    else:
                        flash('Не удалось добавить канал. Проверьте ссылку.', 'error')
                finally:
                    if temp_client.client.is_connected():
                        await temp_client.client.disconnect()
            
            try:
                loop.run_until_complete(add_channel_async())
            finally:
                loop.close()
            
            return redirect(url_for('chats'))
            
        except Exception as e:
            flash(f'Ошибка при добавлении канала: {str(e)}', 'error')
            logger.error(f"Ошибка при добавлении канала: {e}", exc_info=True)
            return render_template('add_channel.html')
    
    return render_template('add_channel.html')


@app.route('/logout')
def logout():
    """Выход из системы."""
    global telethon_client, telethon_thread, telethon_config, notification_scheduler
    
    # Останавливаем планировщик уведомлений
    if notification_scheduler:
        notification_scheduler.stop_scheduler()
        notification_scheduler = None
    
    # Очищаем конфигурацию (поток остановится сам, так как клиент отключится)
    telethon_config.clear()
    telethon_client = None
    telethon_thread = None
    
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('login'))


if __name__ == '__main__':
    # Инициализируем планировщик уведомлений при запуске
    bot_token = os.getenv('BOT_TOKEN')
    notification_scheduler = NotificationScheduler(db, bot_token)
    
    # Загружаем настройки уведомлений и запускаем планировщик, если они включены
    settings = db.get_notification_settings()
    if settings and settings.get('enabled') and settings.get('notification_time'):
        notification_scheduler.update_schedule(True, settings['notification_time'], timezone_msk=True)
        logger.info(f"Планировщик уведомлений запущен. Время МСК: {settings['notification_time']}")
    
    print("\n" + "="*60)
    print("ЗАПУСК FLASK ПРИЛОЖЕНИЯ")
    print("="*60)
    print("Откройте браузер и перейдите по адресу: http://127.0.0.1:5000")
    print("Нажмите Ctrl+C для остановки.\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)


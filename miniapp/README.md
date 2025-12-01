# Telegram Mini App - Просмотр непроанализированных сообщений

Telegram Mini App для просмотра и управления непроанализированными сообщениями из базы данных.

## Описание

Это веб-приложение, которое работает внутри Telegram как Mini App и позволяет:
- Просматривать список непроанализированных сообщений
- Отмечать сообщения как проанализированные
- Видеть статистику по сообщениям
- Загружать сообщения порциями (пагинация)

## Установка

1. Установите зависимости:
```bash
pip install -r miniapp/requirements.txt
```

2. Настройте переменные окружения в `.env`:
```
MINIAPP_PORT=5001
FLASK_SECRET_KEY=your_secret_key
```

## Запуск

```bash
python miniapp/app.py
```

Приложение будет доступно по адресу: http://localhost:5001

## Настройка в Telegram Bot

### Вариант 1: Использование ngrok (для локальной разработки)

1. **Запустите Mini App с ngrok:**
   ```bash
   # Windows
   start_with_ngrok.bat
   
   # Linux/Mac
   ./start_with_ngrok.sh
   ```

2. **Скопируйте HTTPS URL из ngrok** (например: `https://abc123.ngrok-free.app`)

3. **Добавьте кнопку в бота:**
   ```python
   from telebot import types
   
   keyboard = types.InlineKeyboardMarkup()
   keyboard.add(types.InlineKeyboardButton(
       text="📋 Просмотр сообщений",
       web_app=types.WebAppInfo(url="https://YOUR_NGROK_URL.ngrok-free.app")
   ))
   ```

### Вариант 2: Через @BotFather (Menu Button)

1. Откройте @BotFather в Telegram
2. Отправьте `/mybots`
3. Выберите вашего бота
4. Выберите "Bot Settings" → "Menu Button"
5. Выберите "Configure menu button"
6. Отправьте текст кнопки (например: "Просмотр сообщений")
7. Отправьте URL: `https://YOUR_NGROK_URL.ngrok-free.app`

### Вариант 3: Деплой на сервер

Для продакшена задеплойте приложение на сервер с HTTPS и используйте постоянный URL.

**Подробная инструкция:** См. [NGROK_SETUP.md](NGROK_SETUP.md) или [QUICKSTART.md](QUICKSTART.md)

## API Endpoints

- `GET /api/messages/unanalyzed` - Получить непроанализированные сообщения
  - Параметры: `limit` (по умолчанию 50), `offset` (по умолчанию 0)
  
- `POST /api/messages/<message_id>/mark-analyzed` - Отметить сообщение как проанализированное

- `GET /api/stats` - Получить статистику по сообщениям

## База данных

Mini App использует ту же базу данных, что и другие модули:
- `telethon/telegram_messages.db`
- Читает из таблицы `messages`
- Обновляет поле `analyzed`

## Особенности

- ✅ Интеграция с Telegram WebApp API
- ✅ Адаптивный дизайн для мобильных устройств
- ✅ Поддержка темной темы Telegram
- ✅ Пагинация сообщений
- ✅ Массовая отметка сообщений
- ✅ Автоматическое обновление статистики

## Структура

```
miniapp/
├── app.py              # Flask приложение
├── templates/          # HTML шаблоны
│   └── index.html
├── static/            # Статические файлы
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
├── requirements.txt   # Зависимости
└── README.md          # Документация
```


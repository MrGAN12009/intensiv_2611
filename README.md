# Проект сбора и анализа сообщений Telegram

Проект состоит из двух компонентов:
1. **Flask веб-интерфейс** (`flask_telethon/`) - для управления Telethon и выбора чатов
2. **Telegram бот** (`bot/`) - для генерации выжимок по сообщениям

## Быстрый старт

### 1. Установка зависимостей

#### Flask приложение:
```bash
cd flask_telethon
python -m venv venv
venv\Scripts\activate  # Windows
# или
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

#### Telegram бот:
```bash
cd bot
python -m venv venv
venv\Scripts\activate  # Windows
# или
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

### 2. Настройка

#### Flask приложение:
Создайте файл `flask_telethon/.env`:
```env
SECRET_KEY=your-secret-key-change-in-production
```

#### Telegram бот:
Создайте файл `bot/.env`:
```env
BOT_TOKEN=your_telegram_bot_token
CLIENT_ID=your_gigachat_client_id
CLIENT_SECRET=your_gigachat_client_secret
```

### 3. Запуск

#### Запуск Flask приложения:
```bash
cd flask_telethon
python app.py
```
Откройте браузер: http://127.0.0.1:5000

#### Запуск Telegram бота:
```bash
cd bot
python bot.py
```

## Важно

- Оба проекта используют общую базу данных `telegram_messages.db`
- Рекомендуется запускать оба проекта из одной директории
- Сначала запустите Flask приложение и авторизуйтесь в Telegram
- Затем запустите бота для генерации выжимок

## Структура проекта

```
.
├── flask_telethon/      # Flask веб-интерфейс
│   ├── app.py          # Основное приложение
│   ├── db.py           # Работа с БД
│   ├── telethon_client.py  # Клиент Telethon
│   ├── templates/      # HTML шаблоны
│   └── requirements.txt
├── bot/                # Telegram бот
│   ├── bot.py          # Основной файл бота
│   ├── db.py           # Работа с БД
│   ├── gigachat_client.py  # Клиент GigaChat
│   └── requirements.txt
└── README.md           # Этот файл
```

## Документация

Подробная документация для каждого компонента:
- [Flask приложение](flask_telethon/README.md)
- [Telegram бот](bot/README.md)


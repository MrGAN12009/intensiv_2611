# Telegram Mini App - Статистика сообщений

Простое веб-приложение для отображения статистики по сообщениям из базы данных Telegram Messages Manager.

## Описание

Этот Mini App показывает:
- Общее количество сообщений
- Количество проанализированных сообщений
- Количество непроанализированных сообщений
- Количество активных чатов
- Последние 10 сообщений

## Установка

1. Установите зависимости:
```bash
pip install -r requirements.txt
```

## Запуск локально

```bash
python app.py
```

Приложение будет доступно по адресу: `http://127.0.0.1:5001`

## Запуск через ngrok для Telegram Mini App

### Шаг 1: Установите ngrok

Скачайте ngrok с официального сайта: https://ngrok.com/download

Или через пакетный менеджер:
- Windows (Chocolatey): `choco install ngrok`
- macOS (Homebrew): `brew install ngrok`
- Linux: скачайте с сайта или используйте snap: `snap install ngrok`

### Шаг 2: Зарегистрируйтесь на ngrok

1. Зарегистрируйтесь на https://dashboard.ngrok.com/signup
2. Получите authtoken на странице: https://dashboard.ngrok.com/get-started/your-authtoken
3. Выполните команду:
```bash
ngrok config add-authtoken YOUR_AUTHTOKEN
```

### Шаг 3: Запустите Flask приложение

В одной консоли:
```bash
cd miniapp
python app.py
```

### Шаг 4: Запустите ngrok

В другой консоли:
```bash
ngrok http 5001
```

Вы увидите что-то вроде:
```
Forwarding    https://abc123.ngrok-free.app -> http://localhost:5001
```

### Шаг 5: Настройте бота в Telegram

1. Откройте @BotFather в Telegram
2. Отправьте команду `/newapp`
3. Выберите вашего бота
4. Введите название Mini App (например: "Messages Statistics")
5. Введите описание (например: "Статистика по сообщениям")
6. Загрузите иконку (опционально)
7. Введите URL вашего ngrok туннеля: `https://abc123.ngrok-free.app`
8. Сохраните

### Шаг 6: Откройте Mini App

В Telegram найдите вашего бота и нажмите на кнопку "Open Mini App" или используйте команду `/start` и нажмите на кнопку в меню бота.

## Важные замечания

1. **HTTPS обязателен**: Telegram Mini App требует HTTPS, поэтому ngrok необходим
2. **Бесплатный ngrok**: Бесплатная версия ngrok дает случайный URL при каждом запуске. Для постоянного URL нужна платная подписка
3. **Автозапуск ngrok**: Для постоянной работы можно использовать ngrok с фиксированным доменом (платная подписка) или настроить автозапуск через systemd/supervisor
4. **Безопасность**: В продакшене используйте переменные окружения для конфигурации и добавьте аутентификацию

## Структура проекта

```
miniapp/
├── app.py              # Flask приложение
├── templates/
│   └── index.html      # HTML шаблон со статистикой
├── requirements.txt     # Зависимости Python
└── README.md           # Документация
```

## API Endpoints

- `GET /` - Главная страница со статистикой
- `GET /api/stats` - JSON API для получения статистики

## Использование в коде

Mini App автоматически определяет, запущен ли он внутри Telegram, и использует Telegram WebApp API для улучшения UX.


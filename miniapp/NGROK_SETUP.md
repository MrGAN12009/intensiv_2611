# Настройка ngrok для Telegram Mini App

Инструкция по запуску Mini App локально с использованием ngrok для доступа из Telegram.

## Шаг 1: Установка ngrok

### Windows:
1. Скачайте ngrok с официального сайта: https://ngrok.com/download
2. Распакуйте архив
3. Добавьте ngrok.exe в PATH или скопируйте в удобную директорию

### Альтернативно через Chocolatey:
```powershell
choco install ngrok
```

### Или через Scoop:
```powershell
scoop install ngrok
```

## Шаг 2: Регистрация и получение токена

1. Зарегистрируйтесь на https://dashboard.ngrok.com/signup
2. Получите авторизационный токен из Dashboard
3. Авторизуйтесь в ngrok:
```bash
ngrok config add-authtoken YOUR_AUTH_TOKEN
```

## Шаг 3: Запуск Mini App

### Вариант 1: Ручной запуск

1. **Терминал 1 - Запуск Flask приложения:**
```bash
cd miniapp
python app.py
```
Приложение запустится на http://localhost:5001

2. **Терминал 2 - Запуск ngrok:**
```bash
ngrok http 5001
```

3. Скопируйте HTTPS URL из ngrok (например: `https://abc123.ngrok-free.app`)

### Вариант 2: Использование скрипта (Windows)

Используйте готовый скрипт `start_with_ngrok.bat` или `start_with_ngrok.ps1`

## Шаг 4: Настройка в Telegram Bot

### Через код бота:

Добавьте кнопку с Mini App в ваш бот:

```python
from telebot import types

keyboard = types.InlineKeyboardMarkup()
keyboard.add(types.InlineKeyboardButton(
    text="📋 Просмотр сообщений",
    web_app=types.WebAppInfo(url="https://YOUR_NGROK_URL.ngrok-free.app")
))
```

### Через @BotFather:

1. Откройте @BotFather в Telegram
2. Отправьте `/mybots`
3. Выберите вашего бота
4. Выберите "Bot Settings" → "Menu Button"
5. Выберите "Configure menu button"
6. Отправьте текст кнопки (например: "Просмотр сообщений")
7. Отправьте URL: `https://YOUR_NGROK_URL.ngrok-free.app`

## Шаг 5: Проверка

1. Откройте вашего бота в Telegram
2. Нажмите на кнопку меню или отправьте команду
3. Mini App должен открыться внутри Telegram

## Важные замечания

⚠️ **HTTPS обязателен**: Telegram Mini App требует HTTPS, поэтому используйте ngrok (не локальный HTTP)

⚠️ **Динамический URL**: При каждом перезапуске ngrok URL меняется (если используете бесплатный план). Для постоянного URL нужен платный план ngrok.

⚠️ **CORS**: Flask приложение должно разрешать запросы от Telegram. Убедитесь, что CORS настроен правильно.

## Решение проблем

### Ошибка "Invalid WebApp URL"
- Убедитесь, что используете HTTPS URL от ngrok
- URL должен быть доступен публично (проверьте в браузере)

### Mini App не загружается
- Проверьте логи Flask приложения
- Проверьте логи ngrok
- Убедитесь, что Flask приложение запущено на правильном порту

### CORS ошибки
- Добавьте заголовки CORS в Flask приложение (см. app.py)


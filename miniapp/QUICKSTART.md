# Быстрый старт Mini App с ngrok

## Шаг 1: Установка ngrok

1. Скачайте ngrok: https://ngrok.com/download
2. Распакуйте и добавьте в PATH
3. Зарегистрируйтесь на https://dashboard.ngrok.com
4. Получите токен и выполните:
   ```bash
   ngrok config add-authtoken YOUR_TOKEN
   ```

## Шаг 2: Установка зависимостей

```bash
cd miniapp
pip install -r requirements.txt
```

## Шаг 3: Запуск

### Windows:
```bash
start_with_ngrok.bat
```

Или PowerShell:
```powershell
.\start_with_ngrok.ps1
```

### Linux/Mac:
```bash
chmod +x start_with_ngrok.sh
./start_with_ngrok.sh
```

### Вручную:

**Терминал 1:**
```bash
cd miniapp
python app.py
```

**Терминал 2:**
```bash
ngrok http 5001
```

## Шаг 4: Настройка бота

1. Скопируйте HTTPS URL из ngrok (например: `https://abc123.ngrok-free.app`)
2. Добавьте кнопку в бота:

```python
from telebot import types

keyboard = types.InlineKeyboardMarkup()
keyboard.add(types.InlineKeyboardButton(
    text="📋 Просмотр сообщений",
    web_app=types.WebAppInfo(url="https://YOUR_NGROK_URL.ngrok-free.app")
))
```

Или через @BotFather:
- `/mybots` → выберите бота → Bot Settings → Menu Button → Configure
- URL: `https://YOUR_NGROK_URL.ngrok-free.app`

## Готово! 🎉

Откройте бота в Telegram и нажмите на кнопку меню.


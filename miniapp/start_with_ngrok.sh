#!/bin/bash

echo "========================================"
echo "ЗАПУСК MINI APP С NGROK"
echo "========================================"
echo ""

# Проверка наличия ngrok
if ! command -v ngrok &> /dev/null; then
    echo "ОШИБКА: ngrok не найден в PATH"
    echo "Установите ngrok: https://ngrok.com/download"
    exit 1
fi

echo "[1/2] Запуск Flask приложения на порту 5001..."
python app.py &
FLASK_PID=$!

# Ждем немного, чтобы Flask успел запуститься
sleep 3

echo "[2/2] Запуск ngrok туннеля..."
echo ""
echo "========================================"
echo "NGROK ЗАПУЩЕН"
echo "========================================"
echo "Скопируйте HTTPS URL из окна ngrok"
echo "и используйте его для настройки бота в Telegram"
echo ""
echo "Нажмите Ctrl+C для остановки"
echo "========================================"
echo ""

# Запуск ngrok
ngrok http 5001

# Остановка Flask при остановке скрипта
trap "kill $FLASK_PID" EXIT


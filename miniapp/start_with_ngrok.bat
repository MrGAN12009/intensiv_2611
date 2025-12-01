@echo off
echo ========================================
echo ЗАПУСК MINI APP С NGROK
echo ========================================
echo.

REM Проверка наличия ngrok
where ngrok >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo ОШИБКА: ngrok не найден в PATH
    echo Установите ngrok и добавьте его в PATH
    echo Или укажите полный путь к ngrok.exe
    pause
    exit /b 1
)

echo [1/2] Запуск Flask приложения на порту 5001...
cd /d "%~dp0"
start "Flask Mini App" cmd /k "python app.py"

REM Ждем немного, чтобы Flask успел запуститься
timeout /t 3 /nobreak >nul

echo [2/2] Запуск ngrok туннеля...
echo.
echo ========================================
echo NGROK ЗАПУЩЕН
echo ========================================
echo Скопируйте HTTPS URL из окна ngrok
echo и используйте его для настройки бота в Telegram
echo.
echo Нажмите Ctrl+C для остановки
echo ========================================
echo.

ngrok http 5001

pause


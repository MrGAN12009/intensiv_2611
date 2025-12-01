# PowerShell скрипт для запуска Mini App с ngrok

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "ЗАПУСК MINI APP С NGROK" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Проверка наличия ngrok
$ngrokPath = Get-Command ngrok -ErrorAction SilentlyContinue
if (-not $ngrokPath) {
    Write-Host "ОШИБКА: ngrok не найден в PATH" -ForegroundColor Red
    Write-Host "Установите ngrok и добавьте его в PATH" -ForegroundColor Yellow
    Write-Host "Или укажите полный путь к ngrok.exe" -ForegroundColor Yellow
    Read-Host "Нажмите Enter для выхода"
    exit 1
}

Write-Host "[1/2] Запуск Flask приложения на порту 5001..." -ForegroundColor Green
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$scriptPath'; python app.py"

# Ждем немного, чтобы Flask успел запуститься
Start-Sleep -Seconds 3

Write-Host "[2/2] Запуск ngrok туннеля..." -ForegroundColor Green
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "NGROK ЗАПУЩЕН" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Скопируйте HTTPS URL из окна ngrok" -ForegroundColor Yellow
Write-Host "и используйте его для настройки бота в Telegram" -ForegroundColor Yellow
Write-Host ""
Write-Host "Нажмите Ctrl+C для остановки" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Запуск ngrok
ngrok http 5001


"""
Скрипт для запуска Flask веб-приложения.
"""

import os
import sys
from pathlib import Path

# Добавляем текущую директорию в путь
sys.path.insert(0, str(Path(__file__).parent))

from app import app

if __name__ == '__main__':
    # Запуск Flask приложения
    port = int(os.getenv('FLASK_PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'
    
    print("\n" + "="*60)
    print("ЗАПУСК FLASK ВЕБ-ПРИЛОЖЕНИЯ")
    print("="*60)
    print(f"Приложение доступно по адресу: http://localhost:{port}")
    print("Нажмите Ctrl+C для остановки.\n")
    
    app.run(debug=debug, host='0.0.0.0', port=port)


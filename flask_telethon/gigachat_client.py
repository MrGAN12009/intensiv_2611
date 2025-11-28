"""
Модуль для работы с GigaChat API - генерация выжимок текста.
"""

import os
import requests
import logging
from typing import Optional
from dotenv import load_dotenv
import urllib3

# Отключаем предупреждения о небезопасных SSL запросах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Загрузка переменных окружения из .env файла
load_dotenv()

logger = logging.getLogger(__name__)

# URL эндпоинтов GigaChat API
OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
CHAT_COMPLETIONS_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"


class GigaChatError(Exception):
    """Базовое исключение для ошибок GigaChat API."""
    pass


class GigaChatAuthError(GigaChatError):
    """Ошибка аутентификации в GigaChat API."""
    pass


class GigaChatAPIError(GigaChatError):
    """Ошибка при запросе к GigaChat API."""
    pass


class GigaChatClient:
    """Класс для работы с GigaChat API."""
    
    def __init__(self, client_id: Optional[str] = None, client_secret: Optional[str] = None):
        """
        Инициализация клиента GigaChat.
        
        Args:
            client_id: CLIENT_ID из .env (если не указан, берется из переменных окружения)
            client_secret: CLIENT_SECRET из .env (если не указан, берется из переменных окружения)
        """
        if client_id is None:
            client_id = os.getenv("CLIENT_ID")
        if client_secret is None:
            client_secret = os.getenv("CLIENT_SECRET")
        
        if not client_id or not client_secret:
            raise GigaChatAuthError(
                "CLIENT_ID и CLIENT_SECRET должны быть установлены в переменных окружения или .env файле"
            )
        
        self.client_id = client_id.strip().strip('"').strip("'")
        self.client_secret = client_secret.strip().strip('"').strip("'")
        
        logger.info("GigaChat клиент инициализирован")
    
    def get_access_token(self) -> str:
        """
        Получение OAuth токена доступа для GigaChat API.
        
        Returns:
            str: Access token для использования в API запросах
            
        Raises:
            GigaChatAuthError: Если не удалось получить токен
        """
        try:
            logger.info("Получение токена доступа...")
            
            # RqUID должен быть равен CLIENT_ID
            rquid = self.client_id
            
            # Запрос токена
            response = requests.post(
                OAUTH_URL,
                data={
                    "scope": "GIGACHAT_API_PERS"
                },
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                    "RqUID": rquid,
                    "Authorization": f"Basic {self.client_secret}"
                },
                verify=False,
                timeout=10
            )
            
            if response.status_code != 200:
                logger.error(f"Ошибка получения токена: {response.status_code} - {response.text}")
                raise GigaChatAuthError(
                    f"Не удалось получить токен. Код ответа: {response.status_code}. Ответ: {response.text}"
                )
            
            token_data = response.json()
            access_token = token_data.get("access_token")
            
            if not access_token:
                raise GigaChatAuthError("Токен не найден в ответе API")
            
            logger.info("Токен успешно получен")
            return access_token
            
        except requests.exceptions.SSLError as e:
            logger.error(f"Ошибка SSL при получении токена: {e}")
            raise GigaChatAuthError(f"Ошибка SSL: {e}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка сети при получении токена: {e}")
            raise GigaChatAuthError(f"Ошибка сети: {e}")
        except Exception as e:
            logger.error(f"Неожиданная ошибка при получении токена: {e}")
            raise GigaChatAuthError(f"Неожиданная ошибка: {e}")
    
    def generate_summary(self, text: str) -> str:
        """
        Генерация краткой выжимки текста через GigaChat API.
        
        Args:
            text: Текст для обработки
            
        Returns:
            str: Краткая выжимка текста
            
        Raises:
            GigaChatError: Если произошла ошибка при запросе к API
        """
        if not text or not text.strip():
            raise ValueError("Текст не может быть пустым")
        
        try:
            # Получаем токен доступа
            access_token = self.get_access_token()
            
            logger.info("Отправка запроса на генерацию выжимки...")
            
            # Формируем запрос к API
            payload = {
                "model": "GigaChat",
                "messages": [
                    {
                        "role": "system",
                        "content": "Ты – ассистент, который делает краткие выжимки текста."
                    },
                    {
                        "role": "user",
                        "content": text
                    }
                ]
            }
            
            # Отправляем запрос
            response = requests.post(
                CHAT_COMPLETIONS_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                },
                verify=False,
                timeout=30
            )
            
            if response.status_code != 200:
                logger.error(f"Ошибка API: {response.status_code} - {response.text}")
                raise GigaChatAPIError(
                    f"Ошибка при запросе к API. Код ответа: {response.status_code}. "
                    f"Ответ: {response.text}"
                )
            
            # Парсим ответ
            response_data = response.json()
            
            # Извлекаем текст выжимки из ответа
            choices = response_data.get("choices", [])
            if not choices:
                raise GigaChatAPIError("Ответ API не содержит choices")
            
            message = choices[0].get("message", {})
            summary = message.get("content", "")
            
            if not summary:
                raise GigaChatAPIError("Ответ API не содержит текста выжимки")
            
            logger.info("Выжимка успешно сгенерирована")
            return summary.strip()
            
        except GigaChatError:
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка сети при запросе к API: {e}")
            raise GigaChatAPIError(f"Ошибка сети: {e}")
        except Exception as e:
            logger.error(f"Неожиданная ошибка при генерации выжимки: {e}")
            raise GigaChatAPIError(f"Неожиданная ошибка: {e}")


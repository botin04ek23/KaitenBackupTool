"""
Kaiten API Client
Клиент для работы с API Kaiten
"""

import requests
import json
import logging
import time
import re
from typing import Dict, List, Optional

# Настройка логирования
logger = logging.getLogger(__name__)


def _sanitize_log_message(message: str, token: str = None) -> str:
    """
    Очистка сообщения лога от чувствительных данных
    
    Args:
        message: Сообщение для логирования
        token: Токен для маскировки (опционально)
        
    Returns:
        Очищенное сообщение
    """
    if not message:
        return message
    
    # Маскируем токены в формате Bearer token
    message = re.sub(r'Bearer\s+[A-Za-z0-9_-]+', 'Bearer [REDACTED]', message, flags=re.IGNORECASE)
    
    # Маскируем токены в заголовках Authorization
    message = re.sub(r'Authorization:\s*Bearer\s+[A-Za-z0-9_-]+', 'Authorization: Bearer [REDACTED]', message, flags=re.IGNORECASE)
    
    # Если передан токен, маскируем его в любом месте
    if token:
        message = message.replace(token, '[REDACTED]')
    
    # Маскируем возможные токены в JSON ответах
    message = re.sub(r'"token":\s*"[^"]+"', '"token": "[REDACTED]"', message, flags=re.IGNORECASE)
    message = re.sub(r'"api_key":\s*"[^"]+"', '"api_key": "[REDACTED]"', message, flags=re.IGNORECASE)
    message = re.sub(r'"access_token":\s*"[^"]+"', '"access_token": "[REDACTED]"', message, flags=re.IGNORECASE)
    
    return message


class KaitenAPIClient:
    """Клиент для работы с API Kaiten"""
    
    def __init__(self, domain: str, token: str):
        """
        Инициализация клиента
        
        Args:
            domain: Домен Kaiten (например, mycompany.kaiten.ru)
            token: API токен для авторизации
        """
        # Убираем протокол, если он есть
        domain = domain.strip().replace("https://", "").replace("http://", "")
        # Убираем слэш в конце, если есть
        domain = domain.rstrip("/")
        # Убираем /api/latest или /api/v1 если пользователь их добавил
        domain = domain.replace("/api/latest", "").replace("/api/v1", "").rstrip("/")
        
        self.domain = domain
        self.base_url = f"https://{domain}/api/latest"
        self.token = token  # Хранится только в памяти, не логируется
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
        # Статистика ошибок для отчета
        self.failed_requests = []  # Список неудачных запросов: [{"endpoint": "...", "error": "...", "attempts": 3}]
        
        logger.info(f"Инициализирован API клиент для домена: {self.domain}")
        logger.info(f"Base URL: {self.base_url}")
    
    def test_connection(self) -> bool:
        """Проверка подключения к API через получение списка пользователей"""
        test_url = f"{self.base_url}/users"
        logger.info(f"Попытка подключения к: {test_url}")
        
        try:
            response = self.session.get(test_url, timeout=10, params={"limit": 1})
            logger.info(f"Ответ сервера: статус {response.status_code}")
            
            if response.status_code == 200:
                logger.info(f"Подключение к API успешно")
                return True
            else:
                logger.error(f"Ошибка подключения: статус {response.status_code}")
                try:
                    sanitized_response = _sanitize_log_message(response.text[:500], self.token)
                    logger.error(f"Ответ сервера: {sanitized_response}")
                except:
                    pass
                return False
        except requests.exceptions.Timeout:
            logger.error(f"Таймаут при подключении к API. URL: {test_url}")
            return False
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Ошибка соединения: {e}")
            logger.error(f"Проверьте правильность домена: {self.domain}")
            logger.error(f"Убедитесь, что домен в формате: yourcompany.kaiten.ru")
            return False
        except requests.exceptions.SSLError as e:
            logger.error(f"Ошибка SSL: {e}")
            logger.error(f"Проверьте правильность домена: {self.domain}")
            return False
        except Exception as e:
            logger.error(f"Неожиданная ошибка при подключении: {e}")
            logger.error(f"URL: {test_url}")
            return False
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None, max_retries: int = 3) -> Optional[Dict]:
        """
        Выполнение GET запроса к API с повторными попытками при таймаутах
        
        Args:
            endpoint: Эндпоинт API
            params: Параметры запроса
            max_retries: Максимальное количество попыток (по умолчанию 3)
            
        Returns:
            JSON ответ или None в случае ошибки
        """
        url = f"{self.base_url}/{endpoint}"
        last_error = None
        
        for attempt in range(1, max_retries + 1):
            try:
                logger.debug(f"Запрос к {url} с параметрами {params} (попытка {attempt}/{max_retries})")
                response = self.session.get(url, params=params, timeout=30)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.Timeout as e:
                last_error = f"Таймаут при запросе к {endpoint}"
                if attempt < max_retries:
                    logger.warning(f"{last_error} (попытка {attempt}/{max_retries}), повторная попытка через 2 секунды...")
                    time.sleep(2)  # Небольшая задержка перед повторной попыткой
                    continue
                else:
                    logger.error(f"{last_error} (попытка {attempt}/{max_retries}), все попытки исчерпаны")
                    # Сохраняем информацию о неудачном запросе
                    self.failed_requests.append({
                        "endpoint": endpoint,
                        "url": url,
                        "params": params,
                        "error": "Timeout",
                        "error_message": str(e),
                        "attempts": max_retries
                    })
                    return None
            except requests.exceptions.HTTPError as e:
                last_error = f"HTTP ошибка при запросе к {endpoint}: {e}"
                logger.error(last_error)
                if hasattr(e.response, 'status_code'):
                    if e.response.status_code == 401:
                        logger.error("Ошибка авторизации. Проверьте токен.")
                    elif e.response.status_code == 404:
                        logger.error(f"Ресурс не найден: {endpoint}")
                    elif e.response.status_code == 403:
                        logger.error("Доступ запрещен. Проверьте права токена.")
                # HTTP ошибки не повторяем (кроме таймаутов)
                # Но некоторые HTTP ошибки могут быть временными (500, 502, 503, 504)
                status_code = e.response.status_code if hasattr(e, 'response') and e.response else None
                if status_code in [500, 502, 503, 504] and attempt < max_retries:
                    # Повторяем попытку для временных серверных ошибок
                    logger.warning(f"{last_error} (попытка {attempt}/{max_retries}), повторная попытка через 2 секунды...")
                    time.sleep(2)
                    continue
                
                self.failed_requests.append({
                    "endpoint": endpoint,
                    "url": url,
                    "params": params,
                    "error": f"HTTP {status_code if status_code else 'Unknown'}",
                    "error_message": str(e),
                    "attempts": attempt
                })
                return None
            except requests.exceptions.ConnectionError as e:
                last_error = f"Ошибка соединения при запросе к {endpoint}: {e}"
                # Ошибки соединения тоже можно повторять
                if attempt < max_retries:
                    logger.warning(f"{last_error} (попытка {attempt}/{max_retries}), повторная попытка через 2 секунды...")
                    time.sleep(2)  # Небольшая задержка перед повторной попыткой
                    continue
                else:
                    logger.error(f"{last_error} (попытка {attempt}/{max_retries}), все попытки исчерпаны")
                    self.failed_requests.append({
                        "endpoint": endpoint,
                        "url": url,
                        "params": params,
                        "error": "ConnectionError",
                        "error_message": str(e),
                        "attempts": max_retries
                    })
                    return None
            except requests.exceptions.RequestException as e:
                last_error = f"Ошибка запроса к {endpoint}: {e}"
                logger.error(last_error)
                self.failed_requests.append({
                    "endpoint": endpoint,
                    "url": url,
                    "params": params,
                    "error": "RequestException",
                    "error_message": str(e),
                    "attempts": attempt
                })
                return None
            except json.JSONDecodeError as e:
                last_error = f"Ошибка парсинга JSON ответа от {endpoint}: {e}"
                logger.error(last_error)
                # Ошибки парсинга не повторяем
                self.failed_requests.append({
                    "endpoint": endpoint,
                    "url": url,
                    "params": params,
                    "error": "JSONDecodeError",
                    "error_message": str(e),
                    "attempts": attempt
                })
                return None
            except Exception as e:
                last_error = f"Неожиданная ошибка при запросе к {endpoint}: {e}"
                logger.error(last_error)
                self.failed_requests.append({
                    "endpoint": endpoint,
                    "url": url,
                    "params": params,
                    "error": "Exception",
                    "error_message": str(e),
                    "attempts": attempt
                })
                return None
        
        # Если дошли сюда, значит все попытки исчерпаны
        return None
    
    def get_failed_requests_summary(self) -> Dict:
        """
        Получить сводку по неудачным запросам
        
        Returns:
            Словарь со статистикой ошибок
        """
        if not self.failed_requests:
            return {}
        
        summary = {
            "total_failed": len(self.failed_requests),
            "by_error_type": {},
            "by_endpoint": {},
            "details": self.failed_requests
        }
        
        # Группируем по типу ошибки
        for req in self.failed_requests:
            error_type = req.get("error", "Unknown")
            summary["by_error_type"][error_type] = summary["by_error_type"].get(error_type, 0) + 1
            
            # Группируем по endpoint
            endpoint = req.get("endpoint", "Unknown")
            summary["by_endpoint"][endpoint] = summary["by_endpoint"].get(endpoint, 0) + 1
        
        return summary
    
    def get_space(self, space_id: str) -> Optional[Dict]:
        """
        Получение информации о пространстве
        
        Args:
            space_id: ID пространства
            
        Returns:
            Данные пространства
        """
        return self._make_request(f"spaces/{space_id}")
    
    def get_boards(self, space_id: str) -> List[Dict]:
        """
        Получение списка досок в пространстве
        
        Args:
            space_id: ID пространства
            
        Returns:
            Список досок
        """
        # Правильный endpoint: /spaces/{space_id}/boards
        result = self._make_request(f"spaces/{space_id}/boards")
        if result and isinstance(result, list):
            return result
        return []
    
    def get_board(self, board_id: int) -> Optional[Dict]:
        """
        Получение полной информации о доске
        
        Args:
            board_id: ID доски
            
        Returns:
            Данные доски
        """
        return self._make_request(f"boards/{board_id}")
    
    def get_cards(self, board_id: int, limit: int = 100) -> List[Dict]:
        """
        Получение карточек доски
        
        Args:
            board_id: ID доски
            limit: Максимальное количество карточек за запрос
            
        Returns:
            Список карточек
        """
        all_cards = []
        offset = 0
        
        # Правильный endpoint: /cards?board_id={board_id}
        while True:
            result = self._make_request(
                "cards",
                params={
                    "board_id": board_id,
                    "limit": limit,
                    "offset": offset
                }
            )
            
            if not result:
                break
            
            if isinstance(result, list):
                cards = result
            elif isinstance(result, dict) and "data" in result:
                cards = result["data"]
            else:
                break
            
            if not cards:
                break
            
            all_cards.extend(cards)
            
            # Если получили меньше limit, значит это последняя порция
            if len(cards) < limit:
                break
            
            offset += limit
        
        logger.info(f"Получено {len(all_cards)} карточек для доски {board_id}")
        
        # Собираем все ID чеклистов из ответа GET /cards
        all_checklist_ids = []
        for card in all_cards:
            checklist_ids = card.get("checklists")
            if checklist_ids and isinstance(checklist_ids, list) and len(checklist_ids) > 0:
                # Если это массив ID (числа или строки)
                if isinstance(checklist_ids[0], (int, str)):
                    all_checklist_ids.extend([str(cid) for cid in checklist_ids])
        
        # Получаем полные данные чеклистов по ID (один раз для всех карточек)
        checklists_dict = {}
        if all_checklist_ids:
            unique_checklist_ids = list(set(all_checklist_ids))
            logger.info(f"Найдено {len(unique_checklist_ids)} уникальных чеклистов для получения")
            for checklist_id in unique_checklist_ids:
                try:
                    checklist = self.get_checklist(int(checklist_id))
                    if checklist:
                        checklists_dict[str(checklist_id)] = checklist
                except (ValueError, TypeError) as e:
                    logger.debug(f"Неверный ID чеклиста {checklist_id}: {e}")
                    continue
        
        # Получаем детальную информацию по каждой карточке
        detailed_cards = []
        for i, card in enumerate(all_cards):
            card_id = card.get("id")
            if card_id:
                if (i + 1) % 10 == 0:
                    logger.info(f"Обработано карточек: {i + 1}/{len(all_cards)}")
                detailed_card = self.get_card(card_id)
                if detailed_card:
                    # Заменяем ID чеклистов на полные объекты чеклистов из словаря
                    checklist_ids = detailed_card.get("checklists")
                    if checklist_ids and isinstance(checklist_ids, list) and len(checklist_ids) > 0:
                        if isinstance(checklist_ids[0], (int, str)):
                            # Это массив ID, заменяем на полные объекты
                            full_checklists = []
                            for cid in checklist_ids:
                                checklist = checklists_dict.get(str(cid))
                                if checklist:
                                    full_checklists.append(checklist)
                            if full_checklists:
                                detailed_card["checklists"] = full_checklists
                            elif checklist_ids:
                                # Если не удалось получить чеклисты, оставляем ID
                                logger.debug(f"Не удалось получить чеклисты для карточки {card_id}, оставляем ID")
                    detailed_cards.append(detailed_card)
        
        return detailed_cards
    
    def get_card(self, card_id: int) -> Optional[Dict]:
        """
        Получение детальной информации о карточке
        
        Args:
            card_id: ID карточки
            
        Returns:
            Данные карточки
        """
        card = self._make_request(f"cards/{card_id}")
        
        if card:
            # Получаем комментарии (если они не включены в ответ карточки)
            if "comments" not in card or not card.get("comments"):
                comments = self.get_card_comments(card_id)
                if comments:
                    card["comments"] = comments
            
            # Получаем файлы (если они не включены в ответ карточки)
            if "files" not in card or not card.get("files"):
                files = self.get_card_files(card_id)
                if files:
                    card["files"] = files
            
            # Получаем чеклисты по ID из массива checklists
            # В ответе GET /cards может быть массив checklists с ID чеклистов
            # Запросы к чеклистам выполняются ТОЛЬКО если есть ID чеклистов в ответе карточки
            checklist_ids = card.get("checklists")
            if checklist_ids and isinstance(checklist_ids, list) and len(checklist_ids) > 0:
                # Проверяем, это массив ID (числа/строки) или уже полные объекты
                if isinstance(checklist_ids[0], (int, str)):
                    # Это массив ID, получаем полные данные чеклистов
                    full_checklists = []
                    for checklist_id in checklist_ids:
                        checklist = self.get_checklist(checklist_id)
                        if checklist:
                            full_checklists.append(checklist)
                    if full_checklists:
                        card["checklists"] = full_checklists
                # Если это уже полные объекты чеклистов (словари), оставляем как есть
            # Если массив checklists отсутствует, пустой или None - НЕ делаем запросы
        
        return card
    
    def get_card_comments(self, card_id: int) -> List[Dict]:
        """Получение комментариев карточки"""
        result = self._make_request(f"cards/{card_id}/comments")
        if result and isinstance(result, list):
            return result
        return []
    
    def get_card_files(self, card_id: int) -> List[Dict]:
        """Получение файлов карточки"""
        result = self._make_request(f"cards/{card_id}/files")
        if result and isinstance(result, list):
            return result
        return []
    
    def get_card_checklists(self, card_id: int) -> List[Dict]:
        """
        Получение чеклистов карточки через endpoint /cards/{card_id}/checklists
        
        Примечание: Этот endpoint может возвращать 405 Method Not Allowed.
        В таком случае чеклисты нужно получать по ID из массива checklists в ответе GET /cards/{card_id}
        """
        try:
            result = self._make_request(f"cards/{card_id}/checklists")
            if result and isinstance(result, list):
                return result
        except Exception as e:
            # Если endpoint не поддерживается, возвращаем пустой список
            logger.debug(f"Не удалось получить чеклисты для карточки {card_id} через /checklists endpoint: {e}")
        return []
    
    def get_checklist(self, checklist_id: int) -> Optional[Dict]:
        """
        Получение чеклиста по ID
        
        Args:
            checklist_id: ID чеклиста
            
        Returns:
            Данные чеклиста или None
        """
        try:
            result = self._make_request(f"checklists/{checklist_id}")
            if result and isinstance(result, dict):
                return result
        except Exception as e:
            logger.debug(f"Не удалось получить чеклист {checklist_id}: {e}")
        return None
    
    def get_columns(self, board_id: int) -> List[Dict]:
        """
        Получение колонок доски
        
        Args:
            board_id: ID доски
            
        Returns:
            Список колонок
        """
        # Endpoint: /boards/{board_id}/columns
        result = self._make_request(f"boards/{board_id}/columns")
        if result and isinstance(result, list):
            logger.info(f"Получено {len(result)} колонок для доски {board_id}")
            return result
        return []
    
    def get_lanes(self, board_id: int) -> List[Dict]:
        """
        Получение дорожек (lanes) доски
        
        Args:
            board_id: ID доски
            
        Returns:
            Список дорожек
        """
        # Endpoint: /boards/{board_id}/lanes
        result = self._make_request(f"boards/{board_id}/lanes")
        if result and isinstance(result, list):
            logger.info(f"Получено {len(result)} дорожек для доски {board_id}")
            return result
        return []
    
    def get_users(self, limit: int = 100) -> List[Dict]:
        """
        Получение списка пользователей
        
        Args:
            limit: Максимальное количество пользователей за запрос
            
        Returns:
            Список пользователей
        """
        all_users = []
        offset = 0
        
        # Endpoint: /users с пагинацией
        while True:
            result = self._make_request(
                "users",
                params={
                    "limit": limit,
                    "offset": offset
                }
            )
            
            if not result:
                break
            
            if isinstance(result, list):
                users = result
            elif isinstance(result, dict) and "data" in result:
                users = result["data"]
            else:
                break
            
            if not users:
                break
            
            all_users.extend(users)
            
            # Если получили меньше limit, значит это последняя порция
            if len(users) < limit:
                break
            
            offset += limit
        
        logger.info(f"Получено {len(all_users)} пользователей")
        return all_users
    
    def get_custom_fields(self, space_id: str = None, limit: int = 100) -> List[Dict]:
        """
        Получение пользовательских полей (custom properties)
        
        Использует endpoint: GET /company/custom-properties
        
        Args:
            space_id: ID пространства (опционально, не используется для company endpoint)
            limit: Максимальное количество за запрос
            
        Returns:
            Список пользовательских полей
        """
        all_fields = []
        offset = 0
        
        # Используем endpoint company/custom-properties
        endpoint = "company/custom-properties"
        
        logger.info(f"Получение custom properties через endpoint: {endpoint}")
        
        # Пробуем сначала без пагинации (многие company endpoints возвращают все данные сразу)
        result = self._make_request(endpoint)
        
        if result:
            # Обрабатываем разные форматы ответа
            if isinstance(result, list):
                all_fields = result
            elif isinstance(result, dict):
                # Может быть обернут в объект с ключом data или items
                if "data" in result:
                    all_fields = result["data"]
                elif "items" in result:
                    all_fields = result["items"]
                elif "custom_properties" in result:
                    all_fields = result["custom_properties"]
                else:
                    # Если это один объект, оборачиваем в список
                    all_fields = [result] if result else []
            else:
                all_fields = []
            
            # Если получили данные и это список, проверяем, нужна ли пагинация
            # (если получили ровно limit элементов, возможно есть еще)
            if isinstance(all_fields, list) and len(all_fields) >= limit:
                # Пробуем получить следующую страницу для проверки пагинации
                logger.debug(f"Получено {len(all_fields)} элементов, проверяем наличие следующей страницы...")
                next_result = self._make_request(
                    endpoint,
                    params={
                        "limit": limit,
                        "offset": limit
                    }
                )
                if next_result:
                    # Если есть следующая страница, продолжаем пагинацию
                    logger.debug("Обнаружена пагинация, продолжаем получение...")
                    offset = limit
                    while True:
                        if isinstance(next_result, list):
                            next_fields = next_result
                        elif isinstance(next_result, dict):
                            if "data" in next_result:
                                next_fields = next_result["data"]
                            elif "items" in next_result:
                                next_fields = next_result["items"]
                            elif "custom_properties" in next_result:
                                next_fields = next_result["custom_properties"]
                            else:
                                next_fields = []
                        else:
                            break
                        
                        if not next_fields:
                            break
                        
                        all_fields.extend(next_fields)
                        
                        if len(next_fields) < limit:
                            break
                        
                        offset += limit
                        next_result = self._make_request(
                            endpoint,
                            params={
                                "limit": limit,
                                "offset": offset
                            }
                        )
                        if not next_result:
                            break
        else:
            # Если без параметров не получилось, пробуем с пагинацией
            logger.debug("Попытка получить custom-properties с пагинацией...")
            while True:
                try:
                    result = self._make_request(
                        endpoint,
                        params={
                            "limit": limit,
                            "offset": offset
                        }
                    )
                    
                    if not result:
                        break
                    
                    # Обрабатываем разные форматы ответа
                    if isinstance(result, list):
                        fields = result
                    elif isinstance(result, dict):
                        if "data" in result:
                            fields = result["data"]
                        elif "items" in result:
                            fields = result["items"]
                        elif "custom_properties" in result:
                            fields = result["custom_properties"]
                        else:
                            fields = []
                    else:
                        break
                    
                    if not fields:
                        break
                    
                    all_fields.extend(fields)
                    
                    if len(fields) < limit:
                        break
                    
                    offset += limit
                except Exception as e:
                    logger.debug(f"Ошибка при получении custom-properties (offset={offset}): {e}")
                    break
        
        logger.info(f"Получено {len(all_fields)} пользовательских полей (custom properties)")
        return all_fields
    
    def get_folders(self, space_id: str = None, limit: int = 100) -> List[Dict]:
        """
        Получение папок
        
        Args:
            space_id: ID пространства (опционально)
            limit: Максимальное количество за запрос
            
        Returns:
            Список папок
        """
        all_folders = []
        offset = 0
        
        # Пробуем разные endpoints
        endpoints_to_try = []
        if space_id:
            endpoints_to_try = [
                f"spaces/{space_id}/folders",
                "folders"  # Глобальный endpoint
            ]
        else:
            endpoints_to_try = ["folders"]
        
        endpoint = None
        for ep in endpoints_to_try:
            try:
                result = self._make_request(
                    ep,
                    params={
                        "limit": limit,
                        "offset": offset
                    }
                )
                if result is not None:
                    endpoint = ep
                    break
            except Exception as e:
                logger.debug(f"Не удалось использовать endpoint {ep}: {e}")
                continue
        
        if not endpoint:
            logger.warning("Не удалось найти рабочий endpoint для folders")
            # Пробуем извлечь папки из данных пространства
            if space_id:
                try:
                    space = self.get_space(space_id)
                    if space and "folders" in space:
                        all_folders = space["folders"] if isinstance(space["folders"], list) else []
                        logger.info(f"Получено {len(all_folders)} папок из данных пространства")
                        return all_folders
                except Exception as e:
                    logger.debug(f"Не удалось получить папки из пространства: {e}")
            return []
        
        while True:
            try:
                result = self._make_request(
                    endpoint,
                    params={
                        "limit": limit,
                        "offset": offset
                    }
                )
                
                if not result:
                    break
                
                if isinstance(result, list):
                    folders = result
                elif isinstance(result, dict) and "data" in result:
                    folders = result["data"]
                else:
                    break
                
                if not folders:
                    break
                
                all_folders.extend(folders)
                
                if len(folders) < limit:
                    break
                
                offset += limit
            except Exception as e:
                logger.debug(f"Ошибка при получении folders (offset={offset}): {e}")
                break
        
        logger.info(f"Получено {len(all_folders)} папок")
        return all_folders
    
    def get_documents(self, space_id: str = None, limit: int = 100) -> List[Dict]:
        """
        Получение документов
        
        Args:
            space_id: ID пространства (опционально)
            limit: Максимальное количество за запрос
            
        Returns:
            Список документов с полными данными
        """
        all_documents = []
        offset = 0
        
        # Пробуем разные endpoints
        endpoints_to_try = []
        if space_id:
            endpoints_to_try = [
                f"spaces/{space_id}/documents",
                "documents"  # Глобальный endpoint
            ]
        else:
            endpoints_to_try = ["documents"]
        
        endpoint = None
        document_ids = []
        for ep in endpoints_to_try:
            try:
                result = self._make_request(
                    ep,
                    params={
                        "limit": limit,
                        "offset": offset
                    }
                )
                if result is not None:
                    endpoint = ep
                    # Собираем ID документов
                    if isinstance(result, list):
                        document_ids = [doc.get("id") if isinstance(doc, dict) else doc for doc in result]
                    elif isinstance(result, dict) and "data" in result:
                        document_ids = [doc.get("id") if isinstance(doc, dict) else doc for doc in result["data"]]
                    break
            except Exception as e:
                logger.debug(f"Не удалось использовать endpoint {ep}: {e}")
                continue
        
        if not endpoint or not document_ids:
            logger.warning("Не удалось найти рабочий endpoint для documents или документы не найдены")
            # Пробуем извлечь документы из данных пространства
            if space_id:
                try:
                    space = self.get_space(space_id)
                    if space and "documents" in space:
                        all_documents = space["documents"] if isinstance(space["documents"], list) else []
                        logger.info(f"Получено {len(all_documents)} документов из данных пространства")
                        return all_documents
                except Exception as e:
                    logger.debug(f"Не удалось получить документы из пространства: {e}")
            return []
        
        # Получаем полные данные каждого документа
        for doc_id in document_ids:
            try:
                doc_data = self.get_document(doc_id)
                if doc_data:
                    # Получаем файлы документа
                    doc_files = self.get_document_files(doc_id)
                    if doc_files:
                        doc_data["files"] = doc_files
                    all_documents.append(doc_data)
            except Exception as e:
                logger.debug(f"Не удалось получить полные данные документа {doc_id}: {e}")
                continue
        
        logger.info(f"Получено {len(all_documents)} документов")
        return all_documents
    
    def get_document(self, document_id: int) -> Optional[Dict]:
        """
        Получение детальной информации о документе
        
        Args:
            document_id: ID документа
            
        Returns:
            Данные документа
        """
        return self._make_request(f"documents/{document_id}")
    
    def get_document_files(self, document_id: int) -> List[Dict]:
        """
        Получение файлов документа
        
        Args:
            document_id: ID документа
            
        Returns:
            Список файлов документа
        """
        try:
            # Пробуем разные endpoints для получения файлов документа
            # Endpoint может быть не /files, а встроен в данные документа
            result = self._make_request(f"documents/{document_id}/files")
            if result and isinstance(result, list):
                return result
        except Exception as e:
            logger.debug(f"Не удалось получить файлы документа {document_id} через /files endpoint: {e}")
            # Попробуем получить полные данные документа, возможно файлы встроены
            try:
                doc = self.get_document(document_id)
                if doc and "files" in doc:
                    return doc["files"] if isinstance(doc["files"], list) else []
            except Exception as e2:
                logger.debug(f"Не удалось получить файлы документа {document_id} из данных документа: {e2}")
        return []
    
    def get_tags(self, space_id: str = None) -> List[Dict]:
        """
        Получение тегов
        
        Использует endpoint: GET /tags
        
        Args:
            space_id: ID пространства (опционально, не используется для tags endpoint)
            
        Returns:
            Список тегов
        """
        # Используем глобальный endpoint /tags
        endpoint = "tags"
        
        logger.info(f"Получение тегов через endpoint: {endpoint}")
        
        result = self._make_request(endpoint)
        
        if result is not None:
            if isinstance(result, list):
                logger.info(f"Получено {len(result)} тегов")
                return result
            elif isinstance(result, dict):
                # Может быть обернут в объект с ключом data или items
                if "data" in result:
                    tags = result["data"]
                    logger.info(f"Получено {len(tags)} тегов")
                    return tags
                elif "items" in result:
                    tags = result["items"]
                    logger.info(f"Получено {len(tags)} тегов")
                    return tags
                elif "tags" in result:
                    tags = result["tags"]
                    logger.info(f"Получено {len(tags)} тегов")
                    return tags
        
        logger.warning("Не удалось получить теги через endpoint /tags")
        # Альтернатива: собираем теги из карточек
        if space_id:
            try:
                logger.info("Попытка собрать теги из карточек...")
                boards = self.get_boards(space_id)
                tags_dict = {}
                for board in boards:
                    cards = self.get_cards(board["id"])
                    for card in cards:
                        if "tags" in card and isinstance(card["tags"], list):
                            for tag in card["tags"]:
                                if isinstance(tag, dict) and "id" in tag:
                                    tags_dict[tag["id"]] = tag
                tags_list = list(tags_dict.values())
                if tags_list:
                    logger.info(f"Получено {len(tags_list)} тегов из карточек")
                    return tags_list
            except Exception as e:
                logger.debug(f"Не удалось собрать теги из карточек: {e}")
        
        return []
    
    def get_card_types(self, space_id: str) -> List[Dict]:
        """
        Получение типов карточек
        
        Args:
            space_id: ID пространства
            
        Returns:
            Список типов карточек
        """
        # Пробуем разные endpoints
        endpoints_to_try = [
            f"spaces/{space_id}/card_types",
            "card_types"  # Глобальный endpoint
        ]
        
        for endpoint in endpoints_to_try:
            try:
                result = self._make_request(endpoint)
                if result is not None:
                    if isinstance(result, list):
                        logger.info(f"Получено {len(result)} типов карточек")
                        return result
                    elif isinstance(result, dict) and "data" in result:
                        types = result["data"]
                        logger.info(f"Получено {len(types)} типов карточек")
                        return types
            except Exception as e:
                logger.debug(f"Не удалось использовать endpoint {endpoint}: {e}")
                continue
        
        logger.warning("Не удалось найти рабочий endpoint для card_types")
        # Альтернатива: собираем типы карточек из карточек
        try:
            boards = self.get_boards(space_id)
            types_dict = {}
            for board in boards:
                cards = self.get_cards(board["id"])
                for card in cards:
                    if "type" in card and isinstance(card["type"], dict) and "id" in card["type"]:
                        types_dict[card["type"]["id"]] = card["type"]
                    elif "type_id" in card and card.get("type"):
                        if isinstance(card["type"], dict):
                            types_dict[card["type_id"]] = card["type"]
            types_list = list(types_dict.values())
            if types_list:
                logger.info(f"Получено {len(types_list)} типов карточек из карточек")
                return types_list
        except Exception as e:
            logger.debug(f"Не удалось собрать типы карточек из карточек: {e}")
        
        return []
    
    def get_members(self, space_id: str) -> List[Dict]:
        """
        Получение участников пространства
        
        Args:
            space_id: ID пространства
            
        Returns:
            Список участников
        """
        result = self._make_request(f"spaces/{space_id}/members")
        if result and isinstance(result, list):
            logger.info(f"Получено {len(result)} участников пространства")
            return result
        return []


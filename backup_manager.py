"""
Backup Manager
Менеджер для создания и управления бэкапами Kaiten
"""

import json
import os
import logging
from datetime import datetime
from typing import Dict, Optional
import zipfile
import tempfile
import requests
from pathlib import Path

# Настройка логирования
logger = logging.getLogger(__name__)


class BackupManager:
    """Менеджер для создания бэкапов данных Kaiten"""
    
    def __init__(self, backup_dir: str = "backups"):
        """
        Инициализация менеджера бэкапов
        
        Args:
            backup_dir: Директория для сохранения бэкапов
        """
        self.backup_dir = backup_dir
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)
    
    def create_backup(self, data: Dict, space_id: str, api_client: Optional[object] = None) -> str:
        """
        Создание бэкапа данных
        
        Args:
            data: Данные для бэкапа
            space_id: ID пространства (для имени файла)
            api_client: API клиент для скачивания файлов (опционально)
            
        Returns:
            Путь к созданному файлу бэкапа
            
        Raises:
            Exception: При ошибке создания бэкапа
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"kaiten_backup_space_{space_id}_{timestamp}"
            
            logger.info(f"Создание бэкапа для пространства {space_id}")
            
            # Создаем временную директорию для архива
            with tempfile.TemporaryDirectory() as temp_dir:
                # Сохраняем основной JSON файл
                json_file = os.path.join(temp_dir, "backup.json")
                logger.debug("Сохранение backup.json")
                with open(json_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                
                # Создаем метаданные
                metadata = {
                    "version": "1.0.0",
                    "created_at": datetime.now().isoformat(),
                    "space_id": space_id,
                    "format": "kaiten_backup",
                    "description": "Backup created by Kaiten Backup Tool",
                    "statistics": {
                        "boards_count": len(data.get("boards", [])),
                        "total_cards": sum(len(board.get("cards", [])) for board in data.get("boards", []))
                    }
                }
                metadata_file = os.path.join(temp_dir, "metadata.json")
                logger.debug("Создание metadata.json")
                with open(metadata_file, "w", encoding="utf-8") as f:
                    json.dump(metadata, f, ensure_ascii=False, indent=2)
                
                # Формируем данные в формате универсального импорта Kaiten
                logger.debug("Форматирование данных для импорта")
                import_data = self._format_for_import(data)
                import_file = os.path.join(temp_dir, "import_data.json")
                with open(import_file, "w", encoding="utf-8") as f:
                    json.dump(import_data, f, ensure_ascii=False, indent=2)
                
                # Скачиваем файлы карточек, если передан API клиент
                files_info = {}
                if api_client:
                    logger.info("Скачивание файлов карточек...")
                    files_dir = os.path.join(temp_dir, "files")
                    os.makedirs(files_dir, exist_ok=True)
                    files_info = self._download_card_files(data, files_dir, api_client)
                    logger.info(f"Скачано файлов: {len(files_info)}")
                
                # Обновляем метаданные с информацией о файлах
                if files_info:
                    metadata["files_info"] = files_info
                    with open(metadata_file, "w", encoding="utf-8") as f:
                        json.dump(metadata, f, ensure_ascii=False, indent=2)
                
                # Создаем ZIP архив
                zip_path = os.path.join(self.backup_dir, f"{filename}.zip")
                logger.info(f"Создание ZIP архива: {zip_path}")
                with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                    zipf.write(json_file, "backup.json")
                    zipf.write(metadata_file, "metadata.json")
                    zipf.write(import_file, "import_data.json")
                    
                    # Добавляем файлы карточек в архив
                    if files_info:
                        files_dir = os.path.join(temp_dir, "files")
                        for file_info in files_info.values():
                            file_path = file_info.get("archive_path")
                            if file_path and os.path.exists(file_path):
                                archive_name = f"files/{os.path.basename(file_path)}"
                                zipf.write(file_path, archive_name)
                                logger.debug(f"Добавлен файл в архив: {archive_name}")
                
                file_size = os.path.getsize(zip_path)
                logger.info(f"Бэкап успешно создан. Размер: {file_size / 1024 / 1024:.2f} MB")
                
                return zip_path
        except Exception as e:
            logger.error(f"Ошибка при создании бэкапа: {e}")
            raise
    
    def _format_for_import(self, data: Dict) -> Dict:
        """
        Форматирование данных для импорта в Kaiten
        
        Согласно документации https://developers.kaiten.ru/imports
        Формат должен содержать структуру для импорта всех объектов
        
        Args:
            data: Исходные данные
            
        Returns:
            Данные в формате для импорта
        """
        import_data = {
            "version": "1.0",
            "spaces": [],
            "boards": [],
            "cards": [],
            "columns": [],
            "lanes": [],
            "comments": [],
            "custom_fields": [],
            "card_files": [],
            "checklists": [],
            "users": [],
            "tags": [],
            "members": []
        }
        
        # ID пространства по умолчанию (используется если у дочерних объектов не заполнен space_id)
        default_space_id = data.get("space", {}).get("id")
        
        # Обрабатываем пространство
        if "space" in data:
            space = data["space"]
            import_data["spaces"].append({
                "id": space.get("id"),
                "name": space.get("name"),
                "title": space.get("title") or space.get("name"),
                "description": space.get("description"),
                "settings": space.get("settings", {}),
                "created": space.get("created"),
                "updated": space.get("updated"),
                "archived": space.get("archived")
            })
        
        # Обрабатываем пользователей
        if "users" in data:
            for user in data["users"]:
                import_data["users"].append(user)
        
        # Обрабатываем пользовательские поля
        if "custom_fields" in data:
            for field in data["custom_fields"]:
                import_data["custom_fields"].append(field)
        
        # Обрабатываем теги
        if "tags" in data:
            for tag in data["tags"]:
                import_data["tags"].append(tag)
        
        # Обрабатываем участников
        if "members" in data:
            for member in data["members"]:
                import_data["members"].append(member)
        
        # Обрабатываем доски
        if "boards" in data:
            for board in data["boards"]:
                # Извлекаем название доски - в backup.json используется 'title', а не 'name'
                board_name = board.get("title") or board.get("name") or "Board"
                board_import = {
                    "id": board.get("id"),
                    "name": board_name,  # Для обратной совместимости
                    "title": board_name,  # Для API
                    "description": board.get("description") or "",
                    "space_id": board.get("space_id") or default_space_id,
                    "settings": board.get("settings", {}),
                    "type": board.get("type") or "kanban",
                    "top": board.get("top"),  # Y coordinate of the board on space
                    "left": board.get("left"),  # X coordinate of the board on space
                    "created": board.get("created"),
                    "updated": board.get("updated"),
                    "archived": board.get("archived"),
                    "public": board.get("public"),
                    "share_id": board.get("share_id")
                }
                import_data["boards"].append(board_import)
                
                # Обрабатываем колонки
                if "columns" in board:
                    for column in board["columns"]:
                        column_name = column.get("name") or column.get("title") or "Column"
                        column_import = {
                            "id": column.get("id"),
                            "name": column_name,
                            "title": column_name,
                            "board_id": board.get("id"),
                            "position": column.get("position"),
                            "type": column.get("type"),  # Тип колонки: 1 - queue, 2 - in_progress, 3 - done
                            "settings": column.get("settings", {}),
                            "wip_limit": column.get("wip_limit"),
                            "created": column.get("created"),
                            "updated": column.get("updated")
                        }
                        import_data["columns"].append(column_import)
                
                # Обрабатываем дорожки (lanes)
                if "lanes" in board:
                    for lane in board["lanes"]:
                        lane_name = lane.get("name") or lane.get("title") or "Lane"
                        lane_import = {
                            "id": lane.get("id"),
                            "name": lane_name,
                            "title": lane_name,
                            "board_id": board.get("id"),
                            "position": lane.get("position"),
                            "settings": lane.get("settings", {}),
                            "created": lane.get("created"),
                            "updated": lane.get("updated"),
                            "archived": lane.get("archived")
                        }
                        import_data["lanes"].append(lane_import)
                
                # Обрабатываем карточки
                if "cards" in board:
                    for card in board["cards"]:
                        card_import = {
                            "id": card.get("id"),
                            "title": card.get("title"),
                            "description": card.get("description"),
                            "board_id": board.get("id"),
                            "column_id": card.get("column_id"),
                            "lane_id": card.get("lane_id"),
                            "assignee_id": card.get("assignee_id"),
                            "owner_id": card.get("owner_id"),
                            "creator_id": card.get("creator_id"),
                            "due_date": card.get("due_date"),
                            "position": card.get("position"),
                            "tags": card.get("tags", []),
                            "tag_ids": card.get("tag_ids", []),
                            "type_id": card.get("type_id"),
                            "custom_fields": card.get("custom_fields", []),
                            "settings": card.get("settings", {}),
                            "state": card.get("state"),
                            "created": card.get("created"),
                            "updated": card.get("updated"),
                            "archived": card.get("archived"),
                            "asap": card.get("asap"),
                            "size": card.get("size"),
                            "size_unit": card.get("size_unit"),
                            "size_text": card.get("size_text"),
                            "planned_start": card.get("planned_start"),
                            "planned_end": card.get("planned_end"),
                            "completed_at": card.get("completed_at"),
                            "properties": card.get("properties", {}),
                            "parent_link_ids": card.get("parent_link_ids", []),
                            "children_ids": card.get("children_ids", [])
                        }
                        import_data["cards"].append(card_import)
                        
                        # Обрабатываем комментарии карточки
                        if "comments" in card:
                            for comment in card["comments"]:
                                comment_import = {
                                    "id": comment.get("id"),
                                    "card_id": card.get("id"),
                                    "author_id": comment.get("author_id"),
                                    "text": comment.get("text"),
                                    "created": comment.get("created"),
                                    "updated": comment.get("updated"),
                                    "edited": comment.get("edited"),
                                    "attachments": comment.get("attachments", [])
                                }
                                import_data["comments"].append(comment_import)
                        
                        # Обрабатываем файлы карточки
                        if "files" in card:
                            for file in card["files"]:
                                file_import = {
                                    "id": file.get("id"),
                                    "card_id": card.get("id"),
                                    "name": file.get("name"),
                                    "url": file.get("url"),
                                    "size": file.get("size"),
                                    "mime_type": file.get("mime_type"),
                                    "created": file.get("created"),
                                    "creator_id": file.get("creator_id")
                                }
                                import_data["card_files"].append(file_import)
                        
                        # Обрабатываем чеклисты карточки
                        if "checklists" in card:
                            for checklist in card["checklists"]:
                                # Если это ID, пропускаем (уже обработано выше)
                                if isinstance(checklist, (int, str)):
                                    continue
                                # Если это полный объект чеклиста
                                checklist_import = {
                                    "id": checklist.get("id"),
                                    "card_id": card.get("id"),
                                    "name": checklist.get("name") or checklist.get("title") or "Checklist",
                                    "title": checklist.get("title") or checklist.get("name") or "Checklist",
                                    "items": [],
                                    "position": checklist.get("position", 0),
                                    "created": checklist.get("created"),
                                    "updated": checklist.get("updated")
                                }
                                # Обрабатываем элементы чеклиста отдельно
                                if "items" in checklist:
                                    for item in checklist.get("items", []):
                                        item_import = {
                                            "id": item.get("id"),
                                            "text": item.get("text") or item.get("title") or "Item",
                                            "checked": item.get("checked", False),
                                            "position": item.get("position", 0),
                                            "created": item.get("created"),
                                            "updated": item.get("updated")
                                        }
                                        checklist_import["items"].append(item_import)
                                import_data["checklists"].append(checklist_import)
        
        return import_data
    
    def list_backups(self) -> list:
        """Получение списка всех бэкапов"""
        backups = []
        if os.path.exists(self.backup_dir):
            for filename in os.listdir(self.backup_dir):
                if filename.endswith(".zip"):
                    filepath = os.path.join(self.backup_dir, filename)
                    file_stat = os.stat(filepath)
                    backups.append({
                        "filename": filename,
                        "path": filepath,
                        "size": file_stat.st_size,
                        "created": datetime.fromtimestamp(file_stat.st_ctime)
                    })
        return sorted(backups, key=lambda x: x["created"], reverse=True)
    
    def _download_card_files(self, data: Dict, files_dir: str, api_client: object) -> Dict:
        """
        Скачивание файлов карточек
        
        Args:
            data: Данные бэкапа с карточками
            files_dir: Директория для сохранения файлов
            api_client: API клиент для скачивания файлов
            
        Returns:
            Словарь с информацией о скачанных файлах:
            {
                "file_id": {
                    "card_id": ...,
                    "file_id": ...,
                    "original_name": ...,
                    "archive_path": ...,
                    "size": ...,
                    "mime_type": ...
                }
            }
        """
        files_info = {}
        total_files = 0
        downloaded_files = 0
        
        # Подсчитываем общее количество файлов
        if "boards" in data:
            for board in data.get("boards", []):
                if "cards" in board:
                    for card in board.get("cards", []):
                        if "files" in card:
                            total_files += len(card.get("files", []))
        
        logger.info(f"Найдено файлов карточек для скачивания: {total_files}")
        
        if "boards" in data:
            for board in data.get("boards", []):
                if "cards" in board:
                    for card in board.get("cards", []):
                        card_id = card.get("id")
                        if not card_id or "files" not in card:
                            continue
                        
                        for file_data in card.get("files", []):
                            try:
                                file_id = file_data.get("id")
                                file_url = file_data.get("url")
                                file_name = file_data.get("name", "file")
                                file_size = file_data.get("size")
                                mime_type = file_data.get("mime_type")
                                
                                if not file_id or not file_url:
                                    logger.debug(f"Пропущен файл '{file_name}' - нет ID или URL")
                                    continue
                                
                                # Создаем безопасное имя файла для архива
                                # Формат: card_{card_id}_file_{file_id}_{filename}
                                safe_filename = self._sanitize_filename(file_name)
                                archive_filename = f"card_{card_id}_file_{file_id}_{safe_filename}"
                                file_path = os.path.join(files_dir, archive_filename)
                                
                                logger.debug(f"Скачивание файла '{file_name}' (ID: {file_id}) для карточки {card_id}")
                                logger.debug(f"  URL: {file_url}")
                                logger.debug(f"  Сохранение в: {archive_filename}")
                                
                                # Скачиваем файл через API клиент
                                try:
                                    # Используем session из API клиента для скачивания
                                    response = api_client.session.get(file_url, timeout=60, stream=True)
                                    response.raise_for_status()
                                    
                                    # Сохраняем файл
                                    with open(file_path, 'wb') as f:
                                        for chunk in response.iter_content(chunk_size=8192):
                                            if chunk:
                                                f.write(chunk)
                                    
                                    # Проверяем размер файла
                                    actual_size = os.path.getsize(file_path)
                                    if file_size and actual_size != file_size:
                                        logger.warning(
                                            f"Размер файла '{file_name}' не совпадает: "
                                            f"ожидалось {file_size}, получено {actual_size}"
                                        )
                                    
                                    # Сохраняем информацию о файле
                                    files_info[str(file_id)] = {
                                        "card_id": card_id,
                                        "file_id": file_id,
                                        "original_name": file_name,
                                        "archive_path": file_path,
                                        "archive_filename": archive_filename,
                                        "size": actual_size,
                                        "mime_type": mime_type
                                    }
                                    
                                    downloaded_files += 1
                                    if downloaded_files % 10 == 0:
                                        logger.info(f"Скачано файлов: {downloaded_files}/{total_files}")
                                    
                                except requests.exceptions.RequestException as e:
                                    logger.error(f"Ошибка скачивания файла '{file_name}' (ID: {file_id}): {e}")
                                    continue
                                except Exception as e:
                                    logger.error(f"Ошибка при сохранении файла '{file_name}' (ID: {file_id}): {e}")
                                    continue
                                    
                            except Exception as e:
                                logger.error(f"Ошибка при обработке файла карточки {card_id}: {e}")
                                continue
        
        logger.info(f"Скачивание файлов завершено. Успешно: {downloaded_files}/{total_files}")
        return files_info
    
    def _sanitize_filename(self, filename: str) -> str:
        """
        Очистка имени файла для безопасного сохранения
        
        Args:
            filename: Исходное имя файла
            
        Returns:
            Безопасное имя файла
        """
        # Убираем путь, если есть
        filename = os.path.basename(filename)
        
        # Заменяем недопустимые символы
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        
        # Ограничиваем длину имени файла
        if len(filename) > 200:
            name, ext = os.path.splitext(filename)
            filename = name[:200-len(ext)] + ext
        
        return filename


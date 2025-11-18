"""
Import Manager
Менеджер для импорта данных в Kaiten через API
"""

import logging
from typing import Dict, List, Optional
import requests
import zipfile
import tempfile
import os
from kaiten_api import KaitenAPIClient

logger = logging.getLogger(__name__)


class ImportManager:
    """Менеджер для построчного импорта данных в Kaiten"""
    
    def __init__(self, api_client: KaitenAPIClient, status_callback: Optional[callable] = None):
        """
        Инициализация менеджера импорта
        
        Args:
            api_client: Клиент API Kaiten
            status_callback: Функция для обновления статуса (опционально)
        """
        self.api = api_client
        self.status_callback = status_callback
        self.id_mapping = {
            'spaces': {},
            'boards': {},
            'columns': {},
            'lanes': {},
            'cards': {},
            'users': {},
            'tags': {},
            'custom_fields': {},
            'checklists': {}
        }
        # Информация о дорожках с пустыми именами для последующей архивации
        self.empty_lanes_by_board = {}
    
    def _update_status(self, message: str):
        """Обновление статуса через callback, если он установлен"""
        if self.status_callback:
            self.status_callback(message)
    
    def import_data(self, import_data: Dict, target_space_id: Optional[str] = None, selected_objects: Optional[Dict[str, bool]] = None, backup_zip_path: Optional[str] = None, files_info: Optional[Dict] = None) -> Dict:
        """
        Импорт всех данных
        
        Args:
            import_data: Данные для импорта
            target_space_id: ID целевого пространства (если None, создается новое)
            selected_objects: Словарь с выбранными объектами для импорта {object_type: bool}
            
        Returns:
            Статистика импорта
        """
        # Если selected_objects не передан, импортируем все объекты
        if selected_objects is None:
            selected_objects = {
                'spaces': True,
                'boards': True,
                'columns': True,
                'lanes': True,
                'cards': True,
                'comments': True,
                'checklists': True,
                'tags': True,
                'custom_fields': True,
                'members': True,
                'card_files': True
            }
        
        # Логируем структуру полученных данных
        logger.info("=" * 80)
        logger.info("НАЧАЛО ИМПОРТА ДАННЫХ")
        logger.info(f"Ключи в import_data: {list(import_data.keys())}")
        logger.info(f"Количество spaces: {len(import_data.get('spaces', []))}")
        logger.info(f"Количество boards: {len(import_data.get('boards', []))}")
        logger.info(f"Количество cards: {len(import_data.get('cards', []))}")
        logger.info(f"Количество columns: {len(import_data.get('columns', []))}")
        logger.info(f"Количество lanes: {len(import_data.get('lanes', []))}")
        logger.info(f"Target space ID: {target_space_id}")
        logger.info(f"Выбранные объекты для импорта: {[k for k, v in selected_objects.items() if v]}")
        logger.info("=" * 80)
        
        stats = {
            'spaces': 0,
            'boards': 0,
            'columns': 0,
            'lanes': 0,
            'cards': 0,
            'comments': 0,
            'card_files': 0,
            'checklists': 0,
            'users': 0,
            'members': 0,
            'tags': 0,
            'custom_fields': 0,
            'errors': []
        }
        
        # Собираем информацию о дорожках с пустыми именами из бэкапа для последующей архивации
        # Структура: {old_board_id: [lane_id1, lane_id2, ...]}
        # Примечание: Эта информация используется только для статистики,
        # так как архивация Default Lanes происходит для всех досок после импорта
        empty_lanes_by_board = {}
        for lane in import_data.get('lanes', []):
            old_board_id = lane.get('board_id')
            lane_title = lane.get('title')
            lane_name = lane.get('name')
            
            # Если имя пустое или отсутствует (None, пустая строка или только пробелы)
            is_empty_title = lane_title is None or (isinstance(lane_title, str) and lane_title.strip() == "")
            is_empty_name = lane_name is None or (isinstance(lane_name, str) and lane_name.strip() == "")
            
            if is_empty_title and is_empty_name:
                if old_board_id:
                    if old_board_id not in empty_lanes_by_board:
                        empty_lanes_by_board[old_board_id] = []
                    empty_lanes_by_board[old_board_id].append(lane.get('id'))
        
        # Сохраняем информацию для использования в import_boards
        self.empty_lanes_by_board = empty_lanes_by_board
        logger.info(f"Найдено досок с дорожками с пустыми именами: {len(empty_lanes_by_board)}")
        
        try:
            # 1. Импорт или использование существующего пространства
            if selected_objects.get('spaces', True):
                if target_space_id:
                    logger.info(f"Использование существующего пространства: {target_space_id}")
                    space = self.api.get_space(target_space_id)
                    if space:
                        # Маппим старый ID на новый
                        old_space_id = import_data.get('spaces', [{}])[0].get('id')
                        if old_space_id:
                            self.id_mapping['spaces'][old_space_id] = int(target_space_id)
                            logger.info(f"Маппинг пространства: {old_space_id} -> {target_space_id}")
                        stats['spaces'] = 1
                    else:
                        logger.error(f"Не удалось получить пространство {target_space_id}")
                        raise Exception(f"Пространство {target_space_id} не найдено")
                else:
                    logger.info("Создание нового пространства...")
                    spaces_list = import_data.get('spaces', [])
                    logger.info(f"Количество пространств для импорта: {len(spaces_list)}")
                    stats['spaces'] = self.import_spaces(spaces_list)
                    logger.info(f"Создано пространств: {stats['spaces']}")
                    logger.info(f"Маппинг пространств после создания: {self.id_mapping['spaces']}")
            else:
                # Если пространство не импортируется, но указан target_space_id - используем его для маппинга
                if target_space_id:
                    old_space_id = import_data.get('spaces', [{}])[0].get('id')
                    if old_space_id:
                        self.id_mapping['spaces'][old_space_id] = int(target_space_id)
                        logger.info(f"Маппинг пространства (без создания): {old_space_id} -> {target_space_id}")
                        stats['spaces'] = 1
                else:
                    logger.warning("Пропуск импорта пространства, но target_space_id не указан!")
            
            # Проверяем, что маппинг пространств не пустой (нужен для импорта досок)
            if not self.id_mapping['spaces']:
                logger.error("Маппинг пространств пустой! Импорт досок невозможен.")
                raise Exception("Не удалось создать или найти пространство для импорта")
            
            # Собираем колонки для каждой доски перед импортом
            columns_by_board = {}
            if selected_objects.get('columns', True):
                for column in import_data.get('columns', []):
                    old_board_id = column.get('board_id')
                    if old_board_id:
                        if old_board_id not in columns_by_board:
                            columns_by_board[old_board_id] = []
                        columns_by_board[old_board_id].append(column)
                logger.info(f"Собрано колонок для досок: {[(board_id, len(cols)) for board_id, cols in columns_by_board.items()]}")
            
            # 2. Импорт досок (вместе с колонками)
            if selected_objects.get('boards', True):
                logger.info("Импорт досок (с созданием колонок)...")
                logger.info(f"Текущий маппинг пространств: {self.id_mapping['spaces']}")
                boards_data = import_data.get('boards', [])
                if boards_data:
                    self._update_status(f"Импорт досок: найдено {len(boards_data)}")
                stats['boards'] = self.import_boards(boards_data, columns_by_board=columns_by_board)
            else:
                logger.info("Пропуск импорта досок (отключено пользователем)")
            
            # 3. Импорт тегов (до карточек, чтобы можно было привязать к карточкам)
            if selected_objects.get('tags', True):
                logger.info("Импорт тегов...")
                self._update_status("Импорт тегов...")
                stats['tags'] = self.import_tags(import_data.get('tags', []))
            else:
                logger.info("Пропуск импорта тегов (отключено пользователем)")
            
            # 4. Импорт кастомных полей (до карточек, чтобы можно было привязать к карточкам)
            if selected_objects.get('custom_fields', True):
                logger.info("Импорт кастомных полей...")
                self._update_status("Импорт кастомных полей...")
                stats['custom_fields'] = self.import_custom_fields(import_data.get('custom_fields', []))
            else:
                logger.info("Пропуск импорта кастомных полей (отключено пользователем)")
            
            # Примечание: Импорт колонок больше не требуется, они создаются вместе с досками
            stats['columns'] = sum(len(cols) for cols in columns_by_board.values()) if columns_by_board else 0
            
            # 7. Импорт дорожек
            if selected_objects.get('lanes', True):
                logger.info("Импорт дорожек...")
                # Получаем lanes из import_data, если ключ отсутствует - используем пустой список
                lanes_data = import_data.get('lanes')
                if lanes_data is None:
                    # Если ключа 'lanes' нет в бэкапе, создаем пустой список
                    logger.warning("⚠️ В бэкапе отсутствует массив 'lanes', будет использован пустой список")
                    lanes_data = []
                elif not isinstance(lanes_data, list):
                    # Если lanes не список, конвертируем в список
                    logger.warning(f"⚠️ 'lanes' в бэкапе не является массивом (type: {type(lanes_data)}), будет использован пустой список")
                    lanes_data = []
                else:
                    logger.info(f"Найдено {len(lanes_data)} дорожек в бэкапе")
                    self._update_status(f"Импорт дорожек: найдено {len(lanes_data)}")
                
                stats['lanes'] = self.import_lanes(lanes_data)
            else:
                logger.info("Пропуск импорта дорожек (отключено пользователем)")
            
            # 8. Импорт карточек
            if selected_objects.get('cards', True):
                logger.info("Импорт карточек...")
                cards_data = import_data.get('cards', [])
                if cards_data:
                    self._update_status(f"Импорт карточек: найдено {len(cards_data)}")
                stats['cards'] = self.import_cards(cards_data)
            else:
                logger.info("Пропуск импорта карточек (отключено пользователем)")
            
            # 8.5. Архивирование Default Lanes (после импорта дорожек и карточек)
            # Это нужно для скрытия дорожек, которые создаются по умолчанию при создании доски,
            # а также дорожек с пустыми именами и 'Default Lane'
            if stats['boards'] > 0:
                logger.info("")
                logger.info("=" * 80)
                logger.info("🔄 Запуск процедуры архивации Default Lanes для всех созданных досок...")
                logger.info("   (Архивация происходит после импорта дорожек и карточек)")
                logger.info("=" * 80)
                total_archived = 0
                archived_boards = 0
                
                for old_board_id, new_board_id in self.id_mapping['boards'].items():
                    try:
                        archived_count = self._archive_empty_lanes(new_board_id)
                        if archived_count > 0:
                            total_archived += archived_count
                            archived_boards += 1
                            logger.info(f"✅ Для доски {new_board_id} заархивировано {archived_count} пустых/Default Lanes")
                    except Exception as e:
                        logger.error(f"Ошибка при архивации Default Lanes для доски {new_board_id}: {e}")
                        import traceback
                        logger.error(traceback.format_exc())
                
                if total_archived > 0:
                    logger.info("")
                    logger.info(f"✅ Всего заархивировано {total_archived} пустых/Default Lanes на {archived_boards} досках")
                else:
                    logger.info("ℹ️ Не найдено пустых/Default Lanes для архивации")
                logger.info("=" * 80)
            
            # 9. Импорт комментариев
            if selected_objects.get('comments', True):
                logger.info("Импорт комментариев...")
                comments_data = import_data.get('comments', [])
                if comments_data:
                    self._update_status(f"Импорт комментариев: найдено {len(comments_data)}")
                comments_result = self.import_comments(comments_data)
                if isinstance(comments_result, tuple):
                    stats['comments'], comment_errors = comments_result
                    stats['errors'].extend(comment_errors)
                else:
                    stats['comments'] = comments_result
            else:
                logger.info("Пропуск импорта комментариев (отключено пользователем)")
            
            # 10. Импорт файлов карточек
            if selected_objects.get('card_files', True):
                logger.info("Импорт файлов карточек...")
                card_files_data = import_data.get('card_files', [])
                if card_files_data:
                    self._update_status(f"Импорт файлов карточек: найдено {len(card_files_data)}")
                stats['card_files'] = self.import_card_files(card_files_data, backup_zip_path, files_info)
            else:
                logger.info("Пропуск импорта файлов карточек (отключено пользователем)")
            
            # 13. Импорт чеклистов
            if selected_objects.get('checklists', True):
                logger.info("Импорт чеклистов...")
                checklists_data = import_data.get('checklists', [])
                if checklists_data:
                    self._update_status(f"Импорт чеклистов: найдено {len(checklists_data)}")
                stats['checklists'] = self.import_checklists(checklists_data)
            else:
                logger.info("Пропуск импорта чеклистов (отключено пользователем)")
            
            # 14. Импорт участников
            if selected_objects.get('members', True):
                logger.info("Импорт участников...")
                self._update_status("Импорт участников...")
                stats['members'] = self.import_members(import_data.get('members', []))
            else:
                logger.info("Пропуск импорта участников (отключено пользователем)")
            
            logger.info(f"Импорт завершен: {stats}")
            
        except Exception as e:
            logger.error(f"Ошибка при импорте: {e}")
            import traceback
            logger.error(traceback.format_exc())
            stats['errors'].append({
                'type': 'general',
                'error': str(e),
                'traceback': traceback.format_exc()
            })
        
        # Итоговый отчет об ошибках
        self._print_final_error_report(stats)
        
        return stats
    
    def _print_final_error_report(self, stats: Dict):
        """Вывод итогового отчета об ошибках в лог"""
        logger.info("")
        logger.info("=" * 80)
        logger.info("📊 ИТОГОВЫЙ ОТЧЕТ ОБ ОШИБКАХ ИМПОРТА")
        logger.info("=" * 80)
        
        total_errors = len(stats.get('errors', []))
        
        if total_errors == 0:
            logger.info("✅ Ошибок не обнаружено! Импорт выполнен успешно.")
            logger.info("=" * 80)
            return
        
        logger.info(f"⚠️ Всего обнаружено ошибок: {total_errors}")
        logger.info("")
        
        # Группируем ошибки по типам
        error_types = {}
        for error in stats.get('errors', []):
            if isinstance(error, dict):
                # Определяем тип ошибки на основе содержимого
                if 'comment_id' in error:
                    error_type = 'comments'
                elif 'card_id' in error:
                    error_type = 'cards'
                elif 'type' in error:
                    error_type = error.get('type', 'unknown')
                else:
                    error_type = 'unknown'
                
                if error_type not in error_types:
                    error_types[error_type] = []
                error_types[error_type].append(error)
            else:
                # Старые ошибки в виде строк
                if 'string_errors' not in error_types:
                    error_types['string_errors'] = []
                error_types['string_errors'].append(error)
        
        # Выводим ошибки по типам
        for error_type, errors_list in error_types.items():
            logger.info(f"📋 Тип ошибок: {error_type} ({len(errors_list)} шт.)")
            logger.info("-" * 80)
            
            for i, error in enumerate(errors_list[:20], 1):  # Показываем первые 20 ошибок каждого типа
                if isinstance(error, dict):
                    logger.info(f"  {i}. Ошибка #{error.get('comment_id', error.get('card_id', 'N/A'))}")
                    if error.get('old_card_id'):
                        logger.info(f"     Старый ID карточки: {error.get('old_card_id')}")
                    if error.get('card_id'):
                        logger.info(f"     Новый ID карточки: {error.get('card_id')}")
                    if error.get('error'):
                        logger.info(f"     Сообщение: {error.get('error')}")
                    if error.get('details'):
                        logger.info(f"     Детали: {error.get('details')[:200]}")
                    if error.get('status_code'):
                        logger.info(f"     HTTP код: {error.get('status_code')}")
                    if error.get('exception'):
                        logger.info(f"     Исключение: {error.get('exception')}")
                else:
                    logger.info(f"  {i}. {str(error)[:200]}")
                logger.info("")
            
            if len(errors_list) > 20:
                logger.info(f"  ... и еще {len(errors_list) - 20} ошибок этого типа")
                logger.info("")
        
        logger.info("=" * 80)
        logger.info("💡 Совет: Проверьте детали ошибок выше для диагностики проблем")
        logger.info("=" * 80)
        logger.info("")
    
    def import_spaces(self, spaces: List[Dict]) -> int:
        """Импорт пространств"""
        logger.info(f"Начало импорта пространств. Получено: {len(spaces)}")
        count = 0
        for space in spaces:
            try:
                old_id = space.get('id')
                title = space.get('name') or space.get('title', 'Imported Space')
                
                logger.info(f"Создание пространства: {title} (старый ID: {old_id})")
                
                data = {
                    'title': title,
                    'description': space.get('description', '')
                }
                
                response = self.api.session.post(
                    f"{self.api.base_url}/spaces",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    new_space = response.json()
                    new_id = new_space.get('id')
                    self.id_mapping['spaces'][old_id] = new_id
                    logger.info(f"Создано пространство: {new_space.get('title')} (старый ID: {old_id} -> новый ID: {new_id})")
                    count += 1
                else:
                    logger.error(f"Ошибка создания пространства: {response.status_code} - {response.text[:200]}")
                    
            except Exception as e:
                logger.error(f"Ошибка при импорте пространства: {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        logger.info(f"Импорт пространств завершен. Создано: {count}")
        return count
    
    def import_boards(self, boards: List[Dict], columns_by_board: Optional[Dict[int, List[Dict]]] = None) -> int:
        """Импорт досок вместе с колонками
        
        Args:
            boards: Список досок для импорта
            columns_by_board: Словарь {old_board_id: [column1, column2, ...]} с колонками для каждой доски
        """
        if columns_by_board is None:
            columns_by_board = {}
            
        logger.info(f"Начало импорта досок. Получено досок: {len(boards)}")
        logger.info(f"Текущий маппинг пространств: {self.id_mapping['spaces']}")
        self._update_status(f"Импорт досок: 0/{len(boards)}")
        
        if not boards:
            logger.warning("⚠️ Список досок для импорта пуст!")
            return 0
        
        count = 0
        total_columns_created = 0
        
        for i, board in enumerate(boards):
            board_name = board.get('name') or board.get('title') or 'Imported Board'
            self._update_status(f"Создание доски {i+1}/{len(boards)}: {board_name[:30]}...")
            try:
                old_board_id = board.get('id')
                old_space_id = board.get('space_id')
                # Извлекаем название доски - сначала name, потом title
                board_name = board.get('name') or board.get('title') or 'Imported Board'
                
                # Получаем колонки для этой доски
                board_columns = columns_by_board.get(old_board_id, [])
                
                logger.info(f"Обработка доски {i+1}/{len(boards)}: '{board_name}' (ID: {old_board_id}, space_id: {old_space_id})")
                logger.info(f"  📊 Колонок в бэкапе для этой доски: {len(board_columns)}")
                if board_columns:
                    logger.info(f"  📋 Список колонок из бэкапа:")
                    for idx, col in enumerate(board_columns, 1):
                        col_type = col.get('type')
                        type_name = {1: 'queue', 2: 'in_progress', 3: 'done'}.get(col_type, f'unknown({col_type})') if col_type is not None else 'не указан'
                        logger.info(f"    {idx}. Title: '{col.get('title') or col.get('name')}', Type: {col_type} ({type_name}), Position: {col.get('position', 'N/A')}")
                
                # Логируем данные доски для диагностики
                logger.debug(f"Данные доски: name={board.get('name')}, title={board.get('title')}, type={board.get('type')}")
                
                new_space_id = self.id_mapping['spaces'].get(old_space_id)
                
                # Если space_id отсутствует (старые бэкапы), пробуем взять единственное доступное пространство
                if not new_space_id and self.id_mapping['spaces']:
                    if old_space_id is None and len(self.id_mapping['spaces']) == 1:
                        new_space_id = next(iter(self.id_mapping['spaces'].values()))
                        logger.warning(
                            f"Space ID не указан для доски '{board_name}'. "
                            f"Используем единственное доступное пространство {new_space_id}"
                        )
                    else:
                        logger.warning(
                            f"Пропущена доска '{board_name}' - пространство {old_space_id} "
                            f"не найдено в маппинге {self.id_mapping['spaces']}"
                        )
                        continue
                
                logger.info(f"Найден маппинг пространства: {old_space_id} -> {new_space_id}")
                
                board_name = board.get('name') or board.get('title') or "Imported Board"
                board_description = board.get('description') or ""
                board_type = board.get('type') or "kanban"
                board_top = board.get('top')  # Y coordinate of the board on space
                board_left = board.get('left')  # X coordinate of the board on space

                data = {
                    'title': board_name,
                    'name': board_name,
                    'description': board_description,
                    'type': board_type
                }
                
                # Добавляем координаты позиции доски, если они указаны
                if board_top is not None:
                    data['top'] = board_top
                if board_left is not None:
                    data['left'] = board_left
                
                # Формируем массив колонок для создания вместе с доской
                columns_data = []
                if board_columns:
                    # Сортируем колонки по position, если он есть (обрабатываем None)
                    def get_position(column):
                        pos = column.get('position')
                        return pos if pos is not None else 999999  # None значения идут в конец
                    
                    sorted_columns = sorted(board_columns, key=get_position)
                    
                    for column in sorted_columns:
                        column_title = column.get('title') or column.get('name') or "Column"
                        
                        # Получаем тип колонки из бэкапа или используем значение по умолчанию
                        # Тип колонки: 1 - queue, 2 - in_progress, 3 - done
                        column_type = column.get('type')
                        if column_type is None:
                            # Если тип не указан, используем значение по умолчанию 1 (queue)
                            column_type = 1
                            logger.debug(f"    Тип колонки '{column_title}' не указан в бэкапе, используется значение по умолчанию: 1 (queue)")
                        
                        # Формируем данные колонки с обязательными полями title и type
                        column_data = {
                            'title': column_title,
                            'type': column_type  # Обязательное поле: 1 - queue, 2 - in_progress, 3 - done
                        }
                        
                        # Добавляем position, если указан (опционально)
                        if 'position' in column and column.get('position') is not None:
                            column_data['position'] = column.get('position')
                        
                        columns_data.append(column_data)
                        logger.debug(f"    Подготовлена колонка: {column_data}")
                    
                    data['columns'] = columns_data
                    logger.info(f"  📋 Подготовлено {len(columns_data)} колонок для создания вместе с доской")
                    for idx, col in enumerate(columns_data, 1):
                        col_type = col.get('type')
                        type_name = {1: 'queue', 2: 'in_progress', 3: 'done'}.get(col_type, f'unknown({col_type})')
                        logger.info(f"    {idx}. Title: '{col.get('title')}', Type: {col_type} ({type_name}), Position: {col.get('position', 'N/A')}")
                
                # Доски создаются через endpoint пространства
                logger.info(f"  📤 Отправка запроса на создание доски с {len(columns_data)} колонками...")
                logger.info(f"  📋 Структура данных запроса:")
                logger.info(f"     - title: '{data.get('title')}'")
                logger.info(f"     - name: '{data.get('name')}'")
                logger.info(f"     - type: '{data.get('type')}'")
                logger.info(f"     - description: '{data.get('description', '')[:50]}...'")
                if 'top' in data or 'left' in data:
                    logger.info(f"     - top: {data.get('top', 'N/A')} (Y coordinate)")
                    logger.info(f"     - left: {data.get('left', 'N/A')} (X coordinate)")
                logger.info(f"     - columns: {len(data.get('columns', []))} элементов")
                
                response = self.api.session.post(
                    f"{self.api.base_url}/spaces/{new_space_id}/boards",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    new_board = response.json()
                    old_id = board['id']
                    new_id = new_board.get('id')
                    self.id_mapping['boards'][old_id] = new_id
                    
                    # Получаем информацию о созданных колонках из ответа
                    created_columns = new_board.get('columns', [])
                    columns_created_count = len(created_columns)
                    
                    # Создаем маппинг колонок, если они были созданы и есть старые ID
                    if created_columns and board_columns:
                        # Функция для безопасной сортировки с обработкой None
                        def get_position_for_mapping(column):
                            pos = column.get('position')
                            return pos if pos is not None else 999999
                        
                        # Сортируем оба списка по position для сопоставления
                        sorted_old_columns = sorted(board_columns, key=get_position_for_mapping)
                        sorted_new_columns = sorted(created_columns, key=get_position_for_mapping)
                        
                        # Сопоставляем старые и новые колонки по позиции
                        for old_col, new_col in zip(sorted_old_columns, sorted_new_columns):
                            old_col_id = old_col.get('id')
                            new_col_id = new_col.get('id')
                            if old_col_id and new_col_id:
                                self.id_mapping['columns'][old_col_id] = new_col_id
                                logger.debug(f"    Маппинг колонки: {old_col_id} -> {new_col_id} ({old_col.get('title') or old_col.get('name')})")
                    
                    total_columns_created += columns_created_count
                    
                    logger.info(f"✅ Создана доска: {new_board.get('name')} (старый ID: {old_id} -> новый ID: {new_id})")
                    logger.info(f"   📊 Создано колонок: {columns_created_count}")
                    
                    if columns_created_count > 0:
                        logger.info(f"   📋 Список созданных колонок:")
                        for idx, col in enumerate(created_columns, 1):
                            col_title = col.get('title') or col.get('name') or 'Unknown'
                            col_type = col.get('type') or 'Unknown'
                            logger.info(f"      {idx}. {col_title} (type: {col_type}, ID: {col.get('id')})")
                    
                    count += 1
                    self._update_status(f"Создание доски {i+1}/{len(boards)}: {board_name[:30]}... ✅")
                    
                    # Примечание: Архивирование Default Lanes происходит после импорта дорожек и карточек
                    # в методе import_data, чтобы все дорожки были созданы перед архивацией
                else:
                    logger.error(f"❌ Ошибка создания доски '{board_name}': {response.status_code} - {response.text[:500]}")
                    logger.error(f"   URL запроса: {self.api.base_url}/spaces/{new_space_id}/boards")
                    logger.error(f"   Отправленные данные: {data}")
                    if board_columns:
                        logger.error(f"   Колонок в запросе было: {len(columns_data)}")
                        logger.error(f"   Структура колонок: {columns_data}")
                    
            except Exception as e:
                logger.error(f"❌ Ошибка при импорте доски '{board.get('name', 'Unknown')}': {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        logger.info(f"Импорт досок завершен. Создано досок: {count}/{len(boards)}")
        logger.info(f"Всего создано колонок: {total_columns_created}")
        
        # Примечание: Архивирование Default Lanes происходит после импорта дорожек и карточек
        # в методе import_data, чтобы все дорожки были созданы перед архивацией
        
        return count
    
    def _archive_empty_lanes(self, board_id: int) -> int:
        """
        Архивирование дорожек с пустыми именами и 'Default Lane' на доске
        Использует формат из примера: PATCH /boards/{board_id}/lanes/{id} с {"condition": 2}
        
        Архивирует дорожки если:
        - title и name пустые (None, пустая строка или только пробелы)
        - title или name равны 'Default Lane'
        
        Args:
            board_id: ID созданной доски
            
        Returns:
            Количество заархивированных дорожек
        """
        archived_count = 0
        
        logger.info(f"=" * 80)
        logger.info(f"🔄 Начало процедуры архивации дорожек для доски {board_id}")
        logger.info(f"=" * 80)
        
        try:
            # Получаем все дорожки созданной доски
            logger.info(f"📥 Получение списка дорожек для доски {board_id}...")
            lanes = self.api.get_lanes(board_id)
            logger.info(f"📊 Получено {len(lanes)} дорожек для доски {board_id}")
            
            if not lanes:
                logger.info(f"ℹ️ На доске {board_id} нет дорожек для проверки")
                return 0
            
            # Логируем все дорожки для диагностики
            logger.info(f"📋 Список всех дорожек на доске {board_id}:")
            for idx, lane in enumerate(lanes, 1):
                lane_id = lane.get('id')
                lane_title = lane.get('title')
                lane_name = lane.get('name')
                lane_condition = lane.get('condition')
                logger.info(f"  {idx}. Lane ID: {lane_id}, title: '{lane_title}', name: '{lane_name}', condition: {lane_condition}")
            
            empty_lanes_count = 0
            for lane in lanes:
                try:
                    lane_id = lane.get('id')
                    
                    # Проверяем наличие lane_id
                    if not lane_id:
                        logger.warning(f"⚠️ Пропущена дорожка без ID на доске {board_id}: {lane}")
                        continue
                    
                    lane_title = lane.get('title')
                    lane_name = lane.get('name')
                    lane_condition = lane.get('condition')
                    
                    # Проверяем, пустое ли имя дорожки (None, пустая строка или только пробелы)
                    is_empty_title = lane_title is None or (isinstance(lane_title, str) and lane_title.strip() == "")
                    is_empty_name = lane_name is None or (isinstance(lane_name, str) and lane_name.strip() == "")
                    
                    # Проверяем, является ли дорожка Default Lane
                    # Проверяем title и name (регистр и пробелы не учитываются)
                    is_default_lane_title = isinstance(lane_title, str) and lane_title.strip() == "Default Lane"
                    is_default_lane_name = isinstance(lane_name, str) and lane_name.strip() == "Default Lane"
                    is_default_lane = is_default_lane_title or is_default_lane_name
                    
                    # Подробное логирование для отладки
                    logger.info(f"🔍 Проверка дорожки {lane_id}:")
                    logger.info(f"   - Title (raw): {repr(lane_title)} (type: {type(lane_title).__name__})")
                    logger.info(f"   - Name (raw): {repr(lane_name)} (type: {type(lane_name).__name__})")
                    if isinstance(lane_title, str):
                        logger.info(f"   - Title (stripped): '{lane_title.strip()}'")
                    if isinstance(lane_name, str):
                        logger.info(f"   - Name (stripped): '{lane_name.strip()}'")
                    logger.info(f"   - is_empty_title: {is_empty_title}")
                    logger.info(f"   - is_empty_name: {is_empty_name}")
                    logger.info(f"   - is_default_lane_title: {is_default_lane_title}")
                    logger.info(f"   - is_default_lane_name: {is_default_lane_name}")
                    logger.info(f"   - is_default_lane: {is_default_lane}")
                    logger.info(f"   - Условие архивации: (is_empty_title AND is_empty_name) OR is_default_lane = {((is_empty_title and is_empty_name) or is_default_lane)}")
                    
                    # Архивируем дорожку если: пустое имя ИЛИ это Default Lane
                    if (is_empty_title and is_empty_name) or is_default_lane:
                        empty_lanes_count += 1
                        logger.info(f"")
                        
                        # Определяем причину архивации
                        if is_default_lane:
                            reason = "Default Lane"
                            logger.info(f"🎯 Найдена дорожка 'Default Lane' для архивации:")
                        else:
                            reason = "пустое имя"
                            logger.info(f"🎯 Найдена дорожка с пустым именем для архивации:")
                        
                        logger.info(f"   - Lane ID: {lane_id}")
                        logger.info(f"   - Board ID: {board_id}")
                        logger.info(f"   - Title: '{lane_title}' ({reason})")
                        logger.info(f"   - Name: '{lane_name}' ({reason})")
                        logger.info(f"   - Текущий condition: {lane_condition}")
                        logger.info(f"   - Причина архивации: {reason}")
                        
                        # Архивируем дорожку: condition = 2 (archived)
                        # Формат из примера curl: PATCH /boards/{board_id}/lanes/{id} с {"condition": 2}
                        update_data = {
                            'condition': 2  # archived (2 = archived)
                        }
                        
                        logger.info(f"📤 Подготовка PATCH запроса для архивации дорожки {lane_id}:")
                        patch_url = f"{self.api.base_url}/boards/{board_id}/lanes/{lane_id}"
                        logger.info(f"   - URL: {patch_url}")
                        logger.info(f"   - Method: PATCH")
                        logger.info(f"   - Body: {update_data}")
                        # Логируем информацию о заголовках (без полного токена из соображений безопасности)
                        logger.info(f"   - Headers: Authorization: Bearer [TOKEN], Content-Type: application/json")
                        
                        try:
                            # PATCH запрос по формату из примера
                            # PATCH /api/latest/boards/{board_id}/lanes/{id}
                            # Headers: Authorization: Bearer {token}, Content-Type: application/json
                            # Body: {"condition": 2}
                            logger.info(f"⏳ Отправка PATCH запроса...")
                            response = self.api.session.patch(
                                patch_url,
                                json=update_data,
                                timeout=30
                            )
                            
                            logger.info(f"📥 Получен ответ на PATCH запрос для дорожки {lane_id}:")
                            logger.info(f"   - Status Code: {response.status_code}")
                            logger.info(f"   - Status Text: {response.reason if hasattr(response, 'reason') else 'N/A'}")
                            
                            # Логируем заголовки ответа
                            logger.debug(f"   - Response Headers: {dict(response.headers)}")
                            
                            # Логируем тело ответа
                            try:
                                response_json = response.json()
                                logger.info(f"   - Response Body (JSON): {response_json}")
                            except:
                                response_text = response.text
                                logger.info(f"   - Response Body (Text): {response_text[:500] if response_text else 'Empty'}")
                            
                            if response.status_code in [200, 201]:
                                logger.info(f"✅ УСПЕХ: Дорожка {lane_id} (title: '{lane_title}') успешно заархивирована (condition = 2)")
                                archived_count += 1
                            else:
                                logger.warning(f"⚠️ ОШИБКА: Не удалось заархивировать дорожку {lane_id} (title: '{lane_title}')")
                                logger.warning(f"   - Status Code: {response.status_code}")
                                logger.warning(f"   - Response: {response.text[:500] if response.text else 'No response text'}")
                                
                        except requests.exceptions.Timeout as timeout_e:
                            logger.error(f"❌ TIMEOUT: Превышено время ожидания при архивации дорожки {lane_id}")
                            logger.error(f"   - Ошибка: {timeout_e}")
                            import traceback
                            logger.error(traceback.format_exc())
                        except requests.exceptions.ConnectionError as conn_e:
                            logger.error(f"❌ CONNECTION ERROR: Ошибка подключения при архивации дорожки {lane_id}")
                            logger.error(f"   - Ошибка: {conn_e}")
                            import traceback
                            logger.error(traceback.format_exc())
                        except requests.exceptions.HTTPError as http_e:
                            logger.error(f"❌ HTTP ERROR: HTTP ошибка при архивации дорожки {lane_id}")
                            logger.error(f"   - Ошибка: {http_e}")
                            if hasattr(http_e, 'response') and http_e.response is not None:
                                logger.error(f"   - Status Code: {http_e.response.status_code}")
                                logger.error(f"   - Response: {http_e.response.text[:500] if http_e.response.text else 'No response text'}")
                            import traceback
                            logger.error(traceback.format_exc())
                        except requests.exceptions.RequestException as req_e:
                            logger.error(f"❌ REQUEST EXCEPTION: Ошибка HTTP при архивации дорожки {lane_id}")
                            logger.error(f"   - Ошибка: {req_e}")
                            import traceback
                            logger.error(traceback.format_exc())
                        except Exception as patch_e:
                            logger.error(f"❌ EXCEPTION: Неожиданная ошибка при PATCH запросе для дорожки {lane_id}")
                            logger.error(f"   - Ошибка: {patch_e}")
                            logger.error(f"   - Тип ошибки: {type(patch_e).__name__}")
                            import traceback
                            logger.error(traceback.format_exc())
                    else:
                        logger.debug(f"✓ Дорожка {lane_id} имеет обычное имя (title='{lane_title}', name='{lane_name}'), пропускаем")
                            
                except Exception as e:
                    logger.error(f"❌ Ошибка при обработке дорожки {lane.get('id', 'Unknown')}: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
            
            logger.info(f"")
            logger.info(f"=" * 80)
            logger.info(f"📊 Итоговая статистика архивации для доски {board_id}:")
            logger.info(f"   - Всего дорожек на доске: {len(lanes)}")
            logger.info(f"   - Найдено дорожек для архивации (пустые имена + 'Default Lane'): {empty_lanes_count}")
            logger.info(f"   - Успешно заархивировано: {archived_count}")
            logger.info(f"   - Не удалось заархивировать: {empty_lanes_count - archived_count}")
            logger.info(f"=" * 80)
                    
        except Exception as e:
            logger.error(f"❌ КРИТИЧЕСКАЯ ОШИБКА при получении дорожек для доски {board_id}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            logger.info(f"=" * 80)
        
        return archived_count
    
    def import_columns(self, columns: List[Dict]) -> int:
        """Импорт колонок"""
        logger.info(f"Начало импорта колонок. Получено: {len(columns)}")
        logger.info(f"Текущий маппинг досок: {self.id_mapping['boards']}")
        count = 0
        for column in columns:
            try:
                old_board_id = column.get('board_id')
                new_board_id = self.id_mapping['boards'].get(old_board_id)
                
                # Пропускаем колонку, если доска не была создана
                if not new_board_id:
                    logger.warning(f"Пропущена колонка '{column.get('name', 'Unknown')}' - доска {old_board_id} не найдена в маппинге {self.id_mapping['boards']}")
                    continue
                
                column_name = column.get('name') or column.get('title') or "Column"
                data = {
                    'title': column_name,
                    'name': column_name,
                    'position': column.get('position', 0)
                }
                
                # Колонки создаются через endpoint доски
                response = self.api.session.post(
                    f"{self.api.base_url}/boards/{new_board_id}/columns",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    new_column = response.json()
                    old_id = column['id']
                    new_id = new_column['id']
                    self.id_mapping['columns'][old_id] = new_id
                    logger.info(f"Создана колонка: {new_column.get('name')} (ID: {new_id})")
                    count += 1
                else:
                    logger.error(f"Ошибка создания колонки: {response.status_code} - {response.text[:200]}")
                    
            except Exception as e:
                logger.error(f"Ошибка при импорте колонки: {e}")
        
        return count
    
    def import_lanes(self, lanes: List[Dict]) -> int:
        """Импорт дорожек - только из бэкапа, без создания автоматических дорожек"""
        # Проверяем, что lanes является списком
        if lanes is None:
            logger.warning("⚠️ Передан None вместо списка дорожек, будет использован пустой список")
            lanes = []
        elif not isinstance(lanes, list):
            logger.warning(f"⚠️ Передан не список дорожек (type: {type(lanes)}), будет использован пустой список")
            lanes = []
        
        logger.info(f"Начало импорта дорожек. Получено из бэкапа: {len(lanes)}")
        logger.info(f"Текущий маппинг досок: {self.id_mapping['boards']}")
        self._update_status(f"Импорт дорожек: 0/{len(lanes)}")
        count = 0
        skipped_empty = 0
        skipped_no_board = 0
        
        # Если нет дорожек для импорта - просто завершаем
        if not lanes:
            logger.info("ℹ️ Нет дорожек для импорта (список пуст или отсутствует в бэкапе)")
            return 0
        
        for i, lane in enumerate(lanes):
            try:
                lane_name = lane.get('title') or lane.get('name') or 'Lane'
                if (i + 1) % 5 == 0:
                    self._update_status(f"Создание дорожки {i + 1}/{len(lanes)}: {lane_name[:30]}...")
                
                old_board_id = lane.get('board_id')
                new_board_id = self.id_mapping['boards'].get(old_board_id)
                
                # Пропускаем дорожку, если доска не была создана
                if not new_board_id:
                    logger.warning(f"Пропущена дорожка '{lane.get('name', 'Unknown')}' - доска {old_board_id} не найдена в маппинге {self.id_mapping['boards']}")
                    skipped_no_board += 1
                    continue
                
                # Проверяем, что title не пустой - пропускаем дорожку с пустым title
                lane_title = lane.get('title') or ''
                lane_name_orig = lane.get('name') or ''
                
                # Пропускаем дорожку, если title пустой (None, пустая строка или только пробелы)
                # Это предотвращает создание лишних дорожек, которых нет в бэкапе
                if lane_title is None or (isinstance(lane_title, str) and lane_title.strip() == ""):
                    if lane_name_orig is None or (isinstance(lane_name_orig, str) and lane_name_orig.strip() == ""):
                        logger.debug(f"Пропущена дорожка с пустым title/name (board_id: {old_board_id}, lane_id: {lane.get('id')}) - не будет создана лишняя дорожка")
                        skipped_empty += 1
                        continue
                
                # Используем title как основное имя, или name если title отсутствует
                lane_name = lane_title or lane_name_orig or "Lane"
                
                data = {
                    'title': lane_name,
                    'name': lane_name,
                    'position': lane.get('position', 0)
                }
                
                # Дорожки создаются через endpoint доски
                response = self.api.session.post(
                    f"{self.api.base_url}/boards/{new_board_id}/lanes",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    new_lane = response.json()
                    old_id = lane['id']
                    new_id = new_lane['id']
                    self.id_mapping['lanes'][old_id] = new_id
                    logger.info(f"Создана дорожка: {new_lane.get('name')} (ID: {new_id})")
                    count += 1
                else:
                    logger.error(f"Ошибка создания дорожки: {response.status_code} - {response.text[:200]}")
                    
            except Exception as e:
                logger.error(f"Ошибка при импорте дорожки: {e}")
        
        logger.info(f"Импорт дорожек завершен. Создано: {count}/{len(lanes)}, пропущено с пустым title: {skipped_empty}, пропущено без доски: {skipped_no_board}")
        return count
    
    def import_cards(self, cards: List[Dict]) -> int:
        """Импорт карточек"""
        logger.info(f"Начало импорта карточек. Получено: {len(cards)}")
        logger.info(f"Текущий маппинг досок: {self.id_mapping['boards']}")
        logger.info(f"Текущий маппинг колонок: {self.id_mapping['columns']}")
        count = 0
        for i, card in enumerate(cards):
            try:
                if (i + 1) % 10 == 0:
                    logger.info(f"Обработано карточек: {i + 1}/{len(cards)}")
                
                old_board_id = card.get('board_id')
                new_board_id = self.id_mapping['boards'].get(old_board_id)
                
                # Пропускаем карточку, если доска не была создана
                if not new_board_id:
                    logger.debug(f"Пропущена карточка '{card.get('title', 'Unknown')}' - доска {old_board_id} не была создана")
                    continue
                
                old_column_id = card.get('column_id')
                new_column_id = self.id_mapping['columns'].get(old_column_id) if old_column_id else None
                
                old_lane_id = card.get('lane_id')
                new_lane_id = self.id_mapping['lanes'].get(old_lane_id) if old_lane_id else None
                
                # Если колонка не найдена в маппинге, пропускаем или используем первую колонку доски
                if not new_column_id and old_column_id:
                    logger.debug(f"Колонка {old_column_id} не найдена для карточки '{card.get('title', 'Unknown')}', пропуск")
                    continue
                
                card_title = card.get('title') or card.get('name') or 'Imported Card'
                
                data = {
                    'title': card_title,
                    'board_id': new_board_id,  # board_id должен быть в теле запроса
                    'description': card.get('description') or '',
                    'position': card.get('position', 0)
                }
                
                # Добавляем дополнительные поля, если они есть
                if card.get('due_date'):
                    data['due_date'] = card.get('due_date')
                if card.get('assignee_id'):
                    data['assignee_id'] = card.get('assignee_id')
                # owner_id не передаем при создании - может вызывать ошибку "Provided owner doesn't have access to board"
                # Владелец может быть установлен позже через API обновления карточки
                # if card.get('owner_id'):
                #     data['owner_id'] = card.get('owner_id')
                if card.get('type_id'):
                    data['type_id'] = card.get('type_id')
                # Обрабатываем теги
                mapped_tag_ids = []
                
                # Проверяем tag_ids (массив ID)
                if card.get('tag_ids'):
                    logger.debug(f"Обработка тегов карточки '{card_title}' из tag_ids: {card.get('tag_ids')}")
                    for old_tag_id in card.get('tag_ids', []):
                        new_tag_id = self.id_mapping['tags'].get(old_tag_id)
                        if new_tag_id:
                            mapped_tag_ids.append(new_tag_id)
                            logger.debug(f"  Тег ID {old_tag_id} -> {new_tag_id}")
                        else:
                            logger.warning(f"  ⚠️ Тег с ID {old_tag_id} не найден в маппинге для карточки '{card_title}' - пропускаем")
                
                # Проверяем tags (массив объектов тегов)
                if card.get('tags') and isinstance(card.get('tags'), list):
                    logger.debug(f"Обработка тегов карточки '{card_title}' из tags: {len(card.get('tags'))} тегов")
                    for tag_obj in card.get('tags', []):
                        if isinstance(tag_obj, dict):
                            # Если это объект тега, извлекаем ID
                            old_tag_id = tag_obj.get('id')
                        elif isinstance(tag_obj, (int, str)):
                            # Если это просто ID
                            old_tag_id = tag_obj
                        else:
                            continue
                        
                        if old_tag_id:
                            new_tag_id = self.id_mapping['tags'].get(old_tag_id)
                            if new_tag_id and new_tag_id not in mapped_tag_ids:
                                mapped_tag_ids.append(new_tag_id)
                                logger.debug(f"  Тег ID {old_tag_id} -> {new_tag_id}")
                            elif not new_tag_id:
                                logger.warning(f"  ⚠️ Тег с ID {old_tag_id} не найден в маппинге для карточки '{card_title}' - пропускаем")
                
                if mapped_tag_ids:
                    data['tag_ids'] = mapped_tag_ids
                    logger.info(f"  ✅ Привязано {len(mapped_tag_ids)} тегов к карточке '{card_title}': {mapped_tag_ids}")
                else:
                    logger.debug(f"  ℹ️ Нет тегов для привязки к карточке '{card_title}'")
                if card.get('size'):
                    data['size'] = card.get('size')
                if card.get('size_unit'):
                    data['size_unit'] = card.get('size_unit')
                if card.get('planned_start'):
                    data['planned_start'] = card.get('planned_start')
                if card.get('planned_end'):
                    data['planned_end'] = card.get('planned_end')
                if card.get('asap') is not None:
                    data['asap'] = card.get('asap')
                # Передаем флаг archived, если карточка была заархивирована
                if card.get('archived') is not None:
                    data['archived'] = bool(card.get('archived'))
                    if card.get('archived'):
                        logger.info(f"📦 Карточка '{card_title}' будет создана как заархивированная (archived: true)")
                # Обрабатываем кастомные поля
                if card.get('custom_fields'):
                    custom_fields_data = card.get('custom_fields')
                    logger.debug(f"Обработка кастомных полей карточки '{card_title}': {custom_fields_data}")
                    
                    # Кастомные поля могут быть в разных форматах:
                    # 1. Массив объектов: [{"field_id": 123, "value": "..."}, ...]
                    # 2. Объект: {"field_id_1": "value1", "field_id_2": "value2"}
                    # 3. Массив объектов с полной информацией
                    
                    mapped_custom_fields = []
                    
                    if isinstance(custom_fields_data, list):
                        # Формат: массив объектов
                        for field_item in custom_fields_data:
                            if isinstance(field_item, dict):
                                old_field_id = field_item.get('field_id') or field_item.get('id') or field_item.get('custom_field_id')
                                field_value = field_item.get('value')
                                
                                if old_field_id:
                                    new_field_id = self.id_mapping['custom_fields'].get(old_field_id)
                                    if new_field_id:
                                        mapped_custom_fields.append({
                                            'field_id': new_field_id,
                                            'value': field_value
                                        })
                                        logger.debug(f"  Кастомное поле ID {old_field_id} -> {new_field_id}, value: {field_value}")
                                    else:
                                        logger.warning(f"  ⚠️ Кастомное поле с ID {old_field_id} не найдено в маппинге для карточки '{card_title}' - пропускаем")
                    elif isinstance(custom_fields_data, dict):
                        # Формат: объект с ключами-значениями
                        for old_field_id_str, field_value in custom_fields_data.items():
                            try:
                                old_field_id = int(old_field_id_str) if old_field_id_str.isdigit() else old_field_id_str
                                new_field_id = self.id_mapping['custom_fields'].get(old_field_id)
                                if new_field_id:
                                    mapped_custom_fields.append({
                                        'field_id': new_field_id,
                                        'value': field_value
                                    })
                                    logger.debug(f"  Кастомное поле ID {old_field_id} -> {new_field_id}, value: {field_value}")
                                else:
                                    logger.warning(f"  ⚠️ Кастомное поле с ID {old_field_id} не найдено в маппинге для карточки '{card_title}' - пропускаем")
                            except (ValueError, AttributeError):
                                logger.warning(f"  ⚠️ Неверный формат ID кастомного поля: {old_field_id_str}")
                    
                    if mapped_custom_fields:
                        # Пробуем разные форматы для custom_fields
                        # Формат 1: массив объектов
                        data['custom_fields'] = mapped_custom_fields
                        logger.info(f"  ✅ Привязано {len(mapped_custom_fields)} кастомных полей к карточке '{card_title}'")
                    else:
                        logger.debug(f"  ℹ️ Нет кастомных полей для привязки к карточке '{card_title}'")
                
                if new_column_id:
                    data['column_id'] = new_column_id
                
                if new_lane_id:
                    data['lane_id'] = new_lane_id
                
                # Карточки создаются через endpoint /cards с board_id в теле запроса
                archived_status = " (заархивированная)" if data.get('archived') else ""
                tags_info = f", тегов: {len(data.get('tag_ids', []))}" if data.get('tag_ids') else ""
                custom_fields_info = f", кастомных полей: {len(data.get('custom_fields', []))}" if data.get('custom_fields') else ""
                logger.info(f"📤 Создание карточки '{card_title}'{archived_status} на доске {new_board_id}, колонка: {new_column_id}, дорожка: {new_lane_id}{tags_info}{custom_fields_info}")
                logger.debug(f"   Данные запроса: {data}")
                response = self.api.session.post(
                    f"{self.api.base_url}/cards",
                    json=data,
                    timeout=30
                )
                
                logger.debug(f"📥 Получен ответ от сервера:")
                logger.debug(f"   Status Code: {response.status_code}")
                try:
                    response_body = response.json()
                    logger.debug(f"   Response Body: {response_body}")
                except:
                    response_text = response.text[:500] if response.text else 'Empty'
                    logger.debug(f"   Response Text: {response_text}")
                
                if response.status_code in [200, 201]:
                    new_card = response.json()
                    old_id = card['id']
                    new_id = new_card.get('id')
                    if new_id:
                        self.id_mapping['cards'][old_id] = new_id
                        archived_msg = " (заархивированная)" if data.get('archived') else ""
                        tags_msg = f", тегов: {len(new_card.get('tags', []))}" if new_card.get('tags') else ""
                        logger.info(f"✅ Создана карточка: '{card_title}'{archived_msg} (старый ID: {old_id} -> новый ID: {new_id}){tags_msg}")
                        
                        # Если есть owner_id, пытаемся установить его после создания карточки
                        # Это может не сработать, если пользователь не имеет доступа, но мы пробуем
                        if card.get('owner_id'):
                            try:
                                update_data = {'owner_id': card.get('owner_id')}
                                update_response = self.api.session.patch(
                                    f"{self.api.base_url}/cards/{new_id}",
                                    json=update_data,
                                    timeout=30
                                )
                                if update_response.status_code in [200, 201]:
                                    logger.debug(f"Установлен владелец карточки '{card_title}': {card.get('owner_id')}")
                                else:
                                    logger.debug(f"Не удалось установить владельца карточки '{card_title}': {update_response.status_code}")
                            except Exception as e:
                                logger.debug(f"Ошибка при установке владельца карточки: {e}")
                        
                        count += 1
                    else:
                        logger.error(f"❌ Ответ API не содержит ID карточки: {new_card}")
                elif response.status_code == 400 and 'owner' in response.text.lower():
                    # Ошибка из-за owner_id - пробуем создать без него
                    logger.warning(f"⚠️ Ошибка создания карточки '{card_title}' из-за owner_id. Пробуем создать без владельца...")
                    data_without_owner = {k: v for k, v in data.items() if k != 'owner_id'}
                    retry_response = self.api.session.post(
                        f"{self.api.base_url}/cards",
                        json=data_without_owner,
                        timeout=30
                    )
                    if retry_response.status_code in [200, 201]:
                        new_card = retry_response.json()
                        old_id = card['id']
                        new_id = new_card.get('id')
                        if new_id:
                            self.id_mapping['cards'][old_id] = new_id
                            logger.info(f"✅ Создана карточка без владельца: '{card_title}' (ID: {new_id})")
                            count += 1
                    else:
                        logger.error(f"❌ Ошибка создания карточки '{card_title}' даже без owner_id: {retry_response.status_code} - {retry_response.text[:200]}")
                else:
                    logger.error(f"❌ Ошибка создания карточки '{card_title}': {response.status_code} - {response.text[:200]}")
                    logger.debug(f"Данные запроса: {data}")
                    
            except Exception as e:
                logger.error(f"Ошибка при импорте карточки: {e}")
        
        return count
    
    def import_comments(self, comments: List[Dict]) -> tuple:
        """Импорт комментариев
        
        Returns:
            tuple: (count, errors) - количество созданных комментариев и список ошибок
        """
        logger.info(f"Начало импорта комментариев. Получено: {len(comments)}")
        self._update_status(f"Импорт комментариев: 0/{len(comments)}")
        count = 0
        errors = []
        
        for i, comment in enumerate(comments):
            try:
                if (i + 1) % 20 == 0:
                    self._update_status(f"Импорт комментариев: {i + 1}/{len(comments)}")
                
                old_card_id = comment.get('card_id')
                new_card_id = self.id_mapping['cards'].get(old_card_id)
                
                if not new_card_id:
                    error_msg = f"Карточка с ID {old_card_id} не найдена в маппинге для комментария"
                    logger.warning(f"⚠️ {error_msg}")
                    errors.append({
                        'comment_id': comment.get('id'),
                        'old_card_id': old_card_id,
                        'error': error_msg
                    })
                    continue
                
                # Формируем данные для комментария
                # Согласно API Kaiten, комментарий создается только с полем 'text'
                # Поле 'card_id' не должно быть в теле запроса, так как оно в URL
                comment_text = comment.get('text', '')
                if not comment_text or not comment_text.strip():
                    comment_text = '(Пустой комментарий)'
                
                data = {
                    'text': comment_text
                }
                
                # Вложения обычно не передаются при создании комментария через API
                # Они добавляются отдельно после создания комментария
                # Поэтому не добавляем attachments в data
                
                url = f"{self.api.base_url}/cards/{new_card_id}/comments"
                
                logger.debug(f"📤 Создание комментария для карточки {new_card_id}:")
                logger.debug(f"   URL: POST {url}")
                logger.debug(f"   Данные запроса: {data}")
                logger.debug(f"   Исходный комментарий из бэкапа: {comment}")
                
                response = self.api.session.post(
                    url,
                    json=data,
                    timeout=30
                )
                
                logger.debug(f"📥 Получен ответ от сервера:")
                logger.debug(f"   Status Code: {response.status_code}")
                try:
                    response_body = response.json()
                    logger.debug(f"   Response Body: {response_body}")
                except:
                    response_text = response.text[:500] if response.text else 'Empty'
                    logger.debug(f"   Response Text: {response_text}")
                
                if response.status_code in [200, 201]:
                    count += 1
                    logger.debug(f"✅ Комментарий успешно создан для карточки {new_card_id}")
                else:
                    error_msg = f"Ошибка создания комментария: {response.status_code}"
                    error_details = response.text[:500] if response.text else 'Нет деталей'
                    # Маскируем токены в деталях ошибки
                    import re
                    error_details = re.sub(r'Bearer\s+[A-Za-z0-9_-]+', 'Bearer [REDACTED]', error_details, flags=re.IGNORECASE)
                    error_details = re.sub(r'"token":\s*"[^"]+"', '"token": "[REDACTED]"', error_details, flags=re.IGNORECASE)
                    logger.error(f"❌ {error_msg}")
                    logger.error(f"   Детали ошибки: {error_details}")
                    logger.error(f"   URL: {url}")
                    # Маскируем токены в данных запроса
                    import json as json_module
                    data_str = json_module.dumps(data)
                    data_str = re.sub(r'"token":\s*"[^"]+"', '"token": "[REDACTED]"', data_str, flags=re.IGNORECASE)
                    logger.error(f"   Данные запроса: {data_str}")
                    errors.append({
                        'comment_id': comment.get('id'),
                        'card_id': new_card_id,
                        'old_card_id': old_card_id,
                        'error': error_msg,
                        'details': error_details,
                        'status_code': response.status_code
                    })
                    
            except Exception as e:
                error_msg = f"Ошибка при импорте комментария: {e}"
                logger.error(f"❌ {error_msg}")
                import traceback
                logger.error(traceback.format_exc())
                errors.append({
                    'comment_id': comment.get('id'),
                    'old_card_id': comment.get('card_id'),
                    'error': error_msg,
                    'exception': str(e)
                })
        
        if errors:
            logger.warning(f"⚠️ Всего ошибок при импорте комментариев: {len(errors)}")
        
        return count, errors
    
    def import_card_files(self, card_files: List[Dict], backup_zip_path: Optional[str] = None, files_info: Optional[Dict] = None) -> int:
        """Импорт файлов карточек
        
        Загружает файлы из ZIP архива через PUT запрос к cards/{card_id}/files
        
        Args:
            card_files: Список файлов карточек из import_data.json
            backup_zip_path: Путь к ZIP архиву бэкапа (опционально)
            files_info: Словарь с информацией о файлах из metadata.json (опционально)
        """
        logger.info(f"Начало импорта файлов карточек. Получено: {len(card_files)}")
        self._update_status(f"Импорт файлов карточек: 0/{len(card_files)}")
        count = 0
        skipped_no_card = 0
        skipped_no_url = 0
        
        for i, file in enumerate(card_files):
            if (i + 1) % 5 == 0:
                self._update_status(f"Загрузка файла {i + 1}/{len(card_files)}...")
            try:
                old_card_id = file.get('card_id')
                new_card_id = self.id_mapping['cards'].get(old_card_id)
                file_name = file.get('name', 'file')
                file_url = file.get('url')
                
                logger.info(f"Обработка файла карточки: '{file_name}' (старый card_id: {old_card_id})")
                
                # Пропускаем файл, если карточка не была создана
                if not new_card_id:
                    logger.warning(f"⚠️ Пропущен файл '{file_name}' - карточка {old_card_id} не была создана")
                    skipped_no_card += 1
                    continue
                
                logger.info(f"  📊 Данные файла:")
                logger.info(f"     - Name: '{file_name}'")
                logger.info(f"     - Card ID: {old_card_id} -> {new_card_id}")
                logger.info(f"     - URL: {file_url if file_url else 'N/A'}")
                logger.info(f"     - Size: {file.get('size', 'N/A')} байт")
                logger.info(f"     - MIME Type: {file.get('mime_type', 'N/A')}")
                
                file_id = file.get('id')
                file_uploaded = False
                
                # Пробуем загрузить файл из ZIP архива, если доступны
                if backup_zip_path and files_info and file_id:
                    file_info = files_info.get(str(file_id))
                    if file_info:
                        archive_filename = file_info.get('archive_filename')
                        if archive_filename:
                            try:
                                # Извлекаем файл из ZIP архива во временную директорию
                                with zipfile.ZipFile(backup_zip_path, 'r') as zipf:
                                    file_path_in_zip = f"files/{archive_filename}"
                                    if file_path_in_zip in zipf.namelist():
                                        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_name)[1]) as temp_file:
                                            temp_file_path = temp_file.name
                                            with zipf.open(file_path_in_zip) as zipped_file:
                                                temp_file.write(zipped_file.read())
                                        
                                        # Загружаем файл через PUT запрос к cards/{card_id}/files
                                        endpoint = f"{self.api.base_url}/cards/{new_card_id}/files"
                                        logger.info(f"  📤 Отправка запроса на загрузку файла...")
                                        logger.info(f"     URL: {endpoint}")
                                        logger.info(f"     Method: PUT")
                                        logger.info(f"     File: {file_name}")
                                        
                                        try:
                                            with open(temp_file_path, 'rb') as f:
                                                files = {'file': (file_name, f, file.get('mime_type', 'application/octet-stream'))}
                                                headers = {
                                                    'Authorization': self.api.session.headers.get('Authorization')
                                                }
                                                # Убираем Content-Type из headers, чтобы requests автоматически установил multipart/form-data
                                                response = requests.put(endpoint, files=files, headers=headers, timeout=120)
                                            
                                            logger.info(f"  📥 Получен ответ на запрос загрузки файла '{file_name}':")
                                            logger.info(f"     Status Code: {response.status_code}")
                                            logger.info(f"     Status Text: {response.reason if hasattr(response, 'reason') else 'N/A'}")
                                            
                                            try:
                                                response_json = response.json()
                                                logger.info(f"     Response Body (JSON): {response_json}")
                                            except:
                                                response_text = response.text[:500] if response.text else 'Empty'
                                                logger.info(f"     Response Body (Text): {response_text}")
                                            
                                            if response.status_code in [200, 201]:
                                                logger.info(f"✅ Файл '{file_name}' успешно загружен к карточке {new_card_id}")
                                                file_uploaded = True
                                                count += 1
                                            else:
                                                logger.error(f"❌ Ошибка загрузки файла '{file_name}': {response.status_code} - {response.text[:500] if response.text else 'No response text'}")
                                        
                                        except Exception as e:
                                            logger.error(f"❌ Ошибка при загрузке файла '{file_name}': {e}")
                                            import traceback
                                            logger.error(traceback.format_exc())
                                        
                                        finally:
                                            # Удаляем временный файл
                                            try:
                                                if os.path.exists(temp_file_path):
                                                    os.unlink(temp_file_path)
                                            except Exception as e:
                                                logger.debug(f"Не удалось удалить временный файл {temp_file_path}: {e}")
                                    else:
                                        logger.warning(f"⚠️ Файл '{archive_filename}' не найден в ZIP архиве")
                            
                            except Exception as e:
                                logger.error(f"❌ Ошибка при обработке файла из архива '{file_name}': {e}")
                                import traceback
                                logger.error(traceback.format_exc())
                
                # Если файл не был загружен, логируем информацию о нем
                if not file_uploaded:
                    if file_url:
                        logger.info(f"📎 Файл карточки '{file_name}': {file_url} (карточка ID: {new_card_id})")
                        logger.info(f"   ℹ️ Файл не был загружен (нет доступа к архиву или файл отсутствует в архиве)")
                        skipped_no_url += 1
                    else:
                        logger.warning(f"⚠️ Файл '{file_name}' не имеет URL и не найден в архиве, пропуск")
                        skipped_no_url += 1
                
            except Exception as e:
                logger.error(f"❌ Ошибка при импорте файла карточки '{file.get('name', 'Unknown')}': {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        logger.info(f"Импорт файлов карточек завершен. Обработано: {count}/{len(card_files)}")
        if skipped_no_card > 0:
            logger.info(f"  Пропущено файлов (карточка не создана): {skipped_no_card}")
        if skipped_no_url > 0:
            logger.info(f"  Пропущено файлов (нет URL): {skipped_no_url}")
        return count
    
    def import_checklists(self, checklists: List[Dict]) -> int:
        """Импорт чеклистов"""
        logger.info(f"Начало импорта чеклистов. Получено: {len(checklists)}")
        self._update_status(f"Импорт чеклистов: 0/{len(checklists)}")
        count = 0
        for i, checklist in enumerate(checklists):
            if (i + 1) % 5 == 0:
                self._update_status(f"Импорт чеклиста {i + 1}/{len(checklists)}...")
            try:
                old_card_id = checklist.get('card_id')
                new_card_id = self.id_mapping['cards'].get(old_card_id)
                
                # Пропускаем чеклист, если карточка не была создана
                if not new_card_id:
                    logger.debug(f"Пропущен чеклист '{checklist.get('name') or checklist.get('title', 'Unknown')}' - карточка {old_card_id} не была создана")
                    continue
                
                checklist_name = checklist.get('name') or checklist.get('title') or 'Checklist'
                checklist_items = checklist.get('items', [])
                checklist_position = checklist.get('position', 0)
                
                # API требует обязательное поле 'name', а не 'title'
                data = {
                    'name': checklist_name,
                    'position': checklist_position
                }
                
                # Чеклисты создаются через endpoint карточки
                response = self.api.session.post(
                    f"{self.api.base_url}/cards/{new_card_id}/checklists",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    new_checklist = response.json()
                    new_checklist_id = new_checklist.get('id')
                    old_id = checklist.get('id')
                    
                    if old_id and new_checklist_id:
                        # Сохраняем маппинг чеклистов
                        self.id_mapping['checklists'][old_id] = new_checklist_id
                    
                    # Импортируем элементы чеклиста
                    if checklist_items and new_checklist_id:
                        items_count = self.import_checklist_items(new_checklist_id, checklist_items)
                        logger.info(f"✅ Создан чеклист: '{checklist_name}' с {items_count} элементами (ID: {new_checklist_id})")
                    else:
                        logger.info(f"✅ Создан чеклист: '{checklist_name}' (ID: {new_checklist_id})")
                    count += 1
                else:
                    logger.error(f"❌ Ошибка создания чеклиста '{checklist_name}': {response.status_code} - {response.text[:200]}")
                    
            except Exception as e:
                logger.error(f"Ошибка при импорте чеклиста: {e}")
        
        return count
    
    def import_checklist_items(self, checklist_id: int, items: List[Dict]) -> int:
        """Импорт элементов чеклиста"""
        count = 0
        for item in items:
            try:
                item_text = item.get('text') or item.get('title') or 'Item'
                item_checked = item.get('checked', False)
                item_position = item.get('position', count)
                
                data = {
                    'text': item_text,
                    'checked': item_checked,
                    'position': item_position
                }
                
                # Элементы чеклиста создаются через endpoint чеклиста
                response = self.api.session.post(
                    f"{self.api.base_url}/checklists/{checklist_id}/items",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    count += 1
                else:
                    logger.debug(f"Ошибка создания элемента чеклиста '{item_text}': {response.status_code}")
                    
            except Exception as e:
                logger.debug(f"Ошибка при импорте элемента чеклиста: {e}")
        
        return count
    
    def import_members(self, members: List[Dict]) -> int:
        """Импорт участников пространства"""
        logger.info(f"Начало импорта участников. Получено: {len(members)}")
        count = 0
        
        # Нужно найти пространство для добавления участников
        if not self.id_mapping['spaces']:
            logger.warning("Нет пространств для добавления участников")
            return 0
        
        new_space_id = next(iter(self.id_mapping['spaces'].values()))
        
        for member in members:
            try:
                user_id = member.get('user_id')
                role = member.get('role', 'member')
                
                if not user_id:
                    logger.debug(f"Пропущен участник - нет user_id")
                    continue
                
                data = {
                    'user_id': user_id,
                    'role': role
                }
                
                # Участники добавляются через endpoint пространства
                response = self.api.session.post(
                    f"{self.api.base_url}/spaces/{new_space_id}/members",
                    json=data,
                    timeout=30
                )
                
                if response.status_code in [200, 201]:
                    logger.info(f"✅ Добавлен участник: user_id={user_id}, role={role}")
                    count += 1
                else:
                    logger.error(f"❌ Ошибка добавления участника (user_id={user_id}): {response.status_code} - {response.text[:200]}")
                    
            except Exception as e:
                logger.error(f"Ошибка при импорте участника: {e}")
        
        return count
    
    def import_tags(self, tags: List[Dict]) -> int:
        """Импорт тегов
        
        Создает все теги, если их нет в компании. При создании карточек просто линкует нужные теги.
        """
        logger.info(f"Начало импорта тегов. Получено: {len(tags)}")
        self._update_status(f"Импорт тегов: 0/{len(tags)}")
        count = 0
        
        if not tags:
            logger.info("Нет тегов для импорта")
            return 0
        
        # Получаем существующие теги (независимо от пространства, так как endpoint /tags глобальный)
        existing_tags_map = {}
        try:
            logger.info("📤 Запрос получения существующих тегов через API...")
            logger.info(f"   Endpoint: GET {self.api.base_url}/tags")
            existing_tags = self.api.get_tags()  # Не передаем space_id, так как endpoint глобальный
            logger.info(f"📥 Получен ответ от API: {len(existing_tags) if existing_tags else 0} тегов")
            
            if existing_tags:
                logger.info(f"   Детали полученных тегов:")
                for i, existing_tag in enumerate(existing_tags[:10], 1):  # Показываем первые 10
                    tag_id = existing_tag.get('id')
                    tag_name = existing_tag.get('name')
                    logger.info(f"     {i}. ID: {tag_id}, Name: '{tag_name}'")
                if len(existing_tags) > 10:
                    logger.info(f"     ... и еще {len(existing_tags) - 10} тегов")
                
                for existing_tag in existing_tags:
                    tag_name = existing_tag.get('name')
                    if tag_name:
                        existing_tags_map[tag_name.lower()] = existing_tag
                logger.info(f"✅ Создан словарь существующих тегов: {len(existing_tags_map)} записей")
            else:
                logger.info("ℹ️ API вернул пустой список тегов - все теги будут созданы")
        except Exception as e:
            logger.error(f"❌ Ошибка при получении существующих тегов: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        logger.info(f"")
        logger.info(f"Обработка тегов из бэкапа ({len(tags)} тегов)...")
        
        for i, tag in enumerate(tags, 1):
            try:
                old_id = tag.get('id')
                tag_name = tag.get('name') or tag.get('title') or None
                
                if (i + 1) % 5 == 0 or i == 1:
                    self._update_status(f"Импорт тегов: {i}/{len(tags)}")
                
                logger.info(f"  [{i}/{len(tags)}] Обработка тега: ID={old_id}, Name='{tag_name}'")
                
                if not tag_name:
                    logger.warning(f"     ⚠️ Пропущен тег без имени (старый ID: {old_id})")
                    continue
                
                if not old_id:
                    logger.warning(f"     ⚠️ Пропущен тег '{tag_name}' без ID")
                    continue
                
                # Ищем существующий тег по имени (регистронезависимо)
                existing_tag = existing_tags_map.get(tag_name.lower())
                
                if existing_tag:
                    # Найден существующий тег - используем его ID
                    new_id = existing_tag.get('id')
                    if new_id:
                        self.id_mapping['tags'][old_id] = new_id
                        logger.info(f"     ✅ Найден существующий тег '{tag_name}' (старый ID: {old_id} -> новый ID: {new_id})")
                        count += 1
                    else:
                        logger.warning(f"     ⚠️ Тег '{tag_name}' найден, но без ID")
                else:
                    # Тег не существует - создаем его
                    logger.info(f"     📝 Тег '{tag_name}' не найден - создаем новый тег...")
                    
                    try:
                        # Пробуем создать тег через POST /tags
                        data = {
                            'name': tag_name
                        }
                        
                        # Пробуем разные endpoints для создания тега
                        endpoints_to_try = [
                            "tags",  # Основной endpoint
                        ]
                        
                        response = None
                        last_error = None
                        created = False
                        
                        for endpoint in endpoints_to_try:
                            try:
                                url = f"{self.api.base_url}/{endpoint}"
                                logger.info(f"        📤 Попытка создания через: POST {url}")
                                logger.info(f"           Data: {data}")
                                
                                response = self.api.session.post(
                                    url,
                                    json=data,
                                    timeout=30
                                )
                                
                                logger.info(f"        📥 Получен ответ:")
                                logger.info(f"           Status Code: {response.status_code}")
                                logger.info(f"           Status Text: {response.reason if hasattr(response, 'reason') else 'N/A'}")
                                
                                try:
                                    response_body = response.json()
                                    logger.info(f"           Response Body (JSON): {response_body}")
                                except:
                                    response_text = response.text[:500] if response.text else 'Empty'
                                    logger.info(f"           Response Body (Text): {response_text}")
                                
                                if response.status_code in [200, 201]:
                                    new_tag = response.json()
                                    new_id = new_tag.get('id')
                                    if new_id:
                                        self.id_mapping['tags'][old_id] = new_id
                                        # Обновляем словарь существующих тегов
                                        existing_tags_map[tag_name.lower()] = new_tag
                                        logger.info(f"           ✅ Тег '{tag_name}' успешно создан (старый ID: {old_id} -> новый ID: {new_id})")
                                        count += 1
                                        created = True
                                        break
                                elif response.status_code == 404:
                                    logger.warning(f"           ⚠️ Endpoint {endpoint} вернул 404, пробуем следующий...")
                                    last_error = f"404 - {response.text[:200] if response.text else 'Not Found'}"
                                    continue
                                else:
                                    logger.warning(f"           ⚠️ Endpoint {endpoint} вернул {response.status_code}, пробуем следующий...")
                                    last_error = f"{response.status_code} - {response.text[:200] if response.text else 'No response text'}"
                                    continue
                                    
                            except requests.exceptions.Timeout as timeout_e:
                                logger.error(f"           ❌ TIMEOUT при запросе к {endpoint}: {timeout_e}")
                                last_error = f"Timeout: {timeout_e}"
                                continue
                            except requests.exceptions.ConnectionError as conn_e:
                                logger.error(f"           ❌ CONNECTION ERROR при запросе к {endpoint}: {conn_e}")
                                last_error = f"Connection Error: {conn_e}"
                                continue
                            except Exception as e:
                                logger.error(f"           ❌ EXCEPTION при запросе к {endpoint}: {e}")
                                import traceback
                                logger.error(traceback.format_exc())
                                last_error = f"Exception: {e}"
                                continue
                        
                        if not created:
                            error_text = response.text[:500] if response else (last_error or "No response")
                            logger.error(f"        ❌ Не удалось создать тег '{tag_name}': {response.status_code if response else 'No response'} - {error_text}")
                            logger.error(f"           Использованные endpoints: {endpoints_to_try}")
                            logger.error(f"           Data: {data}")
                            logger.warning(f"        ⚠️ Тег '{tag_name}' будет пропущен. При создании карточек тег может быть создан автоматически.")
                            
                    except Exception as e:
                        logger.error(f"        ❌ Ошибка при создании тега '{tag_name}': {e}")
                        import traceback
                        logger.error(traceback.format_exc())
                    
            except Exception as e:
                logger.error(f"     ❌ Ошибка при обработке тега '{tag.get('name', 'Unknown')}': {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        logger.info(f"")
        logger.info(f"📊 Импорт тегов завершен. Создано/найдено: {count}/{len(tags)}")
        
        return count
    
    def import_custom_fields(self, custom_fields: List[Dict]) -> int:
        """Импорт кастомных полей (custom properties)
        
        Проверяет существование полей перед созданием. Если поле существует - использует его ID.
        Если не существует - создает новое поле.
        """
        logger.info(f"Начало импорта кастомных полей. Получено: {len(custom_fields)}")
        self._update_status(f"Импорт кастомных полей: 0/{len(custom_fields)}")
        count = 0
        
        if not custom_fields:
            logger.info("Нет кастомных полей для импорта")
            return 0
        
        # Получаем существующие кастомные поля
        existing_fields_map = {}
        try:
            logger.info("📤 Запрос получения существующих кастомных полей через API...")
            logger.info(f"   Endpoint: GET {self.api.base_url}/company/custom-properties")
            existing_fields = self.api.get_custom_fields()  # Получаем через company endpoint
            logger.info(f"📥 Получен ответ от API: {len(existing_fields) if existing_fields else 0} полей")
            
            if existing_fields:
                logger.info(f"   Детали полученных полей:")
                for i, existing_field in enumerate(existing_fields[:10], 1):  # Показываем первые 10
                    field_id = existing_field.get('id')
                    field_name = existing_field.get('name')
                    field_type = existing_field.get('type')
                    logger.info(f"     {i}. ID: {field_id}, Name: '{field_name}', Type: '{field_type}'")
                if len(existing_fields) > 10:
                    logger.info(f"     ... и еще {len(existing_fields) - 10} полей")
                
                for existing_field in existing_fields:
                    field_name = existing_field.get('name')
                    if field_name:
                        # Используем имя как ключ (регистронезависимо)
                        existing_fields_map[field_name.lower()] = existing_field
                logger.info(f"✅ Создан словарь существующих полей: {len(existing_fields_map)} записей")
            else:
                logger.info("ℹ️ API вернул пустой список полей - все поля будут созданы")
        except Exception as e:
            logger.error(f"❌ Ошибка при получении существующих кастомных полей: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        logger.info(f"")
        logger.info(f"Обработка кастомных полей из бэкапа ({len(custom_fields)} полей)...")
        
        # Кастомные поля создаются через company endpoint, а не через spaces
        # Пробуем разные endpoints
        endpoints_to_try = [
            "company/custom-properties",  # Основной endpoint для custom properties
        ]
        
        # Если есть пространство, можем попробовать и через него
        if self.id_mapping['spaces']:
            new_space_id = next(iter(self.id_mapping['spaces'].values()))
            endpoints_to_try.append(f"spaces/{new_space_id}/custom_fields")
        
        for i, field in enumerate(custom_fields, 1):
            try:
                field_name = field.get('name') or field.get('title') or 'Custom Field'
                field_type = field.get('type', 'text')
                old_id = field.get('id')
                
                if (i + 1) % 5 == 0 or i == 1:
                    self._update_status(f"Импорт кастомных полей: {i}/{len(custom_fields)}")
                
                logger.info(f"")
                logger.info(f"  [{i}/{len(custom_fields)}] Обработка кастомного поля: '{field_name}'")
                logger.info(f"     Данные из бэкапа:")
                logger.info(f"       - ID: {old_id}")
                logger.info(f"       - Name: '{field_name}'")
                logger.info(f"       - Type: '{field_type}'")
                logger.info(f"       - Settings: {field.get('settings', {})}")
                
                # Проверяем, существует ли поле с таким именем
                existing_field = existing_fields_map.get(field_name.lower())
                
                if existing_field:
                    # Поле существует - используем его ID
                    new_id = existing_field.get('id')
                    if new_id and old_id:
                        self.id_mapping['custom_fields'][old_id] = new_id
                        logger.info(f"     ✅ Найдено существующее поле '{field_name}' (старый ID: {old_id} -> новый ID: {new_id})")
                        count += 1
                    else:
                        logger.warning(f"     ⚠️ Поле '{field_name}' найдено, но без ID")
                else:
                    # Поле не существует - создаем его
                    logger.info(f"     📝 Поле '{field_name}' не найдено - создаем новое поле...")
                    
                    data = {
                        'name': field_name,
                        'type': field_type
                    }
                    
                    # Добавляем дополнительные параметры поля, если есть
                    if 'settings' in field and field['settings']:
                        data['settings'] = field['settings']
                    
                    # Пробуем разные endpoints
                    response = None
                    last_error = None
                    used_endpoint = None
                    created = False
                    
                    for endpoint in endpoints_to_try:
                        try:
                            url = f"{self.api.base_url}/{endpoint}"
                            logger.info(f"        📤 Попытка создания через: POST {url}")
                            logger.info(f"           Data: {data}")
                            
                            response = self.api.session.post(
                                url,
                                json=data,
                                timeout=30
                            )
                            
                            logger.info(f"        📥 Получен ответ:")
                            logger.info(f"           Status Code: {response.status_code}")
                            logger.info(f"           Status Text: {response.reason if hasattr(response, 'reason') else 'N/A'}")
                            logger.info(f"           Headers: {dict(response.headers)}")
                            
                            try:
                                response_body = response.json()
                                logger.info(f"           Response Body (JSON): {response_body}")
                            except:
                                response_text = response.text[:500] if response.text else 'Empty'
                                logger.info(f"           Response Body (Text): {response_text}")
                            
                            if response.status_code in [200, 201]:
                                used_endpoint = endpoint
                                new_field = response.json()
                                new_id = new_field.get('id')
                                if new_id and old_id:
                                    self.id_mapping['custom_fields'][old_id] = new_id
                                    # Обновляем словарь существующих полей
                                    existing_fields_map[field_name.lower()] = new_field
                                    logger.info(f"           ✅ Поле '{field_name}' успешно создано (старый ID: {old_id} -> новый ID: {new_id})")
                                    logger.info(f"              Использован endpoint: {used_endpoint}")
                                    count += 1
                                    created = True
                                    break
                            elif response.status_code == 404:
                                logger.warning(f"           ⚠️ Endpoint {endpoint} вернул 404, пробуем следующий...")
                                last_error = f"404 - {response.text[:200] if response.text else 'Not Found'}"
                                continue
                            else:
                                logger.warning(f"           ⚠️ Endpoint {endpoint} вернул {response.status_code}, пробуем следующий...")
                                last_error = f"{response.status_code} - {response.text[:200] if response.text else 'No response text'}"
                                continue
                                
                        except requests.exceptions.Timeout as timeout_e:
                            logger.error(f"           ❌ TIMEOUT при запросе к {endpoint}: {timeout_e}")
                            last_error = f"Timeout: {timeout_e}"
                            continue
                        except requests.exceptions.ConnectionError as conn_e:
                            logger.error(f"           ❌ CONNECTION ERROR при запросе к {endpoint}: {conn_e}")
                            last_error = f"Connection Error: {conn_e}"
                            continue
                        except Exception as e:
                            logger.error(f"           ❌ EXCEPTION при запросе к {endpoint}: {e}")
                            import traceback
                            logger.error(traceback.format_exc())
                            last_error = f"Exception: {e}"
                            continue
                    
                    if not created:
                        error_text = response.text[:500] if response else (last_error or "No response")
                        logger.error(f"        ❌ Не удалось создать поле '{field_name}': {response.status_code if response else 'No response'} - {error_text}")
                        logger.error(f"           Использованные endpoints: {endpoints_to_try}")
                        logger.error(f"           Data: {data}")
                    
            except Exception as e:
                logger.error(f"     ❌ Ошибка при импорте кастомного поля '{field.get('name', 'Unknown')}': {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        logger.info(f"")
        logger.info(f"📊 Импорт кастомных полей завершен. Создано/найдено: {count}/{len(custom_fields)}")
        
        return count


"""
Тестовый скрипт для проверки импорта
"""

import json
import sys
from kaiten_api import KaitenAPIClient
from import_manager import ImportManager

def test_import():
    """Тестирование импорта"""
    
    # Загружаем тестовые данные
    import_data = {
        "version": "1.0",
        "spaces": [{
            "id": 999999,
            "name": "Test Space Import",
            "description": "Test space created by import"
        }],
        "boards": [{
            "id": 888888,
            "name": "Test Board",
            "space_id": 999999,
            "description": "Test board",
            "type": "kanban"
        }],
        "columns": [
            {
                "id": 777771,
                "name": "Backlog",
                "board_id": 888888,
                "position": 0
            },
            {
                "id": 777772,
                "name": "In Progress",
                "board_id": 888888,
                "position": 1
            },
            {
                "id": 777773,
                "name": "Done",
                "board_id": 888888,
                "position": 2
            }
        ],
        "lanes": [],
        "cards": [
            {
                "id": 666661,
                "title": "Test Card 1",
                "description": "Test card description",
                "board_id": 888888,
                "column_id": 777771,
                "position": 0
            },
            {
                "id": 666662,
                "title": "Test Card 2",
                "description": "Another test card",
                "board_id": 888888,
                "column_id": 777772,
                "position": 0
            }
        ],
        "comments": [],
        "custom_fields": [],
        "card_files": [],
        "users": [],
        "folders": [],
        "documents": [],
        "document_files": [],
        "tags": [],
        "card_types": [],
        "members": []
    }
    
    print("=" * 60)
    print("ТЕСТ ИМПОРТА В KAITEN")
    print("=" * 60)
    print()
    
    # Запрашиваем параметры
    domain = input("Введите домен Kaiten (например, test.kaiten.ru): ").strip()
    token = input("Введите API токен: ").strip()
    space_id = input("ID существующего пространства (Enter для создания нового): ").strip()
    
    if not domain or not token:
        print("❌ Необходимо указать домен и токен!")
        return
    
    print()
    print(f"Домен: {domain}")
    print(f"Целевое пространство: {space_id if space_id else 'создать новое'}")
    print()
    print("Тестовые данные:")
    print(f"  - Пространств: {len(import_data['spaces'])}")
    print(f"  - Досок: {len(import_data['boards'])}")
    print(f"  - Колонок: {len(import_data['columns'])}")
    print(f"  - Карточек: {len(import_data['cards'])}")
    print()
    
    confirm = input("Начать импорт? (yes/no): ").strip().lower()
    if confirm not in ['yes', 'y', 'да']:
        print("Отменено")
        return
    
    try:
        # Создаем API клиент
        print("\n1. Подключение к API...")
        api_client = KaitenAPIClient(domain, token)
        
        if not api_client.test_connection():
            print("❌ Не удалось подключиться к API")
            return
        
        print("✅ Подключение успешно")
        
        # Создаем менеджер импорта
        print("\n2. Инициализация импорта...")
        import_manager = ImportManager(api_client)
        
        # Выполняем импорт
        print("\n3. Импорт данных...")
        stats = import_manager.import_data(import_data, space_id or None)
        
        # Результаты
        print("\n" + "=" * 60)
        print("РЕЗУЛЬТАТЫ ИМПОРТА")
        print("=" * 60)
        print(f"✅ Пространств: {stats['spaces']}")
        print(f"✅ Досок: {stats['boards']}")
        print(f"✅ Колонок: {stats['columns']}")
        print(f"✅ Дорожек: {stats['lanes']}")
        print(f"✅ Карточек: {stats['cards']}")
        print(f"✅ Папок: {stats['folders']}")
        print(f"✅ Документов: {stats['documents']}")
        
        if stats['errors']:
            print(f"\n⚠️ Ошибок: {len(stats['errors'])}")
            for error in stats['errors'][:5]:  # Показываем первые 5
                print(f"  - {error}")
        
        print("\n✅ Импорт завершен успешно!")
        print("\nПроверьте созданные объекты в Kaiten")
        
        # Показываем ID маппинг
        print("\n" + "=" * 60)
        print("МАППИНГ ID (старый -> новый)")
        print("=" * 60)
        
        if import_manager.id_mapping['spaces']:
            print("\nПространства:")
            for old_id, new_id in import_manager.id_mapping['spaces'].items():
                print(f"  {old_id} -> {new_id}")
        
        if import_manager.id_mapping['boards']:
            print("\nДоски:")
            for old_id, new_id in import_manager.id_mapping['boards'].items():
                print(f"  {old_id} -> {new_id}")
        
        if import_manager.id_mapping['cards']:
            print("\nКарточки:")
            for old_id, new_id in list(import_manager.id_mapping['cards'].items())[:5]:
                print(f"  {old_id} -> {new_id}")
            if len(import_manager.id_mapping['cards']) > 5:
                print(f"  ... и еще {len(import_manager.id_mapping['cards']) - 5}")
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_import()


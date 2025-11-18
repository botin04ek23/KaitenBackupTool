"""
Скрипт для проверки корректности бэкапа Kaiten
"""

import zipfile
import json
import sys
import io
from pathlib import Path

# Фикс кодировки для Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


def check_backup(backup_path):
    """Проверка структуры и корректности бэкапа"""
    
    print(f"Проверка бэкапа: {backup_path}\n")
    
    if not Path(backup_path).exists():
        print(f"❌ Файл не найден: {backup_path}")
        return False
    
    try:
        with zipfile.ZipFile(backup_path, 'r') as zipf:
            # Проверяем наличие всех файлов
            files = zipf.namelist()
            print("📁 Файлы в архиве:")
            for f in files:
                info = zipf.getinfo(f)
                print(f"  - {f} ({info.file_size} bytes)")
            print()
            
            required_files = ['backup.json', 'metadata.json', 'import_data.json']
            for req_file in required_files:
                if req_file not in files:
                    print(f"❌ Отсутствует обязательный файл: {req_file}")
                    return False
            
            print("✅ Все обязательные файлы присутствуют\n")
            
            # Проверяем metadata.json
            print("📋 Проверка metadata.json:")
            with zipf.open('metadata.json') as f:
                metadata = json.load(f)
                print(f"  Version: {metadata.get('version')}")
                print(f"  Created: {metadata.get('created_at')}")
                print(f"  Space ID: {metadata.get('space_id')}")
                print(f"  Format: {metadata.get('format')}")
                if 'statistics' in metadata:
                    print(f"  Statistics:")
                    for key, value in metadata['statistics'].items():
                        print(f"    - {key}: {value}")
            print("✅ metadata.json корректен\n")
            
            # Проверяем backup.json
            print("📋 Проверка backup.json:")
            with zipf.open('backup.json') as f:
                backup_data = json.load(f)
                print(f"  Ключи верхнего уровня: {list(backup_data.keys())}")
                for key in backup_data.keys():
                    if isinstance(backup_data[key], list):
                        print(f"  - {key}: {len(backup_data[key])} элементов")
                    elif isinstance(backup_data[key], dict):
                        print(f"  - {key}: объект")
                    else:
                        print(f"  - {key}: {type(backup_data[key]).__name__}")
            print("✅ backup.json корректен\n")
            
            # Проверяем import_data.json (основной для импорта)
            print("📋 Проверка import_data.json:")
            with zipf.open('import_data.json') as f:
                content = f.read().decode('utf-8')
                
                # Проверяем, не пустой ли файл
                if not content or content.strip() == '':
                    print("❌ import_data.json пустой!")
                    return False
                
                try:
                    import_data = json.loads(content)
                except json.JSONDecodeError as e:
                    print(f"❌ Ошибка парсинга JSON: {e}")
                    print(f"Содержимое (первые 500 символов): {content[:500]}")
                    return False
                
                print(f"  Version: {import_data.get('version')}")
                print(f"  Ключи верхнего уровня: {list(import_data.keys())}")
                print()
                
                # Детальная статистика
                print("  📊 Статистика объектов для импорта:")
                object_counts = {}
                for key, value in import_data.items():
                    if key == 'version':
                        continue
                    if isinstance(value, list):
                        count = len(value)
                        object_counts[key] = count
                        status = "✅" if count > 0 else "⚠️"
                        print(f"  {status} {key}: {count}")
                
                # Проверяем обязательные поля
                required_keys = ['version', 'spaces', 'boards', 'cards', 'columns', 'users']
                missing_keys = [k for k in required_keys if k not in import_data]
                if missing_keys:
                    print(f"\n⚠️ Отсутствуют ключи: {missing_keys}")
                
                # Проверяем структуру данных
                print("\n  🔍 Проверка структуры данных:")
                
                # Проверяем spaces
                if import_data.get('spaces'):
                    space = import_data['spaces'][0]
                    print(f"  ✅ Spaces: ID={space.get('id')}, Name={space.get('name')}")
                
                # Проверяем boards
                if import_data.get('boards'):
                    print(f"  ✅ Boards: {len(import_data['boards'])} досок")
                    for board in import_data['boards'][:3]:  # Показываем первые 3
                        print(f"      - Board {board.get('id')}: {board.get('name')}")
                
                # Проверяем cards
                if import_data.get('cards'):
                    print(f"  ✅ Cards: {len(import_data['cards'])} карточек")
                else:
                    print(f"  ⚠️ Cards: карточки отсутствуют (возможно, доски пустые)")
                
                # Проверяем users
                if import_data.get('users'):
                    print(f"  ✅ Users: {len(import_data['users'])} пользователей")
                
            print("\n✅ import_data.json корректен\n")
            
        print("=" * 60)
        print("✅ Бэкап прошел все проверки успешно!")
        print("=" * 60)
        return True
        
    except zipfile.BadZipFile:
        print(f"❌ Файл не является корректным ZIP архивом")
        return False
    except Exception as e:
        print(f"❌ Ошибка при проверке: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Использование: python check_backup.py <путь_к_бэкапу.zip>")
        print("\nИли укажите имя файла в папке backups/")
        
        # Ищем последний бэкап
        backup_dir = Path("backups")
        if backup_dir.exists():
            backups = sorted(backup_dir.glob("kaiten_backup_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
            if backups:
                print(f"\nПроверяем последний бэкап: {backups[0].name}")
                check_backup(str(backups[0]))
            else:
                print("Бэкапы не найдены в папке backups/")
        sys.exit(1)
    else:
        backup_path = sys.argv[1]
        if not Path(backup_path).exists():
            # Пробуем найти в папке backups
            backup_path_alt = Path("backups") / backup_path
            if backup_path_alt.exists():
                backup_path = str(backup_path_alt)
        
        result = check_backup(backup_path)
        sys.exit(0 if result else 1)


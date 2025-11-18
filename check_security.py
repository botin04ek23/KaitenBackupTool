#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт проверки безопасности перед коммитом в Git
Проверяет наличие чувствительных данных в коде
"""

import os
import re
import sys
import io
from pathlib import Path

# Фикс кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Паттерны для поиска чувствительных данных
SENSITIVE_PATTERNS = [
    (r'Bearer\s+[A-Za-z0-9_-]{20,}', 'Возможный токен в формате Bearer'),
    (r'api[_-]?key\s*[:=]\s*["\']([^"\']{20,})["\']', 'API ключ'),
    (r'password\s*[:=]\s*["\']([^"\']+)["\']', 'Пароль'),
    (r'secret\s*[:=]\s*["\']([^"\']{10,})["\']', 'Секрет'),
    (r'token\s*[:=]\s*["\']([^"\']{20,})["\']', 'Токен'),
    # Длинные строки только если они не являются именами функций/классов/переменных
    (r'(?<!def\s)(?<!class\s)(?<!import\s)(?<!from\s)[A-Za-z0-9_-]{40,}(?!\s*[:\(=])', 'Длинная строка (возможный токен/ключ)'),
]

# Исключения (файлы, которые не проверяем)
EXCLUDE_PATTERNS = [
    r'\.git',
    r'__pycache__',
    r'\.pyc$',
    r'\.log$',
    r'\.encrypted$',
    r'\.key$',
    r'backups/',
    r'For_export/',
    r'check_security\.py$',
    r'SECURITY\.md$',
]

# Файлы, которые должны быть в .gitignore
REQUIRED_GITIGNORE = [
    '*.log',
    '*.encrypted',
    '.key',
    '.key_import',
    'backups/',
    'For_export/',
    'profiles.encrypted',
    'profiles_import.encrypted',
]


def should_check_file(file_path: str) -> bool:
    """Проверка, нужно ли проверять файл"""
    for pattern in EXCLUDE_PATTERNS:
        if re.search(pattern, file_path, re.IGNORECASE):
            return False
    return True


def check_file(file_path: Path) -> list:
    """Проверка файла на наличие чувствительных данных"""
    issues = []
    
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            
        for line_num, line in enumerate(lines, 1):
            # Пропускаем комментарии с [REDACTED] или [TOKEN]
            if '[REDACTED]' in line or '[TOKEN]' in line:
                continue
                
            for pattern, description in SENSITIVE_PATTERNS:
                matches = re.finditer(pattern, line, re.IGNORECASE)
                for match in matches:
                    # Пропускаем, если это часть кода (переменная, функция и т.д.)
                    matched_text = match.group(0)
                    if len(matched_text) < 20:  # Короткие строки обычно не токены
                        continue
                    if 'REDACTED' in matched_text or 'TOKEN' in matched_text or '[REDACTED]' in matched_text:
                        continue
                    if matched_text.startswith('def ') or matched_text.startswith('class ') or matched_text.startswith('import '):
                        continue
                    # Пропускаем имена функций и классов
                    if 'def ' in line or 'class ' in line or 'import ' in line:
                        continue
                    # Пропускаем комментарии
                    if line.strip().startswith('#'):
                        continue
                    
                    issues.append({
                        'file': str(file_path),
                        'line': line_num,
                        'pattern': description,
                        'text': line.strip()[:100]
                    })
    except Exception as e:
        print(f"⚠️ Ошибка при проверке {file_path}: {e}")
    
    return issues


def check_gitignore():
    """Проверка .gitignore на наличие необходимых паттернов"""
    issues = []
    
    if not os.path.exists('.gitignore'):
        return ['❌ Файл .gitignore отсутствует!']
    
    with open('.gitignore', 'r', encoding='utf-8') as f:
        gitignore_content = f.read()
    
    for pattern in REQUIRED_GITIGNORE:
        if pattern not in gitignore_content:
            issues.append(f'⚠️ В .gitignore отсутствует: {pattern}')
    
    return issues


def main():
    """Основная функция"""
    print("=" * 60)
    print("🔒 ПРОВЕРКА БЕЗОПАСНОСТИ КОДА")
    print("=" * 60)
    print()
    
    # Проверка .gitignore
    print("📋 Проверка .gitignore...")
    gitignore_issues = check_gitignore()
    if gitignore_issues:
        for issue in gitignore_issues:
            print(f"  {issue}")
    else:
        print("  ✅ .gitignore корректен")
    print()
    
    # Поиск всех Python файлов
    print("🔍 Поиск чувствительных данных в коде...")
    all_issues = []
    
    for root, dirs, files in os.walk('.'):
        # Пропускаем скрытые директории
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for file in files:
            if not file.endswith('.py'):
                continue
            
            file_path = Path(root) / file
            rel_path = file_path.relative_to('.')
            
            if not should_check_file(str(rel_path)):
                continue
            
            issues = check_file(file_path)
            all_issues.extend(issues)
    
    # Вывод результатов
    if all_issues:
        print(f"\n❌ Найдено {len(all_issues)} потенциальных проблем:\n")
        for issue in all_issues[:20]:  # Показываем первые 20
            print(f"  📄 {issue['file']}:{issue['line']}")
            print(f"     {issue['pattern']}")
            print(f"     {issue['text']}")
            print()
        
        if len(all_issues) > 20:
            print(f"  ... и еще {len(all_issues) - 20} проблем")
        
        print("\n⚠️ ВНИМАНИЕ: Проверьте эти места перед коммитом!")
        print("   Убедитесь, что токены и секреты не попадут в репозиторий.")
        return 1
    else:
        print("  ✅ Чувствительных данных не найдено")
        print("\n✅ Проверка безопасности пройдена успешно!")
        return 0


if __name__ == '__main__':
    sys.exit(main())


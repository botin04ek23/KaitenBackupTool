#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для сборки исполняемого файла Windows
Использует PyInstaller для создания .exe файла
"""

import subprocess
import sys
import os
from pathlib import Path

def check_pyinstaller():
    """Проверка установки PyInstaller"""
    try:
        import PyInstaller
        print("✅ PyInstaller установлен")
        return True
    except ImportError:
        print("❌ PyInstaller не установлен")
        print("Установите его командой: pip install pyinstaller")
        return False

def build_exe():
    """Сборка исполняемого файла"""
    
    if not check_pyinstaller():
        return False
    
    print("\n" + "=" * 60)
    print("🔨 СБОРКА ИСПОЛНЯЕМОГО ФАЙЛА")
    print("=" * 60)
    print()
    
    # Основные параметры
    script_name = "main.py"
    app_name = "KaitenBackupTool"
    icon_path = None  # Можно добавить иконку .ico если есть
    
    # Команда PyInstaller
    cmd = [
        "pyinstaller",
        "--name", app_name,
        "--onefile",  # Один файл
        "--windowed",  # Без консоли (GUI приложение)
        "--clean",  # Очистка кэша
        "--noconfirm",  # Не спрашивать подтверждение
        # Включаем необходимые модули
        "--hidden-import", "tkinter",
        "--hidden-import", "tkinter.ttk",
        "--hidden-import", "tkinter.messagebox",
        "--hidden-import", "tkinter.filedialog",
        "--hidden-import", "tkinter.simpledialog",
        "--hidden-import", "requests",
        "--hidden-import", "cryptography",
        "--hidden-import", "cryptography.fernet",
        "--hidden-import", "zipfile",
        "--hidden-import", "tempfile",
        "--hidden-import", "threading",
        "--hidden-import", "logging",
        # Исключаем ненужные модули для уменьшения размера
        "--exclude-module", "matplotlib",
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
        "--exclude-module", "PIL",
        # Добавляем данные (если нужны)
        "--add-data", "version.py;.",
        # Иконка (если есть)
    ]
    
    if icon_path and os.path.exists(icon_path):
        cmd.extend(["--icon", icon_path])
    
    cmd.append(script_name)
    
    print("Команда сборки:")
    print(" ".join(cmd))
    print()
    
    try:
        print("⏳ Начинаю сборку...")
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print("✅ Сборка завершена успешно!")
        print()
        print("📁 Исполняемый файл находится в папке: dist/")
        print(f"   {app_name}.exe")
        return True
    except subprocess.CalledProcessError as e:
        print("❌ Ошибка при сборке:")
        print(e.stdout)
        print(e.stderr)
        return False
    except Exception as e:
        print(f"❌ Неожиданная ошибка: {e}")
        return False

if __name__ == "__main__":
    success = build_exe()
    sys.exit(0 if success else 1)




@echo off
chcp 65001 >nul
echo ============================================================
echo 🔨 СБОРКА ИСПОЛНЯЕМОГО ФАЙЛА ДЛЯ WINDOWS
echo ============================================================
echo.

REM Проверка Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python не найден! Установите Python 3.7 или выше.
    pause
    exit /b 1
)

echo ✅ Python найден
python --version
echo.

REM Установка PyInstaller если не установлен
echo Проверка PyInstaller...
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo ⏳ Установка PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo ❌ Ошибка установки PyInstaller
        pause
        exit /b 1
    )
) else (
    echo ✅ PyInstaller установлен
)
echo.

REM Сборка для x64 (по умолчанию)
echo ============================================================
echo 📦 СБОРКА ДЛЯ x64
echo ============================================================
echo.

pyinstaller --name KaitenBackupTool_x64 ^
    --onefile ^
    --windowed ^
    --clean ^
    --noconfirm ^
    --hidden-import tkinter ^
    --hidden-import tkinter.ttk ^
    --hidden-import tkinter.messagebox ^
    --hidden-import tkinter.filedialog ^
    --hidden-import tkinter.simpledialog ^
    --hidden-import requests ^
    --hidden-import cryptography ^
    --hidden-import cryptography.fernet ^
    --hidden-import zipfile ^
    --hidden-import tempfile ^
    --hidden-import threading ^
    --hidden-import logging ^
    --exclude-module matplotlib ^
    --exclude-module numpy ^
    --exclude-module pandas ^
    --exclude-module PIL ^
    --add-data "version.py;." ^
    main.py

if errorlevel 1 (
    echo ❌ Ошибка сборки для x64
    pause
    exit /b 1
)

echo.
echo ✅ Сборка для x64 завершена!
echo 📁 Файл: dist\KaitenBackupTool_x64.exe
echo.

REM Сборка для x32 (если нужна)
echo ============================================================
echo 📦 СБОРКА ДЛЯ x32 (32-бит)
echo ============================================================
echo.
echo ⚠️  Для сборки x32 версии нужен 32-битный Python
echo    Если у вас 64-битный Python, x32 версия не будет создана
echo.

REM Попытка сборки x32 (может не сработать на 64-битном Python)
pyinstaller --name KaitenBackupTool_x32 ^
    --onefile ^
    --windowed ^
    --clean ^
    --noconfirm ^
    --hidden-import tkinter ^
    --hidden-import tkinter.ttk ^
    --hidden-import tkinter.messagebox ^
    --hidden-import tkinter.filedialog ^
    --hidden-import tkinter.simpledialog ^
    --hidden-import requests ^
    --hidden-import cryptography ^
    --hidden-import cryptography.fernet ^
    --hidden-import zipfile ^
    --hidden-import tempfile ^
    --hidden-import threading ^
    --hidden-import logging ^
    --exclude-module matplotlib ^
    --exclude-module numpy ^
    --exclude-module pandas ^
    --exclude-module PIL ^
    --add-data "version.py;." ^
    main.py 2>nul

if errorlevel 1 (
    echo ⚠️  Сборка x32 пропущена (требуется 32-битный Python)
) else (
    echo ✅ Сборка для x32 завершена!
    echo 📁 Файл: dist\KaitenBackupTool_x32.exe
)

echo.
echo ============================================================
echo ✅ СБОРКА ЗАВЕРШЕНА
echo ============================================================
echo.
echo 📁 Исполняемые файлы находятся в папке: dist\
echo.
dir /b dist\*.exe 2>nul
echo.
pause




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

REM Сборка для текущей архитектуры
echo ============================================================
echo 📦 СБОРКА ИСПОЛНЯЕМОГО ФАЙЛА
echo ============================================================
echo.

pyinstaller --name KaitenBackupTool ^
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
    echo ❌ Ошибка сборки
    pause
    exit /b 1
)

echo.
echo ============================================================
echo ✅ СБОРКА ЗАВЕРШЕНА
echo ============================================================
echo.
echo 📁 Исполняемый файл находится в папке: dist\
echo    KaitenBackupTool.exe
echo.
dir /b dist\*.exe 2>nul
echo.
pause




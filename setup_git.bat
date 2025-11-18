@echo off
chcp 65001 >nul
echo ============================================================
echo 🔧 НАСТРОЙКА GIT РЕПОЗИТОРИЯ ДЛЯ GITHUB
echo ============================================================
echo.

REM Проверка Git
where git >nul 2>&1
if errorlevel 1 (
    echo ❌ Git не найден!
    echo.
    echo 📥 Установите Git:
    echo    1. Скачайте: https://git-scm.com/download/win
    echo    2. Установите с настройками по умолчанию
    echo    3. Перезапустите этот скрипт
    echo.
    echo Или откройте браузер:
    start https://git-scm.com/download/win
    pause
    exit /b 1
)

echo ✅ Git найден
git --version
echo.

REM Проверка, инициализирован ли репозиторий
if exist .git (
    echo ℹ️  Git репозиторий уже инициализирован
    echo.
) else (
    echo 📦 Инициализация Git репозитория...
    git init
    if errorlevel 1 (
        echo ❌ Ошибка инициализации
        pause
        exit /b 1
    )
    echo ✅ Репозиторий инициализирован
    echo.
)

REM Проверка безопасности перед коммитом
echo 🔒 Проверка безопасности...
python check_security.py >nul 2>&1
if errorlevel 1 (
    echo ⚠️  Обнаружены проблемы безопасности!
    echo    Запустите: python check_security.py
    echo    Исправьте проблемы перед коммитом
    echo.
    pause
    exit /b 1
) else (
    echo ✅ Проверка безопасности пройдена
    echo.
)

REM Добавление файлов
echo 📝 Добавление файлов в Git...
git add .
if errorlevel 1 (
    echo ❌ Ошибка добавления файлов
    pause
    exit /b 1
)
echo ✅ Файлы добавлены
echo.

REM Проверка статуса
echo 📊 Статус репозитория:
git status --short
echo.

REM Проверка, есть ли коммиты
git rev-parse --verify HEAD >nul 2>&1
if errorlevel 1 (
    echo 💾 Создание первого коммита...
    git commit -m "Initial commit: Kaiten Backup & Restore Tool"
    if errorlevel 1 (
        echo ❌ Ошибка создания коммита
        echo    Возможно, нужно настроить Git:
        echo    git config --global user.name "Ваше Имя"
        echo    git config --global user.email "ваш.email@example.com"
        pause
        exit /b 1
    )
    echo ✅ Первый коммит создан
) else (
    echo ℹ️  Уже есть коммиты в репозитории
    echo    Для создания нового коммита используйте:
    echo    git add .
    echo    git commit -m "Описание изменений"
)
echo.

echo ============================================================
echo ✅ НАСТРОЙКА ЗАВЕРШЕНА
echo ============================================================
echo.
echo 📋 Следующие шаги:
echo.
echo 1. Создайте репозиторий на GitHub:
echo    https://github.com/new
echo.
echo 2. Подключите локальный репозиторий:
echo    git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
echo.
echo 3. Отправьте код:
echo    git branch -M main
echo    git push -u origin main
echo.
echo 📖 Подробная инструкция: см. GITHUB_SETUP.md
echo.
pause



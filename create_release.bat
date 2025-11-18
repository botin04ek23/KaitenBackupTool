@echo off
chcp 65001 >nul
echo ============================================================
echo 🚀 СОЗДАНИЕ РЕЛИЗА НА GITHUB
echo ============================================================
echo.

REM Проверка Git
where git >nul 2>&1
if errorlevel 1 (
    echo ❌ Git не найден!
    echo    Установите Git: https://git-scm.com/download/win
    pause
    exit /b 1
)

echo ✅ Git найден
echo.

REM Проверка версии
echo 📋 Проверка версии...
python -c "import version; print(f'Версия: {version.__version__}')"
if errorlevel 1 (
    echo ❌ Не удалось получить версию из version.py
    pause
    exit /b 1
)
echo.

REM Получение версии
for /f "tokens=*" %%i in ('python -c "import version; print(version.__version__)"') do set VERSION=%%i

echo 📦 Версия проекта: %VERSION%
echo.
echo ============================================================
echo 📋 ПРОВЕРКА ПЕРЕД РЕЛИЗОМ
echo ============================================================
echo.

REM Проверка безопасности
echo 🔒 Проверка безопасности...
python check_security.py
if errorlevel 1 (
    echo ⚠️  Обнаружены проблемы безопасности!
    echo    Исправьте проблемы перед созданием релиза
    pause
    exit /b 1
)
echo.

REM Проверка наличия .exe файла
echo 📦 Проверка исполняемого файла...
if exist dist\KaitenBackupTool.exe (
    echo ✅ Найден: dist\KaitenBackupTool.exe
    dir dist\KaitenBackupTool.exe | findstr "KaitenBackupTool.exe"
) else (
    echo ⚠️  Исполняемый файл не найден в dist\
    echo    Запустите build.bat для сборки
    echo.
    set /p BUILD="Собрать исполняемый файл сейчас? (Y/N): "
    if /i "%BUILD%"=="Y" (
        call build.bat
    ) else (
        echo ❌ Релиз отменен
        pause
        exit /b 1
    )
)
echo.

echo ============================================================
echo 🏷️  СОЗДАНИЕ ТЕГА
echo ============================================================
echo.

REM Проверка, существует ли тег
git tag -l v%VERSION% >nul 2>&1
if not errorlevel 1 (
    echo ⚠️  Тег v%VERSION% уже существует!
    set /p TAG_EXISTS="Пересоздать тег? (Y/N): "
    if /i not "%TAG_EXISTS%"=="Y" (
        echo ❌ Отменено
        pause
        exit /b 1
    )
    git tag -d v%VERSION%
    git push origin :refs/tags/v%VERSION% 2>nul
)

echo Создание тега v%VERSION%...
git tag -a v%VERSION% -m "Release version %VERSION%"
if errorlevel 1 (
    echo ❌ Ошибка создания тега
    pause
    exit /b 1
)

echo ✅ Тег создан локально
echo.

REM Отправка тега на GitHub
echo 📤 Отправка тега на GitHub...
set /p PUSH_TAG="Отправить тег на GitHub? (Y/N): "
if /i "%PUSH_TAG%"=="Y" (
    git push origin v%VERSION%
    if errorlevel 1 (
        echo ❌ Ошибка отправки тега
        echo    Попробуйте вручную: git push origin v%VERSION%
    ) else (
        echo ✅ Тег отправлен на GitHub
    )
) else (
    echo ℹ️  Тег не отправлен. Отправьте вручную:
    echo    git push origin v%VERSION%
)
echo.

echo ============================================================
echo ✅ ПОДГОТОВКА ЗАВЕРШЕНА
echo ============================================================
echo.
echo 📋 Следующие шаги:
echo.
echo 1. Перейдите на GitHub:
echo    https://github.com/YOUR_USERNAME/REPO_NAME/releases/new
echo.
echo 2. Выберите тег: v%VERSION%
echo.
echo 3. Заполните описание релиза (см. RELEASE_GUIDE.md)
echo.
echo 4. Прикрепите файлы из dist\
echo    - dist\KaitenBackupTool.exe
echo.
echo 5. Нажмите "Publish release"
echo.
echo 📖 Подробная инструкция: см. RELEASE_GUIDE.md
echo.
pause


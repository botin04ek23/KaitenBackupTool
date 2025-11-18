# Инструкция по сборке исполняемого файла

## Требования

- Python 3.7 или выше
- Windows 7/8/10/11
- Установленные зависимости (см. requirements.txt)

## Быстрая сборка

### Вариант 1: Использование batch файла (рекомендуется)

1. Откройте командную строку в папке проекта
2. Запустите:
   ```batch
   build.bat
   ```

Этот скрипт автоматически:
- Проверит наличие Python
- Установит PyInstaller если нужно
- Соберет исполняемый файл для текущей архитектуры (x64 или x32)

**Результат:** `dist\KaitenBackupTool.exe`

### Вариант 2: Сборка для обеих архитектур

Для сборки x64 версии (если у вас x64 Python):
```batch
build_exe_32_64.bat
```

**Результат:** `dist\KaitenBackupTool_x64.exe`

**Примечание:** Для сборки x32 версии нужен 32-битный Python. Если у вас 64-битный Python, установите отдельно 32-битный Python и используйте его для сборки x32 версии.

### Вариант 3: Ручная сборка

1. Установите PyInstaller:
   ```bash
   pip install pyinstaller
   ```

2. Соберите исполняемый файл:
   ```bash
   pyinstaller --name KaitenBackupTool --onefile --windowed --clean main.py
   ```

3. Исполняемый файл будет в папке `dist/`

## Сборка для разных архитектур

### x64 (64-бит) - по умолчанию
```bash
pyinstaller --name KaitenBackupTool_x64 --onefile --windowed main.py
```

### x32 (32-бит)
Для сборки x32 версии нужен 32-битный Python:
```bash
pyinstaller --name KaitenBackupTool_x32 --onefile --windowed main.py
```

**Важно:** 64-битный Python не может собрать 32-битный exe. Нужно установить отдельно 32-битный Python.

## Использование spec файла

Для более точной настройки используйте spec файл:

```bash
pyinstaller KaitenBackupTool.spec
```

## Параметры сборки

- `--onefile` - один исполняемый файл (все включено)
- `--windowed` - без консоли (GUI приложение)
- `--clean` - очистка кэша перед сборкой
- `--noconfirm` - не спрашивать подтверждение
- `--icon=icon.ico` - добавить иконку (если есть)

## Результат

После сборки в папке `dist/` будет:
- `KaitenBackupTool.exe` (или KaitenBackupTool_x64.exe / KaitenBackupTool_x32.exe)

## Размер файла

Ожидаемый размер: ~15-25 МБ (зависит от версии Python и зависимостей)

## Распространение

Исполняемый файл можно распространять самостоятельно. Он содержит все необходимые библиотеки.

**Важно:** 
- Антивирусы могут помечать PyInstaller exe как подозрительные (ложное срабатывание)
- Для уменьшения ложных срабатываний можно подписать exe цифровой подписью

## Устранение проблем

### Ошибка "ModuleNotFoundError"
Добавьте недостающий модуль в `--hidden-import`:
```bash
pyinstaller --hidden-import module_name main.py
```

### Большой размер файла
Исключите ненужные модули:
```bash
pyinstaller --exclude-module module_name main.py
```

### Ошибка при запуске exe
Проверьте логи в папке `dist/` или запустите с консолью для отладки:
```bash
pyinstaller --console main.py
```

### Сборка x32 версии на x64 системе
1. Установите 32-битный Python отдельно (например, в `C:\Python32`)
2. Используйте его для сборки:
   ```bash
   C:\Python32\python.exe -m pip install pyinstaller
   C:\Python32\python.exe -m PyInstaller --name KaitenBackupTool_x32 --onefile --windowed main.py
   ```

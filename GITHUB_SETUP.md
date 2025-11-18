# Инструкция по публикации проекта на GitHub

## 📋 Шаг 1: Установка Git

Если Git еще не установлен:

1. Скачайте Git для Windows: https://git-scm.com/download/win
2. Установите с настройками по умолчанию
3. Перезапустите терминал/командную строку

Проверьте установку:
```bash
git --version
```

## 📋 Шаг 2: Настройка Git (первый раз)

Если вы еще не настраивали Git, выполните:

```bash
git config --global user.name "Ваше Имя"
git config --global user.email "ваш.email@example.com"
```

## 📋 Шаг 3: Инициализация репозитория

В папке проекта выполните:

```bash
# Инициализация Git репозитория
git init

# Добавление всех файлов (кроме тех, что в .gitignore)
git add .

# Первый коммит
git commit -m "Initial commit: Kaiten Backup & Restore Tool"
```

## 📋 Шаг 4: Создание репозитория на GitHub

1. Откройте https://github.com
2. Войдите в свой аккаунт (или создайте новый)
3. Нажмите кнопку **"+"** в правом верхнем углу → **"New repository"**
4. Заполните форму:
   - **Repository name:** `KaitenBackupTool` (или другое имя)
   - **Description:** `Backup and restore tool for Kaiten project management system`
   - **Visibility:** Public или Private (на ваше усмотрение)
   - **НЕ** ставьте галочки на "Initialize with README", "Add .gitignore", "Choose a license" (у нас уже есть эти файлы)
5. Нажмите **"Create repository"**

## 📋 Шаг 5: Подключение локального репозитория к GitHub

После создания репозитория GitHub покажет инструкции. Выполните:

```bash
# Добавьте удаленный репозиторий (замените YOUR_USERNAME на ваш GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/KaitenBackupTool.git

# Переименуйте ветку в main (если нужно)
git branch -M main

# Отправьте код на GitHub
git push -u origin main
```

**Важно:** При первом push GitHub может попросить авторизацию. Используйте:
- Personal Access Token (рекомендуется) - создайте в Settings → Developer settings → Personal access tokens → Tokens (classic)
- Или GitHub Desktop для удобной работы

## 📋 Шаг 6: Проверка

Откройте ваш репозиторий на GitHub:
```
https://github.com/YOUR_USERNAME/KaitenBackupTool
```

Вы должны увидеть все файлы проекта.

## 🔄 Дальнейшая работа

### Добавление изменений

```bash
# Посмотреть статус изменений
git status

# Добавить измененные файлы
git add .

# Создать коммит
git commit -m "Описание изменений"

# Отправить на GitHub
git push
```

### Создание релиза

1. На GitHub перейдите в **Releases** → **Create a new release**
2. Укажите версию (например: `v1.0.0`)
3. Добавьте описание
4. Прикрепите файл `dist/KaitenBackupTool.exe` как asset
5. Нажмите **"Publish release"**

## ⚠️ Важные замечания

### Перед коммитом проверьте безопасность:

```bash
python check_security.py
```

Этот скрипт проверит, что вы не коммитите:
- Токены и секреты
- Зашифрованные профили
- Логи
- Личные данные

### Что НЕ будет загружено на GitHub (благодаря .gitignore):

- ✅ Папки `build/` и `dist/` (временные файлы сборки)
- ✅ Папки `backups/` и `For_export/` (личные бэкапы)
- ✅ Файлы `*.encrypted` (зашифрованные профили)
- ✅ Файлы `*.log` (логи)
- ✅ Файлы `__pycache__/` (кэш Python)
- ✅ Ключи шифрования `.key*`

## 📝 Рекомендации

1. **README.md** - уже готов, содержит полное описание проекта
2. **Лицензия** - рассмотрите добавление файла LICENSE (MIT, Apache 2.0 и т.д.)
3. **Issues** - используйте для отслеживания багов и предложений
4. **Releases** - создавайте релизы для каждой версии с прикрепленным .exe файлом

## 🆘 Проблемы и решения

### Ошибка: "remote origin already exists"
```bash
git remote remove origin
git remote add origin https://github.com/YOUR_USERNAME/KaitenBackupTool.git
```

### Ошибка авторизации при push
Используйте Personal Access Token вместо пароля:
1. GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Generate new token (classic)
3. Выберите права: `repo` (полный доступ к репозиториям)
4. Используйте токен как пароль при push

### Отменить последний коммит (еще не отправлен)
```bash
git reset --soft HEAD~1
```

### Посмотреть историю коммитов
```bash
git log --oneline
```

---

**Готово!** Ваш проект теперь на GitHub! 🎉



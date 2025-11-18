"""
Kaiten Backup & Restore Tool
Программа для создания бэкапов данных из Kaiten через API и их восстановления

Версия: 1.0.2
Дата релиза: 2025-11-18
"""

from version import __version__

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import threading
import logging
import traceback
from datetime import datetime
from kaiten_api import KaitenAPIClient
from backup_manager import BackupManager
from import_manager import ImportManager
from profile_manager import ProfileManager
from profile_manager_import import ProfileManagerImport
from gui_styles import ModernStyles

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('kaiten_backup.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class KaitenBackupGUI:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Kaiten Backup & Restore Tool v{__version__}")
        # Увеличиваем размер окна для лучшей видимости элементов
        self.root.geometry("900x1100")
        self.root.resizable(True, True)
        
        # Минимальный размер окна
        self.root.minsize(600, 700)
        
        # Переменные для хранения данных - Бэкап
        self.domain_var = tk.StringVar()
        self.space_id_var = tk.StringVar()
        self.token_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Готов к работе")
        
        # Переменные для хранения данных - Импорт
        self.import_domain_var = tk.StringVar()
        self.import_space_id_var = tk.StringVar()
        self.import_token_var = tk.StringVar()
        self.import_folder_var = tk.StringVar(value="backups")
        self.import_file_var = tk.StringVar()
        self.import_status_var = tk.StringVar(value="Готов к импорту")
        
        # Список файлов бэкапов
        self.backup_files = []
        
        # Переменные для выбора объектов импорта (чекбоксы)
        self.import_objects = {
            'spaces': tk.BooleanVar(value=True),
            'boards': tk.BooleanVar(value=True),
            'columns': tk.BooleanVar(value=True),
            'lanes': tk.BooleanVar(value=True),
            'cards': tk.BooleanVar(value=True),
            'comments': tk.BooleanVar(value=True),
            'checklists': tk.BooleanVar(value=True),
            'tags': tk.BooleanVar(value=True),
            'custom_fields': tk.BooleanVar(value=True),
            'members': tk.BooleanVar(value=True),
            'card_files': tk.BooleanVar(value=True)
        }
        
        # Менеджер профилей (для бэкапа)
        self.profile_manager = ProfileManager()
        
        # Менеджер профилей для импорта (отдельный файл)
        self.profile_manager_import = ProfileManagerImport()
        
        # Настройка современных стилей
        self.style = ModernStyles.setup_styles(root)
        self.allowed_button_styles = {
            "Primary.TButton",
            "Success.TButton",
            "Secondary.TButton",
            "Danger.TButton"
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        # Заголовок с современным дизайном
        title_frame = tk.Frame(self.root, bg=ModernStyles.BG_COLOR)
        title_frame.pack(fill=tk.X, pady=(15, 10))
        
        title_label = tk.Label(
            title_frame,
            text="Kaiten Backup & Restore Tool",
            font=("Segoe UI", 20, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        title_label.pack()
        
        # Кнопка помощи
        help_button = ttk.Button(
            title_frame,
            text="?",
            command=self.show_help_menu,
            style="Primary.TButton",
            width=3
        )
        help_button.pack(side=tk.RIGHT, padx=15, pady=5)
        ModernStyles.create_tooltip(help_button, "Меню помощи и подсказок")
        
        # Создаем вкладки
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Вкладка "Бэкап"
        self.backup_frame = ttk.Frame(notebook)
        notebook.add(self.backup_frame, text="Создание бэкапа")
        
        # Вкладка "Импорт"
        self.import_frame = ttk.Frame(notebook)
        notebook.add(self.import_frame, text="Импорт данных")
        
        # Заполняем вкладки
        self.setup_backup_tab()
        self.setup_import_tab()
        
        # Список всех кнопок для тестирования видимости
        self.all_buttons = []
        
        # Собираем все кнопки после создания UI
        self.root.after(200, self.collect_all_buttons)
        
        # Тестируем видимость кнопок после отрисовки
        self.root.after(300, self.test_button_visibility)
        
        # Привязываем проверку видимости к изменению размера окна
        self.root.bind('<Configure>', self.on_window_configure)
    
    def on_window_configure(self, event=None):
        """Обработчик изменения размера окна"""
        if event and event.widget == self.root:
            self.root.after(50, self.test_button_visibility)
    
    def collect_all_buttons(self):
        """Сбор всех кнопок интерфейса для тестирования видимости"""
        self.all_buttons = []
        
        # Рекурсивно обходим все виджеты и собираем кнопки
        def find_buttons(widget):
            try:
                # Проверяем, является ли виджет кнопкой
                widget_type = widget.winfo_class()
                if widget_type in ['TButton', 'Button']:
                    self.all_buttons.append(widget)
                
                # Обходим дочерние виджеты
                for child in widget.winfo_children():
                    find_buttons(child)
            except tk.TclError:
                # Виджет может быть уничтожен
                pass
        
        find_buttons(self.root)
        logger.debug(f"Найдено кнопок для тестирования: {len(self.all_buttons)}")
        
    def test_button_visibility(self):
        """Автоматическое тестирование видимости всех кнопок"""
        try:
            # Обновляем список кнопок
            self.collect_all_buttons()
            
            window_width = self.root.winfo_width()
            window_height = self.root.winfo_height()
            
            # Пропускаем проверку если окно еще не отрисовано
            if window_width <= 1 or window_height <= 1:
                return
            
            visible_count = 0
            hidden_count = 0
            issues = []
            
            for button in self.all_buttons:
                try:
                    # Проверяем, видим ли виджет
                    if not button.winfo_viewable():
                        hidden_count += 1
                        try:
                            text = button.cget('text')
                        except:
                            text = 'Unknown'
                        issues.append(f"Кнопка не видима: '{text}'")
                        continue
                    
                    # Получаем координаты кнопки относительно окна
                    x = button.winfo_x()
                    y = button.winfo_y()
                    width = button.winfo_width()
                    height = button.winfo_height()
                    
                    # Получаем координаты относительно корневого окна
                    try:
                        abs_x = button.winfo_rootx() - self.root.winfo_rootx()
                        abs_y = button.winfo_rooty() - self.root.winfo_rooty()
                    except:
                        abs_x = x
                        abs_y = y
                    
                    # Проверяем границы (с запасом 50px)
                    margin = 50
                    if abs_x < -margin or abs_y < -margin or \
                       abs_x + width > window_width + margin or \
                       abs_y + height > window_height + margin:
                        hidden_count += 1
                        try:
                            text = button.cget('text')
                        except:
                            text = 'Unknown'
                        issues.append(
                            f"Кнопка '{text}' за пределами окна: "
                            f"x={abs_x}, y={abs_y}, w={width}, h={height}, "
                            f"window={window_width}x{window_height}"
                        )
                    else:
                        visible_count += 1
                        
                except tk.TclError:
                    # Виджет может быть уничтожен или недоступен
                    pass
                except Exception as e:
                    logger.debug(f"Ошибка при проверке кнопки: {e}")
            
            # Если есть проблемы, только логируем (без автоувеличения - пользователь сам решает)
            if issues:
                logger.debug(f"Обнаружены проблемы с видимостью кнопок: {len(issues)} из {len(self.all_buttons)}")
                for issue in issues[:3]:  # Показываем только первые 3 в DEBUG
                    logger.debug(f"  - {issue}")
            else:
                logger.debug(f"Все кнопки видны: {visible_count} видимых из {len(self.all_buttons)}")
                
        except Exception as e:
            logger.error(f"Ошибка при тестировании видимости кнопок: {e}")
        finally:
            self.validate_button_styles()
    
    def validate_button_styles(self):
        """Проверяет, что все кнопки используют контрастные стили"""
        if not hasattr(self, 'all_buttons'):
            return
        
        issues = []
        for button in getattr(self, 'all_buttons', []):
            try:
                style = button.cget('style') or 'TButton'
            except tk.TclError:
                continue
            
            if style in ('', 'TButton'):
                issues.append(f"Кнопка '{button.cget('text')}' использует стиль по умолчанию (TButton)")
                try:
                    button.configure(style='Secondary.TButton')
                except tk.TclError:
                    pass
            elif style not in self.allowed_button_styles:
                issues.append(f"Кнопка '{button.cget('text')}' использует нестандартный стиль '{style}'")
        
        if issues:
            logger.warning("Обнаружены кнопки с неконтрастными стилями:")
            for issue in issues:
                logger.warning(" - %s", issue)
    
    def setup_backup_tab(self):
        """Настройка вкладки бэкапа"""
        # Фрейм для полей ввода с современным дизайном
        input_frame = tk.Frame(self.backup_frame, bg=ModernStyles.BG_COLOR, padx=30, pady=20)
        input_frame.pack(fill=tk.BOTH, expand=True)
        
        # Выбор профиля
        profile_label = tk.Label(
            input_frame, 
            text="Профиль:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        profile_label.grid(row=0, column=0, sticky=tk.W, pady=(0, 8))
        
        profile_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        profile_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 8), padx=10)
        
        self.profile_combo = ttk.Combobox(
            profile_frame, 
            width=35,
            state="readonly",
            style="Modern.TCombobox",
            postcommand=self.refresh_profiles,
            font=("Segoe UI", 11)
        )
        self.profile_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.profile_combo.bind("<<ComboboxSelected>>", self.on_profile_selected)
        ModernStyles.create_tooltip(
            self.profile_combo,
            "Выберите сохраненный профиль для автозаполнения полей"
        )
        
        save_profile_button = ttk.Button(
            profile_frame,
            text="Сохранить",
            command=self.save_current_profile,
            style="Secondary.TButton"
        )
        save_profile_button.pack(side=tk.LEFT, padx=3)
        ModernStyles.create_tooltip(
            save_profile_button,
            "Сохранить текущий профиль (домен, ID пространства, токен)"
        )
        
        delete_profile_button = ttk.Button(
            profile_frame,
            text="Удалить",
            command=self.delete_selected_profile,
            style="Danger.TButton"
        )
        delete_profile_button.pack(side=tk.LEFT, padx=3)
        ModernStyles.create_tooltip(delete_profile_button, "Удалить выбранный профиль")
        
        # Обновляем список профилей
        self.refresh_profiles()
        
        # Поле: Домен
        domain_label = tk.Label(
            input_frame,
            text="Домен:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        domain_label.grid(row=2, column=0, sticky=tk.W, pady=(15, 8))
        
        domain_entry = ttk.Entry(
            input_frame,
            textvariable=self.domain_var,
            width=38,
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        domain_entry.grid(row=2, column=1, pady=(15, 8), padx=10, sticky=tk.W)
        ModernStyles.create_tooltip(
            domain_entry,
            "Адрес вашего Kaiten (например: mycompany.kaiten.ru)\nБез https:// и без /api/latest"
        )
        
        # Поле: ID пространства
        space_id_label = tk.Label(
            input_frame,
            text="ID пространства:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        space_id_label.grid(row=3, column=0, sticky=tk.W, pady=(10, 8))
        
        space_id_entry = ttk.Entry(
            input_frame,
            textvariable=self.space_id_var,
            width=38,
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        space_id_entry.grid(row=3, column=1, pady=(10, 8), padx=10, sticky=tk.W)
        ModernStyles.create_tooltip(
            space_id_entry,
            "Числовой ID пространства\nМожно найти в URL пространства или в настройках"
        )
        
        # Поле: Token
        token_label = tk.Label(
            input_frame,
            text="API Token:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        token_label.grid(row=4, column=0, sticky=tk.W, pady=(10, 8))
        
        token_entry = ttk.Entry(
            input_frame,
            textvariable=self.token_var,
            width=38,
            show="*",
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        token_entry.grid(row=4, column=1, pady=(10, 8), padx=10, sticky=tk.W)
        ModernStyles.create_tooltip(
            token_entry,
            "API токен пользователя\nСоздается в настройках профиля Kaiten в разделе 'API токены'"
        )
        
        # Кнопки с современным дизайном
        buttons_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        buttons_frame.grid(row=5, column=0, columnspan=2, pady=(25, 10), sticky=tk.W)
        
        backup_button = ttk.Button(
            buttons_frame,
            text="📦 Создать бэкап",
            command=self.start_backup,
            style="Success.TButton"
        )
        backup_button.pack(side=tk.LEFT, padx=(0, 10))
        ModernStyles.create_tooltip(backup_button, "Начать создание бэкапа данных из Kaiten")
        
        view_logs_button = ttk.Button(
            buttons_frame,
            text="📋 Логи",
            command=self.view_logs,
            style="Secondary.TButton"
        )
        view_logs_button.pack(side=tk.LEFT, padx=5)
        ModernStyles.create_tooltip(view_logs_button, "Просмотр лог-файла с информацией о работе программы")
        
        # Статус бэкапа с современным дизайном
        status_frame = tk.Frame(self.backup_frame, bg=ModernStyles.BG_COLOR)
        status_frame.pack(fill=tk.X, pady=(15, 5), padx=20)
        
        status_label = tk.Label(
            status_frame,
            textvariable=self.status_var,
            font=("Segoe UI", 11),
            fg=ModernStyles.SECONDARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        status_label.pack()
        
        # Прогресс бар бэкапа
        self.progress = ttk.Progressbar(
            self.backup_frame,
            mode='indeterminate',
            length=700
        )
        self.progress.pack(pady=(5, 15), padx=20, fill=tk.X)
    
    def setup_import_tab(self):
        """Настройка вкладки импорта"""
        # Фрейм для полей ввода с современным дизайном
        input_frame = tk.Frame(self.import_frame, bg=ModernStyles.BG_COLOR, padx=30, pady=20)
        input_frame.pack(fill=tk.BOTH, expand=True)
        
        # Выбор профиля для импорта
        profile_label = tk.Label(
            input_frame,
            text="Профиль:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        profile_label.grid(row=0, column=0, sticky=tk.W, pady=(0, 8))
        
        profile_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        profile_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 8), padx=10)
        
        self.import_profile_combo = ttk.Combobox(
            profile_frame,
            width=35,
            state="readonly",
            style="Modern.TCombobox",
            postcommand=self.refresh_import_profiles,
            font=("Segoe UI", 11)
        )
        self.import_profile_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.import_profile_combo.bind("<<ComboboxSelected>>", self.on_import_profile_selected)
        ModernStyles.create_tooltip(
            self.import_profile_combo,
            "Выберите сохраненный профиль для автозаполнения полей импорта"
        )
        
        save_import_profile_button = ttk.Button(
            profile_frame,
            text="Сохранить",
            command=self.save_current_import_profile,
            style="Secondary.TButton"
        )
        save_import_profile_button.pack(side=tk.LEFT, padx=3)
        ModernStyles.create_tooltip(
            save_import_profile_button,
            "Сохранить текущий профиль импорта (домен, токен)"
        )
        
        delete_import_profile_button = ttk.Button(
            profile_frame,
            text="Удалить",
            command=self.delete_selected_import_profile,
            style="Danger.TButton"
        )
        delete_import_profile_button.pack(side=tk.LEFT, padx=3)
        ModernStyles.create_tooltip(delete_import_profile_button, "Удалить выбранный профиль импорта")
        
        # Обновляем список профилей
        self.refresh_import_profiles()
        
        # Поле: Домен для импорта
        domain_label = tk.Label(
            input_frame,
            text="Домен:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        domain_label.grid(row=1, column=0, sticky=tk.W, pady=(15, 8))
        
        domain_entry = ttk.Entry(
            input_frame,
            textvariable=self.import_domain_var,
            width=38,
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        domain_entry.grid(row=1, column=1, pady=(15, 8), padx=10, sticky=tk.W)
        ModernStyles.create_tooltip(
            domain_entry,
            "Адрес Kaiten, куда будет произведен импорт\n(например: mycompany.kaiten.ru)"
        )
        
        # Поле: Token для импорта
        token_label = tk.Label(
            input_frame,
            text="API Token:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        token_label.grid(row=2, column=0, sticky=tk.W, pady=(10, 8))
        
        token_entry = ttk.Entry(
            input_frame,
            textvariable=self.import_token_var,
            width=38,
            show="*",
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        token_entry.grid(row=2, column=1, pady=(10, 8), padx=10, sticky=tk.W)
        ModernStyles.create_tooltip(
            token_entry,
            "API токен с правами на запись в целевое пространство"
        )
        
        # Поле: ID целевого пространства
        space_id_label = tk.Label(
            input_frame,
            text="ID пространства:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        space_id_label.grid(row=3, column=0, sticky=tk.W, pady=(10, 8))
        
        space_id_entry = ttk.Entry(
            input_frame,
            textvariable=self.import_space_id_var,
            width=38,
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        space_id_entry.grid(row=3, column=1, pady=(10, 8), padx=10, sticky=tk.W)
        ModernStyles.create_tooltip(
            space_id_entry,
            "ID существующего пространства\nОставьте пустым для создания нового"
        )
        
        # Поле: Папка с бэкапами
        folder_label = tk.Label(
            input_frame,
            text="Папка с бэкапами:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        folder_label.grid(row=4, column=0, sticky=tk.W, pady=(10, 8))
        
        folder_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        folder_frame.grid(row=4, column=1, sticky=tk.W, pady=(10, 8), padx=10)
        
        folder_entry = ttk.Entry(
            folder_frame,
            textvariable=self.import_folder_var,
            width=28,
            style="Modern.TEntry",
            font=("Segoe UI", 11)
        )
        folder_entry.pack(side=tk.LEFT)
        ModernStyles.create_tooltip(
            folder_entry,
            "Папка, где находятся файлы бэкапов (ZIP или JSON)"
        )
        
        browse_button = ttk.Button(
            folder_frame,
            text="📁 Обзор",
            command=self.browse_folder,
            style="Secondary.TButton"
        )
        browse_button.pack(side=tk.LEFT, padx=(8, 0))
        ModernStyles.create_tooltip(browse_button, "Выбрать папку с бэкапами")
        
        # Список доступных бэкапов
        list_label = tk.Label(
            input_frame,
            text="Доступные бэкапы:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        list_label.grid(row=5, column=0, sticky=tk.W, pady=(15, 8))
        
        refresh_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        refresh_frame.grid(row=5, column=1, sticky=tk.W, pady=(15, 8), padx=10)
        
        refresh_button = ttk.Button(
            refresh_frame,
            text="🔄 Обновить",
            command=self.refresh_backup_list,
            style="Secondary.TButton"
        )
        refresh_button.pack(side=tk.LEFT)
        ModernStyles.create_tooltip(refresh_button, "Обновить список доступных бэкапов")
        
        # Listbox с прокруткой
        list_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        list_frame.grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 15))
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        self.backup_listbox = tk.Listbox(
            list_frame,
            height=7,
            width=75,
            font=("Segoe UI", 10),
            yscrollcommand=scrollbar.set,
            bg="white",
            fg=ModernStyles.TEXT_COLOR,
            selectbackground=ModernStyles.SECONDARY_COLOR,
            selectforeground="white"
        )
        scrollbar.config(command=self.backup_listbox.yview)
        
        self.backup_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Меню выбора объектов для импорта
        objects_label = tk.Label(
            input_frame,
            text="Выберите объекты для импорта:",
            font=("Segoe UI", 12, "bold"),
            fg=ModernStyles.PRIMARY_COLOR,
            bg=ModernStyles.BG_COLOR
        )
        objects_label.grid(row=7, column=0, columnspan=2, sticky=tk.W, pady=(15, 8), padx=(0, 10))
        
        # Фрейм для чекбоксов объектов
        objects_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        objects_frame.grid(row=8, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 15), padx=10)
        
        # Создаем чекбоксы для всех типов объектов
        objects_labels = {
            'spaces': 'Пространства',
            'boards': 'Доски',
            'columns': 'Колонки',
            'lanes': 'Дорожки',
            'cards': 'Карточки',
            'comments': 'Комментарии',
            'checklists': 'Чеклисты',
            'tags': 'Теги',
            'custom_fields': 'Пользовательские поля',
            'members': 'Участники',
            'card_files': 'Файлы карточек'
        }
        
        # Размещаем чекбоксы в три столбца
        col = 0
        row = 0
        for obj_key, obj_label in objects_labels.items():
            checkbox = tk.Checkbutton(
                objects_frame,
                text=obj_label,
                variable=self.import_objects[obj_key],
                font=("Segoe UI", 10),
                bg=ModernStyles.BG_COLOR,
                fg=ModernStyles.TEXT_COLOR,
                selectcolor=ModernStyles.BG_COLOR,
                activebackground=ModernStyles.BG_COLOR,
                activeforeground=ModernStyles.TEXT_COLOR
            )
            checkbox.grid(row=row, column=col, sticky=tk.W, padx=(0, 25), pady=3)
            
            # Переключаемся между тремя столбцами
            col += 1
            if col >= 3:
                col = 0
                row += 1
        
        # Кнопки с современным дизайном
        buttons_frame = tk.Frame(input_frame, bg=ModernStyles.BG_COLOR)
        buttons_frame.grid(row=9, column=0, columnspan=2, pady=(20, 15), sticky=tk.W)
        
        import_button = ttk.Button(
            buttons_frame,
            text="⬇️ Импортировать",
            command=self.start_import,
            style="Primary.TButton"
        )
        import_button.pack(side=tk.LEFT, padx=(0, 10))
        ModernStyles.create_tooltip(import_button, "Импортировать выбранный бэкап в Kaiten")
        
        view_logs_button = ttk.Button(
            buttons_frame,
            text="📋 Логи",
            command=self.view_logs,
            style="Secondary.TButton"
        )
        view_logs_button.pack(side=tk.LEFT, padx=5)
        ModernStyles.create_tooltip(view_logs_button, "Просмотр лог-файла с информацией о работе программы")
        
        # Статус импорта с современным дизайном
        import_status_frame = tk.Frame(self.import_frame, bg=ModernStyles.BG_COLOR)
        import_status_frame.pack(fill=tk.X, pady=(20, 10), padx=20)
        
        status_label = tk.Label(
            import_status_frame,
            textvariable=self.import_status_var,
            font=("Segoe UI", 11),
            fg=ModernStyles.SECONDARY_COLOR,
            bg=ModernStyles.BG_COLOR,
            wraplength=800
        )
        status_label.pack()
        
        # Прогресс бар импорта
        self.import_progress = ttk.Progressbar(
            self.import_frame,
            mode='indeterminate',
            length=700
        )
        self.import_progress.pack(pady=(10, 20), padx=20, fill=tk.X)
        
        # Загружаем список бэкапов при инициализации
        self.refresh_backup_list()
    
    def refresh_profiles(self):
        """Обновление списка профилей в выпадающем меню для бэкапа"""
        try:
            profile_names = self.profile_manager.get_profile_names()
            self.profile_combo['values'] = profile_names
            if profile_names:
                self.profile_combo.set('')  # Очищаем выбор
        except Exception as e:
            logger.error(f"Ошибка обновления профилей: {e}")
    
    def refresh_import_profiles(self):
        """Обновление списка профилей в выпадающем меню для импорта"""
        try:
            profile_names = self.profile_manager_import.get_profile_names()
            self.import_profile_combo['values'] = profile_names
            if profile_names:
                self.import_profile_combo.set('')  # Очищаем выбор
        except Exception as e:
            logger.error(f"Ошибка обновления профилей импорта: {e}")
    
    def on_profile_selected(self, event=None):
        """Обработка выбора профиля из списка"""
        try:
            selected_index = self.profile_combo.current()
            if selected_index >= 0:
                profile = self.profile_manager.get_profile_by_index(selected_index)
                if profile:
                    # Автозаполнение полей
                    self.domain_var.set(profile.get("domain", ""))
                    self.space_id_var.set(profile.get("space_id", ""))
                    self.token_var.set(profile.get("token", ""))
                    
                    # Обновляем время использования
                    self.profile_manager.update_last_used(
                        profile.get("domain", ""),
                        profile.get("space_id", "")
                    )
                    
                    logger.info(f"Загружен профиль: {profile.get('name', 'Unknown')}")
        except Exception as e:
            logger.error(f"Ошибка выбора профиля: {e}")
            messagebox.showerror("Ошибка", f"Не удалось загрузить профиль: {e}")
    
    def save_current_profile(self):
        """Сохранение текущего профиля"""
        domain = self.domain_var.get().strip()
        space_id = self.space_id_var.get().strip()
        token = self.token_var.get().strip()
        
        if not domain or not space_id or not token:
            messagebox.showwarning(
                "Внимание",
                "Заполните все поля (Домен, ID пространства, Token)\nперед сохранением профиля"
            )
            return
        
        try:
            # Запрашиваем имя профиля
            profile_name = simpledialog.askstring(
                "Сохранение профиля",
                "Введите имя профиля (или оставьте пустым для автоимени):",
                initialvalue=f"{domain} - Space {space_id}"
            )
            
            if profile_name is None:  # Пользователь нажал Отмена
                return
            
            # Сохраняем профиль
            profile = self.profile_manager.save_profile(
                domain=domain,
                space_id=space_id,
                token=token,
                profile_name=profile_name if profile_name else None
            )
            
            # Обновляем список профилей
            self.refresh_profiles()
            
            # Выбираем сохраненный профиль
            profile_names = self.profile_manager.get_profile_names()
            for i, name in enumerate(profile_names):
                if name.startswith(profile.get("name", "")):
                    self.profile_combo.current(i)
                    break
            
            messagebox.showinfo("Успех", f"Профиль '{profile.get('name', 'Unknown')}' успешно сохранен!")
            logger.info(f"Профиль сохранен пользователем: {profile.get('name')}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения профиля: {e}")
            messagebox.showerror("Ошибка", f"Не удалось сохранить профиль: {e}")
    
    def delete_selected_profile(self):
        """Удаление выбранного профиля"""
        try:
            selected_index = self.profile_combo.current()
            if selected_index < 0:
                messagebox.showwarning("Внимание", "Выберите профиль для удаления")
                return
            
            profile = self.profile_manager.get_profile_by_index(selected_index)
            if not profile:
                messagebox.showerror("Ошибка", "Профиль не найден")
                return
            
            # Подтверждение удаления
            profile_name = profile.get("name", "Unknown")
            confirm = messagebox.askyesno(
                "Подтверждение удаления",
                f"Вы уверены, что хотите удалить профиль '{profile_name}'?\n\n"
                f"Домен: {profile.get('domain', '')}\n"
                f"Space ID: {profile.get('space_id', '')}\n\n"
                "Это действие нельзя отменить."
            )
            
            if confirm:
                success = self.profile_manager.delete_profile(
                    profile.get("domain", ""),
                    profile.get("space_id", "")
                )
                
                if success:
                    # Очищаем поля, если был удален текущий профиль
                    if (self.domain_var.get().strip() == profile.get("domain", "") and
                        self.space_id_var.get().strip() == profile.get("space_id", "")):
                        self.domain_var.set("")
                        self.space_id_var.set("")
                        self.token_var.set("")
                    
                    # Обновляем список
                    self.refresh_profiles()
                    messagebox.showinfo("Успех", f"Профиль '{profile_name}' удален")
                    logger.info(f"Профиль удален пользователем: {profile_name}")
                else:
                    messagebox.showerror("Ошибка", "Не удалось удалить профиль")
                    
        except Exception as e:
            logger.error(f"Ошибка удаления профиля: {e}")
            messagebox.showerror("Ошибка", f"Не удалось удалить профиль: {e}")
    
    def on_import_profile_selected(self, event=None):
        """Обработка выбора профиля импорта из списка"""
        try:
            selected_index = self.import_profile_combo.current()
            if selected_index >= 0:
                profile = self.profile_manager_import.get_profile_by_index(selected_index)
                if profile:
                    # Автозаполнение полей импорта
                    self.import_domain_var.set(profile.get("domain", ""))
                    self.import_token_var.set(profile.get("token", ""))
                    # ID пространства не заполняем, т.к. может быть пустым
                    
                    # Обновляем время использования
                    self.profile_manager_import.update_last_used(
                        profile.get("domain", "")
                    )
                    
                    logger.info(f"Загружен профиль импорта: {profile.get('name', 'Unknown')}")
        except Exception as e:
            logger.error(f"Ошибка выбора профиля импорта: {e}")
            messagebox.showerror("Ошибка", f"Не удалось загрузить профиль: {e}")
    
    def save_current_import_profile(self):
        """Сохранение текущего профиля импорта"""
        domain = self.import_domain_var.get().strip()
        token = self.import_token_var.get().strip()
        
        if not domain or not token:
            messagebox.showwarning(
                "Внимание",
                "Заполните поля (Домен, API Token)\nперед сохранением профиля"
            )
            return
        
        # Для профиля импорта используем специальное имя
        profile_name = simpledialog.askstring(
            "Имя профиля",
            "Введите имя для профиля импорта:",
            initialvalue=f"{domain} - Import"
        )
        
        if not profile_name:
            return  # Пользователь отменил
        
        try:
            # Сохраняем профиль импорта
            profile = self.profile_manager_import.save_profile(
                domain=domain,
                token=token,
                profile_name=profile_name
            )
            
            messagebox.showinfo("Успех", f"Профиль импорта '{profile.get('name', 'Unknown')}' успешно сохранен!")
            self.refresh_import_profiles()
        except Exception as e:
            logger.error(f"Ошибка сохранения профиля импорта: {e}")
            messagebox.showerror("Ошибка", f"Не удалось сохранить профиль: {e}")
    
    def delete_selected_import_profile(self):
        """Удаление выбранного профиля импорта"""
        try:
            selected_index = self.import_profile_combo.current()
            if selected_index < 0:
                messagebox.showwarning("Внимание", "Выберите профиль для удаления")
                return
            
            profile = self.profile_manager_import.get_profile_by_index(selected_index)
            if not profile:
                messagebox.showerror("Ошибка", "Профиль не найден")
                return
            
            domain = profile.get("domain", "")
            profile_name = profile.get("name", "Unknown")
            
            # Подтверждение удаления
            confirm = messagebox.askyesno(
                "Подтверждение",
                f"Вы действительно хотите удалить профиль '{profile_name}'?\n\n"
                f"Домен: {domain}"
            )
            
            if confirm:
                if self.profile_manager_import.delete_profile(domain):
                    messagebox.showinfo("Успех", f"Профиль '{profile_name}' удален")
                    self.refresh_import_profiles()
                    # Очищаем поля
                    self.import_domain_var.set("")
                    self.import_token_var.set("")
                    self.import_space_id_var.set("")
                else:
                    messagebox.showerror("Ошибка", "Не удалось удалить профиль")
        except Exception as e:
            logger.error(f"Ошибка удаления профиля импорта: {e}")
            messagebox.showerror("Ошибка", f"Не удалось удалить профиль: {e}")
    
    def validate_inputs(self):
        """Проверка корректности введенных данных"""
        domain = self.domain_var.get().strip()
        space_id = self.space_id_var.get().strip()
        token = self.token_var.get().strip()
        
        if not domain:
            messagebox.showerror("Ошибка", "Введите домен Kaiten\n\nФормат: yourcompany.kaiten.ru\n(без https:// и без /api/latest)")
            return False
        
        # Проверка формата домена
        if not domain.endswith(".kaiten.ru"):
            messagebox.showerror(
                "Ошибка", 
                "Неверный формат домена!\n\n"
                "Домен должен заканчиваться на .kaiten.ru\n"
                "Пример: mycompany.kaiten.ru\n\n"
                "Не указывайте:\n"
                "- https:// или http://\n"
                "- /api/latest или /api/v1\n"
                "- Слэш в конце"
            )
            return False
        
        if not space_id:
            messagebox.showerror("Ошибка", "Введите ID пространства\n\nID можно найти в URL пространства или в настройках")
            return False
        
        # Проверка, что ID пространства - число
        try:
            int(space_id)
        except ValueError:
            messagebox.showerror("Ошибка", "ID пространства должен быть числом")
            return False
        
        if not token:
            messagebox.showerror("Ошибка", "Введите API токен\n\nТокен создается в настройках профиля Kaiten")
            return False
        
        return True
    
    def start_backup(self):
        """Запуск процесса создания бэкапа в отдельном потоке"""
        if not self.validate_inputs():
            return
        
        # Отключаем кнопку во время работы
        self.progress.start()
        self.status_var.set("Создание бэкапа...")
        
        # Запускаем в отдельном потоке, чтобы не блокировать GUI
        thread = threading.Thread(target=self.create_backup, daemon=True)
        thread.start()
    
    def create_backup(self):
        """Создание бэкапа"""
        try:
            domain = self.domain_var.get().strip()
            space_id = self.space_id_var.get().strip()
            token = self.token_var.get().strip()
            
            logger.info(f"Начало создания бэкапа для пространства {space_id} на домене {domain}")
            
            # Создаем API клиент
            api_client = KaitenAPIClient(domain, token)
            
            # Проверяем подключение
            self.update_status("Проверка подключения...")
            if not api_client.test_connection():
                error_msg = (
                    "Не удалось подключиться к API Kaiten.\n\n"
                    "Проверьте:\n"
                    f"1. Домен: {domain}\n"
                    "   Формат должен быть: yourcompany.kaiten.ru\n"
                    "2. API токен (должен быть действительным)\n"
                    "3. Интернет соединение\n\n"
                    f"Попытка подключения к: https://{domain}/api/latest/users\n\n"
                    "Подробности в логе: kaiten_backup.log"
                )
                logger.error(error_msg)
                self.root.after(0, lambda: messagebox.showerror("Ошибка подключения", error_msg))
                self.reset_ui()
                return
            
            # Получаем данные
            self.update_status("Получение данных из пространства...")
            space_data = api_client.get_space(space_id)
            
            if not space_data:
                error_msg = f"Не удалось получить данные пространства {space_id}. Проверьте ID пространства и права доступа."
                logger.error(error_msg)
                self.root.after(0, lambda: messagebox.showerror("Ошибка", error_msg))
                self.reset_ui()
                return
            
            logger.info(f"Получено пространство: {space_data.get('name', 'Unknown')}")
            
            # Инициализируем структуру данных
            backup_data = {
                "space": space_data,
                "boards": [],
                "users": [],
                "custom_fields": [],
                "tags": [],
                "members": []
            }
            
            # Получаем глобальные данные пространства
            self.update_status("Получение пользователей...")
            backup_data["users"] = api_client.get_users()
            users_count = len(backup_data['users'])
            logger.info(f"Получено пользователей: {users_count}")
            if users_count > 0:
                self.update_status(f"Получено пользователей: {users_count}")
            
            self.update_status("Получение пользовательских полей...")
            backup_data["custom_fields"] = api_client.get_custom_fields(space_id)
            custom_fields_count = len(backup_data['custom_fields'])
            logger.info(f"Получено пользовательских полей: {custom_fields_count}")
            if custom_fields_count > 0:
                self.update_status(f"Получено пользовательских полей: {custom_fields_count}")
            
            self.update_status("Получение тегов...")
            backup_data["tags"] = api_client.get_tags(space_id)
            tags_count = len(backup_data['tags'])
            logger.info(f"Получено тегов: {tags_count}")
            if tags_count > 0:
                self.update_status(f"Получено тегов: {tags_count}")
            
            self.update_status("Получение участников пространства...")
            backup_data["members"] = api_client.get_members(space_id)
            members_count = len(backup_data['members'])
            logger.info(f"Получено участников: {members_count}")
            if members_count > 0:
                self.update_status(f"Получено участников: {members_count}")
            
            # Получаем доски
            self.update_status("Получение досок...")
            boards = api_client.get_boards(space_id)
            boards_count = len(boards)
            logger.info(f"Найдено досок: {boards_count}")
            if boards_count > 0:
                self.update_status(f"Найдено досок: {boards_count}")
            
            if not boards:
                logger.warning("В пространстве не найдено досок")
            
            # Обрабатываем каждую доску
            for i, board in enumerate(boards):
                self.update_status(f"Обработка доски {i+1}/{len(boards)}: {board.get('name', 'Unknown')}...")
                board_id = board.get("id")
                logger.info(f"Обработка доски {board_id}: {board.get('name')}")
                
                # Сохраняем координаты top и left из списка досок (они доступны только в списке досок пространства)
                board_top = board.get("top")
                board_left = board.get("left")
                logger.debug(f"Координаты доски {board_id}: top={board_top}, left={board_left}")
                
                # Получаем полные данные доски
                full_board = api_client.get_board(board_id)
                if full_board:
                    # Восстанавливаем координаты top и left, если они были в списке досок
                    # (GET /boards/{board_id} не возвращает эти координаты, они есть только в GET /spaces/{space_id}/boards)
                    if board_top is not None:
                        full_board["top"] = board_top
                        logger.debug(f"Восстановлена координата top={board_top} для доски {board_id}")
                    if board_left is not None:
                        full_board["left"] = board_left
                        logger.debug(f"Восстановлена координата left={board_left} для доски {board_id}")
                    
                    # Получаем колонки
                    logger.debug(f"Получение колонок для доски {board_id}")
                    self.update_status(f"Получение колонок для доски {i+1}/{len(boards)}...")
                    columns = api_client.get_columns(board_id)
                    full_board["columns"] = columns
                    logger.info(f"Получено колонок: {len(columns)}")
                    if columns:
                        self.update_status(f"Доска {i+1}/{len(boards)}: получено {len(columns)} колонок")
                    
                    # Получаем дорожки (lanes)
                    logger.debug(f"Получение дорожек для доски {board_id}")
                    self.update_status(f"Получение дорожек для доски {i+1}/{len(boards)}...")
                    lanes = api_client.get_lanes(board_id)
                    full_board["lanes"] = lanes
                    logger.info(f"Получено дорожек: {len(lanes)}")
                    if lanes:
                        self.update_status(f"Доска {i+1}/{len(boards)}: получено {len(lanes)} дорожек")
                    
                    # Получаем карточки
                    logger.debug(f"Получение карточек для доски {board_id}")
                    self.update_status(f"Получение карточек для доски {i+1}/{len(boards)}...")
                    cards = api_client.get_cards(board_id)
                    full_board["cards"] = cards
                    logger.info(f"Получено карточек: {len(cards)}")
                    if cards:
                        self.update_status(f"Доска {i+1}/{len(boards)}: получено {len(cards)} карточек")
                    
                    backup_data["boards"].append(full_board)
                else:
                    logger.warning(f"Не удалось получить полные данные доски {board_id}")
            
            # Создаем бэкап
            total_boards = len(backup_data.get("boards", []))
            total_cards = sum(len(board.get("cards", [])) for board in backup_data.get("boards", []))
            total_files = sum(len(card.get("files", [])) for board in backup_data.get("boards", []) for card in board.get("cards", []))
            self.update_status(f"Сохранение бэкапа... (досок: {total_boards}, карточек: {total_cards}, файлов: {total_files})")
            backup_manager = BackupManager()
            file_path = backup_manager.create_backup(backup_data, space_id, api_client)
            
            # Получаем статистику неудачных запросов и выводим итог
            failed_summary = api_client.get_failed_requests_summary()
            if failed_summary:
                logger.info("")
                logger.info("=" * 80)
                logger.info("📊 ИТОГОВЫЙ ОТЧЕТ ПО НЕУДАЧНЫМ ЗАПРОСАМ")
                logger.info("=" * 80)
                logger.info(f"Всего неудачных запросов: {failed_summary.get('total_failed', 0)}")
                
                # Статистика по типам ошибок
                by_error_type = failed_summary.get('by_error_type', {})
                if by_error_type:
                    logger.info("\n📋 По типам ошибок:")
                    for error_type, count in sorted(by_error_type.items(), key=lambda x: x[1], reverse=True):
                        logger.info(f"  - {error_type}: {count}")
                
                # Статистика по endpoint
                by_endpoint = failed_summary.get('by_endpoint', {})
                if by_endpoint:
                    logger.info("\n📋 По endpoint:")
                    for endpoint, count in sorted(by_endpoint.items(), key=lambda x: x[1], reverse=True):
                        logger.info(f"  - {endpoint}: {count}")
                
                # Детали неудачных запросов
                details = failed_summary.get('details', [])
                if details:
                    logger.info("\n📋 Детали неудачных запросов:")
                    for i, req in enumerate(details, 1):
                        endpoint = req.get('endpoint', 'Unknown')
                        error = req.get('error', 'Unknown')
                        attempts = req.get('attempts', 0)
                        params = req.get('params')
                        params_str = f" с параметрами {params}" if params else ""
                        logger.info(f"  {i}. {endpoint}{params_str}")
                        logger.info(f"     Ошибка: {error}, попыток: {attempts}")
                
                logger.info("=" * 80)
                logger.info("")
            else:
                logger.info("✅ Все запросы выполнены успешно, неудачных запросов нет")
            
            # Сохраняем или обновляем профиль после успешного бэкапа
            try:
                self.profile_manager.save_profile(
                    domain=domain,
                    space_id=space_id,
                    token=token,
                    profile_name=None  # Используем автоимя
                )
                logger.info(f"Профиль сохранен/обновлен после успешного бэкапа")
            except Exception as e:
                logger.warning(f"Не удалось сохранить профиль: {e}")
            
            # Подсчитываем статистику сохраненных объектов
            total_boards = len(backup_data["boards"])
            total_cards = sum(len(board.get("cards", [])) for board in backup_data["boards"])
            total_columns = sum(len(board.get("columns", [])) for board in backup_data["boards"])
            total_lanes = sum(len(board.get("lanes", [])) for board in backup_data["boards"])
            total_comments = sum(
                len(card.get("comments", [])) 
                for board in backup_data["boards"] 
                for card in board.get("cards", [])
            )
            total_files = sum(
                len(card.get("files", [])) 
                for board in backup_data["boards"] 
                for card in board.get("cards", [])
            )
            total_checklists = sum(
                len(card.get("checklists", [])) 
                for board in backup_data["boards"] 
                for card in board.get("cards", [])
            )
            
            # Формируем сообщение со статистикой
            stats_lines = [
                "📊 СТАТИСТИКА СОХРАНЕННЫХ ОБЪЕКТОВ:",
                f"• Пространств: 1",
                f"• Досок: {total_boards}",
                f"• Карточек: {total_cards}",
                f"• Колонок: {total_columns}",
                f"• Дорожек: {total_lanes}",
                f"• Комментариев: {total_comments}",
                f"• Файлов карточек: {total_files}",
                f"• Чеклистов: {total_checklists}",
                f"• Пользователей: {len(backup_data['users'])}",
                f"• Пользовательских полей: {len(backup_data['custom_fields'])}",
                f"• Тегов: {len(backup_data['tags'])}",
                f"• Участников: {len(backup_data['members'])}"
            ]
            
            # Успех
            success_msg = (
                f"✅ Бэкап успешно создан!\n\n"
                f"{chr(10).join(stats_lines)}\n\n"
                f"📁 Файл сохранен:\n{file_path}"
            )
            
            # Добавляем информацию о неудачных запросах в сообщение, если они есть
            if failed_summary:
                failed_count = failed_summary.get('total_failed', 0)
                success_msg += f"\n\n⚠️ Внимание: {failed_count} запросов завершились с ошибкой.\nПодробности в логе."
            
            logger.info(f"Бэкап успешно создан: {file_path}")
            logger.info(f"Статистика: {total_boards} досок, {total_cards} карточек, {total_columns} колонок")
            self.root.after(0, lambda: messagebox.showinfo("Успех", success_msg))
            self.update_status("Бэкап создан успешно!")
            
            # Обновляем список профилей
            self.root.after(0, self.refresh_profiles)
            
        except KeyboardInterrupt:
            logger.warning("Процесс прерван пользователем")
            self.root.after(0, lambda: messagebox.showwarning("Прервано", "Процесс создания бэкапа был прерван"))
            self.update_status("Процесс прерван")
        except Exception as e:
            error_msg = f"Ошибка при создании бэкапа: {str(e)}"
            logger.error(f"Ошибка при создании бэкапа: {traceback.format_exc()}")
            self.root.after(0, lambda: messagebox.showerror("Ошибка", error_msg))
            self.update_status("Ошибка при создании бэкапа")
        finally:
            self.reset_ui()
    
    def update_status(self, message):
        """Обновление статуса (потокобезопасно)"""
        self.root.after(0, lambda: self.status_var.set(message))
    
    def reset_ui(self):
        """Сброс UI после завершения операции"""
        self.root.after(0, lambda: self.progress.stop())
    
    def show_help_menu(self):
        """Показать меню помощи"""
        help_text = """📚 СПРАВКА - Kaiten Backup & Restore Tool

🔹 СОЗДАНИЕ БЭКАПА:

1. Домен:
   • Формат: yourcompany.kaiten.ru
   • Без https:// и без /api/latest
   • Пример: mycompany.kaiten.ru

2. ID пространства:
   • Числовой ID (например: 660661)
   • Можно найти в URL пространства
   • Или в настройках пространства в Kaiten

3. API Token:
   • Создается в настройках профиля Kaiten
   • Раздел: Профиль → Настройки → API токены
   • Нужны права на чтение данных

🔹 ИМПОРТ ДАННЫХ:

1. Домен: Адрес Kaiten, куда импортировать

2. API Token: Токен с правами на запись

3. ID пространства:
   • Оставьте пустым для создания нового
   • Или укажите ID существующего

4. Папка с бэкапами: Папка с ZIP-архивами

🔹 ПРОФИЛИ:

• Выберите профиль для автозаполнения
• Сохраните профиль для повторного использования
• Профили сохраняются в зашифрованном виде

🔹 ВОПРОСЫ?

Проверьте лог-файл: kaiten_backup.log
При ошибках проверьте права токена и формат данных
"""
        messagebox.showinfo("Справка", help_text)
    
    def view_logs(self):
        """Открытие файла логов"""
        import os
        import subprocess
        import platform
        
        log_file = "kaiten_backup.log"
        if not os.path.exists(log_file):
            messagebox.showinfo("Логи", "Файл логов еще не создан.\nЛоги будут созданы после первой попытки подключения.")
            return
        
        try:
            if platform.system() == 'Windows':
                os.startfile(log_file)
            elif platform.system() == 'Darwin':  # macOS
                subprocess.run(['open', log_file])
            else:  # Linux
                subprocess.run(['xdg-open', log_file])
        except Exception as e:
            # Если не удалось открыть автоматически, показываем содержимое
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                    if not log_content:
                        log_content = "Лог файл пуст"
                    
                    # Создаем окно с логами
                    log_window = tk.Toplevel(self.root)
                    log_window.title("Логи программы")
                    log_window.geometry("800x600")
                    
                    text_widget = tk.Text(log_window, wrap=tk.WORD, font=("Courier", 9))
                    scrollbar = ttk.Scrollbar(log_window, orient=tk.VERTICAL, command=text_widget.yview)
                    text_widget.configure(yscrollcommand=scrollbar.set)
                    
                    text_widget.insert("1.0", log_content)
                    text_widget.config(state=tk.DISABLED)
                    
                    text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
                    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            except Exception as e2:
                messagebox.showerror("Ошибка", f"Не удалось открыть файл логов: {e2}")
    
    def browse_folder(self):
        """Выбор папки с бэкапами"""
        from tkinter import filedialog
        folder = filedialog.askdirectory(initialdir=self.import_folder_var.get(), title="Выберите папку с бэкапами")
        if folder:
            self.import_folder_var.set(folder)
            self.refresh_backup_list()
    
    def refresh_backup_list(self):
        """Обновление списка бэкапов"""
        import os
        from pathlib import Path
        
        self.backup_listbox.delete(0, tk.END)
        self.backup_files = []
        
        folder = self.import_folder_var.get()
        if not folder or not os.path.exists(folder):
            self.backup_listbox.insert(tk.END, "Папка не найдена")
            return
        
        # Ищем ZIP файлы
        backup_dir = Path(folder)
        zip_files = sorted(backup_dir.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
        
        if not zip_files:
            self.backup_listbox.insert(tk.END, "Бэкапы не найдены")
            return
        
        for backup_file in zip_files:
            stat = backup_file.stat()
            size_mb = stat.st_size / 1024 / 1024
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            display_text = f"{backup_file.name} ({size_mb:.2f} MB) - {modified}"
            self.backup_listbox.insert(tk.END, display_text)
            self.backup_files.append(str(backup_file))
    
    def validate_import_inputs(self):
        """Проверка корректности данных для импорта"""
        domain = self.import_domain_var.get().strip()
        token = self.import_token_var.get().strip()
        
        if not domain:
            messagebox.showerror("Ошибка", "Введите домен Kaiten\n\nФормат: yourcompany.kaiten.ru")
            return False
        
        if not domain.endswith(".kaiten.ru"):
            messagebox.showerror(
                "Ошибка", 
                "Неверный формат домена!\n\n"
                "Домен должен заканчиваться на .kaiten.ru\n"
                "Пример: mycompany.kaiten.ru"
            )
            return False
        
        if not token:
            messagebox.showerror("Ошибка", "Введите API токен")
            return False
        
        # Проверяем выбор файла
        selection = self.backup_listbox.curselection()
        if not selection:
            messagebox.showerror("Ошибка", "Выберите бэкап для импорта из списка")
            return False
        
        return True
    
    def start_import(self):
        """Запуск процесса импорта"""
        if not self.validate_import_inputs():
            return
        
        self.import_progress.start()
        self.import_status_var.set("Импорт данных...")
        
        # Запускаем в отдельном потоке
        thread = threading.Thread(target=self.perform_import, daemon=True)
        thread.start()
    
    def perform_import(self):
        """Выполнение импорта"""
        import zipfile
        import json
        from pathlib import Path
        
        try:
            domain = self.import_domain_var.get().strip()
            token = self.import_token_var.get().strip()
            
            # Получаем выбранный файл
            selection = self.backup_listbox.curselection()
            if not selection:
                return
            
            backup_file = Path(self.backup_files[selection[0]])
            logger.info(f"Начало импорта из файла: {backup_file}")
            
            self.update_import_status("Чтение бэкапа...")
            
            # Читаем import_data.json и metadata.json из архива
            files_info = None
            with zipfile.ZipFile(backup_file, 'r') as zipf:
                if 'import_data.json' not in zipf.namelist():
                    raise Exception("Файл import_data.json не найден в архиве")
                
                with zipf.open('import_data.json') as f:
                    import_data = json.load(f)
                
                # Читаем metadata.json для получения информации о файлах
                if 'metadata.json' in zipf.namelist():
                    with zipf.open('metadata.json') as f:
                        metadata = json.load(f)
                        files_info = metadata.get('files_info')
                        if files_info:
                            logger.info(f"Найдена информация о {len(files_info)} файлах в бэкапе")
            
            logger.info(f"Данные загружены: {len(import_data.get('boards', []))} досок, {len(import_data.get('cards', []))} карточек")
            
            # Создаем API клиент
            api_client = KaitenAPIClient(domain, token)
            
            # Проверяем подключение
            self.update_import_status("Проверка подключения...")
            if not api_client.test_connection():
                raise Exception("Не удалось подключиться к API Kaiten")
            
            # Получаем ID целевого пространства
            # Можно либо создать новое пространство, либо импортировать в существующее
            # Пока импортируем в первое доступное пространство
            
            self.update_import_status("Импорт данных...")
            
            # Импортируем через API
            # Здесь нужно использовать специальный endpoint для импорта
            # Или создавать объекты по одному
            
            # Получаем ID целевого пространства (если указан)
            target_space_id = self.import_space_id_var.get().strip()
            if target_space_id:
                logger.info(f"Импорт в существующее пространство: {target_space_id}")
            else:
                logger.info("Будет создано новое пространство")
            
            # Построчный импорт через API
            self.update_import_status("Построчный импорт через API...")
            
            # Создаем менеджер импорта с callback для обновления статуса
            import_manager = ImportManager(api_client, status_callback=self.update_import_status)
            
            # Получаем выбранные объекты для импорта
            selected_objects = {
                key: var.get() 
                for key, var in self.import_objects.items()
            }
            logger.info(f"Выбранные объекты для импорта: {[k for k, v in selected_objects.items() if v]}")
            
            # Выполняем импорт
            stats = import_manager.import_data(
                import_data, 
                target_space_id, 
                selected_objects=selected_objects,
                backup_zip_path=str(backup_file),
                files_info=files_info
            )
            
            # Сохраняем или обновляем профиль после успешного импорта
            try:
                self.profile_manager_import.save_profile(
                    domain=domain,
                    token=token,
                    profile_name=None  # Используем автоимя
                )
                logger.info(f"Профиль импорта сохранен/обновлен после успешного импорта")
                # Обновляем список профилей импорта
                self.root.after(0, self.refresh_import_profiles)
            except Exception as e:
                logger.warning(f"Не удалось сохранить профиль импорта: {e}")
            
            # Показываем результат
            if stats['errors']:
                result_msg = (
                    f"Импорт завершен с предупреждениями:\n\n"
                    f"✅ Пространств: {stats['spaces']}\n"
                    f"✅ Досок: {stats['boards']}\n"
                    f"✅ Колонок: {stats['columns']}\n"
                    f"✅ Дорожек: {stats['lanes']}\n"
                    f"✅ Карточек: {stats['cards']}\n"
                    f"⚠️ Ошибки: {len(stats['errors'])}\n"
                    f"Подробности в логе: kaiten_backup.log"
                )
                self.root.after(0, lambda: messagebox.showwarning("Импорт завершен", result_msg))
            else:
                result_msg = (
                    f"Импорт успешно завершен!\n\n"
                    f"✅ Пространств: {stats['spaces']}\n"
                    f"✅ Досок: {stats['boards']}\n"
                    f"✅ Колонок: {stats['columns']}\n"
                    f"✅ Дорожек: {stats['lanes']}\n"
                    f"✅ Карточек: {stats['cards']}\n"
                    f"Импортировано из: {backup_file.name}"
                )
                self.root.after(0, lambda: messagebox.showinfo("Успех", result_msg))
            
            self.update_import_status("Импорт завершен!")
                
        except Exception as e:
            error_msg = f"Ошибка при импорте: {str(e)}"
            logger.error(f"Ошибка при импорте: {traceback.format_exc()}")
            self.root.after(0, lambda: messagebox.showerror("Ошибка", error_msg))
            self.update_import_status("Ошибка импорта")
        finally:
            self.root.after(0, lambda: self.import_progress.stop())
    
    def update_import_status(self, message):
        """Обновление статуса импорта (потокобезопасно)"""
        self.root.after(0, lambda: self.import_status_var.set(message))


def main():
    root = tk.Tk()
    app = KaitenBackupGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()


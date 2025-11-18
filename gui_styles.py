"""
Современные стили для GUI
"""

import tkinter as tk
from tkinter import ttk

class ModernStyles:
    """Современные стили для интерфейса (Material Design inspired)"""
    
    # Цветовая схема в стиле Material Design
    PRIMARY_COLOR = "#1976D2"      # Material Blue 700 - основной цвет
    SECONDARY_COLOR = "#2196F3"    # Material Blue 500 - для акцентов
    SUCCESS_COLOR = "#4CAF50"      # Material Green 500 - успех
    DANGER_COLOR = "#F44336"       # Material Red 500 - опасность
    WARNING_COLOR = "#FF9800"      # Material Orange 500 - предупреждение
    BG_COLOR = "#FAFAFA"           # Material Grey 50 - фон окна (почти белый, но не чисто белый)
    TEXT_COLOR = "#212121"         # Material Grey 900 - темный текст
    HINT_COLOR = "#757575"         # Material Grey 600 - подсказки
    
    # Дополнительные цвета для кнопок
    SECONDARY_BUTTON_BG = "#E0E0E0"    # Material Grey 300 - светлый фон для secondary кнопок
    SECONDARY_BUTTON_TEXT = "#212121"  # Material Grey 900 - темный текст на светлом фоне
    SECONDARY_BUTTON_HOVER = "#BDBDBD" # Material Grey 400 - при наведении
    
    @staticmethod
    def setup_styles(root):
        """Настройка современных стилей"""
        style = ttk.Style()
        
        # Принудительно используем тему 'clam', чтобы цвета применялись корректно на всех платформах
        # (на Windows тема 'vista' игнорирует переопределение цветов ttk)
        try:
            style.theme_use('clam')
        except tk.TclError:
            # Если по какой-то причине 'clam' недоступна, используем первую доступную тему
            fallback_theme = style.theme_names()[0]
            style.theme_use(fallback_theme)
        
        # Цвет фона окна
        root.configure(bg=ModernStyles.BG_COLOR)
        
        # Базовый стиль для кнопок (чтобы даже без конкретного стиля цвет был читаемым)
        style.configure(
            "TButton",
            font=("Segoe UI", 11, "bold"),
            padding=(16, 9),
            background=ModernStyles.SECONDARY_BUTTON_BG,
            foreground=ModernStyles.SECONDARY_BUTTON_TEXT,
            relief="flat"
        )
        style.map(
            "TButton",
            background=[
                ("active", ModernStyles.SECONDARY_BUTTON_HOVER),
                ("pressed", "#B0BEC5")
            ]
        )
        
        # Стиль для Primary кнопок (главные действия) - Material Blue
        style.configure(
            "Primary.TButton",
            font=("Segoe UI", 11, "bold"),
            padding=(20, 10),
            background=ModernStyles.SECONDARY_COLOR,  # Material Blue 500
            foreground="white",  # Белый текст на синем фоне
            borderwidth=0,
            focuscolor="none",
            relief="flat"
        )
        style.map(
            "Primary.TButton",
            background=[
                ("active", ModernStyles.PRIMARY_COLOR),  # Темнее при наведении (Blue 700)
                ("pressed", "#1565C0")  # Еще темнее при нажатии (Blue 800)
            ],
            foreground=[
                ("active", "white"),
                ("pressed", "white"),
                ("disabled", "#E0E0E0")
            ]
        )
        
        # Стиль для Success кнопок (создание, успех) - Material Green
        style.configure(
            "Success.TButton",
            font=("Segoe UI", 11, "bold"),
            padding=(20, 10),
            background=ModernStyles.SUCCESS_COLOR,  # Material Green 500
            foreground="white",  # Белый текст на зеленом фоне
            borderwidth=0,
            focuscolor="none",
            relief="flat"
        )
        style.map(
            "Success.TButton",
            background=[
                ("active", "#388E3C"),  # Material Green 700 при наведении
                ("pressed", "#2E7D32")  # Material Green 800 при нажатии
            ],
            foreground=[
                ("active", "white"),
                ("pressed", "white"),
                ("disabled", "#E0E0E0")
            ]
        )
        
        # Стиль для Danger кнопок (удаление, опасность) - Material Red
        style.configure(
            "Danger.TButton",
            font=("Segoe UI", 10),
            padding=(15, 8),
            background=ModernStyles.DANGER_COLOR,  # Material Red 500
            foreground="white",  # Белый текст на красном фоне
            borderwidth=0,
            focuscolor="none",
            relief="flat"
        )
        style.map(
            "Danger.TButton",
            background=[
                ("active", "#D32F2F"),  # Material Red 700 при наведении
                ("pressed", "#C62828")  # Material Red 800 при нажатии
            ],
            foreground=[
                ("active", "white"),
                ("pressed", "white"),
                ("disabled", "#FFCDD2")
            ]
        )
        
        # Стиль для Secondary кнопок (вспомогательные) - Material Grey (СВЕТЛЫЙ фон с ТЕМНЫМ текстом!)
        style.configure(
            "Secondary.TButton",
            font=("Segoe UI", 10),
            padding=(15, 8),
            background=ModernStyles.SECONDARY_BUTTON_BG,  # Material Grey 300 - СВЕТЛЫЙ фон
            foreground=ModernStyles.SECONDARY_BUTTON_TEXT,  # Material Grey 900 - ТЕМНЫЙ текст для читаемости
            borderwidth=1,
            bordercolor="#BDBDBD",  # Светлая граница
            focuscolor="none",
            relief="flat"
        )
        style.map(
            "Secondary.TButton",
            background=[
                ("active", ModernStyles.SECONDARY_BUTTON_HOVER),  # Material Grey 400 при наведении
                ("pressed", "#9E9E9E")  # Material Grey 500 при нажатии
            ],
            foreground=[
                ("active", ModernStyles.SECONDARY_BUTTON_TEXT),
                ("pressed", ModernStyles.SECONDARY_BUTTON_TEXT),
                ("disabled", "#9E9E9E")
            ],
            bordercolor=[
                ("active", "#9E9E9E")  # Более темная граница при наведении
            ]
        )
        
        # Стиль для полей ввода
        style.configure(
            "Modern.TEntry",
            font=("Segoe UI", 11),
            padding=(10, 8),
            fieldbackground="white",
            borderwidth=2,
            relief="solid"
        )
        
        # Стиль для меток
        style.configure(
            "Heading.TLabel",
            font=("Segoe UI", 13, "bold"),
            foreground=ModernStyles.PRIMARY_COLOR,
            background=ModernStyles.BG_COLOR
        )
        
        style.configure(
            "Modern.TLabel",
            font=("Segoe UI", 11),
            foreground=ModernStyles.TEXT_COLOR,
            background=ModernStyles.BG_COLOR
        )
        
        # Стиль для Combobox
        style.configure(
            "Modern.TCombobox",
            font=("Segoe UI", 11),
            padding=(8, 6),
            fieldbackground="white"
        )
        
        return style
    
    @staticmethod
    def create_tooltip(widget, text):
        """Создание всплывающей подсказки для виджета"""
        def on_enter(event):
            tooltip = tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{event.x_root+10}+{event.y_root+10}")
            
            label = tk.Label(
                tooltip,
                text=text,
                background="#FFFFCC",
                foreground="#2C3E50",
                font=("Segoe UI", 9),
                relief="solid",
                borderwidth=1,
                justify=tk.LEFT,
                padx=8,
                pady=5
            )
            label.pack()
            widget.tooltip = tooltip
            
        def on_leave(event):
            if hasattr(widget, 'tooltip'):
                try:
                    widget.tooltip.destroy()
                except:
                    pass
                if hasattr(widget, 'tooltip'):
                    del widget.tooltip
        
        widget.bind('<Enter>', on_enter)
        widget.bind('<Leave>', on_leave)


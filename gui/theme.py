"""Оформление окна: палитра, шрифты и стили ttk.

Стили задаются один раз при старте, чтобы все виджеты выглядели одинаково:
светлый фон, белые карточки, синий акцент на главной кнопке.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# Основная палитра
BG = "#F1F4F9"          # фон окна
CARD = "#FFFFFF"        # фон карточек
BORDER = "#D8E0EC"      # тонкие рамки
FRAME = "#333333"       # внешняя рамка вокруг вкладок: тёмно-серая, мягче чёрного
TEXT = "#1B2537"        # основной текст
MUTED = "#6B7789"       # пояснения
ACCENT = "#2563EB"      # главная кнопка
ACCENT_DARK = "#1D4ED8"  # главная кнопка при наведении
OK = "#138A4E"          # успешная проверка
WARN = "#B26A00"        # предупреждение
ERROR = "#C0362C"       # ошибка
LOG_BG = "#111827"      # фон журнала
LOG_FG = "#D5DEEA"      # текст журнала

# Шрифты: Segoe UI есть в Windows, Consolas удобна для журнала
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 17, "bold")
FONT_SMALL = ("Segoe UI", 9)
# Кнопки чуть мельче обычного текста, чтобы панель запуска не выглядела громоздкой
FONT_BTN = ("Segoe UI", 9)
FONT_BTN_BOLD = ("Segoe UI", 9, "bold")
FONT_MONO = ("Consolas", 9)

# Масштаб Windows (100 %, 125 %, 150 %...): нужен для отступов в пикселях
SCALE = 1.0


def px(value: float) -> int:
    """Переводит логические пиксели в реальные с учётом масштаба экрана.

    Args:
        value: Размер в пикселях при масштабе 100 %.

    Returns:
        Размер в реальных пикселях текущего монитора.
    """
    return int(round(value * SCALE))



def _strip_focus(elements: list) -> list:
    """Убирает из layout вкладки индикатор фокуса Notebook.focus.

    В теме clam выбранная вкладка получает пунктирную рамку вокруг надписи
    (элемент Notebook.focus). После щелчка по «Расчёт»/«Настройки» она висит
    и раздражает, поэтому вкладку собираем из тех же частей, но без неё.

    Args:
        elements: Список элементов layout из ttk.Style.layout().

    Returns:
        Новый список элементов без Notebook.focus; подпись поднимается на его место.
    """
    result: list = []
    for name, options in elements:
        children = _strip_focus(options.get("children", []))
        if name == "Notebook.focus":
            result.extend(children)
            continue
        new_options = dict(options)
        if children:
            new_options["children"] = children
        else:
            new_options.pop("children", None)
        result.append((name, new_options))
    return result


def setup(root: tk.Misc) -> ttk.Style:
    """Применяет палитру, шрифты и масштаб к виджетам окна.

    Args:
        root: Корневое окно или любой виджет для поиска ttk.Style.

    Returns:
        Настроенный объект стилей (может пригодиться для точечных правок).
    """
    global SCALE
    # winfo_fpixels("1i") возвращает число пикселей в дюйме: 96 — это 100 %
    SCALE = max(root.winfo_fpixels("1i") / 96.0, 1.0)

    style = ttk.Style(root)
    # clam позволяет красить кнопки и вкладки на Windows, в отличие от нативного vista
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=BG, foreground=TEXT, font=FONT)
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=TEXT, font=FONT)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=FONT_SMALL)

    # Кнопки: обычная и главная (синяя). Мелкий шрифт и узкие отступы — панель компактнее
    style.configure("TButton", padding=(px(8), px(3)), font=FONT_BTN)
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="#FFFFFF",
        font=FONT_BTN_BOLD,
        padding=(px(11), px(4)),
        borderwidth=0,
    )
    style.map(
        "Accent.TButton",
        background=[("active", ACCENT_DARK), ("disabled", "#9DB4E4")],
        foreground=[("disabled", "#FFFFFF")],
    )

    # Вкладки и поля ввода
    # У области вкладок (Notebook.client) есть собственный бордюр. В clam он
    # тёмный со ступенькой и не огибает сами вкладки, поэтому прячем его:
    # видимую внешнюю рамку вокруг всего блокнота рисует контейнер в gui/app.py
    style.configure(
        "TNotebook",
        background=BG,
        borderwidth=0,
        bordercolor=BG,
        lightcolor=BG,
        darkcolor=BG,
    )
    tab_padding = (px(18), px(9))
    style.configure("TNotebook.Tab", padding=tab_padding, font=FONT)
    style.map(
        "TNotebook.Tab",
        background=[("selected", CARD)],
        foreground=[("selected", ACCENT)],
        # clam расширяет выбранную вкладку на пиксель и подменяет ей отступы
        # на (6, 4, 6, 2) — из-за этого надписи «Расчёт»/«Настройки» прыгали.
        # Держим одинаковые размеры во всех состояниях.
        expand=[("selected", (0, 0, 0, 0))],
        padding=[("selected", tab_padding)],
    )
    style.configure("TEntry", fieldbackground=CARD, padding=px(6))

    # Вкладки: убираем пунктирную рамку фокуса вокруг надписи (см. _strip_focus)
    try:
        style.layout("TNotebook.Tab", _strip_focus(style.layout("TNotebook.Tab")))
    except tk.TclError:
        pass

    # Индикатор работы агента
    style.configure("TProgressbar", background=ACCENT, troughcolor="#E2E8F2", borderwidth=0)
    return style

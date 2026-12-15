"""Сборка карточек и вкладок окна: файл, кнопки запуска, журнал и настройки."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from gui import theme


def card(parent: tk.Misc) -> tk.Frame:
    """Создаёт белую карточку с тонкой бледной рамкой.

    Цвет рамки в фокусе совпадает с обычным: иначе по клику рамка становится
    системно-чёрной (SystemWindowFrame) и выглядит как «щель» у края окна.

    Args:
        parent: Родительский контейнер.

    Returns:
        Внутренний фрейм карточки, в него складываются дочерние виджеты.
    """
    return tk.Frame(
        parent,
        background=theme.CARD,
        highlightbackground=theme.BORDER,
        highlightcolor=theme.BORDER,
        highlightthickness=1,
    )


def _label(parent: tk.Misc, text: str, **options) -> tk.Label:
    """Создаёт подпись в стиле карточки, позволяя переопределить цвет и шрифт."""
    params = {"bg": theme.CARD, "fg": theme.TEXT, "font": theme.FONT, "anchor": "w"}
    params.update(options)
    return tk.Label(parent, text=text, **params)


def file_card(parent: tk.Misc, app) -> dict[str, tk.Widget]:
    """Карточка выбора Excel: зона перетаскивания, кнопка и имя выбранного файла.

    Args:
        parent: Вкладка «Расчёт».
        app: Окно приложения с обработчиками on_choose_file и on_drop.

    Returns:
        Словарь виджетов карточки (нужен окну для обновления подписи).
    """
    box = card(parent)
    _label(box, "Файл для расчёта", font=theme.FONT_BOLD).pack(fill="x", padx=16, pady=(14, 0))
    _label(
        box,
        "Нужны колонки: тип (отс/рх/бад), название препарата и производитель. "
        "Порядок столбцов не важен — программа ищет их по названиям.",
        fg=theme.MUTED,
        font=theme.FONT_SMALL,
        wraplength=theme.px(840),
        justify="left",
    ).pack(fill="x", padx=16, pady=(2, 10))

    drop = tk.Frame(
        box,
        background="#F7F9FD",
        highlightbackground=theme.BORDER,
        highlightcolor=theme.BORDER,
        highlightthickness=1,
        cursor="hand2",
    )
    drop.pack(fill="x", padx=16)
    hint = "Перетащите файл .xlsx сюда" if app.dnd_enabled else "Перетаскивание недоступно: pip install tkinterdnd2"
    drop_text = tk.Label(
        drop,
        text=hint,
        bg="#F7F9FD",
        fg=theme.MUTED,
        font=("Segoe UI", 11),
        pady=16,
        cursor="hand2",
    )
    drop_text.pack(fill="x")
    ttk.Button(drop, text="Выбрать файл…", command=app.on_choose_file).pack(pady=(0, 14))

    for widget in (drop, drop_text):
        widget.bind("<Button-1>", lambda _event: app.on_choose_file())
        if app.dnd_enabled:
            widget.drop_target_register(app.dnd_files)
            widget.dnd_bind("<<Drop>>", app.on_drop)

    selected = _label(box, "Файл не выбран", fg=theme.MUTED, font=theme.FONT_SMALL, wraplength=840)
    selected.pack(fill="x", padx=16, pady=(8, 14))
    return {"card": box, "selected": selected}


def run_bar(parent: tk.Misc, app) -> dict[str, tk.Widget]:
    """Панель запуска: кнопки, индикатор работы и строка состояния.

    Args:
        parent: Вкладка «Расчёт».
        app: Окно приложения с методами on_start, on_stop, on_open_result.

    Returns:
        Словарь кнопок и индикатора для управления состоянием.
    """
    bar = tk.Frame(parent, background=theme.BG)
    start = ttk.Button(bar, text="Рассчитать", style="Accent.TButton", command=app.on_start)
    start.grid(row=0, column=0, sticky="w")
    stop = ttk.Button(bar, text="Остановить", command=app.on_stop, state="disabled")
    stop.grid(row=0, column=1, padx=(8, 0))
    open_result = ttk.Button(bar, text="Открыть результат", command=app.on_open_result, state="disabled")
    open_result.grid(row=0, column=2, padx=(8, 0))
    progress = ttk.Progressbar(bar, mode="indeterminate", length=150)
    progress.grid(row=0, column=3, padx=(18, 10))
    status = tk.Label(
        bar,
        textvariable=app.status_var,
        bg=theme.BG,
        fg=theme.MUTED,
        font=theme.FONT_SMALL,
        anchor="w",
    )
    status.grid(row=0, column=4, sticky="ew")
    bar.columnconfigure(4, weight=1)

    # Счётчики хода работы: сначала растёт «найдено инструкций», затем «обработано позиций».
    # Значения приходят от агента маркером @@PROGRESS@@ (см. gui/runner.py).
    found = tk.Label(
        bar,
        text="Найдено инструкций: —",
        bg=theme.BG,
        fg=theme.TEXT,
        font=theme.FONT_SMALL,
        anchor="w",
    )
    found.grid(row=1, column=0, sticky="w", pady=(8, 0))
    courses = tk.Label(
        bar,
        text="Обработано позиций: —",
        bg=theme.BG,
        fg=theme.TEXT,
        font=theme.FONT_SMALL,
        anchor="w",
    )
    courses.grid(row=1, column=1, columnspan=3, sticky="w", padx=(18, 0), pady=(8, 0))

    return {
        "bar": bar,
        "start": start,
        "stop": stop,
        "open_result": open_result,
        "progress": progress,
        "progress_found": found,
        "progress_courses": courses,
    }


def log_card(parent: tk.Misc, app) -> dict[str, tk.Widget]:
    """Журнал работы: тёмная консоль и кнопки открытия логов и результатов.

    Args:
        parent: Вкладка «Расчёт».
        app: Окно приложения с методами on_open_log и on_open_results.

    Returns:
        Словарь с текстовым виджетом журнала.
    """
    box = card(parent)
    head = tk.Frame(box, background=theme.CARD)
    head.pack(fill="x", padx=16, pady=(12, 6))
    _label(head, "Ход работы", font=theme.FONT_BOLD).pack(side="left")
    ttk.Button(head, text="Открыть лог", command=app.on_open_log).pack(side="right")
    ttk.Button(head, text="Папка результатов", command=app.on_open_results).pack(side="right", padx=(0, 8))

    wrapper = tk.Frame(box, background=theme.CARD)
    wrapper.pack(fill="both", expand=True, padx=16, pady=(0, 14))
    text = tk.Text(
        wrapper,
        bg=theme.LOG_BG,
        fg=theme.LOG_FG,
        font=theme.FONT_MONO,
        relief="flat",
        wrap="word",
        height=12,
        padx=10,
        pady=8,
        insertbackground=theme.LOG_FG,
        state="disabled",
    )
    scroll = ttk.Scrollbar(wrapper, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    text.pack(side="left", fill="both", expand=True)

    text.tag_configure("err", foreground="#F87171")
    text.tag_configure("warn", foreground="#FBBF24")
    text.tag_configure("ok", foreground="#4ADE80")
    text.tag_configure("muted", foreground="#94A3B8")
    return {"card": box, "text": text}


def _attach_menu(entry: ttk.Entry) -> None:
    """Добавляет полю ввода меню по правой кнопке мыши.

    Без контекстного меню вставить ключ из буфера привычным способом нельзя:
    остаётся только Ctrl+V, о котором пользователи не всегда знают.
    Заодно добавляем Ctrl+A («выделить всё») и Shift+Insert / Ctrl+Insert —
    привычные сочетания из мира Windows.

    Args:
        entry: Поле ввода, к которому привязывается меню.
    """
    menu = tk.Menu(entry, tearoff=0)
    menu.add_command(label="Вырезать", command=lambda: entry.event_generate("<<Cut>>"))
    menu.add_command(label="Копировать", command=lambda: entry.event_generate("<<Copy>>"))
    menu.add_command(label="Вставить", command=lambda: entry.event_generate("<<Paste>>"))
    menu.add_separator()
    menu.add_command(label="Выделить всё", command=lambda: entry.selection_range(0, "end"))

    def show(event: tk.Event) -> None:
        """Показывает меню в точке клика, предварительно поставив фокус в поле."""
        entry.focus_set()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def hotkey(event: tk.Event) -> str:
        """Ctrl+C/V/X/A по коду клавиши — работает и в русской раскладке.

        В Tk привязка <Control-v> срабатывает только с латинской раскладкой:
        при русской приходит keysym «м», и вставка молчит. Код клавиши
        (keycode) от раскладки не зависит: 65=A, 67=C, 86=V, 88=X.
        """
        code = getattr(event, "keycode", 0)
        if code == 86:
            entry.event_generate("<<Paste>>")
        elif code == 67:
            entry.event_generate("<<Copy>>")
        elif code == 88:
            entry.event_generate("<<Cut>>")
        elif code == 65:
            entry.selection_range(0, "end")
            entry.icursor("end")
        return "break"

    entry.bind("<Button-3>", show)
    entry.bind("<Control-KeyPress>", hotkey)
    entry.bind("<Control-Insert>", lambda _event: entry.event_generate("<<Copy>>"))
    entry.bind("<Shift-Insert>", lambda _event: entry.event_generate("<<Paste>>"))


def _field(parent: tk.Misc, row: int, title: str, var: tk.StringVar, show: str = "") -> ttk.Entry:
    """Добавляет в сетку подпись и поле ввода, возвращает поле."""
    tk.Label(
        parent,
        text=title,
        bg=theme.CARD,
        fg=theme.TEXT,
        font=theme.FONT,
        anchor="w",
    ).grid(row=row, column=0, sticky="w", pady=6)
    entry = ttk.Entry(parent, textvariable=var, show=show)
    entry.grid(row=row, column=1, sticky="ew", padx=(12, 8), pady=6)
    _attach_menu(entry)
    return entry


def settings_tab(parent: tk.Misc, app) -> dict[str, tk.Widget]:
    """Вкладка настроек: ключ, модель и адрес API.

    Args:
        parent: Книга вкладок.
        app: Окно приложения с переменными key_var, model_var, base_var.

    Returns:
        Словарь виджетов вкладки: сам фрейм и поля ввода.
    """
    box = tk.Frame(parent, background=theme.BG)

    access = card(box)
    access.pack(fill="x", pady=(12, 12))
    _label(access, "Доступ к LLM", font=theme.FONT_BOLD).pack(fill="x", padx=16, pady=(14, 8))
    grid = tk.Frame(access, background=theme.CARD)
    grid.pack(fill="x", padx=16)
    grid.columnconfigure(1, weight=1)

    key_entry = _field(grid, 0, "Ключ proxyapi.ru", app.key_var, show="*")
    key_toggle = ttk.Button(grid, text="Показать", command=app.on_toggle_key)
    key_toggle.grid(row=0, column=2, sticky="w")
    model_entry = _field(grid, 1, "Модель LLM", app.model_var)
    base_entry = _field(grid, 2, "Адрес API", app.base_var)

    row = tk.Frame(access, background=theme.CARD)
    row.pack(anchor="w", padx=16, pady=(12, 14))
    ttk.Button(
        row,
        text="Сохранить настройки",
        style="Accent.TButton",
        command=app.on_save_settings,
    ).pack(side="left")
    # Надпись об успехе живёт 3 секунды после нажатия (см. actions.save_settings)
    saved = _label(row, "", fg=theme.OK, font=theme.FONT_BOLD)
    saved.pack(side="left", padx=(12, 0))

    return {
        "frame": box,
        "key_entry": key_entry,
        "key_toggle": key_toggle,
        "model_entry": model_entry,
        "base_entry": base_entry,
        "saved_label": saved,
    }

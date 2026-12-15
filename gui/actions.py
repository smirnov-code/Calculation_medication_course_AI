"""Действия окна: выбор файла, настройки, запуск агента и открытие файлов."""

from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from gui import config, report, runner, theme

EXCEL_SUFFIXES = {".xlsx", ".xlsm"}


def choose_file(app) -> None:
    """Открывает диалог выбора Excel и передаёт путь в set_file."""
    initial = app.settings.last_folder or str(Path.home())
    path = filedialog.askopenfilename(
        parent=app.root,
        title="Выберите Excel-файл из кассы",
        initialdir=initial,
        filetypes=[("Excel", "*.xlsx *.xlsm"), ("Все файлы", "*.*")],
    )
    if path:
        set_file(app, Path(path))


def drop_file(app, event) -> None:
    """Берёт первый перетащенный файл: Windows отдаёт его в event.data."""
    try:
        items = app.root.tk.splitlist(event.data)
    except tk.TclError:
        items = [event.data]
    if items:
        set_file(app, Path(items[0]))


def set_file(app, path: Path) -> None:
    """Проверяет расширение, обновляет подпись и запоминает папку файла."""
    if not path.exists():
        messagebox.showerror("Файл не найден", str(path), parent=app.root)
        return
    if path.suffix.lower() not in EXCEL_SUFFIXES:
        messagebox.showwarning("Нужен Excel", "Поддерживаются файлы .xlsx и .xlsm.", parent=app.root)
        return
    app.selected_file = path
    app.settings.last_folder = str(path.parent)
    size_kb = max(path.stat().st_size // 1024, 1)
    app.widgets["selected"].configure(
        text=f"Выбран: {path.name}  •  {size_kb} КБ  •  {path.parent}",
        fg=theme.TEXT,
    )
    app.status_var.set(f"Выбран файл: {path.name}")
    app.append_log(f"Выбран файл: {path}", "muted")
    app.settings.save()


def save_settings(app, quiet: bool = False) -> bool:
    """Переносит поля окна в настройки и в .env агента и сервера.

    Args:
        app: Окно приложения с полями key_var, model_var, base_var.
        quiet: Не показывать сообщение об успехе (нужно при запуске расчёта).

    Returns:
        True, если настройки сохранены; False при отказе пользователя или ошибке.
    """
    key = app.key_var.get().strip()
    model = app.model_var.get().strip() or config.DEFAULT_MODEL
    base_url = app.base_var.get().strip() or config.DEFAULT_BASE_URL
    if not key:
        messagebox.showwarning("Нужен ключ", "Вставьте ключ proxyapi.ru на вкладке «Настройки».", parent=app.root)
        return False
    if not key.startswith("sk-"):
        question = "Ключ обычно начинается с «sk-». Сохранить как есть?"
        if not messagebox.askyesno("Необычный ключ", question, parent=app.root):
            return False

    app.settings.api_key = key
    app.settings.model = model
    app.settings.base_url = base_url
    try:
        app.settings.save()
        app.settings.sync_env()
    except OSError as error:
        messagebox.showerror("Не удалось сохранить", f"Проверьте права на запись: {error}", parent=app.root)
        return False

    if not quiet:
        app.status_var.set("Настройки сохранены")
        app.append_log("Настройки сохранены", "muted")
        app.flash_saved()
    return True


def toggle_key(app) -> None:
    """Показывает или скрывает ключ в поле ввода."""
    entry = app.widgets["key_entry"]
    hidden = bool(entry.cget("show"))
    entry.configure(show="" if hidden else "*")
    app.widgets["key_toggle"].configure(text="Скрыть" if hidden else "Показать")


def start_run(app) -> None:
    """Проверяет файл и настройки и запускает агента отдельным процессом."""
    if app.running:
        return
    if app.selected_file is None:
        messagebox.showwarning(
            "Файл не выбран",
            "Выберите Excel-файл кнопкой или перетащите его в окно.",
            parent=app.root,
        )
        return
    if not save_settings(app, quiet=True):
        return

    run = runner.AgentRun()
    try:
        run.start(app.selected_file)
    except (OSError, FileNotFoundError) as error:
        messagebox.showerror("Агент не запустился", str(error), parent=app.root)
        return

    app.active_run = run
    app.running = True
    app.stopped = False
    # Окно об ошибке показываем один раз на прогон: флаг сбрасывается здесь
    app.error_shown = False
    app.started_at = time.monotonic()
    app.widgets["start"].configure(state="disabled")
    app.widgets["stop"].configure(state="normal")
    app.widgets["open_result"].configure(state="disabled")
    app.widgets["progress"].start(12)
    app.status_var.set("Агент работает: ищу инструкции и считаю курс…")
    app.append_log(f"── Запуск {datetime.now():%H:%M:%S}: {app.selected_file.name}", "muted")
    app.reset_progress()
    app.begin_polling()


def stop_run(app) -> None:
    """Просит агента остановиться; итог придёт событием done."""
    if app.active_run is None or not app.running:
        return
    app.stopped = True
    app.append_log("Останавливаю агента…", "warn")
    app.active_run.stop()


def open_full_log(app) -> None:
    """Собирает сводный лог из всех журналов и открывает его для просмотра.

    Пользователь видит один файл, который можно переслать разработчику:
    журнал окна, журнал агента, stderr и журнал сервера ГРЛС.

    Args:
        app: Окно приложения.
    """
    try:
        target = report.build(app)
    except OSError as error:
        messagebox.showerror("Не удалось собрать лог", f"Проверьте права на запись: {error}", parent=app.root)
        return
    app.append_log(f"Сводный лог: {target}", "muted")
    try:
        os.startfile(str(target))
    except OSError as error:
        messagebox.showerror("Не удалось открыть лог", str(error), parent=app.root)


def open_path(app, target: str) -> None:
    """Открывает файл или папку средствами Windows."""
    if not target:
        messagebox.showinfo("Пока нечего открывать", "Сначала выполните расчёт.", parent=app.root)
        return
    path = Path(target)
    if not path.exists():
        messagebox.showwarning("Не найдено", f"Файл или папка не существует:\n{path}", parent=app.root)
        return
    try:
        os.startfile(str(path))
    except OSError as error:
        messagebox.showerror("Не удалось открыть", str(error), parent=app.root)

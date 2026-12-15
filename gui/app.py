"""Главное окно: вкладки «Расчёт» и «Настройки», журнал и запуск агента."""

from __future__ import annotations

import logging
import queue
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from gui import actions, config, errors, panels, runner, theme

log = logging.getLogger("gui")

# Заголовки счётчиков хода работы; ключи — виджеты из panels.run_bar
PROGRESS_TITLES = {
    "progress_found": "Найдено инструкций",
    "progress_courses": "Обработано позиций",
}


def _enable_high_dpi() -> None:
    """Включает чёткий рендер на экранах с масштабом Windows.

    Без этого Windows считает окно «тупой картинкой» и растягивает её,
    из-за чего шрифты выглядят мыльными. Вызывать до создания Tk.
    """
    import ctypes

    try:
        # 2 — per-monitor DPI awareness (Windows 8.1 и новее)
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # старые системы знают только базовый вызов
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _create_root() -> tuple[tk.Tk, bool, str | None]:
    """Создаёт окно с поддержкой перетаскивания файлов, если есть tkinterdnd2.

    Returns:
        Корневое окно, признак поддержки Drag & Drop и тип данных DND_FILES.
    """
    _enable_high_dpi()
    try:
        from tkinterdnd2 import DND_FILES, TkinterDnD

        return TkinterDnD.Tk(), True, DND_FILES
    except Exception:  # библиотека необязательна: остаётся кнопка выбора файла
        return tk.Tk(), False, None


def _init_logging() -> Path:
    """Настраивает журнал GUI в logs/gui_<дата>_<время>.log.

    Returns:
        Путь к файлу журнала этого запуска окна.
    """
    config.GUI_LOGS.mkdir(parents=True, exist_ok=True)
    path = config.GUI_LOGS / f"gui_{datetime.now():%Y-%m-%d_%H-%M-%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
        handlers=[logging.FileHandler(path, encoding="utf-8")],
        force=True,
    )
    return path


class App:
    """Окно GUI: хранит настройки, выбранный файл и текущий запуск агента."""

    def __init__(self) -> None:
        self.root, self.dnd_enabled, self.dnd_files = _create_root()
        self.settings = config.Settings.load()
        self.log_file = _init_logging()

        self.root.title("Расчёт курса лекарств")
        self.root.configure(bg=theme.BG)
        # Масштаб Windows: шрифты остаются чёткими, размеры окна растут вместе с ними
        dpi = self.root.winfo_fpixels("1i")
        self.root.tk.call("tk", "scaling", dpi / 72.0)
        scale = dpi / 96.0
        self.root.geometry(f"{int(980 * scale)}x{int(740 * scale)}")
        self.root.minsize(int(860 * scale), int(640 * scale))
        theme.setup(self.root)

        self.selected_file: Path | None = None
        self.active_run: runner.AgentRun | None = None
        self.running = False
        self.stopped = False
        # Признак того, что окно об ошибке этого прогона уже показано
        self.error_shown = False
        self.started_at = 0.0
        self.last_log_path = ""
        self.status_var = tk.StringVar(value="Готов к работе")
        self.key_var = tk.StringVar(value=self.settings.api_key)
        self.model_var = tk.StringVar(value=self.settings.model)
        self.base_var = tk.StringVar(value=self.settings.base_url)
        # Идентификатор таймера надписи «Настройки сохранены» (гаснет через 3 с)
        self._saved_timer: str | None = None

        self.widgets: dict[str, tk.Widget] = {}
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.append_log(f"Окно запущено. Журнал GUI: {self.log_file}", "muted")
        log.info("GUI запущен, лог: %s", self.log_file)

    def _build(self) -> None:
        """Собирает шапку, вкладки и панели окна."""
        header = tk.Frame(self.root, background=theme.BG)
        header.pack(fill="x", padx=18, pady=(16, 8))
        tk.Label(
            header,
            text="Расчёт курса лекарств",
            bg=theme.BG,
            fg=theme.TEXT,
            font=theme.FONT_TITLE,
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            header,
            text="Максимальный обычный расход: за сколько дней закончится упаковка",
            bg=theme.BG,
            fg=theme.MUTED,
            font=theme.FONT_SMALL,
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Внешняя рамка вокруг вкладок и содержимого: тёмный фон контейнера
        # выглядывает по краям на 2 px. Бордюр самого блокнота скрыт в теме.
        outline = tk.Frame(self.root, background=theme.FRAME)
        outline.pack(fill="both", expand=True, padx=18, pady=(4, 16))
        notebook = ttk.Notebook(outline)
        notebook.pack(fill="both", expand=True, padx=2, pady=2)

        calc = tk.Frame(notebook, background=theme.BG)
        file_card = panels.file_card(calc, self)
        file_card["card"].pack(fill="x", pady=(12, 10))
        self.widgets.update(file_card)
        bar = panels.run_bar(calc, self)
        bar["bar"].pack(fill="x", pady=(0, 10))
        self.widgets.update(bar)
        log_card = panels.log_card(calc, self)
        log_card["card"].pack(fill="both", expand=True)
        self.widgets.update(log_card)

        settings = panels.settings_tab(notebook, self)
        self.widgets.update(settings)

        notebook.add(calc, text=" Расчёт ")
        notebook.add(settings["frame"], text=" Настройки ")
        # После переключения вкладки снимаем клавиатурный фокус с блокнота,
        # чтобы вокруг надписи вкладки не висела пунктирная рамка
        notebook.bind("<<NotebookTabChanged>>", lambda _event: self.root.focus_set())

    def flash_saved(self) -> None:
        """Показывает «Настройки сохранены» рядом с кнопкой и гасит через 3 секунды."""
        label = self.widgets.get("saved_label")
        if label is None:
            return
        label.configure(text="Настройки сохранены")
        if self._saved_timer is not None:
            self.root.after_cancel(self._saved_timer)
        self._saved_timer = self.root.after(3000, self._clear_saved)

    def _clear_saved(self) -> None:
        """Убирает надпись об успешном сохранении настроек."""
        label = self.widgets.get("saved_label")
        if label is not None:
            label.configure(text="")
        self._saved_timer = None

    def reset_progress(self) -> None:
        """Сбрасывает счётчики хода работы перед новым запуском."""
        for key, title in PROGRESS_TITLES.items():
            widget = self.widgets.get(key)
            if widget is not None:
                widget.configure(text=f"{title}: —")

    def _show_progress(self, payload: str) -> None:
        """Обновляет счётчик по маркеру агента «@@PROGRESS@@ <этап> <сделано> <всего>».

        Этапы: «found» — найдено инструкций, «courses» — обработано позиций.
        Некорректные строки молча пропускаем: прогресс не должен ломать прогон.
        """
        parts = payload.split()
        if len(parts) != 3:
            return
        stage, done, total = parts
        key = {"found": "progress_found", "courses": "progress_courses"}.get(stage)
        widget = self.widgets.get(key) if key else None
        if widget is None:
            return
        widget.configure(text=f"{PROGRESS_TITLES[key]}: {done} из {total}")

    # --- кнопки окна: передают управление действиям из gui/actions.py ---

    def on_choose_file(self) -> None:
        """Открывает диалог выбора Excel."""
        actions.choose_file(self)

    def on_drop(self, event) -> None:
        """Обрабатывает перетащенный в окно файл."""
        actions.drop_file(self, event)

    def on_save_settings(self) -> bool:
        """Сохраняет настройки и переносит ключ в .env."""
        return actions.save_settings(self)

    def on_toggle_key(self) -> None:
        """Показывает или скрывает ключ."""
        actions.toggle_key(self)

    def on_start(self) -> None:
        """Запускает расчёт."""
        actions.start_run(self)

    def on_stop(self) -> None:
        """Останавливает расчёт."""
        actions.stop_run(self)

    def on_open_result(self) -> None:
        """Открывает последний сохранённый файл результата."""
        path = self.active_run.result_path if self.active_run else ""
        actions.open_path(self, path)

    def on_open_results(self) -> None:
        """Открывает папку с результатами агента."""
        actions.open_path(self, str(config.AGENT_RESULTS))

    def on_open_log(self) -> None:
        """Собирает сводный лог (все журналы последнего запуска) и открывает его."""
        actions.open_full_log(self)

    # --- журнал и обработка событий агента ---

    def append_log(self, text: str, tag: str = "") -> None:
        """Добавляет строку в журнал окна с необязательным цветом."""
        widget = self.widgets.get("text")
        if widget is None:
            return
        widget.configure(state="normal")
        widget.insert("end", text.rstrip() + "\n", (tag,) if tag else ())
        widget.see("end")
        widget.configure(state="disabled")

    def begin_polling(self) -> None:
        """Запускает таймер разбора событий агента."""
        self.root.after(120, self._poll)

    def _poll(self) -> None:
        """Переносит события процесса в журнал, пока агент работает."""
        run = self.active_run
        if run is None:
            return
        while True:
            try:
                event = run.events.get_nowait()
            except queue.Empty:
                break
            self._handle(event)
        if self.running:
            self.root.after(120, self._poll)

    def _handle(self, event: runner.RunEvent) -> None:
        """Обрабатывает одно событие запуска."""
        if event.kind == "line":
            self.append_log(event.text, self._tag_for(event.text))
        elif event.kind == "log":
            self.last_log_path = event.text
            self.append_log(f"Лог агента: {event.text}", "muted")
        elif event.kind == "result":
            log.info("Результат: %s", event.text)
            self.widgets["open_result"].configure(state="normal")
            self.append_log(f"Результат сохранён: {event.text}", "ok")
        elif event.kind == "error":
            # Дублируем в журнал окна: по нему потом видно, что именно сломалось
            log.error("Агент: %s", event.text)
            self.append_log(f"ОШИБКА: {event.text}", "err")
            self.show_error(event.text)
        elif event.kind == "progress":
            self._show_progress(event.text)
        elif event.kind == "done":
            self._finish(event.text)

    def show_error(self, text: str) -> None:
        """Показывает понятное окно об ошибке — один раз на прогон.

        Технический текст ошибки переводится в объяснение (gui/errors.py):
        что случилось и что делать. Повторные ошибки того же прогона
        остаются только в журнале, чтобы не закрывать окно пачкой сообщений.

        Args:
            text: Текст ошибки из маркера `@@ERROR@@`.
        """
        if self.error_shown:
            return
        self.error_shown = True
        title, body = errors.explain(text)
        messagebox.showerror(title, body, parent=self.root)

    @staticmethod
    def _tag_for(line: str) -> str:
        """Подбирает цвет строки журнала по уровню логирования."""
        if "ERROR" in line or "ОШИБКА" in line or "Traceback" in line:
            return "err"
        if "WARNING" in line:
            return "warn"
        if "Результат сохранён" in line or "готово" in line.lower():
            return "ok"
        return ""

    def _finish(self, code: str) -> None:
        """Возвращает окно в спокойное состояние после завершения агента."""
        self.running = False
        elapsed = time.monotonic() - self.started_at
        log.info("Агент завершён: код %s, %.0f с, остановлен пользователем: %s", code, elapsed, self.stopped)
        self.widgets["progress"].stop()
        self.widgets["start"].configure(state="normal")
        self.widgets["stop"].configure(state="disabled")
        result = self.active_run.result_path if self.active_run else ""
        if self.stopped:
            self.status_var.set("Остановлено пользователем")
            self.append_log("Расчёт остановлен пользователем.", "warn")
            return
        if code == "0" and result:
            self.status_var.set(f"Готово за {elapsed:.0f} с: {Path(result).name}")
            self.append_log(f"Расчёт завершён за {elapsed:.0f} с.", "ok")
        elif code == "0":
            self.status_var.set("Готово, но путь результата не передан")
            self.append_log("Агент завершил работу без пути к результату.", "warn")
        else:
            self.status_var.set(f"Агент завершился с кодом {code}")
            self.append_log(f"Агент завершился с кодом {code}. Подробности выше.", "err")
            # Агент мог упасть и без маркера @@ERROR@@: окно всё равно объяснит, что делать
            self.show_error(f"Агент завершился с кодом {code}. Подробности в журнале агента.")

    def on_close(self) -> None:
        """Спрашивает подтверждение, если агент ещё работает, и закрывает окно."""
        if self.running:
            if not messagebox.askyesno("Агент работает", "Остановить расчёт и закрыть окно?", parent=self.root):
                return
            self.on_stop()
        self.root.destroy()


def run() -> None:
    """Создаёт окно и запускает цикл событий tkinter."""
    app = App()
    app.root.mainloop()

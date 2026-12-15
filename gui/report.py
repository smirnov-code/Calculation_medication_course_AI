"""Сводный лог: один файл со всеми журналами — его удобно переслать разработчику.

Кнопка «Открыть лог» в окне собирает: журнал окна, журнал агента, stderr
сервера ГРЛС и журнал сервера за последний запуск. Ключ API в файл не
попадает — только пометка, задан он или нет.
"""

from __future__ import annotations

import platform
from datetime import datetime
from pathlib import Path

from gui import config

# Разделитель разделов сводки
SECTION = "=" * 78

# Сколько символов из одного файла включать в сводку (защита от гигантских логов)
MAX_CHARS = 200_000


def _latest(folder: Path, pattern: str) -> Path | None:
    """Возвращает самый свежий файл по маске или None, если файлов нет.

    Args:
        folder: Папка поиска.
        pattern: Маска имени, например «agent_*.log».

    Returns:
        Путь к самому свежему файлу или None.
    """
    if not folder.exists():
        return None
    files = sorted(folder.glob(pattern), key=lambda path: path.stat().st_mtime, reverse=True)
    return files[0] if files else None


def _read(path: Path | None) -> str:
    """Читает текстовый файл для сводки, не падая на ошибках.

    Args:
        path: Файл журнала или None.

    Returns:
        Текст файла (последние MAX_CHARS символов) или пояснение, почему пусто.
    """
    if path is None:
        return "файла нет"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        return f"не удалось прочитать: {error}"
    return text[-MAX_CHARS:]


def _header(app) -> str:
    """Собирает шапку сводки: где запущено, что выбрано, чем задан доступ к LLM.

    Args:
        app: Окно приложения.

    Returns:
        Многострочный текст шапки.
    """
    lines = [
        f"Сводный лог от {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Система: {platform.platform()}",
        f"Папка программы: {config.PROJECT_ROOT}",
        f"Папка данных: {config.APP_DIR}",
        f"Выбранный файл: {app.selected_file or 'не выбран'}",
        f"Модель: {app.model_var.get().strip() or config.DEFAULT_MODEL}",
        f"Адрес API: {app.base_var.get().strip() or config.DEFAULT_BASE_URL}",
        f"Ключ задан: {'да' if app.key_var.get().strip() else 'нет'}",
    ]
    return "\n".join(lines)


def build(app) -> Path:
    """Собирает сводный файл со всеми журналами последнего запуска.

    Args:
        app: Окно приложения (пути к журналам и выбранный файл).

    Returns:
        Путь к созданному файлу сводного лога.
    """
    logs_dir = config.GUI_LOGS
    logs_dir.mkdir(parents=True, exist_ok=True)
    target = logs_dir / f"Полный лог {datetime.now():%Y-%m-%d_%H-%M-%S}.txt"

    gui_log = Path(app.log_file) if app.log_file else _latest(config.GUI_LOGS, "gui_*.log")
    agent_log = Path(app.last_log_path) if app.last_log_path else _latest(config.AGENT_LOGS, "agent_*.log")
    server_err = config.AGENT_LOGS / "mcp_grls_server_stderr.log"
    grls_log = _latest(config.GRLS_DIR / "results" / "logs", "grls_*.log")

    parts = [
        _header(app),
        "",
        SECTION,
        f"ЖУРНАЛ ОКНА: {gui_log}",
        SECTION,
        _read(gui_log),
        "",
        SECTION,
        f"ЖУРНАЛ АГЕНТА: {agent_log}",
        SECTION,
        _read(agent_log),
        "",
        SECTION,
        f"STDERR СЕРВЕРА ГРЛС: {server_err}",
        SECTION,
        _read(server_err),
        "",
        SECTION,
        f"ЖУРНАЛ СЕРВЕРА ГРЛС: {grls_log}",
        SECTION,
        _read(grls_log),
    ]
    target.write_text("\n".join(parts), encoding="utf-8")
    return target

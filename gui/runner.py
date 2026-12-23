"""Запуск агента отдельным процессом: вывод построчно уходит в окно.

GUI не импортирует pandas и fastmcp: он запускает мост gui/agent_runner.py
интерпретатором .venv из корня проекта (единое окружение разработки, ROOT-004).
Сам MCP-сервер агент поднимает внутри себя (mcp_client.py), поэтому окну
не нужно следить за ним отдельно.
"""

from __future__ import annotations

import os
import queue
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

from gui import config

# Маркеры, которые печатает gui/agent_runner.py: по ним окно узнаёт итог и лог
MARK_RESULT = "@@RESULT@@"
MARK_LOG = "@@LOG@@"
MARK_ERROR = "@@ERROR@@"
MARK_DONE = "@@DONE@@"
# Прогресс работы: «@@PROGRESS@@ <этап> <сделано> <всего>» (found / courses)
MARK_PROGRESS = "@@PROGRESS@@"

# Не показывать консольное окно и не давать Ctrl+C в консоли GUI влиять на агента
_NO_WINDOW = 0x08000000
_NEW_GROUP = 0x00000200


@dataclass
class RunEvent:
    """Событие запуска: строка журнала, путь к логу, результат или код выхода."""

    kind: str
    text: str = ""


class AgentRun:
    """Один запуск агента: старт процесса, чтение вывода в фоне, остановка."""

    def __init__(self) -> None:
        self.events: queue.Queue[RunEvent] = queue.Queue()
        self.log_path: str = ""
        self.result_path: str = ""
        self._proc: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None

    def is_running(self) -> bool:
        """True, пока процесс агента жив."""
        return self._proc is not None and self._proc.poll() is None

    def _command(self, excel: Path) -> tuple[list[str], Path]:
        """Выбирает, чем запускать агента: собранным exe или интерпретатором .venv.

        Args:
            excel: Путь к Excel-файлу, который нужно разметить.

        Returns:
            Команду запуска и рабочую папку процесса.

        Raises:
            FileNotFoundError: Если нет ни agent_runner.exe, ни интерпретатора .venv.
        """
        # Собранная программа: рядом с GUI.exe лежит папка agent_runner с exe
        if config.AGENT_RUNNER_EXE.exists():
            return (
                [str(config.AGENT_RUNNER_EXE), "--file", str(excel)],
                config.AGENT_RUNNER_EXE.parent,
            )
        if not config.DEV_PYTHON.exists():
            raise FileNotFoundError(
                f"Не найден ни {config.AGENT_RUNNER_EXE}, ни интерпретатор "
                f"{config.DEV_PYTHON}"
            )
        if not config.AGENT_RUNNER.exists():
            raise FileNotFoundError(f"Не найден мост GUI: {config.AGENT_RUNNER}")
        return (
            [str(config.DEV_PYTHON), str(config.AGENT_RUNNER), "--file", str(excel)],
            config.AGENT_DIR,
        )

    def start(self, excel: Path) -> None:
        """Запускает агента отдельным процессом: собранным exe или из исходников.

        Args:
            excel: Путь к Excel-файлу, который нужно разметить.

        Raises:
            FileNotFoundError: Если не найдено окружение агента или мост GUI.
        """
        command, work_dir = self._command(excel)

        env = {
            **os.environ,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
            # UTF-8 mode (PEP 540): без него exe-процессы пишут диагностику
            # в системной кодировке (cp866) и в журналах появляются «?»
            "PYTHONUTF8": "1",
            # Агент и сервер внутри exe берут отсюда папки .env, logs и results;
            # в собранной программе это папка bin рядом с exe
            config.HOME_ENV: str(config.APP_DIR),
        }
        self._proc = subprocess.Popen(
            command,
            cwd=str(work_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=_NO_WINDOW | _NEW_GROUP,
        )
        self._thread = threading.Thread(target=self._read, name="agent-run", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Останавливает агента вместе с дочерним процессом MCP-сервера."""
        proc = self._proc
        if proc is None or proc.poll() is not None:
            return
        try:
            # /T — убить всё дерево процессов, иначе сервер ГРЛС останется висеть
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                creationflags=_NO_WINDOW,
                check=False,
            )
        except OSError:
            proc.terminate()

    def _read(self) -> None:
        """Читает stdout процесса и раскладывает строки по событиям для окна."""
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        for raw in proc.stdout:
            line = raw.rstrip("\r\n")
            if not line:
                continue
            if line.startswith(MARK_RESULT):
                self.result_path = line[len(MARK_RESULT):].strip()
                self.events.put(RunEvent("result", self.result_path))
            elif line.startswith(MARK_LOG):
                self.log_path = line[len(MARK_LOG):].strip()
                self.events.put(RunEvent("log", self.log_path))
            elif line.startswith(MARK_ERROR):
                self.events.put(RunEvent("error", line[len(MARK_ERROR):].strip()))
            elif line.startswith(MARK_PROGRESS):
                self.events.put(RunEvent("progress", line[len(MARK_PROGRESS):].strip()))
            elif line.startswith(MARK_DONE):
                continue
            else:
                self.events.put(RunEvent("line", line))
        code = proc.wait()
        self.events.put(RunEvent("done", str(code)))

"""Настройки GUI: config/settings.json и запись ключа в .env агента и сервера.

Агент и сервер ГРЛС читают ключ каждый из своего файла .env, причём на старте
процесса. Поэтому GUI хранит настройки у себя, а перед запуском переносит ключ,
модель и адрес API в оба .env, не затирая остальные строки.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


def _project_root() -> Path:
    """Возвращает корень проекта: папку рядом с exe или уровень выше пакета gui."""
    if getattr(sys, "frozen", False):
        # В сборке рядом с exe лежит папка bin со всеми внутренними файлами
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = _project_root()


def _app_dir() -> Path:
    """Папка со служебными файлами программы.

    В собранной программе всё внутреннее лежит в папке bin рядом с exe:
    в корневой папке остаются только сама программа и инструкция, чтобы
    заказчика не путали четыре непонятные папки. При запуске из исходников
    структура прежняя — корень проекта.

    Returns:
        Папка, от которой строятся пути данных, настроек и журналов.
    """
    if getattr(sys, "frozen", False):
        return PROJECT_ROOT / "bin"
    return PROJECT_ROOT


APP_DIR = _app_dir()
AGENT_DIR = APP_DIR / "agent"
# Единое окружение разработки — .venv в корне проекта (ROOT-004): им окно
# запускает мост gui\agent_runner.py, если рядом нет собранного agent_runner.exe.
# В собранной программе этот путь не используется: там сначала берётся exe.
DEV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
AGENT_RUNNER = PROJECT_ROOT / "gui" / "agent_runner.py"
# Собранная программа: мост расчёта — exe в папке bin рядом с программой
AGENT_RUNNER_EXE = APP_DIR / "agent_runner" / "agent_runner.exe"
# Общий корень данных для агента и сервера внутри exe: они читают эту переменную
# и складывают .env, журналы и результаты рядом с программой, а не во временной папке
HOME_ENV = "CRM_HOME"
AGENT_RESULTS = AGENT_DIR / "results"
AGENT_LOGS = AGENT_DIR / "logs"
GRLS_DIR = APP_DIR / "mcps" / "mcp_grls"
GRLS_SERVER = GRLS_DIR / "server.py"
CONFIG_PATH = APP_DIR / "config" / "settings.json"
GUI_LOGS = APP_DIR / "logs"

# Оба файла .env: агент считает курс, сервер ищет названия и инструкции
ENV_FILES = (AGENT_DIR / ".env", GRLS_DIR / ".env")

DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEFAULT_BASE_URL = "https://api.proxyapi.ru/v1"


def read_env(path: Path) -> dict[str, str]:
    """Читает простой .env в словарь, пропуская комментарии и пустые строки.

    Args:
        path: Путь к файлу .env.

    Returns:
        Словарь KEY -> VALUE; пустой, если файла нет.
    """
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def write_env(path: Path, values: dict[str, str]) -> None:
    """Обновляет в .env только переданные ключи, сохраняя комментарии и прочее.

    Args:
        path: Путь к файлу .env; при отсутствии файл создаётся.
        values: Пары KEY -> VALUE, которые нужно записать.
    """
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    pending = dict(values)
    result: list[str] = []
    for raw in lines:
        line = raw.strip()
        key = ""
        if line and not line.startswith("#") and "=" in line:
            key = line.partition("=")[0].strip()
        if key and key in pending:
            result.append(f"{key}={pending.pop(key)}")
        else:
            result.append(raw)
    for key, value in pending.items():
        result.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(result) + "\n", encoding="utf-8")


@dataclass
class Settings:
    """Пользовательские настройки окна."""

    api_key: str = ""
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    last_folder: str = ""

    @classmethod
    def load(cls) -> "Settings":
        """Читает config/settings.json; при первом запуске берёт значения из agent/.env.

        Returns:
            Настройки с ключом, моделью и адресом API.
        """
        # В релизной сборке ключ из папки агента не подтягиваем:
        # в exe попадает только config/settings.json рядом с программой
        env = {} if getattr(sys, "frozen", False) else read_env(AGENT_DIR / ".env")
        data: dict = {}
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
        return cls(
            api_key=str(data.get("api_key") or env.get("PROXYAPI_KEY", "")),
            model=str(data.get("model") or env.get("LLM_MODEL", DEFAULT_MODEL)),
            base_url=str(data.get("base_url") or env.get("LLM_BASE_URL", DEFAULT_BASE_URL)),
            last_folder=str(data.get("last_folder") or ""),
        )

    def save(self) -> None:
        """Пишет настройки в config/settings.json (включая ключ — только локально)."""
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(asdict(self), ensure_ascii=False, indent=2)
        CONFIG_PATH.write_text(text + "\n", encoding="utf-8")

    def sync_env(self) -> None:
        """Переносит ключ, модель и адрес API в .env агента и сервера ГРЛС."""
        values = {
            "PROXYAPI_KEY": self.api_key,
            "LLM_MODEL": self.model,
            "LLM_BASE_URL": self.base_url,
        }
        for path in ENV_FILES:
            write_env(path, values)

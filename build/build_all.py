"""Сборка программы в один каталог: GUI.exe + агент + MCP-сервер ГРЛС.

Почему три exe, а не один: в agent/ и mcps/mcp_grls/ есть одноимённые модули
верхнего уровня (app_log.py, settings.py, paths.py) с плоскими импортами
(`from app_log import setup`). PyInstaller не может положить их в один бандл,
не переименовывая код модулей. Поэтому каждый блок собирается своим exe,
а пользователь запускает один GUI.exe — окно само вызывает остальные.

Что получается в release/<папка>:

    Расчёт курса лекарств.exe        программа (onefile, без консоли)
    Инструкция к программе.txt       как пользоваться
    bin\\agent_runner\\...exe          расчёт (pandas, fastmcp, pymupdf)
    bin\\mcp_grls_server\\...exe        сервер ГРЛС (stdio MCP)
    bin\\agent\\, bin\\mcps\\mcp_grls\\   .env, logs, results (создаются при работе)

Запуск из корня проекта:

    python build\\build_all.py                 # окружение + зависимости + сборка
    python build\\build_all.py --skip-install  # только пересобрать exe
    python build\\build_all.py --target gui     # только окно
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"
REQUIREMENTS = BUILD_DIR / "requirements-build.txt"
# Всё сборочное — внутри build/: окружение, промежуточная сборка, release
VENV_DIR = BUILD_DIR / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
DIST_DIR = BUILD_DIR / "dist"
RELEASE_DIR = BUILD_DIR / "release"
APP_FOLDER = "Расчёт курса лекарств"
# Имя основного exe: пользователь запускает его двойным щелчком
GUI_EXE_NAME = "Расчёт курса лекарств"
# Инструкция для пользователя лежит рядом с программой
READ_ME_NAME = "Инструкция к программе.txt"

# Сборочные задания: имя задания -> spec-файл в папке build/
TARGETS: dict[str, str] = {
    "gui": "gui.spec",
    "agent": "agent_runner.spec",
    "grls": "mcp_grls_server.spec",
}

ENV_EXAMPLE = """# Ключ и модель для proxyapi.ru.
# Файл .env окно создаёт само при сохранении настроек; это образец.
PROXYAPI_KEY=
LLM_MODEL=deepseek/deepseek-v4.1-flash-1017
LLM_BASE_URL=https://api.proxyapi.ru/v1
"""

READ_ME = """Расчёт курса лекарств — как пользоваться
========================================

1. Запустите «Расчёт курса лекарств.exe» (двойной щелчок).
2. Вкладка «Настройки»: вставьте ключ proxyapi.ru (правая кнопка мыши
   в поле → «Вставить» или Ctrl+V), проверьте модель и адрес API,
   нажмите «Сохранить настройки».
3. Вкладка «Расчёт»: выберите Excel-файл кнопкой или перетащите его в окно.
   Нужны колонки: тип (отс/рх/бад), название препарата и производитель.
4. Нажмите «Рассчитать»: ход работы виден в окне, готовый файл откроется
   кнопкой «Открыть результат».

Если что-то пошло не так
------------------------
Нажмите «Открыть лог» в окне: программа соберёт один файл со всеми журналами
(окно, расчёт, сервер) и откроет его. Этот файл можно переслать разработчику —
ключ в него не попадает.

Папка bin — внутренние файлы программы
--------------------------------------
Раздел bin трогать не нужно: там лежат сам расчёт, сервер поиска инструкций
и служебные журналы.

Где искать готовые файлы
------------------------
bin\\agent\\results                      — результаты расчётов
bin\\agent\\logs                         — журналы работы
bin\\mcps\\mcp_grls\\results\\instructions — скачанные инструкции (PDF)

Про ключ
--------
Ключ хранится только на этом компьютере: bin\\config\\settings.json,
а также bin\\agent\\.env и bin\\mcps\\mcp_grls\\.env. Никому не отправляйте
эти файлы — в них ваш ключ.
"""

def run(command: list[str], title: str) -> None:
    """Запускает команду, показывает её пользователю и падает при ошибке.

    Args:
        command: Команда и её аргументы.
        title: Человеческое описание шага для вывода в консоль.

    Raises:
        SystemExit: Если команда завершилась с ненулевым кодом.
    """
    print(f"\n== {title}")
    print("   " + " ".join(command))
    started = time.time()
    result = subprocess.run(command, cwd=str(ROOT))
    if result.returncode != 0:
        raise SystemExit(f"Шаг не удался ({result.returncode}): {title}")
    print(f"   готово за {time.time() - started:.1f} с")


def find_base_python(explicit: str | None) -> str:
    """Возвращает интерпретатор, которым создаётся сборочное окружение.

    Args:
        explicit: Путь из аргумента --python, если пользователь его указал.

    Returns:
        Путь к существующему python.exe.
    """
    candidates = [explicit] if explicit else []
    candidates += [r"C:\Python_3.13.17\python.exe", sys.executable]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise SystemExit("Не найден Python для создания .venv-build: укажите --python")


def ensure_venv(base_python: str) -> Path:
    """Создаёт .venv-build, если его ещё нет, и возвращает python из него.

    Args:
        base_python: Интерпретатор, из которого создаётся окружение.

    Returns:
        Путь к python.exe сборочного окружения.
    """
    if not VENV_PYTHON.exists():
        run([base_python, "-m", "venv", str(VENV_DIR)], "Создаю окружение build\\.venv")
    return VENV_PYTHON


def install_requirements(venv_python: Path) -> None:
    """Ставит в сборочное окружение PyInstaller и библиотеки всех блоков.

    Args:
        venv_python: Интерпретатор сборочного окружения.
    """
    run([str(venv_python), "-m", "pip", "install", "--upgrade", "pip"], "Обновляю pip")
    run(
        [str(venv_python), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
        "Ставлю зависимости сборки (pandas, fastmcp, pymupdf и другие)",
    )


def clean_output() -> None:
    """Удаляет прошлые результаты сборки, чтобы не смешивать старые файлы."""
    for folder in (DIST_DIR, BUILD_DIR / "work"):
        if folder.exists():
            print(f"   чищу {folder}")
            shutil.rmtree(folder, ignore_errors=True)


def build_target(venv_python: Path, target: str) -> None:
    """Собирает один exe по его spec-файлу.

    Args:
        venv_python: Интерпретатор сборочного окружения с PyInstaller.
        target: Ключ из TARGETS (gui, agent, grls).
    """
    spec = BUILD_DIR / TARGETS[target]
    run(
        [
            str(venv_python),
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--distpath",
            str(DIST_DIR),
            "--workpath",
            str(BUILD_DIR / "work"),
            str(spec),
        ],
        f"Собираю {target} ({spec.name})",
    )


def copy_tree(source: Path, destination: Path) -> None:
    """Копирует папку целиком, заменяя прежнее содержимое.

    Args:
        source: Откуда копировать.
        destination: Куда копировать.
    """
    if not source.exists():
        raise SystemExit(f"Нет результата сборки: {source}")
    if destination.exists():
        shutil.rmtree(destination, ignore_errors=True)
    shutil.copytree(source, destination)


def make_release() -> Path:
    """Собирает готовую папку программы рядом с exe-файлами.

    Returns:
        Путь к папке релиза.
    """
    folder = RELEASE_DIR / APP_FOLDER
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)

    gui_exe = DIST_DIR / f"{GUI_EXE_NAME}.exe"
    if not gui_exe.exists():
        raise SystemExit(f"{gui_exe.name} не собран: сначала выполните --target gui")
    shutil.copy2(gui_exe, folder / gui_exe.name)

    # Всё внутреннее — в папку bin: в корне остаются только программа и инструкция
    bin_dir = folder / "bin"
    copy_tree(DIST_DIR / "agent_runner", bin_dir / "agent_runner")
    copy_tree(DIST_DIR / "mcp_grls_server", bin_dir / "mcp_grls_server")

    agent_folder = bin_dir / "agent"
    agent_folder.mkdir(parents=True)
    (agent_folder / ".env.example").write_text(ENV_EXAMPLE, encoding="utf-8")
    grls_folder = bin_dir / "mcps" / "mcp_grls"
    grls_folder.mkdir(parents=True)
    (grls_folder / ".env.example").write_text(ENV_EXAMPLE, encoding="utf-8")
    (folder / READ_ME_NAME).write_text(READ_ME, encoding="utf-8")
    return folder


def folder_size(folder: Path) -> float:
    """Считает размер папки в мегабайтах.

    Args:
        folder: Папка, размер которой нужен.

    Returns:
        Размер в МБ с одним знаком после запятой.
    """
    total = sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())
    return total / (1024 * 1024)


def main() -> int:
    """Выполняет полный цикл сборки и печатает итог.

    Returns:
        Код возврата: 0 при успехе.
    """
    parser = argparse.ArgumentParser(description="Сборка программы расчёта курса лекарств.")
    parser.add_argument("--python", help="Интерпретатор для создания .venv-build")
    parser.add_argument("--skip-install", action="store_true", help="Не ставить зависимости")
    parser.add_argument("--keep", action="store_true", help="Не чистить прошлые сборки")
    parser.add_argument(
        "--target",
        choices=["all", *TARGETS],
        default="all",
        help="Что собирать: all (по умолчанию) или один блок",
    )
    args = parser.parse_args()

    base_python = find_base_python(args.python)
    venv_python = ensure_venv(base_python)
    if not args.skip_install:
        install_requirements(venv_python)
    if not args.keep:
        clean_output()

    targets = list(TARGETS) if args.target == "all" else [args.target]
    for target in targets:
        build_target(venv_python, target)

    if set(targets) == set(TARGETS):
        folder = make_release()
        print(f"\nГотово. Папка программы: {folder}")
        print(f"Размер: {folder_size(folder):.1f} МБ. Запуск: {GUI_EXE_NAME}.exe")
    else:
        print(f"\nГотово. Собрано: {', '.join(targets)} (папка {DIST_DIR})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

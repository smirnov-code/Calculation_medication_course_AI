# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: agent_runner.exe — мост GUI → агент, всё тяжёлое внутри.

Собирается из gui/agent_runner.py, но с путями к модулям агента: сам агент
(agent/*.py) попадает внутрь exe, поэтому рядом с программой его исходники
не нужны. Окно запускает этот exe как обычный процесс и читает stdout.

Запуск сборки (из корня проекта):

    .venv-build\\Scripts\\python.exe -m PyInstaller --noconfirm --clean ^
        --distpath dist --workpath build/work build/agent_runner.spec
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
AGENT = ROOT / "agent"

# Модули агента импортируются внутри main() (после правки sys.path),
# поэтому перечисляем их явно — иначе PyInstaller их не увидит
AGENT_MODULES = [
    "app_log",
    "excel_processor",
    "excel_styles",
    "llm_course",
    "pdf_text",
    "mcp_client",
]

datas: list = []
binaries: list = []
hidden: list = list(AGENT_MODULES)

# У fastmcp динамические импорты транспортов: забираем пакет целиком
fastmcp_datas, fastmcp_binaries, fastmcp_hidden = collect_all("fastmcp")
datas += fastmcp_datas
binaries += fastmcp_binaries
hidden += fastmcp_hidden

# MCP-SDK: подмодуль mcp.cli при импорте завершает процесс (sys.exit),
# поэтому его исключаем, а остальные части пакета собираем точечно
hidden += collect_submodules("mcp", filter=lambda name: not name.startswith("mcp.cli"))
datas += collect_data_files("mcp")

analysis = Analysis(
    [str(ROOT / "gui" / "agent_runner.py")],
    pathex=[str(ROOT), str(AGENT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    # Окно (tkinter) живёт в GUI.exe; агенту оно не нужно
    excludes=["tkinter", "tkinterdnd2", "_tkinter"],
    noarchive=False,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="agent_runner",
    debug=False,
    strip=False,
    upx=False,
    # Консоль не показывается (окно запускает процесс скрыто), но stdout
    # остаётся рабочим каналом: без console-сборки журнал в окно не придёт
    console=True,
)

collection = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="agent_runner",
)

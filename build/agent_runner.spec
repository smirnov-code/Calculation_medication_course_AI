# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: agent_runner.exe — мост GUI → агент и MCP-сервер ГРЛС в одном exe.

Собирается из gui/agent_runner.py, но с путями к модулям агента (agent/*.py)
и сервера ГРЛС (mcps/mcp_grls/*.py): оба блока попадают внутрь exe, поэтому
рядом с программой их исходники не нужны. Окно запускает этот exe как обычный
процесс и читает stdout, а сам exe с ключом --mcp-server поднимает сервер ГРЛС
(ROOT-007): так библиотеки не дублируются во втором бандле.

Запуск сборки (из корня проекта):

    .venv-build\\Scripts\\python.exe -m PyInstaller --noconfirm --clean ^
        --distpath dist --workpath build/work build/agent_runner.spec
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
AGENT = ROOT / "agent"
GRLS = ROOT / "mcps" / "mcp_grls"

# Модули агента импортируются внутри main() (после правки sys.path),
# поэтому перечисляем их явно — иначе PyInstaller их не увидит.
# Логирование агента — agent_log: имя app_log занято модулем сервера ГРЛС,
# а плоские импорты в бандле живут под своим именем (ROOT-007).
AGENT_MODULES = [
    "agent_log",
    "excel_processor",
    "excel_styles",
    "llm_course",
    "pdf_text",
    "mcp_client",
]

# Модули сервера ГРЛС: он запускается тем же exe с ключом --mcp-server,
# поэтому его плоские импорты (from app_log import ...) собираем в тот же
# бандл — библиотеки больше не дублируются во втором exe (ROOT-007).
GRLS_MODULES = [
    "app_log",
    "excel_handler",
    "excel_links",
    "grls_card",
    "grls_client",
    "grls_one",
    "grls_params",
    "grls_parser",
    "grls_pause",
    "grls_select",
    "grls_stage",
    "llm_client",
    "llm_tasks",
    "paths",
    "server",
    "settings",
]

datas: list = []
binaries: list = []
hidden: list = list(AGENT_MODULES) + list(GRLS_MODULES)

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
    pathex=[str(ROOT), str(AGENT), str(GRLS)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    # Окно (tkinter) живёт в GUI.exe; агенту и серверу оно не нужно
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

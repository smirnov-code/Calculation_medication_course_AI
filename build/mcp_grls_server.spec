# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: mcp_grls_server.exe — MCP-сервер ГРЛС (stdio).

Собирается из mcps/mcp_grls/server.py вместе со всеми модулями сервера.
Агент запускает этот exe вместо python.exe серверного .venv и общается
по протоколу MCP через stdin/stdout.

Запуск сборки (из корня проекта):

    .venv-build\\Scripts\\python.exe -m PyInstaller --noconfirm --clean ^
        --distpath dist --workpath build/work build/mcp_grls_server.spec
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
GRLS = ROOT / "mcps" / "mcp_grls"

# Плоские импорты сервера (from app_log import ...): перечисляем явно,
# иначе сборщик потеряет часть модулей и сервер упадёт при старте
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
    "settings",
]

datas: list = []
binaries: list = []
hidden: list = list(GRLS_MODULES)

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
    [str(GRLS / "server.py")],
    pathex=[str(ROOT), str(GRLS)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    # Окну и агенту нужны свои части бандла: окно и PDF-разбор серверу не нужны
    excludes=["tkinter", "tkinterdnd2", "_tkinter", "pymupdf", "fitz"],
    noarchive=False,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="mcp_grls_server",
    debug=False,
    strip=False,
    upx=False,
    # stdio-протокол MCP требует рабочие stdin/stdout
    console=True,
)

collection = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="mcp_grls_server",
)

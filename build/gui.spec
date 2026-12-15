# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: GUI.exe — окно программы (tkinter, без консоли).

Собирает только корневой GUI. Тяжёлые библиотеки (pandas, fastmcp, pymupdf)
в окно не попадают: их содержит agent_runner.exe, который окно запускает
отдельным процессом.

Запуск сборки (из корня проекта):

    .venv-build\\Scripts\\python.exe -m PyInstaller --noconfirm --clean ^
        --distpath dist --workpath build/work build/gui.spec
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

# SPECPATH — папка build/, корень проекта — уровнем выше
ROOT = Path(SPECPATH).resolve().parent

# tkinterdnd2 возит свои tcl-скрипты: без collect_all перетаскивание не работает
dnd_datas, dnd_binaries, dnd_hidden = collect_all("tkinterdnd2")

analysis = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=dnd_binaries,
    datas=dnd_datas,
    hiddenimports=dnd_hidden,
    hookspath=[],
    runtime_hooks=[],
    # Эти пакеты нужны агенту и серверу, а не окну: не раздуваем GUI.exe
    excludes=["pandas", "fastmcp", "mcp", "pymupdf", "fitz", "httpx", "openpyxl", "dotenv"],
    noarchive=False,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="Расчёт курса лекарств",
    debug=False,
    strip=False,
    upx=False,
    console=False,  # окно без чёрной консоли
)

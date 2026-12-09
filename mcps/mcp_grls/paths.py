"""Пути к входным данным и к файлам результатов."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from settings import DATA_DIR, RESULTS_DIR


def find_input_file(file_name: str | None = None) -> Path:
    """Возвращает путь к входному Excel: указанный или первый файл из data/."""
    if file_name:
        candidate = DATA_DIR / Path(file_name).name
        if not candidate.exists():
            raise FileNotFoundError(f"Файл не найден в data/: {candidate}")
        return candidate
    if not DATA_DIR.exists():
        raise FileNotFoundError(f"Папка с данными не найдена: {DATA_DIR}")
    files = sorted(DATA_DIR.glob("*.xlsx"))
    if not files:
        raise FileNotFoundError(f"В папке '{DATA_DIR}' нет Excel-файлов")
    return files[0]


def result_path(source: Path) -> Path:
    """Формирует путь results/имя_исходника_дата_время.xlsx."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return RESULTS_DIR / f"{source.stem}_{stamp}.xlsx"

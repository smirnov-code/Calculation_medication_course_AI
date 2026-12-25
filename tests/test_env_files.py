"""Тесты чтения и записи .env (gui\\config.py): файлы создаются только во временной папке."""

from __future__ import annotations

from gui.config import read_env, write_env


def test_read_env_missing_file_gives_empty_dict(tmp_path):
    assert read_env(tmp_path / ".env") == {}


def test_read_env_skips_comments_blank_lines_and_garbage(tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "# ключ от proxyapi.ru\n"
        "\n"
        'PROXYAPI_KEY="sk-test"\n'
        "LLM_MODEL='deepseek/deepseek-v4.1-flash-1017'\n"
        "строка без равно\n",
        encoding="utf-8",
    )
    assert read_env(path) == {
        "PROXYAPI_KEY": "sk-test",
        "LLM_MODEL": "deepseek/deepseek-v4.1-flash-1017",
    }


def test_write_env_creates_file_and_missing_folders(tmp_path):
    path = tmp_path / "вложенная" / ".env"
    write_env(path, {"PROXYAPI_KEY": "sk-new"})
    assert path.read_text(encoding="utf-8") == "PROXYAPI_KEY=sk-new\n"
    assert read_env(path) == {"PROXYAPI_KEY": "sk-new"}


def test_write_env_updates_existing_key_and_keeps_the_rest(tmp_path):
    """Комментарии и чужие строки остаются на месте, новые ключи дописываются в конец."""
    path = tmp_path / ".env"
    path.write_text(
        "# ключ от proxyapi.ru\n"
        "PROXYAPI_KEY=sk-old\n"
        "LLM_MODEL=deepseek/deepseek-v4.1-flash-1017\n"
        "\n"
        "# хвостовой комментарий\n",
        encoding="utf-8",
    )
    write_env(path, {"PROXYAPI_KEY": "sk-new", "LLM_BASE_URL": "https://api.proxyapi.ru/v1"})
    assert path.read_text(encoding="utf-8").splitlines() == [
        "# ключ от proxyapi.ru",
        "PROXYAPI_KEY=sk-new",
        "LLM_MODEL=deepseek/deepseek-v4.1-flash-1017",
        "",
        "# хвостовой комментарий",
        "LLM_BASE_URL=https://api.proxyapi.ru/v1",
    ]


def test_write_env_does_not_duplicate_key_on_second_write(tmp_path):
    path = tmp_path / ".env"
    write_env(path, {"PROXYAPI_KEY": "sk-first"})
    write_env(path, {"PROXYAPI_KEY": "sk-second"})
    assert path.read_text(encoding="utf-8").splitlines() == ["PROXYAPI_KEY=sk-second"]

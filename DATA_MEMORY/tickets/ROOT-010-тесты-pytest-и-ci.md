# ROOT-010. Тесты pytest без сети и CI

- Статус: review
- Создан: 2026-12-24 18:51
- Сначала: нет

## Почему
Тестов нет, проверка ручная по критериям приёмки тикетов (`techContext.md`). Для публичного
репозитория и вакансии AI-инженера нужны автотесты без сети и ключа плюс CI: они же страховка
при следующих правках агента и сервера.

## Что сделать
1. `tests\conftest.py`: добавить `agent\` и `mcps\mcp_grls\` в `sys.path` — импорты там плоские
   (`from agent_log import ...`).
2. Тесты:
   - `tests\test_pdf_text.py` — `find_headings` (короткие заголовки, отсев строк с точкой, лимит
     `MAX_HEADINGS`), `section_by_headings` (номера, `-1`), `keyword_section` (fallback и весь текст),
     `slice_between`;
   - `tests\test_excel_columns.py` — `find_type_column` (по имени и по значениям), `find_name_column`,
     `find_maker_column`, `_type_key`, `_is_type_column` на DataFrame в памяти;
   - `tests\test_env_files.py` — `read_env` и `write_env` (`gui\config.py`) в `tmp_path`: создание
     файла, обновление ключа, сохранение комментариев и остальных строк;
   - `tests\test_gui_errors.py` — `explain()` (`gui\errors.py`): 401, 429, ключ не задан, файл не
     найден, прочее;
   - `tests\test_llm_course.py` — `llm_course`: валидация JSON-ответа, пересчёт `ceil`, кэш
     `_sections`/`_courses`; HTTP мокается (`httpx` mock / monkeypatch), ключ не нужен;
   - `tests\test_grls_parser.py` — по возможности разбор сохранённого HTML-фикстура без сети.
3. `requirements-test.txt`: pytest, ruff и минимум импортируемого (pandas, openpyxl, httpx,
   python-dotenv, pymupdf, beautifulsoup4) — без fastmcp и без сборки.
4. `pyproject.toml`: `[tool.ruff]` (target py313, исключить `build/.venv`) и `[tool.pytest.ini_options]`.
5. `.github\workflows\ci.yml`: `ubuntu-latest`, Python 3.13, `pip install -r requirements-test.txt`,
   `ruff check .`, `pytest -q`.
6. Бейдж CI в `README.md`.
7. Прогнать локально `.venv\Scripts\python.exe -m pytest -q` и `-m ruff check .`; замечания разобрать
   (починить или осознанно исключить с пояснением в конфиге).

## Готово, если
1. `pytest -q` зелёный локально и в GitHub Actions; тесты не ходят в сеть и проходят с пустым
   `PROXYAPI_KEY`.
2. Тесты не пишут в `agent\logs`, `agent\results`, `agent\.env`, `config\settings.json` — после
   прогона `git status` чистый.
3. `ruff check .` без ошибок (или с явно описанными исключениями в `pyproject.toml`).
4. Бейдж CI в README открывается и зелёный.
5. Не сломано: запуск из исходников и сборка (`python build\build_all.py --skip-install`).

## Ограничения задачи
- Максимум 300 строк на файл; комментарии по-русски.
- Логику агента и сервера ради тестов не менять; если правка всё же нужна — минимальная и с пояснением.
- Зафиксированные версии зависимостей не «размораживать».

## Состояние
- 2026-12-24 18:51: тикет создан, статус `todo`.
- 2026-12-25 13:13: сделано всё по списку «Что сделать», кроме подтверждения в GitHub Actions:
  `tests\` — `conftest.py`, 6 файлов тестов и HTML-фикстура (`tests\fixtures\grls_search.html`),
  `pytest -q` — 64 теста зелёные (~2 с), `ruff check .` — без замечаний (набор правил `E4,E7,E9,F,W`
  и причины, почему расширенные не включены, — в `pyproject.toml`), `requirements-test.txt`
  (без `fastmcp`: в `conftest.py` заглушка), `.github\workflows\ci.yml`, бейдж CI в `README.md`
  (адрес репозитория `smirnov-code/Calculation_medication_course_AI` дал пользователь).
  После прогона `git status` показывает только новые файлы: в `agent\.env`, `agent\logs`,
  `agent\results` и `config\settings.json` тесты не пишут. Логику агента и сервера не меняли.
  Статус → `review`: осталось проверить CI и бейдж после push (ROOT-011) и закрыть тикет.
- 2026-12-25 (ROOT-011): первый прогон CI на GitHub упал — `pytest -q` код 2,
  `ModuleNotFoundError: No module named 'gui'` в `test_env_files.py` и `test_gui_errors.py`.
  Причина: консольный `pytest.exe` (как в CI) не добавляет текущую папку в `sys.path`,
  а `tests\conftest.py` добавлял только `agent\` и `mcps\mcp_grls\`; локально проходило, потому
  что запускали `python -m pytest`. Исправлено: в `conftest.py` в `sys.path` добавлен и корень
  проекта; `pytest.exe -q` — 64 passed, `ruff check .` — чисто. Экшены в `ci.yml` подняты
  до `checkout@v7` и `setup-python@v7` (Node.js 24 вместо 20).

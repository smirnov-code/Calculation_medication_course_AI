> Обновлено: 2026-12-24 15:10.

# Технический контекст agent

## Стек
Python 3.13, единое окружение `.venv` в корне (ROOT-004); версии всех библиотек — в корневом `techContext.md`.
Здесь: `pandas` + `openpyxl` (Excel: чтение, запись, стили, гиперссылки), `pymupdf`
(`pymupdf.open(...).get_text("text")`), `httpx` (запрос к LLM, таймаут 180 с), `fastmcp` 4.2.7
(`Client`, `StdioTransport`, `PythonStdioTransport`), `python-dotenv`
(`load_dotenv(AGENT_HOME / ".env")` при импорте `llm_course`).

`.env` (рядом с модулями; в exe — `<CRM_HOME>\agent\.env`):
`PROXYAPI_KEY`, `LLM_BASE_URL` (боевое значение `https://api.proxyapi.ru/v1`),
`LLM_MODEL` (боевое `deepseek/deepseek-v4.1-flash-1017`).
Дефолты в коде иные (`gpt-4o-mini`, `/openai/v1`) — они только запасные:
в рабочем запуске значения берутся из `.env`.

## Модули
| Файл | Роль |
|---|---|
| `main.py` | консольный вход: `setup("agent")` → `select_file` → `process_excel` → `save_result` |
| `excel_processor.py` | пути `DATA_DIR`/`RESULTS_DIR`, поиск колонок, разметка, `save_result` |
| `mcp_client.py` | пути к серверу, выбор запуска, сессия MCP, `get_instruction(s)` |
| `llm_course.py` | `ask_json`, кэш, `choose_section`, `calculate_course`, `course_for_pdf` |
| `pdf_text.py` | `extract_text`, `find_headings`, `slice_between`, `section_by_headings`, `keyword_section` |
| `excel_styles.py` | `style_result_file` (шапка, ширины ≤60, `freeze_panes="A2"`), `apply_instruction_links` |
| `agent_log.py` | `CRM_HOME`, `AGENT_HOME`, `LOGS_DIR`, `setup(stem)`, `get_logger` (до ROOT-007 — `app_log.py`) |

## Пути и окружение
- `agent_log.CRM_HOME` = `os.getenv("CRM_HOME", "").strip()`; `AGENT_HOME` =
  `<CRM_HOME>\agent` либо папка модуля; `LOGS_DIR = AGENT_HOME / "logs"`.
- `excel_processor.DATA_DIR = AGENT_HOME / "data"`, `RESULTS_DIR = AGENT_HOME / "results"`.
- `mcp_client.PROJECT_ROOT = CRM_HOME` либо `AGENT_HOME.parent`;
  `GRLS_SERVER = <корень>\mcps\mcp_grls\server.py`; `DEV_PYTHON = <корень>\.venv\Scripts\python.exe`
  (единое окружение разработки, ROOT-004); `MCP_SERVER_FLAG = "--mcp-server"` — с ним exe агента
  поднимает сервер ГРЛС (`sys.executable --mcp-server`, `cwd = CRM_HOME`; ROOT-007).

## Что помнить при правках кода
1. **`_resolve_server_launch()` — чистая**: не логирует, не создаёт папок; её
   вызывает `_make_transport()`, который и пишет причину в журнал.
2. **`CALL_TIMEOUT = 900`** — сервер может ждать снятия 503; уменьшать нельзя.
3. **`SERVER_ENV`** выключает баннер и rich-логи fastmcp (иначе stderr красится
   красным), stderr сервера идёт в `logs\mcp_grls_server_stderr.log`.
4. **Без `PROXYAPI_KEY`** `ask_json` бросает `RuntimeError` с подсказкой про `.env`.
5. **Ответ LLM — JSON** (`response_format=json_object`, `temperature=0`); в
   промптах слово «JSON» обязательно, иначе провайдер отклонит запрос.
6. **Расход токенов логируется** в `ask_json` — по нему видно цену шага.
7. **`_sections` / `_courses` — кэш на процесс**; при отладке помнить, что
   второй прогон в том же процессе не пойдёт в LLM.
8. **`select_file()`** рассчитан на `data/` и консоль: в релизе папки `data/` нет,
   файл передаёт окно. `results/` создаёт `save_result`.
9. **Тип строки сравнивается в нижнем регистре** (`_type_key`); новое написание
   типа добавлять в `BAD_KEYS` / `GRLS_KEYS`.
10. **Колонка «Инструкция»** служит якорем для ссылок: имя берётся из
    `apply_instruction_links(target, links, INSTRUCTION_COLUMN)`.
11. **Два места с LLM**: свой `ask_json` в `llm_course.py` (раздел, расчёт) и очистка названий
    через MCP-инструмент `get_drug_name` (LLM сервера, `mcps\mcp_grls\llm_client.py`).

## Ограничения
- Максимум 300 строк на файл; комментарии и docstrings — по-русски.
- С 23.12 (ROOT-001) репозиторий один — корневой: правки в `agent\` и `mcps\` идут одним коммитом из корня.
- Новые модули не заводить без правки спеки: `build\agent_runner.spec` перечисляет
  `AGENT_MODULES` явно.
- Проверка после правок: `python -m py_compile <файл>`; запуск из исходников —
  `python main.py` на `.venv` в корне проекта; в exe — `agent_runner.exe` с `CRM_HOME`.

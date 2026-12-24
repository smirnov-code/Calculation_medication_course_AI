> Обновлено: 2026-12-24 15:10.

# Архитектура и решения agent

## Слои и поток одного запуска
```
main.py                        консольный вход: select_file -> process_excel -> save_result
excel_processor.process_excel  разбор Excel, сбор запросов, раскладка ответов по строкам
  ├── mcp_client.get_instructions   MCP-клиент к mcp_grls (одна сессия на всю пачку)
  └── llm_course.course_for_pdf     PDF -> раздел о дозах -> дозы -> дни (кэш)
excel_processor.save_result    Excel + excel_styles (шапка, ширины, ссылки)
agent_log                      CRM_HOME / AGENT_HOME, журнал сессии, get_logger
```
Модули: `main`, `excel_processor`, `mcp_client`, `llm_course`, `pdf_text`,
`excel_styles`, `agent_log` (до ROOT-007 — `app_log`: имя освободили модулю сервера ГРЛС).
Новые модули не заводить: `build\agent_runner.spec` перечисляет их явно в `AGENT_MODULES`.

В релизе точка входа — мост `gui\agent_runner.py` (собирается в `agent_runner.exe`): зовёт
`agent_log.setup("agent")` → `process_excel` → `save_result`, итог окну отдаёт маркерами
`@@RESULT@@`/`@@LOG@@`/`@@ERROR@@`/`@@DONE@@`. `main.py` с `select_file()` — запуск из исходников.
Тот же exe с ключом `--mcp-server` поднимает MCP-сервер ГРЛС (ROOT-007).

## Поток по строкам
1. `process_excel` читает файл, находит колонки (`find_type_column`,
   `find_name_column`, `find_maker_column`) и идёт по строкам.
2. «бад» → сразу заглушки (`PLACEHOLDER_TEXT`, `COURSE_BAD = "Сеть"`), без сети.
3. «отс»/«рх» → пара (название, производитель) в общий список запросов.
4. `get_instructions` поднимает сервер один раз на пачку и для каждой пары:
   `get_drug_name` (LLM чистит название) → `get_instruction` (поиск, карточка, PDF).
5. Ответ применим, если `found` и `Path(instruction_path).exists()`: имя PDF идёт
   в «Инструкцию», полный путь — в `df.attrs["instruction_links"]` для ссылки,
   пара (упаковка, PDF) — в очередь на расчёт курса.
6. `course_for_pdf` → `extract_text` → `find_headings` → `choose_section` →
   `calculate_course`, результат в «Курс» и «Текст для LLM».
7. `save_result` пишет `results/<имя>_result_<дата>_<время>.xlsx`, оформляет и
   ставит гиперссылки в колонку «Инструкция».

## Ключевые решения и почему так
| Решение | Причина |
|---|---|
| Сервер — отдельным процессом по MCP, не импортом | контракт — JSON-строки инструментов; с ROOT-007 это тот же exe агента с ключом `--mcp-server` (раньше — свой exe, до ROOT-004 — свой `.venv`) |
| Одна сессия `Client` на всю пачку (`_fetch_many`) | внутренние паузы сервера против 503 живут в процессе; перезапуск их сбрасывал |
| `CRM_HOME` как контракт путей | в PyInstaller `Path(__file__)` ведёт в `_MEIxxxx`; переменную ставит окно |
| `_resolve_server_launch()` — чистая функция | выбор «exe с `--mcp-server` или server.py на .venv» тестируется без запуска; причина пишется в журнал |
| Кэш `_sections` (по имени PDF) и `_courses` (по «PDF + упаковка») | заголовки и раздел — самые дорогие запросы; повторные строки денег не стоят |
| Раздел ищет модель по **заголовкам**, а не по всему тексту | дешевле по токенам и точнее: модель видит структуру, текст режется по смещениям |
| Резерв: `keyword_section` → вся инструкция | лучше дороже, чем без курса; случай попадает в журнал |
| Арифметика перепроверяется: `ceil(round(pack_units / daily_units, 3))` | модель ошибается в делении; `round` до тысячных лечит 70 из 1/7 (иначе 71) |
| Ссылка — обычный путь Windows | `file:///` с кириллицей Excel не открывает |
| Ошибка одной строки не роняет прогон | в лог, строка остаётся с заглушкой, остальные считаются |
| Имя результата с датой и временем | не перезаписывать прошлый файл |

## Форматы
- Типы строк: `отс`/`otc`, `рх`/`rx` → ГРЛС; `бад`/`bad` → «Сеть».
- Колонки входа: тип (`TYPE_COLUMN_HINTS`), название (`NAME_COLUMNS`:
  «номенклатура», «название»), «производитель».
- Колонки результата: `INSTRUCTION_COLUMN`, `COURSE_COLUMN`, `SECTION_COLUMN`.

## Логирование
1. `agent_log.setup("agent")` — `logs\<stem>_<дата>_<время>.log`, в консоль и файл;
   вызывается первым в `main.main()`.
2. `get_logger("agent.excel")` и т.п. — по модулю; сторонние библиотеки
   (`httpx`, `fastmcp`, `openpyxl`) — только WARNING, чтобы не шуметь.
3. stderr сервера не в консоль, а в `logs\mcp_grls_server_stderr.log`.

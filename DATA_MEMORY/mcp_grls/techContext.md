> Обновлено: 2026-12-24 15:10.

# Технический контекст mcp_grls

## Стек

Python 3.13, единое окружение `.venv` в корне (ROOT-004); версии всех библиотек — в корневом `techContext.md`.
Здесь: `fastmcp` 4.2.7 (`@mcp.tool`, `mcp.run()`, `mcp.list_tools()`), `httpx`, `BeautifulSoup`
(`html.parser`), `pandas` + `openpyxl`, LLM `proxyapi.ru` (`llm_client.ask_json`), настройки —
`settings.py` + `dotenv`; клиент агента — `fastmcp` `Client` + `PythonStdioTransport`
(пример — `client_example.py`).

Переменные `.env`: `PROXYAPI_KEY`, `LLM_BASE_URL`, `LLM_MODEL`.

## Модули

| Файл | Роль |
|---|---|
| `settings.py` | пути, ключи, имена колонок Excel, паузы |
| `paths.py` | входной файл из `data/`, имя результата в `results/` |
| `grls_params.py` | заголовки, параметры поиска, поля капчи |
| `grls_client.py` | поиск, повторы, политика 503 |
| `grls_parser.py` | разбор таблицы результатов |
| `grls_select.py` | промпт выбора варианта силами LLM |
| `grls_card.py` | карточка, `AddInstrImg`, скачивание PDF, кэш по guid |
| `grls_one.py` | **ядро**: один препарат от поиска до PDF |
| `grls_stage.py` | Excel-адаптер: строки, паузы, колонки |
| `excel_links.py` | кликабельные ссылки в готовом файле |
| `server.py` | MCP-сервер, 4 инструмента |
| `main.py`, `run_grls.py` | запуск полного цикла / только ГРЛС |

## Что помнить при правках кода

- **Капча клиентская.** Сервер код не сверяет: подходит любой символ
  (`grls_params.captcha_code`).
- **TLS не проверяется** (`verify=False` в `grls_card`): у сайта сертификат
  российского УЦ, иначе запрос падает.
- **Инструкция** берётся через `POST AddInstrImg` с `regNumber` и `idReg`;
  оба значения лежат в скрытых полях карточки.
- **Политика 503** живёт в `grls_client`: `BUSY_CODES`, ожидание 10 минут,
  число ожиданий не ограничено. Сетевые сбои — 3 попытки, потом статус
  «сетевая ошибка».
- **Повторы ГРЛС** (GR-002): `grls_card.fetch_instruction` — до 3 попыток при
  HTTP 5xx и таймауте (`CARD_ATTEMPTS`, `CARD_PAUSE_MIN/MAX` 30–60 с);
  `grls_one._lookup` — один повтор через 30–60 с при 0 результатов поиска
  (`EMPTY_PAUSE_MIN/MAX`). Паузы — через `grls_pause.wait`.
- **Ошибки LLM** (AG-002, 24.12): в `llm_client.ask_json` 401/403 — сразу `LLMError`
  про ключ, 429 — до 3 попыток с паузой 30 с (`RATE_LIMIT_ATTEMPTS`), прочее — до 10 попыток.
- **Паузы** — `settings.GRLS_PAUSE_*` для батча и `grls_pause.throttle()`
  для одиночных вызовов сервера.
- **Логи** — `app_log.setup(stem)` создаёт `results/logs/<stem>_<дата>_<время>.log` (свой файл на
  запуск), в сервере вызывается один раз на процесс через `_ensure_log`; `app_log.say(text)` —
  печать в консоль и дублирование в лог.

## Ограничения проекта

- Не более 300 строк на файл; не влезает — делить на модули;
- комментарии и docstrings — только по-русски;
- работаем из корня проекта; в `.venv` и `site-packages` не заходить (исключение — запуск интерпретатора `.venv\Scripts\python.exe`);
- новые модули не заводить без правки спеки: `build\agent_runner.spec` перечисляет `GRLS_MODULES` явно
  (с ROOT-007 сервер ГРЛС в бандле расчёта, отдельного exe и spec-файла нет);
- Excel читать через `pandas`, не через PowerShell.

# Архитектура

> Как устроена программа: окно → агент → MCP-сервер ГРЛС → ГРЛС и LLM.
> Причины принятых решений и полные детали — в памяти проекта (`DATA_MEMORY/systemPatterns.md`).
> Файл лежит в `docs\` (ROOT-013); пути в тексте — от корня репозитория.

## Схема

```
Расчёт курса лекарств.exe            окно: tkinter, без консоли (build/gui.spec, console=False)
  └─ agent_runner.exe --file <путь.xlsx>   мост gui/agent_runner.py, маркеры в stdout
       │   @@LOG@@ / @@PROGRESS@@ / @@RESULT@@ / @@ERROR@@ / @@DONE@@<код>  → gui/runner.py
       └─ agent/*.py                  excel_processor → mcp_client → llm_course
            └─ MCP stdio (одна сессия на пачку) → agent_runner.exe --mcp-server (FastMCP)
                 ├─ ГРЛС: поиск, карточка, PDF-инструкция
                 └─ LLM proxyapi.ru: ответы в JSON
```

Окно ничего не считает: оно запускает процесс расчёта и читает строки-маркеры.
Агент не импортирует сервер — общается с ним по протоколу MCP через stdin/stdout.
Ключ, модель и адрес API агент берёт из `agent\.env` (шаблон — `agent/.env.example`).

## Инструменты сервера ГРЛС (`mcps/mcp_grls/server.py`)

| Инструмент | Что делает |
|---|---|
| `get_drug_name(raw_name)` | LLM чистит строку выгрузки до названия препарата |
| `get_instruction(drug_name, maker="")` | поиск в ГРЛС → выбор варианта LLM → карточка → PDF |
| `fill_names_from_excel(file_name, limit)` | пакетно заполняет колонку «название от llm» |
| `fill_trade_names_from_grls(file_name, limit)` | пакетно собирает данные ГРЛС и скачивает инструкции |

В расчёте из окна вызываются первые два (`agent/mcp_client.py`); пакетные — для
локальных прогонов на больших таблицах (описание — в docstring инструмента).

## Почему два exe, а не один (ROOT-007)

1. Окну консоль не нужна и вредна: `build/gui.spec` — onefile, `console=False`,
   без pandas/fastmcp/pymupdf (около 15 МБ).
2. Расчёту и MCP-серверу нужен stdio: `build/agent_runner.spec` — onedir, консоль.
3. Модули сервера ГРЛС (`GRLS_MODULES`) входят в тот же бандл расчёта: агент
   запускает `sys.executable --mcp-server` (`agent/mcp_client.py::_resolve_server_launch`,
   `cwd = CRM_HOME`), сервер поднимает `gui/agent_runner.py::_run_mcp_server`
   и в этом режиме ничего не печатает в stdout.
4. Итог: `Расчёт курса лекарств.exe` + `bin\agent_runner\agent_runner.exe`; библиотеки
   лежат в бандле один раз — релиз 213,6 МБ вместо 317 МБ из трёх exe.

## Контракт CRM_HOME

1. Окно выставляет дочерним процессам `CRM_HOME` (`gui/runner.py`) — корень программы
   (в релизе это папка `bin` рядом с exe).
2. Агент: `<CRM_HOME>\agent\{.env, logs, results, data}` (`agent/agent_log.py`);
   сервер: `<CRM_HOME>\mcps\mcp_grls\{.env, data, results}` (`mcps/mcp_grls/settings.py`).
3. Без `CRM_HOME` (запуск из исходников) базой считается папка модуля.
4. Причина: внутри PyInstaller `Path(__file__)` ведёт в `_MEIxxxx`, и без контракта
   `.env`, журналы и PDF терялись бы во временной папке.

## Антибан и таймауты

1. ГРЛС: паузы 5–10 с между препаратами, 60–120 с между группами по 10
   (`mcps/mcp_grls/settings.py`, `grls_pause.py`); ответы 429/500/502/503/504 —
   ждём 600 с и повторяем (`grls_client.py`); пустой поиск — одна повторная попытка
   через 30–60 с (GR-002).
2. `CALL_TIMEOUT = 900` с на вызов MCP (`agent/mcp_client.py`): сервер может
   ждать снятия 503.
3. LLM: 401/403 — ошибка сразу; 429 — до 3 попыток с паузой 30 с; прочие сбои —
   до 10 попыток у сервера (`LLM_ATTEMPTS`, `LLM_PAUSE = 1,5` с). Агент прочие
   ошибки не повторяет: прогон останавливается одной строкой `@@ERROR@@` (AG-002).
4. stderr сервера не идёт в окно, а пишется в `agent\logs\mcp_grls_server_stderr.log`.

## Кэши

- Сервер: карточка и PDF — по `routingGuid` (`mcps/mcp_grls/grls_card.py`), повторная
  запись той же записи реестра не тратит запросы к сайту.
- Агент: раздел о дозах — по имени PDF (`_sections`), расчёт курса — по паре
  (PDF, упаковка) (`_courses`) — `agent/llm_course.py`.

## Защита от галлюцинаций и сбоев

1. Ответ LLM — JSON с валидацией (`ask_json`, `response_format=json_object`,
   `temperature=0`) и в агенте, и на сервере.
2. Арифметика перепроверяется: `math.ceil(round(pack_units / daily_units, 3))` —
   модель ошибается в делении, `round` лечит ровно 70 дней из 1/7 (иначе 71).
3. Раздел инструкции модель ищет по заголовкам; не нашла — запасной поиск
   `keyword_section` (`agent/pdf_text.py`), случай пишется в журнал.
4. Ошибка строки не роняет прогон; ошибка всей задачи → `@@ERROR@@` и код 1,
   окно показывает понятный текст (`gui/errors.py`).

## Куда смотреть дальше

- `build/README.md` — сборка, структура релиза и два exe;
- `gui/README.md` — окно, настройки, `.env`;
- `agent/.env.example`, `mcps/mcp_grls/.env.example` — переменные окружения;
- `DATA_MEMORY/systemPatterns.md` — решения и причины (память проекта).

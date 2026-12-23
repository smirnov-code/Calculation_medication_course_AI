# ROOT-007. Два exe вместо трёх: сервер ГРЛС в одном exe с агентом

- Статус: todo
- Создан: 2026-12-24 01:52
- Сначала: нет

## Почему
Релиз 24.12 — три exe: окно (15 МБ), `agent_runner.exe` (198,6 МБ) и `mcp_grls_server.exe` (103,5 МБ),
всего 317 МБ. Агент и сервер разделены из-за конфликта имён: `agent\app_log.py` и `mcps\mcp_grls\app_log.py`
импортируются плоско (`from app_log import setup`), а PyInstaller держит модуль в бандле под его именем.
Из-за разделения библиотеки дублируются в обоих бандлах (`python313.dll`, `libcrypto-3.dll`, numpy/openblas,
`_pydantic_core`, `_rust.pyd` — свыше 50 МБ лишнего). Если сервер будет запускаться тем же exe с ключом
`--mcp-server`, от трёх exe останется два (окно + расчёт), релиз похудеет, а вопрос «почему три?» снимется.

## Что сделать
1. `agent\app_log.py` → переименовать в `agent\agent_log.py`; поправить импорты во всех модулях агента
   (`excel_processor.py`, `llm_course.py`, `mcp_client.py`, `gui\agent_runner.py`, `agent\main.py`).
2. `build\agent_runner.spec`: в `AGENT_MODULES` новое имя (`agent_log`), добавить модули сервера (бывший
   `GRLS_MODULES` из `mcp_grls_server.spec`) и `pathex` на `mcps\mcp_grls`; `mcp_grls_server.spec` удалить.
3. `gui\agent_runner.py`: режим сервера — флаг `--mcp-server`: не считать Excel, а импортировать
   `server.py` сервера и вызвать `mcp.run()` (stdio); `main()` при этом флаге не требует `--file`.
4. `agent\mcp_client.py` (`_resolve_server_launch`): в собранном exe (`sys.frozen`) запускать
   `sys.executable` с `--mcp-server` (cwd = `<CRM_HOME>`), а не `GRLS_EXE`; из исходников — как сейчас
   (`server.py` на `.venv`). Запись в журнал «вид запуска» сохранить.
5. `build\build_all.py`: убрать цель `grls` из `TARGETS` и копирование `mcp_grls_server` в `make_release()`;
   обновить `build\README.md`, `READ_ME` и `systemPatterns.md`/`techContext.md` (память).
6. Проверить пути сервера при запуске из общего exe: `settings._base_dir()` → `<CRM_HOME>\mcps\mcp_grls`
   (журнал `results\logs\grls_*.log` и PDF-инструкции там же).
7. Пересобрать и прогнать из релиза: успешный прогон, неверный ключ (401), 429, повторы ГРЛС.

## Готово, если
1. В релизе два exe: корневой `Расчёт курса лекарств.exe` и один exe расчёта в `bin\`; `mcp_grls_server.exe` нет.
2. Прогон из релиза `test_file.xlsx` — 3 из 3 (7/10/30 дней), `@@RESULT@@` и `@@DONE@@0` на месте.
3. Сервер работает из общего exe: в `bin\agent\logs\agent_*.log` вид запуска exe, в
   `bin\mcps\mcp_grls\results\logs\grls_*.log` — `инструкция сохранена (попытка 1/3)`.
4. Размер релиза заметно меньше 317 МБ (ориентир — не больше ~250 МБ).
5. Не сломано: 401/429 (одна строка `@@ERROR@@` и код 1), UTF-8 логов (ROOT-003), маркеры окна,
   запуск из исходников (`python main.py`, `agent\main.py`), прогон сервера на `.venv` (`client_example.py`).

## Ограничения задачи
- Максимум 300 строк на файл; комментарии и docstrings по-русски.
- Контракт MCP и маркеры окна (`@@RESULT@@`/`@@LOG@@`/`@@ERROR@@`/`@@PROGRESS@@`/`@@DONE@@`) не менять.
- Ключ в релиз не класть (только `.env.example`); `.venv` не трогать.
- Окно остаётся отдельным exe (лёгкое, `console=False`) — в один exe не сливать.

## Состояние
- 2026-12-24 01:52: тикет создан, статус `todo`.

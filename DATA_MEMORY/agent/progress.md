> Обновлено: 2026-12-24 00:53.

# Что сделано в agent (итоги закрытых тикетов)

## AG-001. Пути агента при запуске из собранного exe (2026-12-15, закрыт 2026-12-22)
Что было: внутри PyInstaller `Path(__file__)` ведёт в `_MEIxxxx`, поэтому в exe журналы
и результаты писались во временную папку, `.env` не находился, а сервер агент искал
как `python.exe` из `.venv`, которого в релизе нет.
Что сделано:
1. `app_log.AGENT_HOME` — базовая папка данных: `<CRM_HOME>\agent`, если переменная
   задана, иначе папка модуля. От неё строятся `LOGS_DIR` и путь к `.env`.
2. `excel_processor` — `DATA_DIR` и `RESULTS_DIR` от `AGENT_HOME`; `llm_course` читает
   `.env` оттуда же.
3. `mcp_client._resolve_server_launch()` — чистый выбор запуска сервера: exe из
   `<CRM_HOME>\mcp_grls_server` (с `cwd=<CRM_HOME>`) либо `server.py` на `.venv`;
   `FileNotFoundError` перечисляет проверенные пути; решение пишется в журнал.
Как проверено: журнал при `CRM_HOME` и без него, ветки `StdioTransport`/`PythonStdioTransport`,
`py_compile` exit 0, мост `gui\agent_runner.py` с CRM_HOME создаёт журнал рядом с программой.
Приёмка №3 (реальный прогон из релиза 21.12): 3 строки из 3 (Агалатес 7, Аденопросин 10,
Аевит 30 дней), 3 PDF, `test_file_result_20261221_164908.xlsx` с 3 ссылками, журнал в
`bin\agent\logs`, сервер запущен exe из `bin\mcp_grls_server` (лог агента 21.12 16:47).

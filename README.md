# Расчёт курса лекарств / Medication course calculator

[![CI](https://github.com/smirnov-code/Calculation_medication_course_AI/actions/workflows/ci.yml/badge.svg)](https://github.com/smirnov-code/Calculation_medication_course_AI/actions/workflows/ci.yml)

Pharmacy cash-desk helper for Windows: it takes an Excel list of drugs from a receipt, finds the
official instruction for each item in the Russian state registry (ГРЛС), asks an LLM for the maximum
usual daily dose and divides the pack size by it — the minimum usual course in days. The output is
the same Excel plus the columns «Инструкция» (clickable link to the downloaded PDF), «Курс» and
«Текст для LLM». GUI on tkinter, agent ↔ MCP server over stdio, two PyInstaller exe.
No API key is stored in the repository — put your own proxyapi.ru key into `agent\.env`.

## Что это

Фармацевту у кассы нужно за секунды ответить, на сколько дней хватит упаковки.
Программа берёт Excel со списком товаров из чека, находит официальную инструкцию в ГРЛС,
считает по ней минимальный обычный курс в днях и возвращает тот же файл с колонками
«Инструкция», «Курс» и «Текст для LLM».

## Скриншоты

![Главное окно](screenshots/main_window.png)

| Вкладка «Настройки» | Ошибка «Ключ proxyapi.ru не принят» |
|---|---|
| ![Настройки](screenshots/settings_window.png) | ![Ошибка](screenshots/error_window.png) |

Фрагмент «до → после» — файлы `examples\example_input.xlsx` и `examples\example_result.xlsx`:

| Номенклатура | отс/рх/бад | Инструкция | Курс |
|---|---|---|---|
| Аевит капс. 200мг №30 | отс | Аевит_ЛП-№(010652)-(РГ-RU).pdf | 30 |
| Агалатес таб. 0,5мг №8 | рх | Агалатес_ЛП-№(001465)-(РГ-RU).pdf | 7 |
| Доппельгерц Актив Витамин Д 1000МЕ таб. №30 | бад | Здесь будет инструкция | Сеть |

## Схема

```
Расчёт курса лекарств.exe            окно: tkinter, без консоли (build/gui.spec)
  └─ agent_runner.exe --file <xlsx>  мост gui/agent_runner.py, маркеры в stdout
       └─ agent/*.py                 excel_processor → mcp_client → llm_course
            └─ MCP stdio → agent_runner.exe --mcp-server (FastMCP)
                 ├─ ГРЛС: поиск, карточка, PDF-инструкция
                 └─ LLM proxyapi.ru: ответы в JSON
```

## Запуск из исходников (Windows, Python 3.13)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy agent\.env.example agent\.env      # вписать свой PROXYAPI_KEY
.\.venv\Scripts\python.exe main.py
```

Ключ можно вставить и на вкладке «Настройки»: перед расчётом окно само пишет его
в `agent\.env` и `mcps\mcp_grls\.env`. Сборка exe — `python build\build_all.py`
(подробности в `build\README.md`).

## Что демонстрирует

1. **MCP по stdio** — агент и сервер ГРЛС в разных процессах; тот же exe поднимает сервер ключом `--mcp-server`.
2. **LLM с JSON-валидацией** — `response_format=json_object`, `temperature=0`, ответ проверяется до расчёта.
3. **Перепроверка арифметики** — дни считает модель, а `math.ceil(round(pack_units / daily_units, 3))` проверяет за ней.
4. **Кэш** — карточка и PDF по `routingGuid`, раздел о дозах и курс по PDF: повторный прогон не тратит запросы.
5. **Антибан** — паузы 5–10 с между препаратами, 429/5xx — ожидание и повтор, пустой поиск — повтор через 30–60 с.
6. **PyInstaller** — два exe (`gui.spec`, `agent_runner.spec`), релиз 213,6 МБ, контракт `CRM_HOME`.
7. **Инженерный процесс** — `.clinerules` и `DATA_MEMORY\` в репозитории: тикеты, решения и их причины.

## Ограничения

1. Только Windows: tkinter, пути и exe; Python 3.13.
2. Нужен свой платный ключ proxyapi.ru — в репозитории его нет.
3. БАД не подключены: `mcp_bad` — заглушка, курс «Сеть», инструкция «Здесь будет инструкция».
4. ГРЛС нестабилен (500/503, пустой поиск) — прогон может идти минутами.
5. exe без подписи — SmartScreen предупредит при первом запуске.
6. Не заменяет инструкцию: считает по максимальной обычной суточной дозе.

## Что смотреть дальше

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — инструменты MCP, контракт `CRM_HOME`, кэши, защита от галлюцинаций.
- `DATA_MEMORY\` — память проекта: решения, причины, история закрытых тикетов.
- `build\README.md` — сборка, структура релиза, два exe.
- `examples\` — вход и результат без запуска; `screenshots\` — снимки окна.

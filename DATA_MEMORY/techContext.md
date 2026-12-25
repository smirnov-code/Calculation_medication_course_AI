> Обновлено: 2026-12-25 13:13.

# Tech context — стек, окружения, ограничения

## Язык и библиотеки
| Что | Версия / имя | Где используется |
|---|---|---|
| Python | 3.13 | везде |
| FastMCP | 4.2.7 | `mcps/mcp_grls/server.py`, `mcps/mcp_bad/server.py`, клиент агента |
| pandas | 3.1.2 | чтение/запись Excel (`agent/excel_processor.py`) |
| openpyxl | ставится с pandas | стили и гиперссылки (`agent/excel_styles.py`) |
| PyMuPDF (`pymupdf`) | 2.2 | текст PDF (`agent/pdf_text.py`) |
| httpx | — | LLM-запросы (`agent/llm_course.py`, `mcps/mcp_grls/llm_client.py`) |
| BeautifulSoup4 | — | разбор HTML ГРЛС (`grls_parser.py`, `grls_card.py`) |
| python-dotenv | — | чтение `.env` в агенте и сервере |
| tkinter + tkinterdnd2 | tkinterdnd2 ≥ 0.4.2 | окно, перетаскивание файла |
| PyInstaller | 6.22.3 | сборка двух exe |

## Окружения (ROOT-004, 23.12: два вместо пяти)
1. `.venv` в корне — единое окружение разработки: окно, мост агента, сервер ГРЛС.
   Ставится из корневого `requirements.txt` (`tkinterdnd2==0.7.0` + `-r agent/requirements.txt`
   + `-r mcps/mcp_grls/requirements.txt`). Модульных `.venv` нет: код запуска из
   исходников берёт только его (`gui\config.py` и `agent\mcp_client.py` — `DEV_PYTHON`).
2. `build\.venv` — только сборка (PyInstaller + всё перечисленное), ~429 МБ, в git не входит.
   Сервер БАД (`mcps\mcp_bad\.venv`, ~260 МБ) удалён: к агенту он не подключён; когда
   дойдёт до BAD-*, окружение поднимается по `mcps\mcp_bad\requirements.txt`
   (версии зафиксированы и там, и в `mcps\mcp_grls\requirements.txt`).

## Сборка
1. Команда: `python build\build_all.py` (создать окружение и поставить зависимости) или
   `python build\build_all.py --skip-install` (только пересобрать). Флаг `--target gui|agent`.
2. Spec-файлы: `build\gui.spec` (onefile, без консоли) и `build\agent_runner.spec`
   (onedir, консоль нужна для stdio-протокола). С ROOT-007 в бандл расчёта входят и модули
   сервера ГРЛС (`GRLS_MODULES`); отдельного `mcp_grls_server.spec` больше нет.
3. Особенность: `mcp.cli` при импорте делает `sys.exit` — в spec исключён
   (`collect_submodules("mcp", filter=...)`), иначе exe падал на старте.
4. Результат: `build\release\Расчёт курса лекарств\` — 213,6 МБ (было 317 МБ из трёх exe):
   окно 15,0 МБ + `bin\agent_runner\agent_runner.exe` 23,4 МБ (он же сервер ГРЛС); копия
   на рабочем столе `C:\Users\Admin\Desktop\Расчёт курса лекарств` обновляется после сборки.
5. Всё сборочное — в `build\`: `build\.venv` (окружение), `build\dist` и `build\work`
   (промежуточная сборка), `build\release` (итог), `build\README.md` (описание сборки).
   Всё это в git не входит; в корне от сборки остаётся только папка `build\`.

## Git
Правила (запреты, сообщения коммитов, что не хранится) — в корневом `.clinerules`.
1. Один репозиторий — корневой (ROOT-001, 23.12), ветка `main`, автор коммитов
   `Smirnov_Ivan <ivansmi.go@yandex.ru>`; история начата заново — 5 коммитов по блокам
   (БАД 04.12 → ГРЛС 09.12 → правила 14.12 → агент 15.12 → окно и сборка 15.12);
   старые `.git` — в архиве `build\work\git_backup_2026-12-23\`.
2. Один общий `.gitignore` в корне (ROOT-005), разделы по блокам: корень (`.venv/`, `.idea/`,
   `logs/`, `config/settings.json`), агент/ГРЛС/БАД (`.idea/`, `.venv/`, `data/`, `logs/`,
   `results/`, `.env`; у БАД `instructions/*` кроме `.gitkeep`), общие (`__pycache__/`,
   `.clineignore`, `build\.venv|dist|work|release`).
3. Память проекта (`DATA_MEMORY\`) — в том же корневом репозитории (ROOT-006, 24.12): коммит один —
   код, правила и память. До 24.12 велась отдельным локальным репозиторием (ROOT-002), он удалён.

## Внешние сервисы и данные
1. LLM: `https://api.proxyapi.ru/v1`, модель по умолчанию `deepseek/deepseek-v4.1-flash-1017`,
   ответы в формате JSON.
2. ГРЛС (`grls.rosminzdrav.ru`): поиск, карточка, PDF-инструкция; жёсткие паузы, кэш по `routingGuid`.
3. БАД-сервер: поиск PDF через DuckDuckGo, домены аптек и справочников.
4. Вход: Excel с колонками «Номенклатура»/«Название», тип «отс/рх/бад», «Производитель».

## Секреты
1. `PROXYAPI_KEY` — в `config\settings.json` и в двух `.env` (`agent\.env`, `mcps\mcp_grls\.env`).
2. `.env` и `config\settings.json` в `.gitignore`; в релиз кладётся только `.env.example`.
3. Ключ никогда не попадает в журналы: в логах только факт наличия/отсутствия.

## Ограничения и известные особенности
1. Только Windows: пути с `\`, `.venv\Scripts`, DPI-awareness окна; exe не подписан — SmartScreen
   предупреждает при первом запуске.
2. Один exe невозможен: окну нужна сборка без консоли (`console=False`), а расчёту и серверу — stdio (см. `systemPatterns.md`); с ROOT-007 exe два.
3. Сайт ГРЛС нестабилен (503, 500): прогон на десятки препаратов идёт минуты — это норма; повторы — GR-002.
4. Тесты и линтер (ROOT-010, 25.12): `tests\` — 64 теста без сети и ключа (`pytest -q`, ~2 с),
   линтер `ruff check .`; настройки — `pyproject.toml` (набор правил `E4,E7,E9,F,W` и причины,
   почему расширенные не включены), зависимости — `requirements-test.txt` (без `fastmcp` и сборки),
   CI — `.github\workflows\ci.yml` (ubuntu, Python 3.13). `tests\conftest.py` добавляет `agent\`
   и `mcps\mcp_grls\` в `sys.path`, подменяет `fastmcp` заглушкой, уводит `CRM_HOME` во временную
   папку и убирает `PROXYAPI_KEY` из окружения — прогон ничего не пишет в проект. Ручная проверка
   по критериям приёмки остаётся для сетевых прогонов (ГРЛС, LLM).
5. Переводы строк — `* text=auto eol=lf` в корневом `.gitattributes` (ROOT-012, 25.12): в репозитории и в рабочей
   копии LF, независимо от `core.autocrlf` (у Git for Windows он `true`); бинарники (png/jpg/ico/xlsx/pdf/exe/zip)
   помечены `binary`. Встроенный `editor` не находил многострочный `old_text` в CRLF-файлах (однострочные правки
   проходили); после ROOT-012 файлы в рабочей копии — LF (`git ls-files --eol`: все `w/lf`), многострочные правки
   редактором проходят; запасной вариант — `jetbrains-pycharm__apply_patch`.

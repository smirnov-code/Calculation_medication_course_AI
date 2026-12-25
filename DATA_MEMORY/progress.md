> Обновлено: 2026-12-25 15:05.

# Progress — что работает, что осталось (корень)

## Что умеет окно и мост (проверено)
1. **Окно** (`gui/app.py`, `panels.py`, `actions.py`, `runner.py`): вкладки «Расчёт» и «Настройки»,
   выбор файла и перетаскивание, журнал в окне, кнопка «Стоп» с остановкой дерева процессов,
   «Открыть результат», настройки ключа/модели/адреса, DPI-awareness.
2. **Мост GUI → агент** (`gui/agent_runner.py`): считает Excel без диалога, коды возврата 0/1/2/3,
   маркеры для окна; проверен запуском из исходников и из exe.
3. **По замечаниям заказчика** (16.12): в корне релиза `Расчёт курса лекарств.exe` и «Инструкция
   к программе.txt», всё внутреннее — в `bin\`; ПКМ и Ctrl+V в поле ключа в любой раскладке;
   зелёная надпись «Сохранено» на 3 с; кнопка «Открыть лог» собирает «Полный лог <дата>.txt»
   (окно + агент + stderr + журнал сервера).
4. **Правки 21.12**: убран пунктир фокуса у вкладок; окно задаёт `PYTHONUTF8=1` дочерним процессам —
   на релизе 23.12 этого не хватило (кракозябры `�` в логах), вылечено в ROOT-003 (24.12: `force_utf8`
   в агенте, мосте и сервере — не полагается на переменные окружения).
5. **Индикаторы хода работы** (23.12): счётчики «Найдено инструкций: N из M» и «Обработано позиций:
   N из M»; агент печатает `@@PROGRESS@@ found|courses N M` (`agent\mcp_client.py`,
   `agent\excel_processor.py`), окно ловит маркер (`gui\runner.py` → `gui\app.py`, `gui\panels.py`),
   при старте счётчики сбрасываются. Проверено: `py_compile`, тест разбора маркера, сборка трёх exe 23.12.
6. **Сборка 24.12** (до ROOT-007): три exe пересобраны (`python build\build_all.py --skip-install`), релиз 317 МБ,
   копия на рабочем столе обновлена (настройки пользователя сохранены). Прогоны из релиза: 401 и 429 —
   одна строка `@@ERROR@@` и код 1, успешный `test_file.xlsx` — 3 из 3 (7/10/30 дней), stdout/stderr — UTF-8.

## Где смотреть остальное
- Агент (AG-001 и др.): `agent\projectbrief.md`, `systemPatterns.md`, `techContext.md`, `progress.md`.
- Сервер ГРЛС (GR-001, GR-002): `mcp_grls\projectbrief.md`, `systemPatterns.md`, `techContext.md`, `progress.md`.
- Сборка, окружения, пути `CRM_HOME`: корневые `techContext.md` и `systemPatterns.md`.

## Итоги корневых тикетов
1. **ROOT-001** (23.12): четыре локальных `.git` сведены в корневой; история начата заново — 5 коммитов
   по блокам, автор `Smirnov_Ivan`; в индексе 65 файлов (agent 10, mcps 33), старые `.git` — в архиве
   `build\work\git_backup_2026-12-23\`.
2. **ROOT-002** (23.12): память сведена в `DATA_MEMORY\`; модульные `.clinerules`/`.clineignore` (6 файлов)
   удалены — правила только из корня. (С 24.12 память — в корневом репозитории, см. ROOT-006.)
3. **ROOT-004** (23.12): модульные `.venv` удалены (~0,9 ГБ), разработка — на `.venv` в корне; корневой
   `requirements.txt` — единая точка входа; `DEV_PYTHON` в `gui\config.py` и `agent\mcp_client.py`.
   Модульные `.idea` (`agent\`, `mcps\mcp_grls\`, `mcps\mcp_bad\`) удалены 24.12 — осталась корневая.
4. **ROOT-005** (23.12): корневой `.gitignore` переписан по блокам (проверено `git check-ignore` —
   27 путей, коммит `384512b`); переупаковка `agent\` (7 плоских модулей) отклонена — плоские импорты
   завязаны на `gui\agent_runner.py`, `AGENT_MODULES` в spec и `Path(__file__).parent` в `app_log.py`.
5. **ROOT-006** (24.12): память сжата без потери фактов и включена в корневой репозиторий: внутренний
   `DATA_MEMORY\.git` и `README.md` удалены, `DATA_MEMORY/` убран из `.gitignore`, модульные
   `activeContext.md` удалены (их факты перенесены в `techContext.md` модулей); принцип «один факт —
   в одном месте» записан в `.clinerules`.
6. **ROOT-003** (24.12): кракозябры «�» в логах из exe. `force_utf8()` в `agent\app_log.py` (вызов в
   `setup()`), `_force_utf8()` в `gui\agent_runner.py` (первой строкой `main()`), reconfigure
   stdout/stderr в `mcps\mcp_grls\app_log.py`. Прогон из релиза 24.12: `agent_runner.exe` и
   `mcp_grls_server.exe` с перенаправленным выводом (без `PYTHONUTF8`/`PYTHONIOENCODING`) печатают
   кириллицу как UTF-8; `mcp_grls_server_stderr.log` и пути в `@@LOG@@`/`@@RESULT@@` целые.
7. **GUI-001** (24.12): понятные окна при ошибках расчёта. `gui\errors.py` — `explain(text)` (ключ 401/403,
   лимит 429, ключ не задан, файл не найден, модули агента, прочее); `gui\app.py` — `show_error()`:
   `messagebox.showerror` один раз на прогон (флаг `error_shown` сбрасывается в `actions.start_run`),
   вызов из `_handle` (событие `error`) и из `_finish` (код != 0 без маркера). Проверено: `explain()`
   на текстах ошибок из релиза 24.12, показ окна — 23.12 (исходники), живое окно GUI.exe 24.12 —
   «Ключ proxyapi.ru не принят» (подтвердил пользователь).

8. **ROOT-007** (24.12): два exe вместо трёх. `agent\app_log.py` → `agent_log.py`; модули сервера
   ГРЛС (`GRLS_MODULES`) вошли в `build\agent_runner.spec` (pathex на `mcps\mcp_grls`),
   `build\mcp_grls_server.spec` удалён; `gui\agent_runner.py --mcp-server` поднимает сервер
   (`_run_mcp_server`, в stdout ничего не печатает); `agent\mcp_client.py` в exe запускает
   `sys.executable --mcp-server` с `cwd = CRM_HOME`; `build\build_all.py` — без цели `grls`.
   Релиз 213,6 МБ вместо 317 МБ. Прогон из релиза 24.12: 3/3 (7/10/30 дней), `@@RESULT@@`/`@@DONE@@0`,
   в журнале агента «вид запуска exe … тот же exe … --mcp-server», в `bin\mcps\mcp_grls\results\logs`
   «инструкция сохранена (попытка 1/3)»; неверный ключ — одна строка `@@ERROR@@` и код 1 (exe и исходники);
   копия на рабочем столе обновлена с сохранением настроек и ключей.

9. **ROOT-008** (25.12): `agent\.env.example` (без ключа: `PROXYAPI_KEY=` пустой, модель и адрес — как `DEFAULT_MODEL`/`DEFAULT_BASE_URL` в `gui\config.py`) и `ARCHITECTURE.md` (92 строки; с 25.12 лежит в `docs\ARCHITECTURE.md`, см. ROOT-013): схема GUI → агент → MCP stdio → ГРЛС/LLM, 4 инструмента сервера, два exe, `CRM_HOME`, антибан и таймауты, кэши, защита от галлюцинаций; `git check-ignore` шаблон не накрывает.

10. **ROOT-012** (25.12): `.gitattributes` в корне — `* text=auto eol=lf` (переводы строк не зависят от
    `core.autocrlf`), бинарники (`png`/`jpg`/`jpeg`/`ico`/`xlsx`/`pdf`/`exe`/`zip`) — `binary`. В индексе уже был LF
    (`git add --renormalize .` — без изменений); рабочая копия переведена на LF документированной для `.gitattributes`
    последовательностью `git rm --cached -r .` + `git reset --hard` (`checkout-index -f -a` существующие файлы
    не перезаписывает): `git ls-files --eol` — 77 `w/lf` и пустой `.gitkeep`; `py_compile` модулей — ок,
    `.venv`, `.env`, `logs`, `results` не тронуты.

11. **ROOT-009** (25.12): корневой `README.md` (81 строка): английская шапка, «Что это», три скриншота
    окна из релиза (`screenshots\main_window.png`, `settings_window.png`, `error_window.png` — снял
    пользователь), таблица «до → после», схема, запуск из исходников, «Что демонстрирует», ограничения,
    ссылки на `ARCHITECTURE.md`, `DATA_MEMORY\`, `build\README.md`. `examples\`: `example_input.xlsx`
    (3 строки отс/рх/бад) и `example_result.xlsx` (данные прогона 23.12, оформление
    `excel_styles.style_result_file`), ключа и личных данных нет. Расширение снимков — `.png` строчными:
    на GitHub пути чувствительны к регистру.

12. **ROOT-010** (25.12): тесты pytest без сети и ключа (`tests\` — `conftest.py`, 6 файлов тестов,
    фикстура `grls_search.html`; 64 теста), `pyproject.toml` (pytest + ruff, набор `E4,E7,E9,F,W`),
    `requirements-test.txt` (без `fastmcp` — заглушка в `conftest.py`), `.github\workflows\ci.yml`,
    бейдж CI в `README.md`. Первый прогон CI упал (код 2, `No module named 'gui'`): консольный
    `pytest.exe` не добавляет корень проекта в `sys.path` — в `conftest.py` добавлен корень.
    Второй прогон зелёный, бейдж «CI - passing»; локально `pytest.exe -q` — 64 passed, `ruff` чисто.
    Экшены — `actions/checkout@v7`, `actions/setup-python@v7` (Node.js 24 вместо 20).
13. **ROOT-011** (25.12): гигиена и публикация. `.gitignore` — добавлены `.pytest_cache/` и `.ruff_cache/`;
    `screenshots/` и `examples/` не игнорируются. История проверена на секреты: в коммитах только
    `.env.example`, реального ключа нет (фейки `sk-test`/`sk-new` — в `tests\test_env_files.py`).
    `git ls-files` — 94 файла, в индекс не попали `.idea/`, `logs/`, `results/`, `data/`, `.venv/`,
    `build\dist|work|release`, `config\settings.json`. `origin` → `github.com/smirnov-code/Calculation_medication_course_AI`,
    `main` запушена (коммит `62803a0`), вход — Git Credential Manager (браузер, аккаунт `smirnov-code`).
    Осталось на стороне GitHub (делает пользователь): `LICENSE` (MIT), описание, topics, закрепление репозитория.
14. **ROOT-013** (25.12): `ARCHITECTURE.md` перенесён в `docs\ARCHITECTURE.md` (`git mv`), в шапке файла
    пометка «пути — от корня репозитория»; в `README.md` («Что смотреть дальше») — ссылка
    `[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)`. В корне остались только нужные GitHub и инструментам
    файлы: `README.md`, `LICENSE`, `.gitignore`, `.gitattributes`, `pyproject.toml`, `requirements*.txt`.
    `git ls-files` — 92 файла (94 было до закрытия ROOT-010 и ROOT-011: удалены два файла тикетов).
15. **ROOT-014** (25.12): позиционирование — софт для категорийных менеджеров (товарные матрицы),
    а не для кассы: курс кладётся в карточку товара и выводится на кассе, но считается заранее,
    в базах, — подтормаживания ГРЛС не критичны. `README.md`: английская шапка и «Что это»
    переписаны, добавлен раздел «Выгода» (оклад 80 000 ₽/мес, 168 ч → ≈ 476 ₽/ч и ≈ 7,9 ₽/мин;
    1,5 мин на позицию ≈ 12 ₽; 100 позиций — 2,5 ч ≈ 1 190 ₽ против ≈ 50 мин машины и 5–10 мин
    проверки, экономия ≈ 2,4 ч ≈ 1 100 ₽; 1 000 позиций — 25 ч ≈ 11 900 ₽ против ≈ 8 ч машины
    и 15–30 мин проверки, экономия ≈ 24,5 ч ≈ 11 700 ₽; машинное время ≈ 30 с на позицию —
    оценка по паузам антибана); в «Ограничениях» — ГРЛС нестабилен, но для матрицы не критично.
    `docs\ARCHITECTURE.md` — «строка выгрузки» вместо «строки из чека». `projectbrief.md` (корень,
    агент, сервер ГРЛС) — задача и пользователи. Код, промпты и тексты окна не менялись: там
    остались «чек»/«касса» (`gui\actions.py` — заголовок диалога, промпты `agent\llm_course.py`,
    `mcps\mcp_grls\llm_tasks.py`, `grls_select.py`), правка потребует пересборки exe.

## Осталось сделать
1. `mcp_bad`: сервер умеет искать инструкции БАДов (DuckDuckGo), но агент его не вызывает — БАДы пока идут заглушкой «Сеть».
2. На GitHub в браузере: `LICENSE` (MIT), описание репозитория, topics (`python`, `llm`, `mcp`, `fastmcp`, `excel`, `pyinstaller`, `ai-agent`), закрепить репозиторий на профиле.
3. `ROOT-015` (`tickets.md`, todo): тексты в коде под новое позиционирование — «Выберите Excel-файл из кассы» (`gui\actions.py`), docstrings и промпты про «кассовый чек» (`agent\llm_course.py`, `agent\mcp_client.py`, `mcps\mcp_grls\server.py`, `llm_tasks.py`, `grls_select.py`); делать вместе с пересборкой exe (в планах).

## Известные проблемы (остальное — `techContext.md`)
1. **Размер релиза**: 317 МБ было до ROOT-007 (библиотеки дублировались в двух бандлах); сейчас 213,6 МБ — два exe.
2. **Ключ в `.env`**: при копировании папки программы на другой компьютер ключ уезжает вместе с ней — ожидаемо, но требует аккуратности.
3. **`agent\data` в релизе отсутствует**: `select_file()` (консольный режим) рассчитан на исходники; в релизе файл передаёт окно.

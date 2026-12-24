# Сборка программы в один каталог

Один `.exe` собрать нельзя: окно намеренно лёгкое и без консоли (`console=False`),
а расчёту и MCP-серверу ГРЛС нужна консоль (stdio-протокол). Поэтому собираются
**два exe**: окно и расчёт, в бандл которого входит и сервер ГРЛС — тот же exe
запускает его с ключом `--mcp-server` (ROOT-007). Пользователь запускает
**одну программу `Расчёт курса лекарств.exe`** — окно само вызывает расчёт.

## Как собрать

Из корня проекта (нужен только Python 3.13 — остальное скрипт поставит сам):

```powershell
python build\build_all.py
```

Что произойдёт:
1. Создастся сборочное окружение `build\.venv` и в него встанут PyInstaller,
   pandas, openpyxl, fastmcp, pymupdf, httpx, python-dotenv, beautifulsoup4.
2. Соберутся два exe.
3. Появится готовая папка `build\release\Расчёт курса лекарств\`.

Повторная сборка после правок кода (зависимости уже стоят):

```powershell
python build\build_all.py --skip-install
```

Собрать только окно (быстро, ~20 с): `python build\build_all.py --skip-install --target gui`.

## Что получается

```
build\release\Расчёт курса лекарств\
├── Расчёт курса лекарств.exe    программа (onefile, без консоли, ~15 МБ)
├── Инструкция к программе.txt   как пользоваться
└── bin\                         всё внутреннее — в корне не мешает
    ├── agent_runner\            расчёт: pandas, fastmcp, pymupdf, openpyxl
    │                            (тем же exe с --mcp-server — сервер ГРЛС)
    ├── agent\.env.example       образец: ключ, модель, адрес API
    └── mcps\mcp_grls\.env.example
```

Папки `bin\agent\logs`, `bin\agent\results`, `bin\mcps\mcp_grls\results`
появляются при первом расчёте — они создаются рядом с программой, а не во
временной папке.

## Как всё связано в собранной программе

```
Расчёт курса лекарств.exe  ──запускает──►  bin\agent_runner\agent_runner.exe
                                                │
                                                ├── agent_* (pandas, openpyxl, pymupdf)
                                                └── MCP по stdio ──► agent_runner.exe --mcp-server
```

Второй процесс — тот же exe: с ключом `--mcp-server` он не считает Excel,
а поднимает MCP-сервер ГРЛС (ROOT-007). Поэтому библиотеки лежат в бандле
один раз.

Окно передаёт дочерним процессам переменную окружения `CRM_HOME` — это папка
`bin` рядом с программой. По ней агент и сервер понимают, куда писать `.env`,
журналы и результаты. Правки путей в модулях — задачи AG-001 и GR-001.

## Что не попадает в релиз

- `bin\config\settings.json` — личные настройки с ключом (создаются пользователем);
- `bin\agent\.env` и `bin\mcps\mcp_grls\.env` — там тоже ключ (создаются окном);
- `bin\agent\logs`, `bin\agent\results`, `bin\mcps\mcp_grls\results`, а также
  служебные папки сборки `build\dist\`, `build\release\`, `build\.venv`.

## Если PyInstaller ругается

- `No module named PyInstaller` — повторите запуск без `--skip-install`.
- Сборка падает на `mcp.cli` — этот подмодуль намеренно исключён в spec-файлах:
  он завершает процесс при импорте, а для работы через stdio не нужен.
- Если не работает перетаскивание файла в окно — проверьте, что в сборке
  остался `--collect-all tkinterdnd2` (это делает `build\gui.spec`).

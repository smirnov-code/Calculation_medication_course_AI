# ROOT-008. Шаблон .env агента и ARCHITECTURE.md

- Статус: todo
- Создан: 2026-12-24 18:51
- Сначала: нет

## Почему
`gui\README.md` и `build\README.md` ссылаются на `agent\.env.example`, но в репозитории его нет:
человек, склонировавший проект, не видит, какие переменные нужны агенту. Архитектура описана только
в памяти проекта (`DATA_MEMORY\systemPatterns.md`), а тому, кто открыл репозиторий, нужен
`ARCHITECTURE.md` на один экран: MCP stdio, почему два exe, антибан, кэш, `CRM_HOME`.

## Что сделать
1. Создать `agent\.env.example` по образцу `mcps\mcp_grls\.env.example`: `PROXYAPI_KEY=`,
   `LLM_MODEL=deepseek/deepseek-v4.1-flash-1017`, `LLM_BASE_URL=https://api.proxyapi.ru/v1`
   (значения — как `DEFAULT_MODEL` и `DEFAULT_BASE_URL` в `gui\config.py`). Ключа внутри нет.
2. Проверить, что шаблон не игнорируется: `git check-ignore -v agent/.env.example` (правило
   `agent/.env` не должно накрывать `.env.example`).
3. Написать `ARCHITECTURE.md` в корне: схема `GUI → агент → MCP stdio → ГРЛС/LLM`; 4 инструмента
   сервера; почему два exe (`console=False` у окна против stdio у расчёта, ROOT-007); контракт
   `CRM_HOME`; антибан и таймауты; кэши (карточка и PDF по `routingGuid`, раздел и расчёт — по PDF);
   защита от галлюцинаций (JSON с валидацией, пересчёт `ceil`, fallback по ключевым словам).
4. Факты брать из `DATA_MEMORY\systemPatterns.md` и `DATA_MEMORY\techContext.md`; ссылки — на
   `build\README.md`, `gui\README.md`, `mcps\mcp_grls\.env.example`.

## Готово, если
1. `agent\.env.example` есть в git, `git check-ignore` его не накрывает, ключа в файле нет.
2. `ARCHITECTURE.md` в корне, укладывается в один экран (до ~120 строк), схема совпадает с фактами кода.
3. Все упомянутые в файле пути и имена модулей существуют (сверить с `git ls-files`).
4. Не сломано: `.env` и `config\settings.json` не попали в индекс, `git status` чистый после коммита.

## Ограничения задачи
- Максимум 300 строк на файл; комментарии и текст по-русски.
- Ключей и реальных значений `.env` не класть; `.venv` не трогать.

## Состояние
- 2026-12-24 18:51: тикет создан, статус `todo`.

# ROOT-011. Публикация на GitHub: гигиена репозитория и первый push

- Статус: in-progress
- Создан: 2026-12-24 18:51
- Сначала: ROOT-008, ROOT-009, ROOT-010

## Почему
Репозиторий только локальный — `git remote` пуст, проект никто не видит. Перед публикацией нужно
убедиться, что наружу не уедет лишнее (`.env`, `config\settings.json`, `.venv`, журналы) и что в
истории коммитов никогда не было ключа, а `.gitignore` закрывает артефакты тестов.

## Что сделать
1. `.gitignore`: добавить `.pytest_cache/` и `.ruff_cache/`; проверить, что `screenshots\` и
   `examples\` не игнорируются.
2. Проверить всю историю на секреты: `git log --all -p | Select-String 'PROXYAPI_KEY='` и поиск
   `sk-`; убедиться, что `config\settings.json` и `.env` никогда не попадали в коммиты.
3. `git status` чистый; `git ls-files` — обзор: нет `.idea/`, `logs/`, `results/`, `data/`,
   `build\dist|work|release`.
4. Создать пустой репозиторий на GitHub (без README и LICENSE), `git remote add origin <url>`,
   `git push -u origin main`.
5. На GitHub: описание, topics (`python`, `llm`, `mcp`, `fastmcp`, `excel`, `pyinstaller`,
   `ai-agent`), закрепить репозиторий на профиле. `LICENSE` (MIT) добавляет пользователь.
6. Проверить, что CI запустился и зелёный, бейдж в README открывается.

## Готово, если
1. `git remote -v` показывает origin; `main` запушена; на GitHub тот же набор файлов, что в `git ls-files`.
2. В истории и в файлах нет ключа proxyapi и `config\settings.json`.
3. CI на GitHub зелёный, бейдж открывается; README отображается с картинками по относительным путям.
4. Не сломано: локальные `.env`, `config\settings.json`, `.venv` и `build\` на месте — ничего не удалено.

## Ограничения задачи
- **Запрещено**: `git clean -xdf`, `git clean -xffd` и любые массовые удаления.
- История не переписывается без нужды; собранные exe и архивы не публикуются.

## Состояние
- 2026-12-24 18:51: тикет создан, статус `todo`.
- 2026-12-25: `.gitignore` — добавлены `.pytest_cache/` и `.ruff_cache/`, `screenshots/` и `examples/` не игнорируются (проверено `git check-ignore`). История проверена: в коммитах только `.env.example`, реального ключа нет (`PROXYAPI_KEY=` со значением — только фейки `sk-test`/`sk-new` в `tests\\test_env_files.py`). `git ls-files` — 94 файла, запрещённых путей нет. `origin` добавлен на `main`, push не прошёл: нет сохранённых учётных данных GitHub.

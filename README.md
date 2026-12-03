# NeyStore

Магазин приложений для Linux: установка популярных программ в один клик.

## Установка одной командой

```bash
curl -fsSL https://github.com/Bublik148867/neystore/releases/latest/download/install.sh | bash
```

Ставит NeyStore в `~/.local/share/neystore/app`, добавляет значок в меню и на рабочий стол и запускает.

## Запуск из папки с кодом

```bash
pip install -r requirements.txt   # или: sudo pacman -S pyside6
python3 main.py
```

## Как добавить приложение

Откройте `apps.json` и добавьте запись в список `apps`.

Приложение из Flathub:

```json
{
  "name": "Krita",
  "description": "Программа для цифрового рисования.",
  "category": "Графика",
  "flatpak_id": "org.kde.krita"
}
```

Приложение, которое ставится скриптом (`"type": "script"`):

```json
{
  "name": "Claude Code",
  "description": "ИИ-помощник для программирования в терминале.",
  "category": "Разработка",
  "type": "script",
  "install": "curl -fsSL https://claude.ai/install.sh | bash",
  "uninstall": "rm -f ~/.local/bin/claude && rm -rf ~/.local/share/claude",
  "check": "test -e ~/.local/bin/claude"
}
```

- `install` / `uninstall` выполняются через `bash -c` от имени пользователя.
- `check` должен завершаться с кодом 0, если приложение установлено.
- Необязательное поле `remote` (по умолчанию `flathub`) — из какого Flatpak-репозитория ставить.
- Необязательное поле `icon` — ссылка на PNG-иконку. Для приложений с Flathub иконка подтягивается сама
  и кешируется в `~/.cache/neystore/icons`; если иконки нет, рисуется цветная плашка с буквой.

- Необязательное поле `desktop` (для `script`) — путь к `.desktop`-файлу, который создаёт установщик.
  Тогда NeyStore перед установкой спросит, положить ли ярлык на рабочий стол. Для Flatpak спрашивает всегда.
- Необязательное поле `requires` — список того, что нужно поставить заранее (`flatpak_id` или название),
  например `"requires": ["org.vinegarhq.Sober"]` у Masterstrap.

Другой файл со списком можно указать через переменную `NEYSTORE_APPS=/путь/к/apps.json`.

## Как выпустить обновление

Один раз: создай репозиторий на GitHub и впиши его в `neystore/__init__.py`:

```python
UPDATE_REPO = "твой-логин/neystore"
```

Каждый раз, когда выпускаешь новую версию:

```bash
python3 tools/release.py 0.2.0 "Что нового в этой версии"
```

Скрипт поднимет номер версии, соберёт `dist/NeyStore.zip` и `dist/update.json` и подскажет,
как выложить их в релиз на GitHub (если установлен `gh`, выложит сам).
У всех, кто откроет NeyStore, сверху появится «Вышла новая версия… [Обновить]» —
программа скачает обновление, проверит контрольную сумму, установит его и перезапустится.

`python3 tools/release.py` без аргументов просто пересобирает архив текущей версии.

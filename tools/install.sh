#!/usr/bin/env bash
# Установка NeyStore одной командой:
#   curl -fsSL https://github.com/Bublik148867/neystore/releases/latest/download/install.sh | bash
# Ставит всё в домашнюю папку, добавляет значок в меню и на рабочий стол и запускает магазин.
set -euo pipefail

REPO="Bublik148867/neystore"
ZIP_URL="${NEYSTORE_ZIP_URL:-https://github.com/$REPO/releases/latest/download/NeyStore.zip}"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/neystore/app"

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

say "Скачиваю NeyStore…"
if command -v curl >/dev/null 2>&1; then
    curl -fL --progress-bar "$ZIP_URL" -o "$tmp/NeyStore.zip"
elif command -v wget >/dev/null 2>&1; then
    wget -q --show-progress -O "$tmp/NeyStore.zip" "$ZIP_URL"
else
    echo "Нужен curl или wget."; exit 1
fi

say "Распаковываю…"
mkdir -p "$tmp/x"
if command -v python3 >/dev/null 2>&1; then
    python3 -m zipfile -e "$tmp/NeyStore.zip" "$tmp/x"
elif command -v bsdtar >/dev/null 2>&1; then
    bsdtar -xf "$tmp/NeyStore.zip" -C "$tmp/x"
elif command -v unzip >/dev/null 2>&1; then
    unzip -q "$tmp/NeyStore.zip" -d "$tmp/x"
else
    echo "Нечем распаковать архив. Установи python3 или unzip и повтори."; exit 1
fi
[ -f "$tmp/x/neystore/run.sh" ] || { echo "Архив скачался с ошибкой, повтори команду."; exit 1; }

mkdir -p "$DATA/neystore"
rm -rf "$APP.old"
[ ! -d "$APP" ] || mv "$APP" "$APP.old"
mv "$tmp/x/neystore" "$APP"
rm -rf "$APP.old"
chmod +x "$APP/run.sh"

say "Добавляю NeyStore в меню и на рабочий стол…"
icon_dir="$DATA/icons/hicolor/256x256/apps"
apps_dir="$DATA/applications"
mkdir -p "$icon_dir" "$apps_dir"
cp -f "$APP/neystore/assets/icon-256.png" "$icon_dir/neystore.png"
cat > "$apps_dir/neystore.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=NeyStore
Comment=Магазин приложений
Exec=bash "$APP/run.sh"
Icon=neystore
Terminal=false
Categories=System;PackageManager;
EOF
chmod +x "$apps_dir/neystore.desktop"

desk=$(xdg-user-dir DESKTOP 2>/dev/null || true)
if [ -z "$desk" ] || [ "$desk" = "$HOME" ]; then desk="$HOME/Desktop"; fi
if [ -d "$desk" ]; then
    cp -f "$apps_dir/neystore.desktop" "$desk/neystore.desktop"
    chmod +x "$desk/neystore.desktop"
    if command -v gio >/dev/null 2>&1; then
        gio set "$desk/neystore.desktop" metadata::trusted true 2>/dev/null || true
    fi
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$apps_dir" 2>/dev/null || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$DATA/icons/hicolor" 2>/dev/null || true
fi

rm -rf "$tmp"
trap - EXIT
if [ -n "${NEYSTORE_NO_LAUNCH:-}" ]; then
    say "Установлено в $APP"
    exit 0
fi

say "Запускаю NeyStore (в первый раз — пара минут)…"
cd "$APP"
# Скрипт пришёл через «curl | bash», поэтому ввод пароля берём с клавиатуры, а не из трубы
if { : </dev/tty; } 2>/dev/null; then
    exec bash run.sh </dev/tty
fi
exec bash run.sh

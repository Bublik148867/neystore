#!/usr/bin/env bash
# Запуск NeyStore. При первом запуске сам доустанавливает всё, что нужно.
cd "$(dirname "$(readlink -f "$0")")" || exit 1

VENV="${XDG_DATA_HOME:-$HOME/.local/share}/neystore/venv"

# 1) PySide6 уже есть в системе
if [ -z "$NEYSTORE_FORCE_VENV" ] && python3 -c "import PySide6" 2>/dev/null; then
    exec python3 main.py "$@"
fi

# 2) PySide6 уже поставлен в собственное окружение NeyStore
if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import PySide6" 2>/dev/null; then
    exec "$VENV/bin/python" main.py "$@"
fi

# 3) Первый запуск. Сначала системные пакеты, которых может не быть на свежей системе.
OS_RELEASE="${NEYSTORE_OS_RELEASE:-/etc/os-release}"
ID="" ; ID_LIKE=""
[ -r "$OS_RELEASE" ] && . "$OS_RELEASE"
case " $ID $ID_LIKE " in
    *" arch "*)                PM=arch ;;
    *" debian "*|*" ubuntu "*) PM=debian ;;
    *" fedora "*|*" rhel "*)   PM=fedora ;;
    *)                         PM="" ;;
esac

pkg() {  # имя пакета для нужной вещи в этом дистрибутиве
    case "$PM:$1" in
        arch:python)   echo python ;;
        arch:xcb)      echo xcb-util-cursor ;;
        debian:python) echo python3 ;;
        debian:venv)   echo python3-venv ;;
        debian:xcb)    echo libxcb-cursor0 ;;
        fedora:python) echo python3 ;;
        fedora:xcb)    echo xcb-util-cursor ;;
        *:curl)        [ -n "$PM" ] && echo curl ;;
    esac
}
has_lib() { compgen -G "/usr/lib*/$1*" >/dev/null || compgen -G "/usr/lib*/*/$1*" >/dev/null; }

missing=()
command -v python3 >/dev/null 2>&1 || missing+=(python)
python3 -c "import venv, ensurepip" 2>/dev/null || missing+=(venv)
has_lib libxcb-cursor.so.0 || missing+=(xcb)
command -v curl >/dev/null 2>&1 || missing+=(curl)

pkgs=()
for m in "${missing[@]}"; do
    p=$(pkg "$m")
    [ -n "$p" ] && [[ " ${pkgs[*]} " != *" $p "* ]] && pkgs+=("$p")
done

if [ ${#pkgs[@]} -gt 0 ]; then
    SUDO=sudo
    [ "$(id -u)" = 0 ] && SUDO=""
    case $PM in
        arch)   cmd="$SUDO pacman -S --needed --noconfirm ${pkgs[*]}" ;;
        debian) cmd="$SUDO apt-get update && $SUDO apt-get install -y ${pkgs[*]}" ;;
        fedora) cmd="$SUDO dnf install -y ${pkgs[*]}" ;;
    esac
    echo "Нужно доустановить: ${pkgs[*]}"
    if [ -n "$NEYSTORE_DRYRUN" ]; then echo "[dry-run] $cmd"; exit 0; fi
    echo "Введи пароль от компьютера (символы не видны — это нормально) и нажми Enter."
    if ! eval "$cmd"; then
        echo
        echo "Не получилось установить: ${pkgs[*]}"
        echo "Проверь интернет и запусти ещё раз."
        exit 1
    fi
elif [ ${#missing[@]} -gt 0 ] && [ -z "$PM" ]; then
    echo "Не знаю этот дистрибутив. Если не запустится, установи: python3, python3-venv, libxcb-cursor."
fi
[ -n "$NEYSTORE_DRYRUN" ] && { echo "[dry-run] всё есть, ставить нечего"; exit 0; }

if ! command -v python3 >/dev/null 2>&1; then
    echo "Не найден Python 3. Установи его и запусти ещё раз."
    exit 1
fi

echo "Скачиваю библиотеку для окна (около 90 МБ, пара минут)…"
if ! python3 -m venv "$VENV"; then
    rm -rf "$VENV"
    echo "Не получилось создать окружение Python. Установи python3-venv и запусти ещё раз."
    exit 1
fi
if ! "$VENV/bin/python" -m pip install -q --disable-pip-version-check "PySide6-Essentials>=6.5"; then
    echo "Не удалось скачать PySide6. Проверь интернет и запусти ещё раз."
    exit 1
fi
echo "Готово, запускаю NeyStore…"
exec "$VENV/bin/python" main.py "$@"

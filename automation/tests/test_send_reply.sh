#!/usr/bin/env bash
# BL-095: снимок ответа до отправки, печать только нового куска. Xorg не стартует.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
sh="$root/automation/cursor-stand.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

extract() {
  awk -v fn="$1" '
    $0 ~ ("^" fn "\\(\\)") {p=1}
    p {print}
    p && /^}/ {exit}
  ' "$sh"
}

# Нет адреса — выход 2 до python.
(
  eval "$(extract cmd_send_reply)"
  python3() { echo "python без адреса" >&2; exit 9; }
  cmd_composer_send() { echo "send без адреса" >&2; exit 9; }
  cmd_send_reply 'hello'
) >"$tmp/noid.out" 2>"$tmp/noid.err" && rc=0 || rc=$?
[ "$rc" = 2 ]
grep -q 'нужен --id или --current' "$tmp/noid.err"
[ ! -s "$tmp/noid.out" ]

# Пустая защита — до снимка ответа.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_send_reply)"
  ARCHIVE_PROTECTED_IDS=
  ARCHIVE_PROTECTED_NAMES=
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      *) echo "python после пустой защиты: $*" >&2; exit 9 ;;
    esac
  }
  cmd_composer_send() { echo "send после пустой защиты" >&2; exit 9; }
  cmd_send_reply --id bc-target hello
) >"$tmp/empty.out" 2>"$tmp/empty.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'список защиты пуст' "$tmp/empty.err"

# Защищённый id — снимок не читается.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_send_reply)"
  ARCHIVE_PROTECTED_IDS=bc-target
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      *) echo "python на защищённом id: $*" >&2; exit 9 ;;
    esac
  }
  cmd_composer_send() { echo "send на защищённом id" >&2; exit 9; }
  cmd_send_reply --id bc-target hello
) >"$tmp/prot.out" 2>"$tmp/prot.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'защищённая сессия' "$tmp/prot.err"

# Отказ отправки чтение нового ответа не начинает.
# Счётчик — файл: вызов python внутри $() идёт в подоболочке.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract send_reply_restore)"
  eval "$(extract cmd_send_reply)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  REPLY_WAIT_SEC=5
  : >"$tmp/fail.calls"
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      selected) printf 'bc-prev\n' ;;
      reply-current) echo x >>"$tmp/fail.calls"; printf 'OLD\n' ;;
      *) echo "лишний python: $*" >&2; exit 9 ;;
    esac
  }
  cmd_composer_send() { return 1; }
  glass_focus_bcid() { :; }
  sleep() { echo "sleep после отказа" >&2; exit 9; }
  cmd_send_reply --id bc-target hello
) >"$tmp/fail.out" 2>"$tmp/fail.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
[ "$(wc -l <"$tmp/fail.calls" | tr -d ' ')" = 1 ]
[ ! -s "$tmp/fail.out" ]

# Новый кусок печатается. Прежний — нет.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract send_reply_restore)"
  eval "$(extract cmd_send_reply)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  REPLY_WAIT_SEC=5
  : >"$tmp/new.calls"
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      selected) printf 'bc-prev\n' ;;
      reply-current)
        echo x >>"$tmp/new.calls"
        n=$(wc -l <"$tmp/new.calls" | tr -d ' ')
        if [ "$n" -ge 2 ]; then printf 'NEW\nline\n'; else printf 'OLD\nline\n'; fi
        ;;
      *) echo "лишний python: $*" >&2; exit 9 ;;
    esac
  }
  cmd_composer_send() { printf 'SENT\n'; return 0; }
  glass_focus_bcid() { :; }
  sleep() { :; }
  cmd_send_reply --id bc-target hello
) >"$tmp/new.out" 2>"$tmp/new.err" && rc=0 || rc=$?
[ "$rc" = 0 ]
grep -q 'NEW' "$tmp/new.out"
grep -q 'line' "$tmp/new.out"
! grep -q 'OLD' "$tmp/new.out"
[ "$(wc -l <"$tmp/new.calls" | tr -d ' ')" = 2 ]

# Тот же текст до потолка не печатается.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract send_reply_restore)"
  eval "$(extract cmd_send_reply)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  REPLY_WAIT_SEC=2
  : >"$tmp/same.calls"
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      selected) printf 'bc-prev\n' ;;
      reply-current) echo x >>"$tmp/same.calls"; printf 'OLD\n' ;;
      reply-under) ;;
      *) echo "лишний python: $*" >&2; exit 9 ;;
    esac
  }
  cmd_composer_send() { return 0; }
  cmd_shot() { printf '/tmp/shot.png\n'; }
  glass_focus_bcid() { :; }
  sleep() { :; }
  cmd_send_reply --id bc-target hello
) >"$tmp/same.out" 2>"$tmp/same.err" && rc=0 || rc=$?
[ "$rc" = 4 ]
[ "$(wc -l <"$tmp/same.calls" | tr -d ' ')" = 3 ]
[ ! -s "$tmp/same.out" ]
grep -q 'новый ответ не появился' "$tmp/same.err"

# --dry-run индекс не читает.
(
  eval "$(extract cmd_send_reply)"
  python3() { echo "python на dry-run" >&2; exit 9; }
  cmd_composer_send() {
    [ "$1" = "--dry-run" ] || { echo "нет --dry-run" >&2; exit 9; }
    [ "$2" = "--id" ] || { echo "нет --id" >&2; exit 9; }
    printf 'DRY\n'
    return 0
  }
  cmd_send_reply --dry-run --id bc-target hello
) >"$tmp/dry.out" 2>"$tmp/dry.err" && rc=0 || rc=$?
[ "$rc" = 0 ]
grep -q 'DRY' "$tmp/dry.out"

# Экран: индекс не сменился, два одинаковых чтения дают ответ.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract send_reply_restore)"
  eval "$(extract cmd_send_reply)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  REPLY_WAIT_SEC=5
  : >"$tmp/screen.calls"
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      selected) printf 'bc-prev\n' ;;
      reply-current) printf 'OLD\n' ;;
      reply-under)
        echo x >>"$tmp/screen.calls"
        n=$(wc -l <"$tmp/screen.calls" | tr -d ' ')
        if [ "$n" -ge 2 ]; then printf 'kestrel\n'; fi
        ;;
      *) echo "лишний python: $*" >&2; exit 9 ;;
    esac
  }
  cmd_composer_send() {
    case " $* " in
      *" --stay "*) ;;
      *) echo "нет --stay" >&2; exit 9 ;;
    esac
    return 0
  }
  cmd_shot() { printf '/tmp/shot.png\n'; }
  glass_focus_bcid() { :; }
  sleep() { :; }
  cmd_send_reply --id bc-target hello
) >"$tmp/screen.out" 2>"$tmp/screen.err" && rc=0 || rc=$?
[ "$rc" = 0 ]
grep -qx 'kestrel' "$tmp/screen.out"
[ "$(wc -l <"$tmp/screen.calls" | tr -d ' ')" = 3 ]

echo "send-reply gates ok"

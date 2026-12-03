#!/usr/bin/env bash
# BL-086…BL-092: адрес, защита и занятость до клика. Xorg не стартует.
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

# Выход 2 раньше adopt и раньше любого python.
(
  eval "$(extract cmd_composer_send)"
  python3() { echo "python вызван без адреса" >&2; exit 9; }
  adopt_if_live() { echo "adopt без адреса" >&2; exit 9; }
  xdotool() { echo "xdotool без адреса" >&2; exit 9; }
  cmd_composer_send 'hello'
) >"$tmp/noid.out" 2>"$tmp/noid.err" && rc=0 || rc=$?
[ "$rc" = 2 ]
grep -q 'нужен --id или --current' "$tmp/noid.err"
[ ! -s "$tmp/noid.out" ]

# Пустые списки защиты отказывают до send-block и до adopt.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_composer_send)"
  ARCHIVE_PROTECTED_IDS=
  ARCHIVE_PROTECTED_NAMES=
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      *) echo "python дальше защиты: $*" >&2; exit 9 ;;
    esac
  }
  adopt_if_live() { echo "adopt после пустой защиты" >&2; exit 9; }
  xdotool() { echo "xdotool после пустой защиты" >&2; exit 9; }
  cmd_composer_send --id bc-target hello
) >"$tmp/empty.out" 2>"$tmp/empty.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'список защиты пуст' "$tmp/empty.err"

# Совпадение id — отказ до клика.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_composer_send)"
  ARCHIVE_PROTECTED_IDS=bc-target
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      *) echo "python после защищённого id: $*" >&2; exit 9 ;;
    esac
  }
  adopt_if_live() { echo "adopt на защищённом id" >&2; exit 9; }
  cmd_composer_send --id bc-target hello
) >"$tmp/prot.out" 2>"$tmp/prot.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'защищённая сессия' "$tmp/prot.err"

# Свой ход и чужой ход на том же воркере — отказ до adopt.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_composer_send)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      send-block) printf 'self\tbc-target\n'; return 1 ;;
      *) echo "python после self: $*" >&2; exit 9 ;;
    esac
  }
  adopt_if_live() { echo "adopt при своём ходе" >&2; exit 9; }
  cmd_composer_send --id bc-target hello
) >"$tmp/self.out" 2>"$tmp/self.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'ход уже идёт у bc-target' "$tmp/self.err"

(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_composer_send)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      resolve) printf 'bc-target\nname\n/ws\n' ;;
      send-block) printf 'other\tbc-busy\n'; return 1 ;;
      *) echo "python после other: $*" >&2; exit 9 ;;
    esac
  }
  adopt_if_live() { echo "adopt при чужом ходе" >&2; exit 9; }
  cmd_composer_send --id bc-target hello
) >"$tmp/other.out" 2>"$tmp/other.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'воркер занят вкладкой bc-busy' "$tmp/other.err"

# --current печатает id до клика.
(
  eval "$(extract archive_protection_ok)"
  eval "$(extract cmd_composer_send)"
  ARCHIVE_PROTECTED_IDS=bc-keep
  ARCHIVE_PROTECTED_NAMES='^keep$'
  GLASS_AGENTS=/tmp/glass
  python3() {
    case "$2" in
      selected) echo bc-current ;;
      resolve) printf 'bc-current\ncur\n/ws\n' ;;
      send-block) printf 'self\tbc-current\n'; return 1 ;;
      *) echo "python после current: $*" >&2; exit 9 ;;
    esac
  }
  adopt_if_live() { echo "adopt на current" >&2; exit 9; }
  cmd_composer_send --current hello
) >"$tmp/cur.out" 2>"$tmp/cur.err" && rc=0 || rc=$?
[ "$rc" = 1 ]
grep -q 'composer-send: --current bc-current' "$tmp/cur.out"

# Неудачный возврат окна не затирает уже доказанную отправку.
(
  eval "$(extract composer_send_finish)"
  glass_focus_bcid() { return 1; }
  composer_send_finish 0 bc-target bc-prev prev 0
) >"$tmp/back.out" 2>"$tmp/back.err"
grep -q 'окно осталось на bc-target' "$tmp/back.err"
(
  eval "$(extract composer_send_finish)"
  glass_focus_bcid() { echo called; return 0; }
  composer_send_finish 0 bc-target bc-prev prev 1
) >"$tmp/stay.out" 2>"$tmp/stay.err"
[ ! -s "$tmp/stay.out" ]

awk '
  /^cmd_composer_send\(\)/ {p=1}
  p && /adopt_if_live/ && !seen {print "adopt раньше выхода 2" > "/dev/stderr"; exit 1}
  p && /нужен --id или --current/ {seen=1}
  p && /^}/ {exit}
  END {exit !seen}
' "$sh"

awk '
  /^cmd_composer_send\(\)/ {p=1}
  p && /glass_focus_bcid/ && !prot {print "фокус раньше защиты" > "/dev/stderr"; exit 1}
  p && /archive_protection_ok/ {prot=1}
  p && /glass_focus_bcid/ && !block {print "фокус раньше занятости" > "/dev/stderr"; exit 1}
  p && /send-block/ {block=1}
  p && /^}/ {exit}
  END {exit !(prot && block)}
' "$sh"

grep -q 'send-landed' "$sh"
grep -q 'cmd_composer_send --stay --id' "$sh"

echo "send gates ok"

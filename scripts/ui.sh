# Shared terminal output for start.sh and stop.sh (sourced, not run). Plain bash 3.2, no dependencies.
#
#   ui_init <logfile>      call once; the full output of every step is kept in <logfile>
#   step "Title" cmd ...   run cmd with its output hidden behind a spinner; press d to show or hide the live output
#   ok "text" / warn "text" / fail "text"   one finished line
#
# With no terminal (launchd, a pipe) it prints plain lines and still writes the log.

UI_TTY=0
if [ -t 1 ] && [ -r /dev/tty ] && UI_STTY="$(stty -g 2>/dev/null </dev/tty)"; then UI_TTY=1; fi
if [ -z "$NO_COLOR" ] && [ "$UI_TTY" = 1 ]; then
  C_OK=$'\033[32m' C_WARN=$'\033[33m' C_ERR=$'\033[31m' C_DIM=$'\033[2m' C_OFF=$'\033[0m'
else
  C_OK="" C_WARN="" C_ERR="" C_DIM="" C_OFF=""
fi

UI_LOG=/dev/null
UI_SHOW=0
UI_DETAIL_LINES=8
UI_CHILD=""

ui_init() {
  UI_LOG="$1"
  mkdir -p "$(dirname "$UI_LOG")"
  : > "$UI_LOG"
  trap ui_cleanup EXIT
  trap 'ui_interrupt' INT TERM
}

ui_cleanup() {
  if [ "$UI_TTY" = 1 ]; then
    stty "$UI_STTY" 2>/dev/null </dev/tty
    printf '\033[?25h'
  fi
}

ui_interrupt() {
  [ -n "$UI_CHILD" ] && kill "$UI_CHILD" 2>/dev/null
  printf '\r\033[J%s✖ Dibatalkan%s\n' "$C_ERR" "$C_OFF"
  exit 130
}

ok()   { printf '%s✔%s %s\n' "$C_OK" "$C_OFF" "$1"; }
warn() { printf '%s⚠%s %s\n' "$C_WARN" "$C_OFF" "$1"; }
fail() { printf '%s✖%s %s\n' "$C_ERR" "$C_OFF" "$1"; }

# The last lines of a step's output, one terminal line each: carriage returns split, color codes stripped, cut to width.
ui_tail() {
  local width=$(( $(tput cols 2>/dev/null || echo 80) - 6 ))
  tr '\r' '\n' < "$1" | sed $'s/\033\\[[0-9;?]*[a-zA-Z]//g' | grep -v '^[[:space:]]*$' | tail -n "$UI_DETAIL_LINES" | cut -c1-"$width"
}

step() {
  local title="$1"; shift
  local out; out="$(mktemp "${TMPDIR:-/tmp}/bimbim-step.XXXXXX")"
  local rc

  if [ "$UI_TTY" != 1 ]; then
    echo "-> $title"
    "$@" > "$out" 2>&1; rc=$?
    { echo "== $title"; cat "$out"; } >> "$UI_LOG"; rm -f "$out"
    [ "$rc" = 0 ] && ok "$title" || { fail "$title (kode $rc). Log: $UI_LOG"; return "$rc"; }
    return 0
  fi

  "$@" > "$out" 2>&1 &
  UI_CHILD=$!
  local frames=('⠋' '⠙' '⠹' '⠸' '⠼' '⠴' '⠦' '⠧' '⠇' '⠏') i=0 drawn=0 key t0=$SECONDS
  printf '\033[?25l'
  stty -icanon -echo min 0 time 1 </dev/tty        # a read now waits at most 0.1 s, so the spinner keeps moving
  while kill -0 "$UI_CHILD" 2>/dev/null; do
    key="$(dd bs=1 count=1 2>/dev/null </dev/tty)"     # bash 3.2 read -n resets the tty modes and would block, so dd does the timed read
    case "$key" in d|D) UI_SHOW=$((1 - UI_SHOW));; esac
    [ "$drawn" -gt 0 ] && printf '\033[%dA' "$drawn"
    printf '\r\033[J'
    local hint="tekan d untuk lihat detail"; [ "$UI_SHOW" = 1 ] && hint="tekan d untuk lipat"
    printf '%s %s %s(%ss, %s)%s\n' "${frames[i % 10]}" "$title" "$C_DIM" "$((SECONDS - t0))" "$hint" "$C_OFF"
    drawn=1
    if [ "$UI_SHOW" = 1 ]; then
      while IFS= read -r line; do printf '%s    %s%s\n' "$C_DIM" "$line" "$C_OFF"; drawn=$((drawn + 1)); done < <(ui_tail "$out")
    fi
    i=$((i + 1))
  done
  wait "$UI_CHILD"; rc=$?
  UI_CHILD=""
  stty "$UI_STTY" </dev/tty
  [ "$drawn" -gt 0 ] && printf '\033[%dA' "$drawn"
  printf '\r\033[J\033[?25h'
  { echo "== $title"; cat "$out"; } >> "$UI_LOG"
  if [ "$rc" = 0 ]; then
    ok "$title ${C_DIM}($((SECONDS - t0))s)${C_OFF}"
  else
    fail "$title"
    ui_tail "$out" | sed "s/^/    /"
    echo "    Log lengkap: $UI_LOG"
  fi
  rm -f "$out"
  return "$rc"
}

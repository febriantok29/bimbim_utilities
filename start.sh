#!/usr/bin/env bash
# Runs bimbim utilities. Default: a Podman container (web + Python + ffmpeg/tesseract/...) plus a small host agent for the
# three tools that need this Mac. --local keeps the old venv mode. See --help.
cd "$(dirname "$0")" || exit 1
ROOT="$PWD"
RUN="$ROOT/.run"
LABEL="com.bimbim.utilities"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

usage() {
  cat <<'TXT'
Pemakaian: ./start.sh [opsi]
  (tanpa opsi)     nyalakan semuanya (container Podman + agen Mac untuk Build & Deploy, Homebrew, Flutter Cleanup) dan buka browser
  --local          mode lama tanpa container (venv Python di Mac)
  --no-open        jangan buka browser
  --autostart      nyalakan otomatis tiap login (LaunchAgent)
  --no-autostart   matikan nyala otomatis
Berhenti: ./stop.sh   (./stop.sh --vm juga mematikan VM Podman)
TXT
}

MODE=container OPEN=1 AUTOSTART=""
for arg in "$@"; do
  case "$arg" in
    --local) MODE=local ;;
    --no-open) OPEN=0 ;;
    --host-tools) ;;  # now the default; still accepted so the old command keeps working
    --autostart) AUTOSTART=on ;;
    --no-autostart) AUTOSTART=off ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opsi tidak dikenal: $arg"; usage; exit 1 ;;
  esac
done

[ "$MODE" = local ] && exec "$ROOT/scripts/start_local.sh"

if [ "$AUTOSTART" = off ]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
  rm -f "$PLIST"
  echo "Nyala otomatis dimatikan."
  exit 0
fi
if [ "$AUTOSTART" = on ]; then
  mkdir -p "$RUN" "$(dirname "$PLIST")"
  # launchd starts with a minimal PATH, so podman (Homebrew) is added explicitly. AbandonProcessGroup keeps the host agent
  # alive after this script exits.
  cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/start.sh</string><string>--no-open</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
  <key>RunAtLoad</key><true/>
  <key>AbandonProcessGroup</key><true/>
  <key>StandardOutPath</key><string>$RUN/launchd.log</string>
  <key>StandardErrorPath</key><string>$RUN/launchd.log</string>
</dict></plist>
PL
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
  launchctl bootstrap "gui/$(id -u)" "$PLIST" && echo "Nyala otomatis aktif: akan jalan tiap login. Matikan dengan ./start.sh --no-autostart"
  exit 0
fi

if ! command -v podman >/dev/null 2>&1; then
  echo "Podman belum terpasang. Pasang dulu: brew install podman  (atau pakai ./start.sh --local)"
  exit 1
fi

free_port() { p="$1"; while lsof -i ":$p" >/dev/null 2>&1; do p=$((p + 1)); done; echo "$p"; }

mkdir -p "$RUN"
# shellcheck disable=SC1091
. "$ROOT/scripts/ui.sh"
ui_init "$RUN/start.log"
echo "bimbim utilities"

# --- Podman VM ---
vm_start() {
  if ! podman machine inspect >/dev/null 2>&1; then
    podman machine init --cpus 4 --memory 6144 --disk-size 40 || return 1
  fi
  podman machine start
}
if podman machine inspect --format '{{.State}}' 2>/dev/null | grep -q running; then
  ok "VM Podman sudah menyala"
else
  step "Menyalakan VM Podman" vm_start || exit 1
fi
MEM=$(podman machine inspect --format '{{.Resources.Memory}}' 2>/dev/null)
if [ -n "$MEM" ] && [ "$MEM" -lt 4096 ] 2>/dev/null; then
  warn "VM Podman hanya ${MEM} MiB, OCR dan video butuh lebih. Naikkan: ./stop-vm.sh && podman machine set --memory 6144"
fi

[ -f "$RUN/agent.token" ] || { umask 077; openssl rand -hex 24 > "$RUN/agent.token"; }
export HOST_AGENT_TOKEN="$(cat "$RUN/agent.token")"

# --- host agent (a failure only warns: the other tools do not need it) ---
# The command is checked too: after a reboot the saved pid can belong to another program.
agent_up() { [ -f "$RUN/agent.pid" ] && ps -p "$(cat "$RUN/agent.pid")" -o command= 2>/dev/null | grep -q host_agent.py; }
agent_start() {
  if [ ! -d .venv ]; then python3 -m venv .venv || return 1; fi
  # shellcheck disable=SC1091
  source .venv/bin/activate
  python -m pip install -q -r requirements.txt || { echo "Install dependency untuk agen gagal."; return 1; }
  AGENT_PORT="$(free_port 5051)"
  echo "$AGENT_PORT" > "$RUN/agent.port"
  AGENT_PORT="$AGENT_PORT" nohup python host_agent.py >> "$RUN/agent.log" 2>&1 &
  echo $! > "$RUN/agent.pid"
  for _ in $(seq 1 40); do
    sleep 0.5
    agent_up || break
    curl -s -o /dev/null --max-time 1 "http://127.0.0.1:$AGENT_PORT" && return 0
  done
  echo "Agen tidak menyala. Akhir .run/agent.log:"
  tail -n 5 "$RUN/agent.log"
  kill "$(cat "$RUN/agent.pid")" 2>/dev/null
  rm -f "$RUN/agent.pid"
  return 1
}
if agent_up; then
  ok "Agen Mac sudah menyala"
else
  step "Menyiapkan agen Mac (Build & Deploy, Homebrew, Flutter Cleanup)" agent_start || warn "Lanjut tanpa tiga tool itu"
fi
if [ -f "$RUN/agent.port" ]; then export AGENT_PORT="$(cat "$RUN/agent.port")"; fi

# --- container ---
if podman ps --format '{{.Names}}' | grep -qx bimbim-utilities; then
  PORT="$(podman port bimbim-utilities 5050 | head -1 | sed 's/.*://')"
else
  PORT="$(free_port "${PORT:-5050}")"
fi
export PORT
export TZ="${TZ:-$(readlink /etc/localtime | sed 's#.*/zoneinfo/##')}"
step "Membangun dan menyalakan container (build pertama bisa beberapa menit)" podman compose up -d --build || exit 1

URL="http://127.0.0.1:$PORT"
wait_ready() {
  for _ in $(seq 1 120); do
    curl -s -o /dev/null --max-time 1 "$URL" && return 0
    sleep 0.5
  done
  echo "Server tidak menjawab di $URL"
  return 1
}
step "Menunggu server siap" wait_ready || exit 1

echo ""
echo "Siap: $URL"
echo "UI baru: $URL/next/"
agent_up || echo "(Build & Deploy, Homebrew, Flutter Cleanup tidak aktif: agen Mac gagal menyala, lihat .run/start.log)"
echo "Berhenti: ./stop.sh   atau ./stop-vm.sh   (log lengkap: .run/start.log)"
[ "$OPEN" = 1 ] && open "$URL" 2>/dev/null
exit 0

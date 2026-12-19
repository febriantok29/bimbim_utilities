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
  (tanpa opsi)     nyalakan di container Podman dan buka browser
  --host-tools     siapkan venv dan nyalakan agen untuk Build & Deploy, Homebrew, Flutter Cleanup
  --local          mode lama tanpa container (venv Python di Mac)
  --no-open        jangan buka browser
  --autostart      nyalakan otomatis tiap login (LaunchAgent)
  --no-autostart   matikan nyala otomatis
Berhenti: ./stop.sh   (./stop.sh --vm juga mematikan VM Podman)
TXT
}

MODE=container OPEN=1 HOST_TOOLS=0 AUTOSTART=""
for arg in "$@"; do
  case "$arg" in
    --local) MODE=local ;;
    --no-open) OPEN=0 ;;
    --host-tools) HOST_TOOLS=1 ;;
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
  # launchd starts with a minimal PATH, so podman (Homebrew) is added explicitly.
  cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/start.sh</string><string>--no-open</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
  <key>RunAtLoad</key><true/>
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

# --- Podman VM ---
if ! podman machine inspect --format '{{.State}}' 2>/dev/null | grep -q running; then
  if ! podman machine inspect >/dev/null 2>&1; then
    echo "Membuat VM Podman (sekali saja)..."
    podman machine init --cpus 4 --memory 6144 --disk-size 40 || exit 1
  fi
  echo "Menyalakan VM Podman..."
  podman machine start || exit 1
fi
MEM=$(podman machine inspect --format '{{.Resources.Memory}}' 2>/dev/null)
if [ -n "$MEM" ] && [ "$MEM" -lt 4096 ] 2>/dev/null; then
  echo "Peringatan: VM Podman hanya ${MEM} MiB. OCR dan video butuh lebih. Naikkan: ./stop.sh --vm && podman machine set --memory 6144"
fi

free_port() { p="$1"; while lsof -i ":$p" >/dev/null 2>&1; do p=$((p + 1)); done; echo "$p"; }

mkdir -p "$RUN"
[ -f "$RUN/agent.token" ] || { umask 077; openssl rand -hex 24 > "$RUN/agent.token"; }
export HOST_AGENT_TOKEN="$(cat "$RUN/agent.token")"

# --- host agent (optional) ---
agent_up() { [ -f "$RUN/agent.pid" ] && kill -0 "$(cat "$RUN/agent.pid")" 2>/dev/null; }
if [ "$HOST_TOOLS" = 1 ] && ! agent_up; then
  if [ ! -d .venv ]; then python3 -m venv .venv || exit 1; fi
  # shellcheck disable=SC1091
  source .venv/bin/activate
  python -m pip install -q -r requirements.txt || { echo "Install dependency untuk agen gagal."; exit 1; }
  AGENT_PORT="$(free_port 5051)"
  echo "$AGENT_PORT" > "$RUN/agent.port"
  AGENT_PORT="$AGENT_PORT" nohup python host_agent.py >> "$RUN/agent.log" 2>&1 &
  echo $! > "$RUN/agent.pid"
  deactivate
fi
if [ -f "$RUN/agent.port" ]; then export AGENT_PORT="$(cat "$RUN/agent.port")"; fi

# --- container ---
if podman ps --format '{{.Names}}' | grep -qx bimbim-utilities; then
  PORT="$(podman port bimbim-utilities 5050 | head -1 | sed 's/.*://')"
else
  PORT="$(free_port "${PORT:-5050}")"
fi
export PORT
echo "Menyalakan container (build pertama bisa beberapa menit)..."
podman compose up -d --build || { echo "Gagal menyalakan container."; exit 1; }

URL="http://127.0.0.1:$PORT"
for _ in $(seq 1 120); do
  curl -s -o /dev/null --max-time 1 "$URL" && break
  sleep 0.5
done
echo ""
echo "Siap: $URL"
agent_up || echo "(Build & Deploy, Homebrew, Flutter Cleanup belum aktif: ./start.sh --host-tools)"
[ "$OPEN" = 1 ] && open "$URL" 2>/dev/null
exit 0

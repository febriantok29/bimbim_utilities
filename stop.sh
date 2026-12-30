#!/usr/bin/env bash
# Stops bimbim utilities: the container and the host agent. --vm also stops the Podman VM to free its memory.
cd "$(dirname "$0")" || exit 1
ROOT="$PWD"
# shellcheck disable=SC1091
. "$ROOT/scripts/ui.sh"
ui_init "$ROOT/.run/stop.log"
echo "bimbim utilities"

stop_container() { command -v podman >/dev/null 2>&1 && podman compose down; true; }
stop_agent() {
  if [ -f .run/agent.pid ]; then
    # after a reboot the saved pid can belong to another program
    ps -p "$(cat .run/agent.pid)" -o command= 2>/dev/null | grep -q host_agent.py && kill "$(cat .run/agent.pid)"
    rm -f .run/agent.pid
  fi
  true
}

step "Menghentikan container" stop_container
step "Menghentikan agen host" stop_agent

if [ "$1" = "--vm" ]; then
  step "Mematikan VM Podman (RAM kembali ke Mac)" podman machine stop || exit 1
fi
echo "Selesai."

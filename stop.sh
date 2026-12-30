#!/usr/bin/env bash
# Stops everything start.sh started: the container, the Mac agent and the Podman VM (its memory goes back to the Mac).
# The VM stays on while other containers use it. The old --vm option is accepted and changes nothing.
cd "$(dirname "$0")" || exit 1
ROOT="$PWD"
# shellcheck disable=SC1091
. "$ROOT/scripts/ui.sh"
ui_init "$ROOT/.run/stop.log"
echo "bimbim utilities"

vm_on() { podman machine inspect --format '{{.State}}' 2>/dev/null | grep -q running; }
stop_agent() {
  if [ -f .run/agent.pid ]; then
    # after a reboot the saved pid can belong to another program
    ps -p "$(cat .run/agent.pid)" -o command= 2>/dev/null | grep -q host_agent.py && kill "$(cat .run/agent.pid)"
    rm -f .run/agent.pid
  fi
  true
}

step "Menghentikan agen Mac" stop_agent
if vm_on; then
  step "Menghentikan container" podman compose down || exit 1
  others="$(podman ps --format '{{.Names}}')" || exit 1  # not knowing what else runs is no reason to cut it off
  if [ -n "$others" ]; then
    warn "VM Podman dibiarkan menyala, masih dipakai: $(echo $others)"
  else
    step "Mematikan VM Podman (RAM kembali ke Mac)" podman machine stop || exit 1
  fi
else
  ok "VM Podman sudah mati"
fi
echo "Selesai."

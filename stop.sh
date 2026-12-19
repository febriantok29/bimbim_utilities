#!/usr/bin/env bash
# Stops bimbim utilities: the container and the host agent. --vm also stops the Podman VM to free its memory.
cd "$(dirname "$0")" || exit 1

if command -v podman >/dev/null 2>&1; then
  podman compose down 2>/dev/null || true
fi
if [ -f .run/agent.pid ]; then
  kill "$(cat .run/agent.pid)" 2>/dev/null || true
  rm -f .run/agent.pid
fi
echo "bimbim utilities berhenti."

if [ "$1" = "--vm" ]; then
  podman machine stop && echo "VM Podman berhenti (RAM dikembalikan ke Mac)."
fi

#!/usr/bin/env bash
# Stops everything, including the Podman VM, so its memory goes back to the Mac. Same as ./stop.sh --vm.
exec "$(dirname "$0")/stop.sh" --vm

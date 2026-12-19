#!/usr/bin/env bash
cd "$(dirname "$0")/.."

DEFAULT_PORT=5050
PORT="$DEFAULT_PORT"

port_busy() {
  lsof -i ":$1" >/dev/null 2>&1
}

# --- venv ---
# a venv stores absolute paths; if the project folder is moved, the old venv breaks (pip/python not found)
if [ -d .venv ] && ! grep -q "VIRTUAL_ENV=\"$PWD/.venv\"" .venv/bin/activate; then
  echo "Virtualenv lama menunjuk ke lokasi lain (folder dipindah), bikin ulang..."
  rm -rf .venv
fi

if [ ! -d .venv ]; then
  echo "Belum ada virtualenv, bikin dulu..."
  if ! python3 -m venv .venv; then
    echo "Gagal bikin virtualenv. Pastikan python3 terpasang, lalu coba lagi."
    exit 1
  fi
fi

source .venv/bin/activate

# --- install deps, retry on failure ---
while true; do
  echo "Install dependencies..."
  if python -m pip install -q -r requirements.txt; then
    break
  fi
  echo ""
  echo "Install dependencies gagal (lihat error di atas)."
  read -r -p "Coba lagi? [y/n/skip] " choice
  case "$choice" in
    y|Y) continue ;;
    skip|s|S) echo "Lanjut tanpa install ulang (mungkin ada modul yang belum lengkap)."; break ;;
    *) echo "Dibatalkan."; exit 1 ;;
  esac
done

# --- check the port, offer another one on conflict ---
while port_busy "$PORT"; do
  echo ""
  echo "Port $PORT lagi dipakai proses lain (di Mac, port 5000 sering kepakai AirPlay Receiver)."
  read -r -p "Pakai port berapa? (kosongkan untuk coba $((PORT + 1))) " new_port
  if [ -z "$new_port" ]; then
    PORT=$((PORT + 1))
  elif [[ "$new_port" =~ ^[0-9]+$ ]]; then
    PORT="$new_port"
  else
    echo "Input tidak valid, harus angka."
  fi
done

URL="http://127.0.0.1:$PORT"
echo ""
echo "Menyalakan server di $URL (browser dibuka otomatis kalau sudah siap)..."

# wait until the server really answers, then open the browser (max ~60 seconds)
(
  for _ in $(seq 1 120); do
    if curl -s -o /dev/null --max-time 1 "$URL"; then
      open "$URL" 2>/dev/null
      exit 0
    fi
    sleep 0.5
  done
) &
WATCHER=$!
trap 'kill "$WATCHER" 2>/dev/null' EXIT

PORT="$PORT" python app.py

#!/usr/bin/env bash
# Borrowed ears on a Pi 5 (or any Linux computer at home): runs whisper.cpp's whisper-server
# as the service chatty-ears, so Chatty's Pi can send it the clip of each question
# (CHATTY_WHISPER_URL, see src/whisper_stt.py). Nothing goes to the cloud and nothing is
# kept: the clip arrives in memory, the words go back, that's all.
#
# Run this ON THE OTHER COMPUTER (not on Chatty), from the repo folder:
#   bash scripts/install_ears_server.sh               base.en (the same model as Chatty's Pi)
#   EARS_MODEL=small.en bash scripts/install_ears_server.sh   sharper, about 3x slower
#   bash scripts/install_ears_server.sh --undo        stop and remove the service
#
# It listens on port 8178 on the home network and Tailscale. Never forward that port on
# the router. Then on Chatty's Pi: CHATTY_WHISPER_URL=http://<this computer's name>:8178
set -euo pipefail

WHISPER_DIR="${WHISPER_DIR:-$HOME/whisper.cpp}"
WHISPER_TAG="${WHISPER_TAG:-v1.9.5}"
EARS_MODEL="${EARS_MODEL:-base.en}"
EARS_PORT="${EARS_PORT:-8178}"
THREADS="${EARS_THREADS:-4}"
UNIT=chatty-ears.service

if [ "${1:-}" = "--undo" ]; then
  sudo systemctl disable --now "$UNIT" 2>/dev/null || true
  sudo rm -f "/etc/systemd/system/$UNIT"
  sudo systemctl daemon-reload
  echo "chatty-ears removed. (Chatty uses her own Whisper again after a few minutes.)"
  exit 0
fi

sudo apt-get update
sudo apt-get install -y build-essential cmake git curl

if [ ! -d "$WHISPER_DIR/.git" ]; then
  git clone --depth 1 --branch "$WHISPER_TAG" https://github.com/ggml-org/whisper.cpp "$WHISPER_DIR"
fi
cd "$WHISPER_DIR"

if [ ! -x build/bin/whisper-server ]; then
  echo "Building whisper-server (about 5-10 minutes on a Pi 5)..."
  cmake -B build -DCMAKE_BUILD_TYPE=Release
  cmake --build build -j4 --config Release --target whisper-server whisper-cli
fi

if [ ! -f "models/ggml-$EARS_MODEL.bin" ]; then
  sh ./models/download-ggml-model.sh "$EARS_MODEL"
fi

TMP="$(mktemp)"
cat > "$TMP" <<UNITFILE
[Unit]
Description=Chatty's borrowed ears (whisper.cpp whisper-server, $EARS_MODEL)
After=network-online.target
Wants=network-online.target

[Service]
User=$(id -un)
WorkingDirectory=$WHISPER_DIR
ExecStart=$WHISPER_DIR/build/bin/whisper-server -m $WHISPER_DIR/models/ggml-$EARS_MODEL.bin --host 0.0.0.0 --port $EARS_PORT -t $THREADS
Restart=always
RestartSec=5
Nice=5

[Install]
WantedBy=multi-user.target
UNITFILE
sudo install -m 644 "$TMP" "/etc/systemd/system/$UNIT"
rm -f "$TMP"
sudo systemctl daemon-reload
sudo systemctl enable "$UNIT" >/dev/null 2>&1
sudo systemctl restart "$UNIT"

echo "Waiting for the ears to load the model..."
for i in $(seq 30); do
  sleep 1
  if curl -s -o /dev/null "http://127.0.0.1:$EARS_PORT/"; then
    break
  fi
done

echo
echo "Speed test (the sample is 11 seconds of speech):"
time curl -s "http://127.0.0.1:$EARS_PORT/inference" -F file=@samples/jfk.wav -F response_format=json
echo
echo
systemctl --no-pager --lines=0 status "$UNIT" | head -n 3
echo
echo "Done. Its name on Tailscale: $(hostname)"
echo "On Chatty's Pi, put this line in /etc/chatty/secrets.env:"
echo "  CHATTY_WHISPER_URL=http://$(hostname):$EARS_PORT   (or this computer's Tailscale address)"

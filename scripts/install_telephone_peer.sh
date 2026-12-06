#!/usr/bin/env bash
# Run this ON A NODE (Lightning, Rain, Greenhouse...) to let it slip in its own word
# in the word game. Optional: without it Chatty picks the node's word.
#
#   bash install_telephone_peer.sh lightning [broker]
#
# Needs telephone_peer.py and telephone.py in the same folder as this script
# (copy them from Chatty: see the Pi steps). Installs a tiny systemd service
# "chatty-telephone" that runs at the lowest CPU priority, capped at 10% of one core.
set -euo pipefail

NAME="${1:?Usage: bash install_telephone_peer.sh <node-name> [broker-host]}"
HOST="${2:-chatty-node.local}"
DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="$(id -un)"

for f in telephone_peer.py telephone.py; do
  [ -f "$DIR/$f" ] || { echo "Missing $DIR/$f"; exit 1; }
done
python3 -c "import paho.mqtt.client" 2>/dev/null || sudo apt-get install -y python3-paho-mqtt

sudo tee /etc/systemd/system/chatty-telephone.service >/dev/null <<EOF
[Unit]
Description=Word game player for Chatty's node network ($NAME)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
ExecStart=/usr/bin/python3 $DIR/telephone_peer.py --name $NAME --host $HOST
Restart=on-failure
RestartSec=30
Nice=19
CPUQuota=10%
MemoryMax=40M

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now chatty-telephone
sleep 2
systemctl --no-pager --lines=3 status chatty-telephone | head -n 8

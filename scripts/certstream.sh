#!/usr/bin/env bash
# Lance le serveur certstream auto-hébergé (certstream-server-go v1.10.1) sur 127.0.0.1:8090.
# Usage : scripts/certstream.sh   (télécharge et vérifie le binaire au premier lancement)
set -euo pipefail
V=1.10.1
DIR="$(cd "$(dirname "$0")/../tools/certstream" && pwd)"
BIN="$DIR/certstream-server-go_${V}_linux_amd64"
URL="https://github.com/d-Rickyy-b/certstream-server-go/releases/download/v$V"
if [ ! -x "$BIN" ]; then
  curl -fsSL -o "$BIN.tmp" "$URL/$(basename "$BIN")"
  SUM=$(curl -fsSL "$URL/certstream-server-go_${V}_checksums.txt" | awk -v f="$(basename "$BIN")" '$2==f {print $1}')
  [ -n "$SUM" ] || { echo "somme de contrôle introuvable pour $(basename "$BIN")" >&2; exit 1; }
  echo "$SUM  $BIN.tmp" | sha256sum -c --quiet
  chmod +x "$BIN.tmp" && mv "$BIN.tmp" "$BIN"
fi
cd "$DIR"
exec "$BIN" --config "$DIR/config.yaml"

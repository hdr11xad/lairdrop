#!/bin/bash
# Nimmt Dateien an, die über die Tailscale-App (Taildrop) geschickt werden,
# und legt sie in $BASIS/Receive ab.
source "$HOME/.config/iphone-drop/config"
DIR="$BASIS/Receive"
TMP="$HOME/.cache/taildrop-eingang"
N="$HOME/.local/bin/notify-open.sh"
mkdir -p "$DIR" "$TMP"

while true; do
  if ! tailscale file get --wait --conflict=rename "$TMP"; then sleep 10; continue; fi
  for f in "$TMP"/*; do
    [ -f "$f" ] || continue
    name="$(basename "$f")"; ziel="$DIR/$name"; i=1
    while [ -e "$ziel" ]; do
      if [[ "$name" == *.* ]]; then ziel="$DIR/${name%.*} ($i).${name##*.}"; else ziel="$DIR/$name ($i)"; fi
      i=$((i+1))
    done
    mv "$f" "$ziel"
    systemd-run --user --quiet --collect "$N" "Vom iPhone empfangen" "$(basename "$ziel")" "$DIR" cloud-download "" "$ziel"
  done
done

#!/bin/bash
# papirus-icon.sh ICONNAME
# Gibt den Pfad zum Icon aus Papirus-Dark (bzw. Papirus) aus.
# Wird nichts gefunden, kommt der Name unverändert zurück.
for theme in Papirus-Dark Papirus; do
  for size in 64x64 48x48 24x24 22x22; do
    for base in "$HOME/.local/share/icons" "$HOME/.icons" /usr/share/icons; do
      p=$(find -L "$base/$theme/$size" -name "$1.svg" 2>/dev/null | head -n1)
      [ -n "$p" ] && { echo "$p"; exit 0; }
    done
  done
done
echo "$1"

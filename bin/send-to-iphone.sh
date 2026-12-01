#!/bin/bash
# Schickt alle Dateien aus $BASIS/iPhone per Taildrop ans iPhone
# und verschiebt sie danach nach $BASIS/Sent.
# Hängt der Laptop am iPhone-Hotspot (HOTSPOT in der Config), wandern große
# Dateien stattdessen nach $BASIS/Abholen: Das iPhone holt sie per Kurzbefehl
# direkt ab, statt dass Taildrop sie über ein Relay schickt.
# Wird von send-to-iphone.path ausgelöst, sobald der Ordner nicht leer ist.
source "$HOME/.config/iphone-drop/config"
HOTSPOT="${HOTSPOT:-}"
ABHOLEN_AB_MB="${ABHOLEN_AB_MB:-20}"
N="$HOME/.local/bin/notify-open.sh"
ICON="$("$HOME/.local/bin/papirus-icon.sh" cloud-upload)"
WARN="$("$HOME/.local/bin/papirus-icon.sh" dialog-warning)"
STATE="${XDG_RUNTIME_DIR:-/tmp}/send-to-iphone"; mkdir -p "$STATE"
mkdir -p "$STATE/abholen" "$BASIS/Abholen"
declare -A ids

key() { printf '%s' "$1" | md5sum | cut -c1-32; }

# "Wird gesendet …" anzeigen bzw. eine ältere Meldung zu dieser Datei ersetzen
ankuendigen() {
  local k alt; k=$(key "$1"); alt=$(cat "$STATE/$k" 2>/dev/null)
  ids["$1"]=$(notify-send -p ${alt:+-r "$alt"} -i "$ICON" "Wird an iPhone gesendet …" "$(basename "$1")")
  echo "${ids[$1]}" > "$STATE/$k"
}

am_hotspot() {
  [ -n "$HOTSPOT" ] && nmcli -t -f NAME connection show --active 2>/dev/null \
    | sed 's/\\:/:/g' | grep -Fxq "$HOTSPOT"
}

# Datei nach $BASIS/Abholen verschieben, ohne Vorhandenes zu überschreiben
zum_abholen() {
  local name ziel i=1
  name="$(basename "$1")"; ziel="$BASIS/Abholen/$name"
  while [ -e "$ziel" ]; do
    if [[ "$name" == *.* ]]; then ziel="$BASIS/Abholen/${name%.*} ($i).${name##*.}"; else ziel="$BASIS/Abholen/$name ($i)"; fi
    i=$((i+1))
  done
  mv "$1" "$ziel"
  basename "$ziel"
}

for f in "$BASIS/iPhone"/*; do [ -f "$f" ] && ankuendigen "$f"; done
sleep 3   # laufende Kopiervorgänge abwarten

hotspot=0; am_hotspot && hotspot=1

fehler=0
for f in "$BASIS/iPhone"/*; do
  [ -f "$f" ] || continue
  [ -n "${ids[$f]}" ] || ankuendigen "$f"
  name="$(basename "$f")"
  if [ $hotspot -eq 1 ] && [ "$(stat -c %s "$f")" -ge $((ABHOLEN_AB_MB * 1024 * 1024)) ]; then
    neu="$(zum_abholen "$f")"
    rm -f "$STATE/$(key "$f")"
    echo "${ids[$f]}" > "$STATE/abholen/$(key "$neu")"
    notify-send -r "${ids[$f]}" -i "$ICON" "Wartet aufs Abholen" "$neu – auf dem iPhone „Vom Laptop holen“ ausführen"
    continue
  fi
  if tailscale file cp "$f" "$ZIEL:"; then
    mv --backup=numbered "$f" "$BASIS/Sent/"
    rm -f "$STATE/$(key "$f")"
    systemd-run --user --quiet --collect "$N" "An iPhone gesendet" "$name" "$BASIS/Sent" cloud-upload "${ids[$f]}"
  else
    fehler=1
    notify-send -r "${ids[$f]}" -i "$WARN" "iPhone nicht erreichbar" "$name – neuer Versuch in 1 Minute"
  fi
done

# Bei Fehlern eine Minute warten; danach löst die .path-Unit erneut aus.
[ $fehler -eq 1 ] && sleep 60
exit 0

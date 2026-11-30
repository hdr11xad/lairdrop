#!/bin/bash
# Schickt alle Dateien aus $BASIS/iPhone per Taildrop ans iPhone
# und verschiebt sie danach nach $BASIS/Sent.
# Wird von send-to-iphone.path ausgelöst, sobald der Ordner nicht leer ist.
source "$HOME/.config/iphone-drop/config"
N="$HOME/.local/bin/notify-open.sh"
ICON="$("$HOME/.local/bin/papirus-icon.sh" cloud-upload)"
WARN="$("$HOME/.local/bin/papirus-icon.sh" dialog-warning)"
STATE="${XDG_RUNTIME_DIR:-/tmp}/send-to-iphone"; mkdir -p "$STATE"
declare -A ids

key() { printf '%s' "$1" | md5sum | cut -c1-32; }

# "Wird gesendet …" anzeigen bzw. eine ältere Meldung zu dieser Datei ersetzen
ankuendigen() {
  local k alt; k=$(key "$1"); alt=$(cat "$STATE/$k" 2>/dev/null)
  ids["$1"]=$(notify-send -p ${alt:+-r "$alt"} -i "$ICON" "Wird an iPhone gesendet …" "$(basename "$1")")
  echo "${ids[$1]}" > "$STATE/$k"
}

for f in "$BASIS/iPhone"/*; do [ -f "$f" ] && ankuendigen "$f"; done
sleep 3   # laufende Kopiervorgänge abwarten

fehler=0
for f in "$BASIS/iPhone"/*; do
  [ -f "$f" ] || continue
  [ -n "${ids[$f]}" ] || ankuendigen "$f"
  name="$(basename "$f")"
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

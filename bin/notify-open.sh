#!/bin/bash
# notify-open.sh TITEL TEXT ORDNER ICONNAME [ERSETZE_ID] [DATEI]
# Zeigt eine Benachrichtigung; mit ERSETZE_ID wird eine bestehende ersetzt.
#
# Ohne DATEI: ein Klick darauf öffnet ORDNER.
# Mit DATEI:  ein Klick darauf öffnet die Datei; dazu zwei Knöpfe
#             „Öffnen“ (Datei) und „Im Ordner zeigen“ (Ordner, Datei markiert).
icon="$("$HOME/.local/bin/papirus-icon.sh" "$4")"
r=(); [ -n "${5:-}" ] && r=(-r "$5")
datei="${6:-}"

if [ -z "$datei" ]; then
  aktion=$(timeout 12h notify-send "${r[@]}" -i "$icon" -A default=Öffnen --wait "$1" "$2")
  [ "$aktion" = "default" ] && xdg-open "$3"
  exit 0
fi

aktion=$(timeout 12h notify-send "${r[@]}" -i "$icon" \
  -A default=Öffnen -A oeffnen=Öffnen -A ordner="Im Ordner zeigen" --wait "$1" "$2")
case "$aktion" in
  default|oeffnen)
    xdg-open "$datei"
    ;;
  ordner)
    # Dateimanager öffnen und die Datei markieren (Nautilus u. a.); sonst nur den Ordner
    uri="$(python3 -c 'import pathlib, sys; print(pathlib.Path(sys.argv[1]).as_uri())' "$datei")"
    gdbus call --session --dest org.freedesktop.FileManager1 \
      --object-path /org/freedesktop/FileManager1 \
      --method org.freedesktop.FileManager1.ShowItems "['$uri']" "" >/dev/null 2>&1 \
      || xdg-open "$3"
    ;;
esac
exit 0

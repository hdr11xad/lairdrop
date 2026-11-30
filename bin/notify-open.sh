#!/bin/bash
# notify-open.sh TITEL TEXT ORDNER ICONNAME [ERSETZE_ID]
# Zeigt eine Benachrichtigung; ein Klick darauf öffnet ORDNER.
# Mit ERSETZE_ID wird eine bestehende Benachrichtigung ersetzt.
icon="$("$HOME/.local/bin/papirus-icon.sh" "$4")"
r=(); [ -n "$5" ] && r=(-r "$5")
aktion=$(timeout 12h notify-send "${r[@]}" -i "$icon" -A default=Öffnen --wait "$1" "$2")
[ "$aktion" = "default" ] && xdg-open "$3"

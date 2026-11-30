#!/bin/bash
# iphone-drop – Deinstallation
# Entfernt Skripte, Units und Nautilus-Integration.
# Konfiguration, Token und die Ordner mit deinen Dateien bleiben erhalten.
set -u

systemctl --user disable --now send-to-iphone.path send-to-iphone.service \
  taildrop-empfang.service iphone-upload.service 2>/dev/null

rm -f "$HOME/.config/systemd/user/"{send-to-iphone.path,send-to-iphone.service,taildrop-empfang.service,iphone-upload.service}
rm -f "$HOME/.local/bin/"{papirus-icon.sh,notify-open.sh,send-to-iphone.sh,receive-from-iphone.sh,iphone-upload-server.py}
rm -f "$HOME/.local/share/nautilus/scripts/An iPhone senden"
rm -f "$HOME/.local/share/nautilus-python/extensions/send_to_iphone.py"
[ -f "$HOME/.config/nautilus/scripts-accels" ] && sed -i '/An iPhone senden$/d' "$HOME/.config/nautilus/scripts-accels"

systemctl --user daemon-reload
nautilus -q 2>/dev/null || true

echo "iphone-drop entfernt. Behalten wurden: ~/.config/iphone-drop und deine Send-Ordner."

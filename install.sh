#!/bin/bash
# iphone-drop – Installation
# Kann gefahrlos mehrfach ausgeführt werden (z. B. nach einem Update).
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
CONF_DIR="$HOME/.config/iphone-drop"
CONF="$CONF_DIR/config"
BIN="$HOME/.local/bin"
UNITS="$HOME/.config/systemd/user"

info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*"; }

# --- Voraussetzungen --------------------------------------------------------
for cmd in tailscale notify-send python3 openssl systemd-run xdg-open; do
  command -v "$cmd" >/dev/null || { warn "$cmd fehlt – bitte zuerst installieren."; exit 1; }
done

# Tailscale ohne sudo bedienen dürfen (für tailscale file cp/get)
if ! tailscale file cp --targets >/dev/null 2>&1; then
  info "Erlaube $USER, Tailscale ohne sudo zu nutzen …"
  sudo tailscale set --operator="$USER"
fi

# --- Konfiguration ----------------------------------------------------------
mkdir -p "$CONF_DIR"
if [ ! -f "$CONF" ]; then
  info "Lege Konfiguration an …"
  laptop_ip="$(tailscale ip -4 | head -n1)"
  mapfile -t ziele < <(tailscale file cp --targets 2>/dev/null | awk '{print $2}' | sed '/^$/d')
  if [ "${#ziele[@]}" -eq 1 ]; then
    ziel="${ziele[0]}"
  else
    echo "Verfügbare Geräte: ${ziele[*]:-keine gefunden}"
    read -rp "Tailscale-Name des iPhones: " ziel
  fi
  sed -e "s|^ZIEL=.*|ZIEL=\"$ziel\"|" \
      -e "s|^LAPTOP_IP=.*|LAPTOP_IP=\"$laptop_ip\"|" \
      "$REPO/config.example" > "$CONF"
  info "Konfiguration: $CONF (iPhone: $ziel, Laptop-IP: $laptop_ip)"
fi
# shellcheck source=/dev/null
source "$CONF"

# Token: wird auf jedem Rechner neu und zufällig erzeugt, niemals aus dem Repo
if [ ! -f "$CONF_DIR/token" ]; then
  openssl rand -hex 16 > "$CONF_DIR/token"
  info "Neuen Token erzeugt: $CONF_DIR/token"
fi
chmod 600 "$CONF_DIR/token"

# --- Ordner -----------------------------------------------------------------
mkdir -p "$BASIS/iPhone" "$BASIS/Receive" "$BASIS/Sent" "$BASIS/Abholen" "$HOME/.cache/taildrop-eingang"

# Weitere Geräte (WEITERE_ZIELE="iPad=tailscale-name …"): je ein Sendeordner
weitere=()
for eintrag in ${WEITERE_ZIELE:-}; do
  name="${eintrag%%=*}"
  if [[ "$eintrag" == *=* && "$name" =~ ^[A-Za-z0-9_-]+$ ]]; then
    weitere+=("$name"); mkdir -p "$BASIS/$name"
  else
    warn "WEITERE_ZIELE: „$eintrag“ ignoriert (Format: Name=tailscale-name, Name nur A–Z, 0–9, _ und -)"
  fi
done

# --- Skripte ----------------------------------------------------------------
info "Installiere Skripte nach $BIN …"
mkdir -p "$BIN"
for f in "$REPO"/bin/*; do
  install -m 755 "$f" "$BIN/"
done

# --- systemd-Units ----------------------------------------------------------
info "Installiere systemd-Units …"
mkdir -p "$UNITS"
for f in "$REPO"/systemd/*; do
  sed "s|@BASIS@|$BASIS|g" "$f" > "$UNITS/$(basename "$f")"
done
for name in "${weitere[@]}"; do   # .path-Unit überwacht auch die weiteren Ordner
  sed -i "\|^DirectoryNotEmpty=.*/iPhone\$|a DirectoryNotEmpty=$BASIS/$name" "$UNITS/send-to-iphone.path"
done
systemctl --user daemon-reload
systemctl --user enable send-to-iphone.path taildrop-empfang.service iphone-upload.service
systemctl --user restart send-to-iphone.path taildrop-empfang.service iphone-upload.service

# --- Nautilus ---------------------------------------------------------------
info "Richte Nautilus ein …"
mkdir -p "$HOME/.local/share/nautilus/scripts" "$HOME/.config/nautilus"
install -m 755 "$REPO/nautilus/An iPhone senden" "$HOME/.local/share/nautilus/scripts/"
for name in "${weitere[@]}"; do
  install -m 755 "$REPO/nautilus/An iPhone senden" "$HOME/.local/share/nautilus/scripts/An $name senden"
done
accels="$HOME/.config/nautilus/scripts-accels"
touch "$accels"
grep -q 'An iPhone senden$' "$accels" || echo '<Control>udiaeresis An iPhone senden' >> "$accels"

mkdir -p "$HOME/.local/share/nautilus-python/extensions"
install -m 644 "$REPO/nautilus/send_to_iphone.py" "$HOME/.local/share/nautilus-python/extensions/"
if ! rpm -q nautilus-python >/dev/null 2>&1; then
  warn "nautilus-python ist nicht installiert – der Eintrag im Rechtsklick-Menü erscheint erst nach:"
  warn "  sudo dnf install nautilus-python"
fi
nautilus -q 2>/dev/null || true

if ! command -v wl-copy >/dev/null && ! command -v xclip >/dev/null; then
  warn "Für die Zwischenablage fehlt wl-clipboard:  sudo dnf install wl-clipboard xclip"
fi

# --- Fertig -----------------------------------------------------------------
echo
info "Fertig."
echo "  Senden:     Dateien nach $BASIS/iPhone legen, Strg+Ü oder Rechtsklick → „An iPhone senden“"
for name in "${weitere[@]}"; do
  echo "              an $name: Dateien nach $BASIS/$name legen oder Rechtsklick → „An $name senden“"
done
echo "  Empfangen:  landet in $BASIS/Receive"
echo "  Kurzbefehl: http://$LAPTOP_IP:$PORT/  (Token: $CONF_DIR/token)"
if [ -n "${HOTSPOT:-}" ]; then
  echo "  Im Hotspot „$HOTSPOT“: http://$(hostname -s).local:$PORT/"
  echo "  Weg-Abfrage für den Kurzbefehl: http://$LAPTOP_IP:$PORT/netz"
fi

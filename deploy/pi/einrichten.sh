#!/usr/bin/env bash
# Einmalige Einrichtung auf dem Pi (als root). Wird von deploy/aufspielen.sh beim ersten Mal aufgerufen,
# kann aber auch von Hand laufen. Mehrfach ausführen schadet nicht.
#
# Legt an: Benutzer hearth (rootless Podman, eigene subuid-Spanne, Linger), /opt/hearth/{daten,sicherung,releases},
#          /opt/hearth/hearth.env (aus dem Beispiel, Rechte 600).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Bitte als root ausführen." >&2; exit 1; }
HIER="$(cd "$(dirname "$0")" && pwd)"

echo "→ Voraussetzungen prüfen"
command -v podman >/dev/null || { echo "podman fehlt: apt install podman" >&2; exit 1; }
echo "   $(podman --version)"
FEHLT=()
for paket in uidmap slirp4netns; do dpkg -s "$paket" >/dev/null 2>&1 || FEHLT+=("$paket"); done
if [ ${#FEHLT[@]} -gt 0 ]; then
  echo "Für rootless Podman fehlen Pakete: apt install ${FEHLT[*]}" >&2
  exit 1
fi

echo "→ Benutzer hearth"
if ! id hearth >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash --comment "Hearth Familienplaner" hearth
fi
# subuid/subgid: nötig für rootless Container. Freie Spanne hinter allen vorhandenen wählen.
for datei in /etc/subuid /etc/subgid; do
  touch "$datei"
  if ! grep -q '^hearth:' "$datei"; then
    start=$(awk -F: 'BEGIN{m=100000} {e=$2+$3; if (e>m) m=e} END{print m}' "$datei")
    echo "hearth:$start:65536" >> "$datei"
    echo "   $datei: hearth:$start:65536"
  fi
done
# Benutzerdienste auch ohne Anmeldung und nach einem Neustart
loginctl enable-linger hearth
UID_H=$(id -u hearth)
for _ in $(seq 1 20); do [ -S "/run/user/$UID_H/bus" ] && break; sleep 0.5; done
[ -S "/run/user/$UID_H/bus" ] || echo "   Hinweis: /run/user/$UID_H/bus fehlt noch, systemd --user startet evtl. verzögert"

echo "→ Ordner /opt/hearth"
install -d -o hearth -g hearth -m 750 /opt/hearth /opt/hearth/daten /opt/hearth/sicherung /opt/hearth/releases
if [ ! -f /opt/hearth/hearth.env ]; then
  install -o hearth -g hearth -m 600 "$HIER/../hearth.env.beispiel" /opt/hearth/hearth.env
  echo "   /opt/hearth/hearth.env angelegt (noch ohne Geheimnisse, die kommen erst in Phase 4)"
fi

touch /opt/hearth/.eingerichtet
echo "✓ Pi eingerichtet"

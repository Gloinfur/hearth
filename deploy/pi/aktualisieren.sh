#!/usr/bin/env bash
# Baut das Image aus /opt/hearth/app und (re)startet den Dienst hearth.service.
# Läuft als Benutzer hearth (rootless Podman), aufgerufen von deploy/aufspielen.sh oder von Hand:
#
#   sudo -iu hearth bash /opt/hearth/app/deploy/pi/aktualisieren.sh
#
# Podman 4.3.1 kennt noch keine Quadlets, daher: podman create → podman generate systemd --new.
set -euo pipefail

APP=/opt/hearth/app
DATEN=/opt/hearth/daten
SICHERUNG=/opt/hearth/sicherung
ENVDATEI=/opt/hearth/hearth.env
PORT="${HEARTH_PORT:-8091}"
DIENST=hearth.service

[ "$(id -un)" = hearth ] || { echo "Bitte als Benutzer hearth ausführen (sudo -iu hearth …)." >&2; exit 1; }
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
VERSION=$(cat "$APP/VERSION")

echo "→ Image bauen: localhost/hearth:$VERSION (beim ersten Mal einige Minuten)"
podman build --tag "localhost/hearth:$VERSION" --tag localhost/hearth:latest --file "$APP/deploy/Containerfile" "$APP"

echo "→ Dienst anhalten und Datenbank sichern"
systemctl --user stop "$DIENST" 2>/dev/null || true
if [ -f "$DATEN/hearth.db" ]; then
  ZEIT=$(date +%Y-%m-%d_%H%M)
  for f in "$DATEN"/hearth.db "$DATEN"/hearth.db-wal; do
    if [ -f "$f" ]; then cp -p "$f" "$SICHERUNG/$(basename "$f").$ZEIT.vor-$VERSION"; fi
  done
  # Nur die letzten 10 Sicherungen behalten
  ls -1t "$SICHERUNG"/hearth.db.* 2>/dev/null | tail -n +11 | while read -r alt; do rm -f -- "$alt" "${alt/hearth.db./hearth.db-wal.}"; done
fi

echo "→ Container anlegen und systemd-Unit erzeugen"
podman rm --force hearth >/dev/null 2>&1 || true
SPEICHER=()
CG="/sys/fs/cgroup/user.slice/user-$(id -u).slice/user@$(id -u).service/cgroup.controllers"
if grep -qw memory "$CG" 2>/dev/null; then
  SPEICHER=(--memory 256m)   # Obergrenze, damit FHEM und lwz-dash nie leiden
else
  echo "   Hinweis: cgroup-Speichercontroller nicht verfügbar, Container läuft ohne Speichergrenze"
fi
podman create --name hearth \
  --publish "$PORT:8091" \
  --volume "$DATEN:/data" \
  --volume "$SICHERUNG:/sicherung" \
  --env-file "$ENVDATEI" \
  --label "hearth.version=$VERSION" \
  "${SPEICHER[@]}" \
  "localhost/hearth:$VERSION" >/dev/null

mkdir -p ~/.config/systemd/user
(
  cd ~/.config/systemd/user
  podman generate systemd --new --name --files --restart-policy=always --restart-sec=10 hearth >/dev/null
  mv -f container-hearth.service "$DIENST"
)
podman rm hearth >/dev/null

systemctl --user daemon-reload
systemctl --user enable "$DIENST" >/dev/null 2>&1
systemctl --user restart "$DIENST"

echo "→ Warten, bis Hearth antwortet"
for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$PORT/api/kern/status" >/dev/null 2>&1; then
    echo "✓ Hearth $VERSION antwortet auf Port $PORT (nach ${i}s)"
    podman image prune --force >/dev/null 2>&1 || true
    exit 0
  fi
  sleep 1
done
echo "✗ Hearth antwortet nicht. Letzte Meldungen:" >&2
journalctl --user -u "$DIENST" -n 30 --no-pager >&2 || true
exit 1

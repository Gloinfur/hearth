#!/usr/bin/env bash
# Spielt Hearth vom PC (WSL) auf den Raspberry Pi und startet den Dienst neu.
# Beim ersten Mal richtet es den Pi ein (Benutzer hearth, /opt/hearth, Linger), siehe deploy/pi/einrichten.sh.
#
#   ./deploy/aufspielen.sh                 Paket bauen und aufspielen
#   ./deploy/aufspielen.sh --ohne-bauen    vorhandenes dist/hearth-<version>.tar.gz nehmen
#
# Ziel überschreiben:  HEARTH_HOST=root@192.168.178.28 ./deploy/aufspielen.sh
set -euo pipefail
cd "$(dirname "$0")/.."

HOST="${HEARTH_HOST:-pi}"   # ~/.ssh/config: Host pi → root@192.168.178.28
BAUEN=1
for arg in "$@"; do
  case "$arg" in
    --ohne-bauen) BAUEN=0 ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $arg" >&2; exit 1 ;;
  esac
done

VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' backend/hearth/__init__.py)
PAKET="dist/hearth-$VERSION.tar.gz"
if [ "$BAUEN" = 1 ]; then bash ./deploy/paket_bauen.sh; fi
[ -f "$PAKET" ] || { echo "$PAKET fehlt. Erst ./deploy/paket_bauen.sh ausführen." >&2; exit 1; }

echo "→ Paket kopieren nach $HOST"
scp -q "$PAKET" "$HOST:/tmp/hearth-$VERSION.tar.gz"

echo "→ Auf dem Pi auspacken, ggf. einrichten, Image bauen, Dienst starten"
ssh "$HOST" "VERSION=$VERSION bash -s" <<'PI'
set -euo pipefail
ZIEL=/opt/hearth/releases/$VERSION
rm -rf "$ZIEL" && mkdir -p "$ZIEL"
tar -xzf "/tmp/hearth-$VERSION.tar.gz" -C "$ZIEL"
rm -f "/tmp/hearth-$VERSION.tar.gz"
if [ ! -f /opt/hearth/.eingerichtet ]; then
  bash "$ZIEL/deploy/pi/einrichten.sh"
fi
chown -R hearth:hearth "$ZIEL"
ln -sfn "$ZIEL" /opt/hearth/app
chown -h hearth:hearth /opt/hearth/app
UID_H=$(id -u hearth)
runuser -u hearth -- env XDG_RUNTIME_DIR=/run/user/$UID_H DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$UID_H/bus \
  bash -c 'cd ~ && bash /opt/hearth/app/deploy/pi/aktualisieren.sh'
# Alte Versionen aufräumen, die letzten 3 bleiben für ein Zurück
ls -1dt /opt/hearth/releases/*/ | tail -n +4 | xargs -r rm -rf --
PI

echo "✓ Hearth $VERSION läuft: http://192.168.178.28:8091"

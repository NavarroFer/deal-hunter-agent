#!/bin/sh
# Runs inside the Luxor sandbox: swaps in the new agent code and restarts it.
# A supervisor loop in the sandbox restarts agent.py whenever it exits, and the
# keys live in that supervisor's environment, so they survive the restart.
set -eu
BASE="${BASE:-/home/tenki}"
APP="$BASE/fetch-agent"
NEW="$BASE/staging"
OLD="$BASE/previous"
# Anchored, so it matches the agent and not the supervisor that mentions it.
AGENT="${AGENT:-^\.venv/bin/python -u agent\.py}"

rm -rf "$NEW" "$OLD"
mkdir -p "$NEW" "$OLD"
tar xzf "$BASE/code.tgz" -C "$NEW"
"$APP/.venv/bin/python" -m pip install -q -r "$NEW/requirements.txt"

# Keep the files about to be replaced, so a bad version can be undone.
(cd "$NEW" && find . -type f) | while read -r file; do
  if [ -f "$APP/$file" ]; then
    mkdir -p "$OLD/$(dirname "$file")"
    cp "$APP/$file" "$OLD/$file"
  fi
done

restart() { pkill -f "$AGENT" || true; }

# The same process still running after 20 s: it started and is not crash-looping.
alive() {
  sleep 10
  first=$(pgrep -f "$AGENT" || true)
  sleep 20
  [ -n "$first" ] && [ "$first" = "$(pgrep -f "$AGENT" || true)" ]
}

cp -R "$NEW/." "$APP/"
restart
if alive; then
  echo "Publicado: el agente quedó corriendo."
else
  cp -R "$OLD/." "$APP/"
  restart
  echo "La versión nueva no quedó corriendo. Repuse la anterior." >&2
  exit 1
fi

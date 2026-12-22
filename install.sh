#!/bin/sh
# Installs the Cinnamon applet for this user, pointing it at server.py in this folder.
set -e
HERE=$(dirname "$(readlink -f "$0")")
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/cinnamon/applets/claude-usage@local"
mkdir -p "$DEST"
cp "$HERE/applet/metadata.json" "$HERE/applet/stylesheet.css" "$DEST/"
python3 - "$HERE" "$DEST" <<'PY'
import json, sys
here, dest = sys.argv[1:]
with open(f"{here}/applet/applet.js") as f:
    source = f.read()
with open(f"{dest}/applet.js", "w") as f:
    f.write(source.replace("'@SERVER@'", json.dumps(f"{here}/server.py")))
command = json.dumps({"statusLine": {"type": "command", "command": f'python3 "{here}/statusline.py"'}}, indent=2)
print(f"""Applet installed.

1. Add this to ~/.claude/settings.json, if it isn't there yet:

{command}

2. Right-click your panel > Applets, and add "Claude Usage".""")
PY

#!/bin/sh
# Starts the server if needed, then opens the widget (or brings it forward if already open).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
if ! curl -fs -o /dev/null http://localhost:8787/; then
  nohup setsid python3 server.py >/dev/null 2>&1 &
  sleep 1
fi
nohup setsid python3 widget.py >/dev/null 2>&1 &

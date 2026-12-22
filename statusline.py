#!/usr/bin/env python3
"""Claude Code status line: saves plan limits and context use for the widget, and prints them."""
import json, os, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def save(path, value):
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value))
    tmp.replace(path)


data = json.load(sys.stdin)
rl = data.get("rate_limits") or {}
ctx = data.get("context_window") or {}
model = data.get("model") or {}
sid = data.get("session_id") or ""
if rl:
    save(HERE / "rate_limits.json", {"captured_at": time.time(), **rl})
if ctx and re.fullmatch(r"[\w-]+", sid):
    save(HERE / "contexts" / f"{sid}.json", {
        "model": model.get("id"), "tokens": ctx.get("total_input_tokens"),
        "percent": ctx.get("used_percentage"), "window": ctx.get("context_window_size")})
parts = [model.get("display_name") or "Claude"]
if ctx.get("used_percentage") is not None:
    parts.append(f"context {ctx['used_percentage']:.0f}%")
for key, name in (("five_hour", "5h"), ("seven_day", "7d")):
    pct = (rl.get(key) or {}).get("used_percentage")
    if pct is not None:
        parts.append(f"{name} {pct:.0f}%")
print(" · ".join(parts))

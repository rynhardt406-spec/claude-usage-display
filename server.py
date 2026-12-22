#!/usr/bin/env python3
"""Serves the usage widget on 127.0.0.1: plan limits, open sessions and their context."""
import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
LOCK = threading.Lock()
LOGS = {}  # session id -> [path, bytes read, {"model", "tokens"}]


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def alive(s):
    """True if the process still runs, and its pid hasn't been reused by another program."""
    try:
        stat = Path(f"/proc/{int(s['pid'])}/stat").read_text()
        return stat.rsplit(")", 1)[1].split()[19] == str(s["procStart"])
    except (OSError, KeyError, ValueError, IndexError):
        return False


def context(sid):
    """Tokens in the session's context as of its latest reply, read from its log."""
    if sid not in LOGS:
        path = next((CONFIG / "projects").glob(f"*/{sid}.jsonl"), None)
        if not path:
            return {}
        LOGS[sid] = [path, 0, {}]
    log = LOGS[sid]
    try:
        with open(log[0], "rb") as f:
            f.seek(log[1])
            for line in f:
                if not line.endswith(b"\n"):
                    break  # still being written
                log[1] += len(line)
                if b'"usage"' not in line and b"compact_boundary" not in line:
                    continue
                try:
                    d = json.loads(line)
                    if d.get("isSidechain"):
                        continue
                    if d.get("subtype") == "compact_boundary":
                        log[2] = {**log[2], "tokens": (d.get("compactMetadata") or {}).get("postTokens")}
                    elif d.get("type") == "assistant" and d["message"].get("model") != "<synthetic>":
                        u = d["message"]["usage"]
                        log[2] = {"model": d["message"]["model"], "tokens": sum(u.get(k) or 0 for k in (
                            "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))}
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        del LOGS[sid]
        return {}
    return log[2]


def limit(c):
    """Tokens at which a session counts as full (its auto-compact point), from a status line
    reading. The reading is a whole percent, so snap to the nearest 50K."""
    tokens, percent = c.get("tokens"), c.get("percent")
    if not tokens or not percent or percent < 5:
        return None
    return round(tokens * 100 / percent / 50_000) * 50_000 or None


def sessions():
    saved = {p.stem: load(p) for p in (HERE / "contexts").glob("*.json")}
    by_model = {}  # the reading with the most tokens gives the most exact limit
    for c in sorted(saved.values(), key=lambda c: c.get("tokens") or 0):
        if limit(c):
            by_model[c.get("model")] = limit(c)
    out = []
    for path in (CONFIG / "sessions").glob("*.json"):
        s = load(path)
        if not alive(s):
            continue
        c, own = context(s.get("sessionId")), limit(saved.get(s.get("sessionId"), {}))
        out.append({"started": s.get("startedAt") or 0, "name": s.get("name") or Path(s.get("cwd") or "?").name, "status": s.get("status"),
                    "app": s.get("entrypoint") == "claude-desktop", "model": c.get("model"),
                    "tokens": c.get("tokens"), "limit": own or by_model.get(c.get("model")),
                    "estimated": not own})
    return sorted(out, key=lambda s: s["started"])


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Only answer to local names, so other websites can't read this via DNS rebinding.
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
            return self.send_error(403)
        if self.path == "/":
            body, kind = (HERE / "index.html").read_bytes(), "text/html; charset=utf-8"
        elif self.path == "/status":
            with LOCK:
                body = json.dumps({"limits": load(HERE / "rate_limits.json"), "sessions": sessions()}).encode()
            kind = "application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8787), Handler).serve_forever()

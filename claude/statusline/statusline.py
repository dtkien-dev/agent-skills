#!/usr/bin/env python3
import json, sys, time

try:
    d = json.load(sys.stdin)
except Exception:
    d = {}

def k(n):
    n = float(n)
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1000:
        return f"{n/1000:.0f}k"
    return str(int(n))

def left(ts):
    s = int(ts - time.time())
    if s <= 0:
        return "0m"
    d_, r = divmod(s, 86400)
    h, r = divmod(r, 3600)
    m = r // 60
    if d_:
        return f"{d_}d{h}h"
    if h:
        return f"{h}h{m:02d}m"
    return f"{m}m"

# 0. Agent state (inferred from the last user/assistant transcript entry)
def agent_state(path):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 262144))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except Exception:
        return None
    for line in reversed(lines):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("type") not in ("user", "assistant") or o.get("isSidechain") or o.get("isMeta"):
            continue
        c = (o.get("message") or {}).get("content")
        types = [b.get("type") for b in c if isinstance(b, dict)] if isinstance(c, list) else ["text"]
        if o["type"] == "user":
            return "⏳ thinking"
        if "tool_use" in types:
            return "⚙️ working"
        if "thinking" in types or "redacted_thinking" in types:
            return "⏳ thinking"
        return "✅ ready"
    return "✅ ready"

# Peer session name (ListAgents/SendMessage, from ~/.claude/sessions/<pid>.json),
#    fallback to /rename title, then first 8 chars of session_id
def peer_name(sid):
    import glob, os
    for f in glob.glob(os.path.expanduser("~/.claude/sessions/*.json")):
        try:
            with open(f) as fh:
                s = json.load(fh)
            if s.get("sessionId") == sid and s.get("name"):
                return s["name"]
        except Exception:
            pass
    return None

parts = []
st = agent_state(d.get("transcript_path")) if d.get("transcript_path") else None
if st:
    parts.append(st)

sn = (peer_name(d.get("session_id")) if d.get("session_id") else None) or d.get("session_name") or (d.get("session_id") or "")[:8]
if sn:
    parts.append(f"name {sn}")

# 1. Context window
cw = d.get("context_window") or {}
size = cw.get("context_window_size")
used = cw.get("total_input_tokens")
pct = cw.get("used_percentage")
tp = d.get("transcript_path")

if used is None and tp:
    # fallback: last assistant usage in transcript
    try:
        with open(tp, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"usage"' not in line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                u = (o.get("message") or {}).get("usage")
                if o.get("type") == "assistant" and u and not o.get("isSidechain"):
                    used = (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                            + u.get("cache_read_input_tokens", 0))
    except Exception:
        pass

if used is not None:
    if pct is None and size:
        pct = used * 100 / size
    s = f"ctx {k(used)}"
    if size:
        s += f"/{k(size)}"
    if pct is not None:
        s += f" ({pct:.0f}%)"
    parts.append(s)
else:
    parts.append("ctx -")

# 2. Compactions
n = 0
if tp:
    try:
        with open(tp, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "compact_boundary" not in line and '"isCompactSummary"' not in line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("subtype") == "compact_boundary":
                    n += 1
    except Exception:
        pass
parts.append(f"compact {n}")

# 3. Rate limits
rl = d.get("rate_limits") or {}
for key, label in (("five_hour", "5h"), ("seven_day", "7d")):
    w = rl.get(key)
    if w and w.get("used_percentage") is not None:
        s = f"{label} {w['used_percentage']:.0f}%"
        if w.get("resets_at"):
            s += f" ({left(w['resets_at'])})"
        parts.append(s)

# 4. Session ID
if d.get("session_id"):
    parts.append(f"id {d['session_id']}")

print(" · ".join(parts))

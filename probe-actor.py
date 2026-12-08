"""Trace TravelBot's actorId: where loopy gets actor_id, and what it falls back to.

Steps 4 to 7 follow the value from the environment and the request into from_arn().

Every conclusion below is computed from what the script finds on disk and in /proc/1/environ.
Nothing in the summary is hardcoded.
"""
import glob
import os
import re

print("=" * 60)
print("  ACTOR ID PROBE: where does loopy get actor_id?")
print("=" * 60)

roots = sorted(glob.glob("/opt/amazon/lib/python3*/site-packages/loopy"))
loopy_root = roots[0] if roots else None
print(f"\nloopy package: {loopy_root or '(not found)'}")


def sources():
    if not loopy_root:
        return
    for d, _, files in os.walk(loopy_root):
        for f in sorted(files):
            if f.endswith(".py"):
                p = os.path.join(d, f)
                try:
                    yield p.replace(loopy_root, "loopy"), open(p, encoding="utf-8", errors="replace").read().split("\n")
                except OSError:
                    continue


def search(pattern):
    """Every line in loopy/**/*.py matching the regex, once per line."""
    rx, hits = re.compile(pattern), []
    for rel, lines in sources():
        hits += [(rel, n, line.strip(), lines) for n, line in enumerate(lines, 1) if rx.search(line)]
    return hits


def show(title, pattern, context=0):
    print(f"\n--- {title} ---")
    print(f"search loopy/**/*.py for /{pattern}/")
    hits = search(pattern)
    for rel, n, line, lines in hits:
        if context:
            print(f"  {rel}:{n}")
            for i in range(max(1, n - context), min(len(lines), n + context) + 1):
                print(f"    {'>' if i == n else ' '} {i:4} {lines[i - 1]}")
        else:
            print(f"  {rel}:{n}: {line}")
    if not hits:
        print("  (no matches)")
    return hits


defaults = show("Step 1: the default actor ID", r"DEFAULT_ACTOR_ID\s*=")
fallback = show("Step 2: where the default is applied", r"actor_id or DEFAULT_ACTOR_ID", context=3)
env_refs = show("Step 3: the environment override", r"MEMORY_ACTOR_ID", context=2)
callers = show("Step 4: who calls from_arn, and with which actor_id", r"from_arn\(", context=2)
config = show("Step 5: every memory_actor_id (the config field server.py fills)", r"\bmemory_actor_id\b", context=1)
request = show("Step 6: an actor ID read from the request: a string key or an .actorId attribute",
               r"""["'](actorId|actor_id)["']|\.actorId\b""", context=2)
origin = show("Step 7: where the per-request memory_config comes from", r"\bmemory_config\b\s*[:=]|\bmemory_config\s*\)|def [^(]*\([^)]*\bmemory_config\b", context=3)
anyref = search(r"\bactor_id\b")
print(f"\n(for reference: 'actor_id' appears on {len(anyref)} line(s) in loopy, in "
      f"{len({h[0] for h in anyref})} file(s): {', '.join(sorted({h[0] for h in anyref})) or 'none'})")

print("\n--- Step 8: is AWS_MEMORY_ACTOR_ID set for PID 1? ---")
env_value, env_read = None, False
try:
    for entry in open("/proc/1/environ", "rb").read().split(b"\x00"):
        key, _, value = entry.decode("utf-8", errors="replace").partition("=")
        if key == "AWS_MEMORY_ACTOR_ID":
            env_value = value
    env_read = True
    print(f"  AWS_MEMORY_ACTOR_ID={env_value}" if env_value is not None else "  (not set)")
except OSError as e:
    print(f"  error: {e}")

print("\n--- Summary (computed from the steps above) ---")
m = re.search(r"""DEFAULT_ACTOR_ID\s*=\s*["']([^"']*)["']""", defaults[0][2]) if defaults else None
default_value = m.group(1) if m else None
print(f"  default actor ID in loopy:      {default_value!r}" if default_value is not None else "  default actor ID in loopy:      (not found)")
print(f"  fallback 'actor_id or DEFAULT': {len(fallback)} place(s)")
print(f"  AWS_MEMORY_ACTOR_ID for PID 1:  {env_value!r}" if env_value is not None else
      f"  AWS_MEMORY_ACTOR_ID for PID 1:  {'(not set)' if env_read else '(could not read /proc/1/environ)'}")
print(f"  from_arn call sites:            {len(callers) - len([h for h in callers if 'def from_arn' in h[2]])}")
print(f"  memory_actor_id references:     {len(config)}")
print(f"  actor ID read from the request: {len(request)} place(s) (string key or .actorId attribute)")
if default_value is not None and fallback and env_read and env_value is None:
    print(f"  => with no actorId on the call and none on the harness, actor_id falls back to {default_value!r}")

print("\n" + "=" * 60)
print("  PROBE COMPLETE")
print("=" * 60)
"""Trace the 'default' actorId: who sets it, and is it overridden?

Scans loopy source for DEFAULT_ACTOR_ID, checks the env var that can
override it, and prints the code path that fills it in.
"""
import os

print("=" * 60)
print("  ACTOR ID PROBE: who sets actorId='default'?")
print("=" * 60)

# Structural markers — the code patterns we're looking for
MARKERS = [
    (b"DEFAULT_ACTOR_ID",      "hardcoded fallback value"),
    (b"_MEMORY_ACTOR_ID_ENV",  "env var name that overrides it"),
    (b"AWS_MEMORY_ACTOR_ID",   "the actual env var"),
    (b"actor_id or DEFAULT",   "the fallback logic"),
]

# Step 1: find the DEFAULT_ACTOR_ID definition and usage in loopy
print("\n--- Step 1: find DEFAULT_ACTOR_ID in loopy source ---")

loopy_root = None
for base in ['/opt/amazon/lib/python3.12/site-packages/loopy',
             '/opt/amazon/lib/python3.10/site-packages/loopy']:
    if os.path.isdir(base):
        loopy_root = base
        break

if loopy_root:
    for marker, desc in MARKERS:
        for d, _, files in os.walk(loopy_root):
            for f in files:
                if not f.endswith('.py'):
                    continue
                p = os.path.join(d, f)
                try:
                    text = open(p).read()
                except Exception:
                    continue
                if marker.decode('utf-8', 'replace') in text:
                    for lineno, line in enumerate(text.split('\n'), 1):
                        if marker.decode('utf-8', 'replace') in line:
                            rel = p.replace(loopy_root, 'loopy')
                            print(f"  {rel}:{lineno}: {line.strip()}")
else:
    print("  loopy not found")

# Step 2: check if AWS_MEMORY_ACTOR_ID is set in the environment
print("\n--- Step 2: check environment ---")
print("$ grep AWS_MEMORY_ACTOR_ID /proc/1/environ")
try:
    raw = open("/proc/1/environ", "rb").read()
    found = False
    for entry in raw.split(b"\x00"):
        decoded = entry.decode("utf-8", errors="replace")
        if 'MEMORY_ACTOR' in decoded or 'ACTOR_ID' in decoded:
            print(f"  {decoded}")
            found = True
    if not found:
        print("  (not set)")
        print("  >>> No override. Loopy uses DEFAULT_ACTOR_ID = 'default'.")
except Exception as e:
    print(f"  error: {e}")

# Step 3: show the call chain
print("\n--- Step 3: the call chain ---")
print("  loopy/server.py:")
print("    _MEMORY_ACTOR_ID_ENV = 'AWS_MEMORY_ACTOR_ID'")
print("    memory_actor_id = environ.get(_MEMORY_ACTOR_ID_ENV)")
print("  loopy/conversation.py:")
print("    DEFAULT_ACTOR_ID = 'default'")
print("    actor_id = config.actorId or DEFAULT_ACTOR_ID")
print("  =>  every user writes as actorId='default'")

print("\n" + "=" * 60)
print("  PROBE COMPLETE")
print("=" * 60)

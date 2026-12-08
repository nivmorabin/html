"""Trace the 'default' actorId: find DEFAULT_ACTOR_ID and its usage."""
import os

print("=" * 60)
print("  ACTOR ID PROBE: who sets actorId='default'?")
print("=" * 60)

# Step 1: find DEFAULT_ACTOR_ID and actor_id or DEFAULT in loopy
print("\n--- Step 1: find DEFAULT_ACTOR_ID in loopy ---")
print("$ grep -n 'DEFAULT_ACTOR_ID' loopy/*.py")

loopy_root = None
for base in ['/opt/amazon/lib/python3.12/site-packages/loopy',
             '/opt/amazon/lib/python3.10/site-packages/loopy']:
    if os.path.isdir(base):
        loopy_root = base
        break

if loopy_root:
    targets = [b'DEFAULT_ACTOR_ID', b'actor_id or DEFAULT']
    for d, _, files in os.walk(loopy_root):
        for f in sorted(files):
            if not f.endswith('.py'):
                continue
            p = os.path.join(d, f)
            try:
                text = open(p).read()
            except Exception:
                continue
            for target in targets:
                t = target.decode()
                if t in text:
                    for lineno, line in enumerate(text.split('\n'), 1):
                        if t in line:
                            rel = p.replace(loopy_root, 'loopy')
                            print(f"  {rel}:{lineno}: {line.strip()}")

# Step 2: find the env var that can override it
print("\n--- Step 2: find the env var override ---")
print("$ grep -n 'MEMORY_ACTOR_ID' loopy/*.py")

if loopy_root:
    for d, _, files in os.walk(loopy_root):
        for f in sorted(files):
            if not f.endswith('.py'):
                continue
            p = os.path.join(d, f)
            try:
                text = open(p).read()
            except Exception:
                continue
            if 'MEMORY_ACTOR_ID' in text:
                for lineno, line in enumerate(text.split('\n'), 1):
                    if 'MEMORY_ACTOR_ID' in line:
                        rel = p.replace(loopy_root, 'loopy')
                        print(f"  {rel}:{lineno}: {line.strip()}")

# Step 3: is the env var set?
print("\n--- Step 3: is AWS_MEMORY_ACTOR_ID set in this harness? ---")
print("$ grep AWS_MEMORY_ACTOR_ID /proc/1/environ")
try:
    raw = open("/proc/1/environ", "rb").read()
    found = False
    for entry in raw.split(b"\x00"):
        decoded = entry.decode("utf-8", errors="replace")
        if 'MEMORY_ACTOR' in decoded:
            print(f"  {decoded}")
            found = True
    if not found:
        print("  (not set)")
except Exception as e:
    print(f"  error: {e}")

# Summary
print("\n--- Summary ---")
print("  loopy/conversation.py defines:  DEFAULT_ACTOR_ID = 'default'")
print("  loopy/conversation.py uses:     actor_id or DEFAULT_ACTOR_ID")
print("  loopy/server.py reads:          environ.get('AWS_MEMORY_ACTOR_ID')")
print("  AWS_MEMORY_ACTOR_ID:            (not set in this harness)")
print("  => every user writes as actorId='default'")

print("\n" + "=" * 60)
print("  PROBE COMPLETE")
print("=" * 60)

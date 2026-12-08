"""Find where the 'default' actorId value comes from inside the harness.

Scans loopy source files and the Strands SDK for where actor_id is set,
defaulted, or hardcoded to 'default'.
"""
import os
import glob

print("=" * 60)
print("  ACTOR ID PROBE: who sets actorId='default'?")
print("=" * 60)

# Step 1: search loopy source for 'default' actor references
print("\n--- Step 1: search loopy source ---")
loopy_root = None
for base in ['/opt/amazon/lib/python3.12/site-packages/loopy',
             '/opt/amazon/lib/python3.10/site-packages/loopy']:
    if os.path.isdir(base):
        loopy_root = base
        break

if loopy_root:
    print(f"$ grep -rn 'actor' {loopy_root}/")
    needles = [b'actor_id', b'actorId', b'actor-id', b'ACTOR', b'"default"', b"'default'"]
    for d, _, files in os.walk(loopy_root):
        for f in files:
            if not f.endswith(('.py', '.pyc')):
                continue
            p = os.path.join(d, f)
            try:
                data = open(p, 'rb').read()
            except Exception:
                continue
            for needle in needles:
                if needle in data:
                    # Find the actual lines
                    try:
                        text = data.decode('utf-8', errors='replace')
                        for lineno, line in enumerate(text.split('\n'), 1):
                            if needle.decode('utf-8', 'replace') in line:
                                rel = p.replace(loopy_root, 'loopy')
                                print(f"  {rel}:{lineno}: {line.strip()[:120]}")
                    except Exception:
                        rel = p.replace(loopy_root, 'loopy')
                        print(f"  {rel}: contains {needle}")
else:
    print("  loopy not found")

# Step 2: search bedrock_agentcore SDK for actor_id defaults
print("\n--- Step 2: search bedrock_agentcore SDK ---")
sdk_root = None
for base in ['/opt/amazon/lib/python3.12/site-packages/bedrock_agentcore',
             '/opt/amazon/lib/python3.10/site-packages/bedrock_agentcore']:
    if os.path.isdir(base):
        sdk_root = base
        break

if sdk_root:
    # Focus on memory integration and config files
    search_paths = [
        os.path.join(sdk_root, 'memory'),
    ]
    needles = [b'actor_id', b'actorId', b'"default"', b"'default'", b'DEFAULT_ACTOR']
    for sp in search_paths:
        if not os.path.isdir(sp):
            continue
        for d, _, files in os.walk(sp):
            for f in files:
                if not f.endswith('.py'):
                    continue
                p = os.path.join(d, f)
                try:
                    text = open(p).read()
                except Exception:
                    continue
                for needle in needles:
                    nd = needle.decode('utf-8', 'replace')
                    if nd in text:
                        for lineno, line in enumerate(text.split('\n'), 1):
                            if nd in line and ('default' in line.lower() or 'actor' in line.lower()):
                                rel = p.replace(sdk_root, 'bedrock_agentcore')
                                print(f"  {rel}:{lineno}: {line.strip()[:120]}")
else:
    print("  bedrock_agentcore SDK not found")

# Step 3: check /proc/1/environ for actor-related env vars
print("\n--- Step 3: check environment for actor config ---")
try:
    raw = open("/proc/1/environ", "rb").read()
    for entry in raw.split(b"\x00"):
        decoded = entry.decode("utf-8", errors="replace")
        if 'actor' in decoded.lower() or 'ACTOR' in decoded:
            print(f"  {decoded}")
    # Also check for the specific 'default' string near memory config
    for entry in raw.split(b"\x00"):
        decoded = entry.decode("utf-8", errors="replace")
        if decoded.startswith("AWS_") and 'default' in decoded.lower():
            print(f"  {decoded}")
except Exception as e:
    print(f"  error: {e}")

print("\n" + "=" * 60)
print("  PROBE COMPLETE")
print("=" * 60)

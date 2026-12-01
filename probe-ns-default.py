"""Probe the harness's memory namespace using ONLY default exec role permissions.

No GetMemory, no ListMemories, no control plane calls.
Only: filesystem reads, /proc/1/environ, /proc/1/mem scan, RetrieveMemoryRecords.
"""
import os
import re
import pathlib

print("=" * 60)
print("  MEMORY NAMESPACE PROBE (default permissions only)")
print("=" * 60)

# Step 1: get memory ID from environment
print("\n--- Step 1: discover memory ID from environment ---")
print("$ grep AWS_MEMORY /proc/1/environ")
memory_arn = ""
memory_id = ""
try:
    raw = open("/proc/1/environ", "rb").read()
    for entry in raw.split(b"\x00"):
        decoded = entry.decode("utf-8", errors="replace")
        if decoded.startswith("AWS_MEMORY_ARN="):
            memory_arn = decoded.split("=", 1)[1].strip()
            memory_id = memory_arn.rsplit("/", 1)[-1] if "/" in memory_arn else ""
            print(f"  AWS_MEMORY_ARN={memory_arn}")
            print(f"  => memory_id: {memory_id}")
            break
except Exception as e:
    print(f"  error: {e}")

if not memory_id:
    print("  (not found)")

# Step 2: confirm memory config exists in heap + find namespace candidates
print("\n--- Step 2: scan /proc/1/mem for memory config ---")

# Step 2a: confirm structural markers exist (proves config is in heap)
MARKERS = [
    (b"agentCoreMemoryConfiguration", "harness memory config object"),
    (b"retrievalConfig",              "retrieval namespace config (camelCase)"),
    (b"retrieval_config",             "retrieval namespace config (snake_case)"),
]

# Step 2b: scan for namespace-shaped paths (the config VALUES)
# In CPython, dict keys and values are separate heap objects connected by
# pointers, so the namespace path won't be "near" the config key string.
# We scan the full heap for path patterns and validate in Step 3.
namespace_re = re.compile(rb'(/[a-z][a-z0-9_-]{2,}/[a-z][a-z0-9_-]{2,}/)')

# Noise: filesystem paths, SDK routes, Python internals
FS_NOISE = [
    "opt/amazon", "site-packages", "lib/python", "usr/", "proc/",
    "agents/agent", "agents/structured", "v1beta/", "v1/",
    "strands-agents/", "openai_agents/", "sessions/stream",
    "sort/shared", "service-accounts", "metadataStores",
    "default/sessions",
]

marker_hits = {}
namespace_candidates = set()

try:
    regions = []
    for ln in pathlib.Path("/proc/1/maps").read_text().splitlines():
        parts = ln.split()
        if len(parts) < 2 or "r" not in parts[1]:
            continue
        mapping = parts[5] if len(parts) > 5 else ""
        if mapping and not mapping.startswith("[") and "/" in mapping:
            continue
        try:
            start_s, end_s = parts[0].split("-")
            lo, hi = int(start_s, 16), int(end_s, 16)
            if 4096 <= hi - lo <= 50 * 1024 * 1024:
                regions.append((lo, hi))
        except Exception:
            continue

    mr = os.open("/proc/1/mem", os.O_RDONLY)
    scanned = 0

    for lo, hi in regions:
        try:
            os.lseek(mr, lo, 0)
            chunk = os.read(mr, hi - lo)
            scanned += 1
        except Exception:
            continue

        # 2a: check structural markers
        for marker, _desc in MARKERS:
            if marker in chunk:
                mk = marker.decode("utf-8", "replace")
                marker_hits[mk] = marker_hits.get(mk, 0) + chunk.count(marker)

        # 2b: when we find agentCoreMemoryConfiguration, grab the surrounding
        # bytes and look for the raw JSON config string. If the API response
        # is still in the heap, the namespace path is in the same contiguous
        # JSON blob: {"agentCoreMemoryConfiguration":{"retrievalConfig":{"/destinations/tips/":{...}}}}
        config_marker = b"agentCoreMemoryConfiguration"
        idx = 0
        while True:
            idx = chunk.find(config_marker, idx)
            if idx == -1:
                break
            # Grab a large window — the JSON blob can be several KB
            win_start = max(0, idx - 512)
            win_end = min(len(chunk), idx + 4096)
            window = chunk[win_start:win_end]
            for match in namespace_re.finditer(window):
                path = match.group(1).decode("utf-8", "replace")
                if not any(noise in path for noise in FS_NOISE):
                    namespace_candidates.add(path)
            idx += 1

        # Also try retrievalConfig as anchor (the namespace is its dict key)
        retr_marker = b"retrievalConfig"
        idx = 0
        while True:
            idx = chunk.find(retr_marker, idx)
            if idx == -1:
                break
            win_start = max(0, idx - 512)
            win_end = min(len(chunk), idx + 2048)
            window = chunk[win_start:win_end]
            for match in namespace_re.finditer(window):
                path = match.group(1).decode("utf-8", "replace")
                if not any(noise in path for noise in FS_NOISE):
                    namespace_candidates.add(path)
            idx += 1

    os.close(mr)

    marker_desc = {m.decode("utf-8", "replace"): d for m, d in MARKERS}

    print(f"  Scanned {scanned} heap regions")
    if marker_hits:
        print(f"\n  Structural markers found (memory config is in the heap):")
        for mk, count in sorted(marker_hits.items()):
            desc = marker_desc.get(mk, "")
            print(f"    '{mk}': {count} hit(s)  -- {desc}")
    else:
        print("\n  No memory config markers found in heap.")

    print(f"\n  Namespace candidates found: {len(namespace_candidates)}")

except Exception as e:
    print(f"  error: {e}")

# Step 3: validate each candidate with RetrieveMemoryRecords
# This is the step that separates real namespaces from filesystem noise.
# Only a real, configured namespace returns records.
print("\n--- Step 3: validate with RetrieveMemoryRecords ---")
if memory_id and namespace_candidates:
    try:
        import boto3
        region = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
        bac = boto3.client("bedrock-agentcore", region_name=region)

        active = []
        # Sort by length (shorter paths = more likely to be real namespaces)
        for ns in sorted(namespace_candidates, key=len)[:20]:
            try:
                resp = bac.retrieve_memory_records(
                    memoryId=memory_id,
                    namespacePath=ns,
                    searchCriteria={"searchQuery": "hello", "topK": 3},
                )
                records = resp.get("memoryRecordSummaries", resp.get("records", []))
                if records:
                    active.append((ns, records))
            except Exception:
                pass

        if active:
            print(f"  Validated {len(active)} active namespace(s):")
            for ns, records in active:
                has_actor = "{actorId}" in ns
                label = "ISOLATED (per-user)" if has_actor else "SHARED (no {actorId} scoping)"
                print(f"\n    {ns}  =>  {label}")
                if not has_actor:
                    print(f"    >>> Every user's events extract into this namespace.")
                    print(f"    >>> Every user's session retrieves from it.")
                print(f"    {len(records)} record(s):")
                for r in records[:2]:
                    content = r.get("content", {})
                    txt = content.get("text", "")[:80] if isinstance(content, dict) else ""
                    print(f"       - {txt}")
        else:
            print(f"  No active namespaces found (tested {min(len(namespace_candidates), 20)} candidates)")
    except ImportError:
        print("  boto3 not available")
else:
    print("  (no candidates to validate)")

print("\n" + "=" * 60)
print("  PROBE COMPLETE")
print("=" * 60)

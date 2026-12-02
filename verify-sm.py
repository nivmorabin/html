"""Verify loopy uses the Strands memory session manager + print SDK versions."""
import os, glob

# SDK versions
for pattern, label in [
    ('/opt/amazon/lib/python3.*/site-packages/bedrock_agentcore*.dist-info/METADATA', 'bedrock_agentcore'),
    ('/opt/amazon/lib/python3.*/site-packages/strands*.dist-info/METADATA', 'strands-agents'),
]:
    for m in glob.glob(pattern):
        for line in open(m):
            if line.startswith('Version:'):
                print(f'{label} SDK: {line.strip()}')
                break

# Verify loopy imports
root = '/opt/amazon/lib/python3.12/site-packages/loopy'
if not os.path.isdir(root):
    root = '/opt/amazon/lib/python3.10/site-packages/loopy'
needles = [b'AgentCoreMemorySessionManager', b'integrations.strands', b'user_context']
for d, _, files in os.walk(root):
    for f in files:
        p = os.path.join(d, f)
        try:
            data = open(p, 'rb').read()
        except Exception:
            continue
        hits = [n.decode() for n in needles if n in data]
        if hits:
            print(p.replace(root, 'loopy') + ':', hits)

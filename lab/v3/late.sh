#!/bin/bash
# reader added while shutdown starts, 300 ms pause after its power up. cd = with the card-detect patch
cd "$(dirname "$0")/.."; O=results/v3late; export TAG=late SHOW=0
python3 -I v3/run.py $O 3 fast-r2,fast-r3,fast-r2cd,fast-r3cd high 20000:320000:20000 5 512M "lab=unplug mode=2 d=0 b={} lab_p1=300"
python3 -I - <<'P'
import json,collections
R=[json.loads(l) for l in open('results/v3late/results.jsonl')]; C=collections.defaultdict(collections.Counter)
for r in R:
    e=dict(x.split('=') for x in (r['end'] or '').replace('scans after the notifier','scans').split()) if r['end'] else {}
    C[r['img']][(r['res'],'irq on' if e.get('enabled')=='1' else 'irq off' if e else 'no reader','scans '+e.get('scans','-'),'power '+e.get('power','-'))]+=1
for k,v in C.items(): print(k,dict(v))
P

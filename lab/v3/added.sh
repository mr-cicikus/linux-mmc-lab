#!/bin/bash
# another notifier ends the chain (lab_cut=1), and shutdown meets a card that is added but not yet marked present
cd "$(dirname "$0")/.."; O=results/v3added
for v in 0 2 3; do p=$(grep -F 'mmc_add_card | mmc_card_set_present(card);' v3/points-r$v.txt | cut -d' ' -f1)
 for m in sdhci emmc; do TAG=added-$m python3 -I v3/run.py $O 2 sdhci-p$v $m 1000:8000:700 5 512M "lab=point sc=5 lab_cut=1 lab_pt=$p d={}" & done; wait; done
python3 -I - <<'P'
import json,collections
C=collections.defaultdict(collections.Counter)
for l in open('results/v3added/results.jsonl'):
    r=json.loads(l); s=open('results/v3added/'+r['log'],errors='replace').read()
    C[(r['img'],r['dt'])][(r['res'],'stop reached' if 'at point' in s else 'not reached','SHUTDOWN SKIPPED' if r['skipped'] else 'card shut down')]+=1
for k,v in C.items(): print(k,dict(v))
P

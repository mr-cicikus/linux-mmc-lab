"""usage: report.py <results.jsonl>   Prints the matrix as Markdown."""
import json, sys, math
from collections import defaultdict
rows = [json.loads(l) for l in open(sys.argv[1])]
g = defaultdict(list)
for r in rows: g[(r['variant'], r['kernel'])].append(r)
def tot(rs, ph, k): return sum(r.get(ph, {}).get(k, 0) for r in rs)
print('| Setup | Kernel | VMs | Phantom card in empty slot | Missed inserts | Lost insert during probe | Slot dead after deferral | WP wrong | Kernel warnings | Incomplete |')
print('|---|---|---|---|---|---|---|---|---|---|')
T = defaultdict(lambda: defaultdict(int))
for v in dict.fromkeys(r['variant'] for r in rows):
    for k in ('base', 'fix'):
        rs = g.get((v, k))
        if not rs: continue
        c = {p: (tot(rs, *a), tot(rs, a[0], 'tries')) for p, a in dict(ph=('cycle','phantom'), mi=('cycle','missed-insert'), lo=('race','lost-insert'), sd=('defer','slot-dead')).items()}
        inc = sum(r['end'] != 'done' or 'defer' not in r or not r['pin'] for r in rs); sp = sum(r['splat'] for r in rs); wp = tot(rs, 'cycle', 'wp-wrong')
        print(f"| {v} | {k} | {len(rs)} | " + ' | '.join(f'{a}/{b}' for a, b in c.values()) + f' | {wp} | {sp} | {inc} |')
        for p, (a, b) in c.items(): T[k][p] += a; T[k][p + 'n'] += b
        T[k]['vm'] += len(rs); T[k]['wp'] += wp; T[k]['sp'] += sp; T[k]['inc'] += inc; T[k]['bf'] += tot(rs, 'cycle', 'bind-fail'); T[k]['df'] += tot(rs, 'defer', 'deferred')
for k in ('base', 'fix'):
    t = T[k]; print(f"| **total** | {k} | {t['vm']} | " + ' | '.join(f"{t[p]}/{t[p+'n']}" for p in ('ph', 'mi', 'lo', 'sd')) + f" | {t['wp']} | {t['sp']} | {t['inc']} |")
    print(f"<!-- {k}: bind-fail={t['bf']} deferred={t['df']} -->")
t = T['fix']
if t['phn'] and not t['ph']: print(f"\nZero failures in {t['phn']} tries: 95% upper bound on the per-try failure rate is about {300/t['phn']:.2f}% (rule of three).")

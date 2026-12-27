"""usage: recount.py <results dir>   Rebuilds the counts from the logs into results.fixed.jsonl, repairing RESULT
lines that a kernel message was printed into. The raw results.jsonl is left alone."""
import json, re, sys
d = sys.argv[1]; out = []
for r in map(json.loads, open(f'{d}/results.jsonl')):
    s = open(f"{d}/{r['variant']}-{r['kernel']}-{r['rep']}.log", errors='replace').read().replace('\r', '')
    s = re.sub(r'(?m)^(LAB: ?[A-Za-z0-9 =:-]*)\[ *\d+\.\d+\] .*\n', r'\1', s)
    for ph, body in re.findall(r'LAB: RESULT (\w+) (.*)', s):
        v = {a: int(b) for a, b in re.findall(r'([\w-]+)=(-?\d+)', body)}
        if ph not in r: print('recovered', r['variant'], r['kernel'], r['rep'], ph, v)
        elif r[ph] != v: print('DIFFERS', r['variant'], r['kernel'], r['rep'], ph, r[ph], v)
        r[ph] = v
    out.append(json.dumps(r))
open(f'{d}/results.fixed.jsonl', 'w').write('\n'.join(out) + '\n')

"""usage: pointrun.py reach|run   Stops the kernel at every statement that a scenario reaches, one VM per stop. 10 VMs at a time in all."""
import sys, re, os, json, glob, subprocess, collections
from concurrent.futures import ThreadPoolExecutor
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(L); IM = [('sdhci-p0', 'sdhci'), ('sdhci-p2', 'sdhci'), ('sdhci-p3', 'sdhci'), ('fast-p3', 'high')]
def go(out, par, img, dt, vals, app, tag): subprocess.run([sys.executable, '-I', 'v3/run.py', out, str(par), img, dt, ','.join(map(str, vals)), '5', '512M', app], env={**os.environ, 'TAG': tag})
if sys.argv[1] == 'reach':
    J = [(i, d, s, h) for i, d in IM for s in range(1, 7) for h in (0, 1)]
    with ThreadPoolExecutor(5) as x: list(x.map(lambda j: go('results/v3reach', 2, j[0], j[1], [1000, 20000, 60000], f'lab=point lab_pt_host={j[3]} sc={j[2]} d={{}}', f'sc{j[2]}h{j[3]}'), J))
R = collections.defaultdict(set)
for f in glob.glob('results/v3reach/*.log'):
    k = re.match(r'(\w+-p\d)-\w+-sc(\d)h(\d)-', os.path.basename(f)); m = re.search(r'LABP: ([\d,-]*)', open(f, errors='replace').read())
    if not m: print('no list', f); continue
    for x in filter(None, m.group(1).split(',')): a, _, z = x.partition('-'); R[k.groups()] |= set(range(int(a), int(z or a) + 1))
J = []
for (img, sc, h), v in sorted(R.items()):
    name = {int(l.split()[0]): l.split()[1] for l in open(f'v3/points-r{img[-1]}.txt')}
    if h == '1': v = {p for p in v if name[p].startswith('core.c:device_')}      # only these depend on the device
    J.append((img, dict(IM)[img], sc, h, sorted(v)))
print('cases', sum(len(j[4]) for j in J), collections.Counter({j[0]: 0 for j in J}) + sum((collections.Counter({j[0]: len(j[4])}) for j in J), collections.Counter()))
if sys.argv[1] == 'run':
    done = set()                                    # resume: skip what has a result already
    if os.path.exists('results/v3point/results.jsonl'):
        for l in open('results/v3point/results.jsonl'): r = json.loads(l); done.add((r['img'], r['app']))
    J = [(i, d, s, h, [p for p in v if (i, f'lab=point lab_pt_host={h} sc={s} lab_pt={p}') not in done]) for i, d, s, h, v in J]; J = [j for j in J if j[4]]
    print('still to do', sum(len(j[4]) for j in J), flush=True)
    with ThreadPoolExecutor(3) as x: list(x.map(lambda j: go('results/v3point', int(os.environ.get('P', 3)), j[0], j[1], j[4], f'lab=point lab_pt_host={j[3]} sc={j[2]} lab_pt={{}}', f'sc{j[2]}h{j[3]}{os.environ.get("PASS", "")}'), sorted(J, key=lambda j: -len(j[4]))))

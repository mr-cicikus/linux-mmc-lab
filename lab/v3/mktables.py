"""usage: mktables.py   Prints every result table of the version 3 campaign (markdown), computed from results/v3*/results.jsonl."""
import json, collections, re, os, statistics as st
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(L); CC, DD = collections.Counter, collections.defaultdict
def load(d):
    p = f'results/{d}/results.jsonl'; return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
def text(d, r): return open(f'results/{d}/{r["log"]}', errors='replace').read()
V = {'0': 'original', '2': 'version 2', '3': 'version 3'}; ver = lambda i: V[re.search(r'-[rp](\d)', i).group(1)] + (' + card-detect patch' if i.endswith('cd') else ''); cfg = lambda i: i.split('-')[0]
def num(s, k): m = re.search(re.escape(k) + r'=(\d+)', s); return int(m.group(1)) if m else 0
def res(c): return ', '.join(f'{v} {k}' for k, v in sorted(c.items()))
R = load('v3race')
print('### Many races per VM\n\n| Race | Kernel | VMs | Tries | Bad outcomes | Offsets reached |\n|---|---|---|---|---|---|')
G = DD(list)
for r in R: G[(r['log'].split('-')[3], cfg(r['img']), ver(r['img']))].append(r)
for (t, c, v), q in sorted(G.items()):
    s = [text('v3race', r).replace('\r', '') for r in q]; n = sum(num(x, 'race1 tries') + num(x, 'race2 tries') for x in s); keys = {'race1': ['IRQ-LEFT-ON', 'QUEUED-AFTER-STOP', 'SCAN-AFTER-STOP', 'POWER-LEFT-ON'], 'race2': ['MARK-LOST', 'REMOVED-LOST']}
    if t.startswith('race1'): k = keys['race1']
    elif t == 'race2': k = keys['race2']
    else: k = keys['race2'] if any('race2 tries' in x for x in s) else []
    bad = ', '.join(f'{a} {sum(num(x, a) for x in s)}' for a in k); steps = sum(num(x, 'shutdown-steps') for x in s); late = sum(num(x, 'too-late') for x in s)
    n += sum(num(x, 'race2 tries') for x in s) if t == 'race23' else 0
    if steps: n += steps + late; bad += (', ' if bad else '') + f'{late} came after the removal'
    cov = [re.search(r'median step=(\d+) ns, 99% step=(\d+) ns, largest hole=(\d+)', x) for x in s]; cov = [list(map(int, m.groups())) for m in cov if m]
    print(f"| {t} | {c}, {v} | {res(CC(r['res'] for r in q))} | {n:,} | {bad} | " + (f'median step {max(x[0] for x in cov)} ns, largest hole {max(x[2] for x in cov):,} ns' if cov else '') + ' |')
N = {v: {int(l.split()[0]): l.split(' ', 1)[1].strip() for l in open(f'v3/points-r{v}{"-2patch" if v == "3" else ""}.txt')} for v in '023'}
SC = {'1': 'card pulled, then shutdown', '2': 'shutdown, then card pulled', '3': 'shutdown, then reader unplugged', '4': 'reader unplugged, then shutdown', '5': 'reader added, then shutdown', '6': 'reader added, card pulled, then shutdown'}
R = load('v3point'); C = DD(CC); B = DD(set); H = DD(set)
for r in R:
    sc = re.search(r' sc=(\d)', r['app']).group(1); hit = 'LAB: at point' in text('v3point', r); C[(sc, r['img'])][r['res'] if hit or r['res'] != 'ok' else 'stop not reached'] += 1
    if hit: H[r['img']].add(r['v'])
    if r['res'] != 'ok': B[(r['img'], sc)].add((r['v'], r['res'], int('lab_pt_host=1' in r['app'])))
print('\nrace23: the first of its two VMs (race2 with 30,000 tries, KASAN and lockdep) hit the 400 s limit, and its log was overwritten. race2slow repeats it with 1,500 tries.\nrace3err, version 2: the VMs stopped at the first crash or hang, so no try count.')
print('\n### A stop at nearly every statement\n\n| Scenario | ' + ' | '.join(f'{ver(i)}, {cfg(i)}' for i in ('sdhci-p0', 'sdhci-p2', 'sdhci-p3', 'fast-p3')) + ' |\n|---|---|---|---|---|')
for s in '123456': print(f'| {SC[s]} | ' + ' | '.join(res(C[(s, i)]) for i in ('sdhci-p0', 'sdhci-p2', 'sdhci-p3', 'fast-p3')) + ' |')
print('\nStatements where the kernel was really held: ' + ', '.join(f'{ver(i)} ({cfg(i)}) {len(h)} of {len(N[i[-1]])}' for i, h in sorted(H.items())))
print('\nStatements at which a kernel failed:\n\n| Kernel | Scenario | Result | Function and statement |\n|---|---|---|---|')
for (i, s), b in sorted(B.items()):
    for p, x, h in sorted(b): f, _, c = N[i[-1]][p].partition(' | '); print(f'| {ver(i)}, {cfg(i)} | {SC[s]}{" (stop on the reader)" if h else ""} | {x} | `{f.split(":")[1]}`: `{c.replace("|", chr(92) + "|")}` |')
for d, title in (('v3late', 'Reader added while shutdown starts (300 ms pause after power up, 15 VMs each)'), ('v3added', 'Card added but not yet marked, another notifier has ended the chain')):
    C = DD(CC)
    for r in load(d):
        t = text(d, r)
        if d == 'v3late': e = r['end'] or ''; k = ('interrupt left on' if 'enabled=1' in e else 'interrupt off') + (', slot powered' if 'power=2' in e else ', slot off')
        else: k = "card's shutdown skipped" if r['skipped'] else 'card shut down'
        C[(r['dt'], ver(r['img']))][r['res'] if r['res'] != 'ok' else k] += 1
    print(f'\n### {title}\n\n| Kernel | Result |\n|---|---|'); [print(f'| {v}, {m} | {res(c)} |') for (m, v), c in sorted(C.items())]
R = load('v3exact'); G = DD(list); M = {'sdhci': 'PCI SD', 'high': 'SPI SD', 'emmc': 'PCI eMMC'}
for r in R: G[(M[r['dt']], ver(r['img']))].append(r)
print("""
### One real shutdown per VM, started at a chosen time after the card scan began

"Gap" is measured in the kernel: from the start of the first scan after the eject to the start of the reboot notifiers. On SPI that scan often still finds the card, see the line below the table.

| Setup | Kernel | VMs | Result | Gap under 12 ms: VMs, median spacing | 12 to 60 ms: VMs, median spacing |
|---|---|---|---|---|---|""")
def sp(g): d = [b - a for a, b in zip(g, g[1:])]; return f'{len(g):,}, {st.median(d) / 1000:,.1f} us' if len(d) > 2 else str(len(g))
for (m, v), q in sorted(G.items()):
    g = sorted(-r['t'][0] for r in q if r.get('t') and r['t'][0]); print(f"| {m} | {v} | {len(q):,} | {res(CC(r['res'] for r in q))} | {sp([x for x in g if 0 <= x < 12e6])} | {sp([x for x in g if 12e6 <= x < 60e6])} |")
ph = CC()
for r in R:
    t = r.get('t')
    if t and t[0] and r['img'].endswith('r3'): ph['in a scan that never removed the card (weaker test, SPI only)' if t[1] is None else 'before the removal began' if t[1] > 0 else 'while the card was being removed' if t[2] is None or t[2] > 0 else 'after the card was gone'] += 1
print('\nWhere the shutdown started in version 3: ' + ', '.join(f'{v:,} {k}' for k, v in ph.items()))
q = load('v3sweepold'); print(f'\nAn earlier sweep with a fixed delay from user space was stopped after {len(q)} VMs, because it mostly missed the window: {res(CC(r["res"] for r in q))}.')
R = load('v3cut'); C = DD(CC)
for r in R: C[ver(r['img'])][r['res']] += 1
print('\n### Another notifier fails and ends the chain first (the fallback, card pulled)\n\n| Kernel | Result |\n|---|---|'); [print(f'| {v} | {res(c)} |') for v, c in sorted(C.items())]
CF = {'fast': 'normal', 'sdhci': 'normal', 'up': 'one CPU', 'dbg': 'lockdep, slab debugging', 'kasan': 'KASAN', 'sdchk': 'KASAN and lockdep', 'fw': 'normal, card driver asks for missing firmware'}
DT = {'high': 'SPI SD', 'nogpio': 'SPI SD, polling', 'sdhci': 'PCI SD', 'emmc': 'PCI eMMC', 'sdhci2': 'two PCI SD readers'}; G = DD(CC)
for d in ('v3matrix', 'v3matrixu'):
    for r in load(d):
        a = dict(p.split('=', 1) for p in r['extra'].split()); how = a.get('how', '0')
        s = {'0': 'reader unplugged', '1': 'PCI device removed', '2': 'reader added'}[a.get('mode', '0')] if d[-1] == 'u' else {'0': 'card pulled', '1': 'card left in', '2': 'card inserted', '3': 'card pulled during firmware wait'}[how]
        s += ', disk being read' if a.get('rd') == '1' else ''; s += ', restart' if a.get('rst') == '1' else ''; G[(DT[r['dt']], s, CF[r['img'].split('-')[0]])][r['res']] += 1
print('\n### Broad matrix on the plain version 3 kernel (no instruments)\n\n| Setup | Event around shutdown | Kernel | Result |\n|---|---|---|---|')
for (a, b, c), k in sorted(G.items()): print(f'| {a} | {b} | {c} | {res(k)} |')
print('\nTotal: ' + res(sum(G.values(), CC())))

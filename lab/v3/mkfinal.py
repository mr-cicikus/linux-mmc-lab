"""usage: mkfinal.py   Result tables of the final three-patch series and of the undervoltage tests (markdown)."""
import json, collections, re, os
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(L); CC, DD = collections.Counter, collections.defaultdict
def load(d):
    p = f'results/{d}/results.jsonl'; return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
def text(d, r): return open(f'results/{d}/{r["log"]}', errors='replace').read()
def res(c): return ', '.join(f'{v:,} {k}' for k, v in sorted(c.items()))
V = {'r0': 'original', 'v2': 'version 2 (as sent)', 'v3': 'two-patch version 3', 'f0': 'original + patch 1', 'f3': 'patch 1 + two-patch version 3', 'f3b': 'three patches, first form', 'o0': 'original', 'o1': 'three patches, first form', 'o2': 'final series'}
CF = {'uv': 'normal', 'uvkasan': 'KASAN, debug objects', 'uvlock': 'lockdep'}
print('''## Undervoltage event while the card is being removed

PCI reader with an eMMC, emulated regulator. "ok" means here that the VM really switched itself off (QEMU exited), and every eject was confirmed by QEMU.

### Order of events forced with pauses

| Order | Kernel | Checker | Result |
|---|---|---|---|''')
M = {'1': 'scan finds the card gone, then undervoltage, no shutdown', '2': 'scan finds the card gone, then shutdown stops detection, then undervoltage', '3': 'the same without undervoltage (control)'}
G = DD(CC)
for d in ('v3uv', 'v3uvchk', 'v3uvagain'):
    for r in load(d):
        c, k = r['img'].split('-')
        if r['app'] == 'm={}': G[(str(r['v']), k, CF[c])][r['res']] += 1
o = list(V)
for (m, k, c), x in sorted(G.items(), key=lambda i: (i[0][0], o.index(i[0][1]), i[0][2])): print(f'| {M[m]} | {V[k]} | {c} | {res(x)} |')
print('\nThe original and "original + patch 1" also hang in the last two orders because of the other bug, the one patch 2 fixes.')
print('\n### No pauses: event 0 to 6 ms after the start of the scan\n\n| Kernel | Checker | VMs | Result | Undervoltage work ran |\n|---|---|---|---|---|')
G = DD(list)
for d in ('v3uvsweep', 'v3uvchk', 'v3uvlock20', 'v3uvagain', 'v3uvsweep2'):
    for r in load(d):
        c, k = r['img'].split('-')
        if r['app'].startswith('m=5'): G[(V[k] + (', second round' if k == 'o0' else ''), CF[c] + (', hang limit 20 s' if d == 'v3uvlock20' else ''))].append(r)
for (k, c), q in sorted(G.items()): print(f"| {k} | {c} | {len(q)} | {res(CC(r['res'] for r in q))} | {sum(r['uv'] for r in q)} |")
print('\n"Second round" ran at the same time and under the same load as the final series, so compare these two. The 2 HANG reports of the first form with lockdep are not deadlocks: the removal took 5.2 s in these slow VMs, the hang detector was set to 5 s, and both then finished and switched off. Repeated with 20 s.')
G = DD(CC)
for d in ('v3uv', 'v3uvchk', 'v3uvagain'):
    for r in load(d):
        c, k = r['img'].split('-')
        if r['app'].startswith('m=4'): G[('card pulled first' if 'gone=1' in r['app'] else 'card in place', V[k], CF[c])][r['res']] += 1
print('\n### Reader unplugged while the undervoltage work is running\n\n| | Kernel | Checker | Result |\n|---|---|---|---|'); [print(f'| {a} | {b} | {c} | {res(x)} |') for (a, b, c), x in sorted(G.items())]
print('''
### Second review: does the undervoltage work touch the card while it is torn down?

The reader is unbound with the eMMC in place. "Overlap" means that the emergency suspend was running when `mmc_remove_card()` reached `device_del()` or the CQE teardown.
"Event not handled" means that the notifier was already gone, so the ordinary removal powers the card off.

| Event | Kernel | Checker | VMs | Result | Overlap | Event not handled |
|---|---|---|---|---|---|---|''')
G = DD(list); PO = {1: 'forced, right after detection was stopped', 2: 'forced, right before the card is removed'}
for d in ('v3uvorder', 'v3uvorderchk', 'v3uvordersweep'):
    for r in load(d):
        c, k = r['img'].split('-')
        if r['app'][:3] in ('m=6', 'm=8'): G[(PO[r['v']] if r['app'][:3] == 'm=6' else 'no pauses, 0 to 590 us after the removal began', k, CF[c])].append(r)
for (a, k, c), q in sorted(G.items()): print(f"| {a} | {V[k]} | {c} | {len(q)} | {res(CC(r['res'] for r in q))} | {sum(any('emergency' in o for o in r['overlap']) for r in q)} | {sum(not r['uv'] for r in q)} |")
print('\n### Second review: the same scan removes the card and finds it again\n\n| Kernel | Checker | Result | New card suspended by the waiting work | Read afterwards |\n|---|---|---|---|---|')
G = DD(list)
for d in ('v3uvorder', 'v3uvorderchk'):
    for r in load(d):
        c, k = r['img'].split('-')
        if r['v'] == 7: G[(k, CF[c])].append((r, text(d, r)))
for (k, c), q in sorted(G.items()): print(f"| {V[k]} | {c} | {res(CC(r['res'] for r, _ in q))} | {sum('emergency suspend ends' in t for _, t in q)} | {res(CC('fails, as intended' if 'LAB: read fails' in t else 'works' if 'LAB: read works' in t else 'not reached' for _, t in q))} |")
SC = {'1': 'card pulled, then shutdown', '2': 'shutdown, then card pulled', '3': 'shutdown, then reader unplugged', '4': 'reader unplugged, then shutdown', '5': 'reader added, then shutdown', '6': 'reader added, card pulled, then shutdown'}
print('\n## Final series: a stop at nearly every statement\n\n| Scenario | PCI | SPI | Eject confirmed by QEMU |\n|---|---|---|---|'); C = DD(CC); E = DD(CC)
for r in load('v3fpoint'):
    s = re.search(r' sc=(\d)', r['app']).group(1); hit = 'LAB: at point' in text('v3fpoint', r); C[(s, r['img'])][r['res'] if hit or r['res'] != 'ok' else 'stop not reached'] += 1; E[s][r.get('eject_confirmed') or 'no'] += 1
for s in '123456': print(f"| {SC[s]} | {res(C[(s, 'sdhci-p3')])} | {res(C[(s, 'fast-p3')])} | {res(E[s]) if s in '126' else 'not needed'} |")
print('\n## Final series: other campaigns\n\n| Campaign | Kernel | Result |\n|---|---|---|')
for r in load('v3flate'):
    e = r['end'] or ''; C[('Reader added while shutdown starts', r['img'])][r['res'] + (', interrupt left on' if 'enabled=1' in e else ', interrupt off') + (', slot powered' if 'power=2' in e else ', slot off')] += 1
for r in load('v3fadded'): C[('Card just added, another notifier ended the chain', r['img'] + ' ' + r['dt'])][r['res'] + (', shutdown skipped' if r['skipped'] else ', card shut down')] += 1
for r in load('v3fexact'): t = r.get('t'); C[('Shutdown at a chosen time after the scan began', r['img'] + ' ' + r['dt'])][r['res'] + (', removal seen' if t and t[1] is not None else ', no removal')] += 1
for r in load('v3frace'): C[('Races, ' + r['log'].split('-')[3], r['img'])][r['res']] += 1
for d, n in (('v3fmatrix', 'Matrix, card pulled'), ('v3fmatrixu', 'Matrix, reader unplugged or added')):
    for r in load(d): C[(n, r['img'] + ' ' + r['dt'])][r['res']] += 1
for (a, b), x in sorted(C.items()):
    if len(a) > 1: print(f'| {a} | {b} | {res(x)} |')
print('\n"exited" with an eMMC is a crash of QEMU itself (an assertion in `sd.c`, `sd_mode`) when the reader is unbound, not of the kernel. "interrupt left on" without the card-detect patch is the known `mmc_spi` issue.')

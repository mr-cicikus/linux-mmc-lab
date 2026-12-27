"""usage: matrix.py <outdir> <parallel VMs> <plan>   Runs the plan, honouring the battery/heat guard."""
import subprocess, sys, os, re, json, time
from concurrent.futures import ThreadPoolExecutor
L = os.path.dirname(os.path.abspath(__file__)); out, par, plan = sys.argv[1], int(sys.argv[2]), sys.argv[3]
os.makedirs(out, exist_ok=True)
# name: (kernel, smp, mem, board variant, card, accel, extra args, time limit)
V = {
 'dbg-4cpu':       ('dbg',  5, '512M', 'high', 'sdsc', 'tcg', '', 200),
 'dbg-1cpu':       ('dbg',  2, '256M', 'high', 'sdsc', 'tcg', '', 200),
 'dbg-2cpu-sdhc':  ('dbg',  3, '1G',   'high', 'sdhc', 'tcg', '', 200),
 'dbg-cpu-load':   ('dbg',  5, '512M', 'high', 'sdsc', 'tcg', 'load=6 w=600', 260),
 'dbg-wp-pin':     ('dbg',  5, '512M', 'wp',   'sdsc', 'tcg', 'wp=1', 200),
 'dbg-irq-line':   ('dbg',  5, '512M', 'irq',  'sdsc', 'tcg', '', 200),
 'fast-4cpu':      ('fast', 5, '512M', 'high', 'sdsc', 'tcg', '', 160),
 'fast-1cpu':      ('fast', 2, '256M', 'high', 'sdsc', 'tcg', '', 160),
 'fast-1thread':   ('fast', 5, '512M', 'high', 'sdsc', 'tcg,thread=single', 'w=600', 260),
 'fast-activelow': ('fast', 5, '512M', 'low',  'sdsc', 'tcg', 'low=1', 160),
 'fast-5MHz-sdhc': ('fast', 5, '512M', 'slow', 'sdhc', 'tcg', '', 160),
 'kasan-4cpu':     ('kasan',5, '1G',   'high', 'sdsc', 'tcg', 'w=900', 420),
 'kasan-2cpu':     ('kasan',3, '1G',   'high', 'sdhc', 'tcg', 'w=900', 420),
 'uniproc':        ('up',   2, '256M', 'high', 'sdsc', 'tcg', '', 200),
}
jobs = []
if plan == 'full':
    for rep in range(3):
        for n in V:
            if rep == 0: jobs.append((n, 'base', rep))
            jobs.append((n, 'fix', rep))
elif plan == 'poweroff':
    for i in range(24): jobs.append(('fast-4cpu', 'base', i))
def run(j):
    n, tag, rep = j; k, smp, mem, dt, card, acc, extra, lim = V[n]
    log = f'{out}/{n}-{tag}-{rep}.log'
    subprocess.run(['bash', '-c', f'. {L}/guard.sh; guard'], check=False)
    a = f'lab=suite n=40 m=10 w=300 seed={rep*7+1}' if plan == 'full' else f'lab=poweroff d={rep*12000}'
    # later duplicates win in our parser only if listed first, so put overrides in front
    t = time.time(); subprocess.run([f'{L}/vm.sh', f'{k}-{tag}', str(smp), mem, dt, card, log, str(lim if plan == 'full' else 45), acc, *(extra + ' ' + a).split()])
    s = open(log, errors='replace').read()
    r = {'variant': n, 'kernel': tag, 'rep': rep, 'secs': round(time.time() - t), 'end': (re.findall(r'HOST: end=(\S+)', s) or ['?'])[0],
         'pin': 'pin claimed by driver=yes' in s,
         'splat': len(re.findall(r'WARNING:|BUG:|Oops|KASAN:|ODEBUG:|possible circular|Kernel panic', s)),
         'mmc_bus_shutdown': 'mmc_bus_shutdown+' in s}
    for ph, body in re.findall(r'LAB: RESULT (\w+) (.*)', s): r[ph] = {a: int(b) for a, b in re.findall(r'([\w-]+)=(-?\d+)', body)}
    d = s.split('LAB: PHASE defer')[-1].split('LAB: PHASE end')[0] if 'PHASE defer' in s else ''
    r['defer_teardowns'] = len(re.findall(r'without|SPI card removed', d))
    open(f'{out}/results.jsonl', 'a').write(json.dumps(r) + '\n'); print(n, tag, rep, r['end'], r['secs'], 's splat', r['splat'], flush=True)
with ThreadPoolExecutor(par) as p: list(p.map(run, jobs))
print('ALL FINISHED')

"""usage: rerun.py <outdir> <parallel>
Repeats every incomplete run of results/full with identical kernel, board, seed and tries but a longer limit,
plus 40 extra fast 4-CPU runs. A VM silent for 8 s gets one harmless monitor query per 8 s ("nudge"); each is counted."""
import subprocess, sys, os, socket, time, tempfile, re, json, runpy
from concurrent.futures import ThreadPoolExecutor
L = os.path.dirname(os.path.abspath(__file__)); out, par = sys.argv[1], int(sys.argv[2]); os.makedirs(out, exist_ok=True)
src = open(f'{L}/matrix.py').read(); ns = {}; exec(src[src.index('V = {'):src.index('jobs = []')], ns); V = ns['V']
jobs = [(r['variant'], r['kernel'], r['rep'], 'rerun') for r in map(json.loads, open(f'{L}/results/full/results.jsonl')) if r['end'] != 'done']
jobs += [(('fast-4cpu', 'fast-activelow')[(i // 2) % 2], ('base', 'fix')[i % 2], 100 + i, 'extra') for i in range(40)]
def nudge(path):
    s = socket.socket(socket.AF_UNIX); s.connect(path); s.settimeout(1); s.sendall(b'info registers -a\n')
    try:
        while s.recv(65536): pass
    except socket.timeout: pass
    s.close()
def run(j):
    n, tag, rep, kind = j; k, smp, mem, dt, card, acc, extra, lim = V[n]; name = f'{n}-{tag}-{rep}'; log = f'{out}/{name}.log'
    subprocess.run(['bash', '-c', f'. {L}/guard.sh; guard'])
    m = tempfile.mktemp(prefix='labre.', dir='/tmp'); start = time.time()
    with open(log, 'wb') as f:
        p = subprocess.Popen(['qemu-system-riscv64', '-accel', acc, '-M', 'sifive_u', '-smp', str(smp), '-m', mem, '-display', 'none', '-serial', 'stdio',
            '-monitor', f'unix:{m},server,nowait', '-nic', 'none', '-dtb', f'{L}/dtb/s{smp}-m{mem}-{dt}.dtb', '-kernel', f'{L}/img/{k}-{tag}', '-initrd', f'{L}/initrd.cpio',
            '-drive', f'file={L}/img/{card}.img,if=sd,format=raw,snapshot=on', '-append',
            f'earlycon console=ttySIF0 panic=-1 loglevel=7 {extra} lab=suite n=40 m=10 w=300 seed={rep*7+1}'], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    size, t0, end, nudges, revived, pend = 0, time.time(), 'timeout', 0, 0, False
    while time.time() - start < 560:
        time.sleep(.4); s = os.path.getsize(log)
        if s != size:
            if pend and time.time() - tn < 3: revived += 1
            pend = False; size, t0 = s, time.time()
            with open(log, 'rb') as f: f.seek(max(0, s - 400)); tail = f.read()
            if b'LAB: done' in tail: end = 'done'; break
        elif time.time() - t0 > 8: nudge(m); nudges += 1; tn = t0 = time.time(); pend = True
        if p.poll() is not None: end = 'exited'; break
    p.kill(); p.wait(); os.path.exists(m) and os.unlink(m)
    s = open(log, errors='replace').read()
    r = {'variant': n, 'kernel': tag, 'rep': rep, 'kind': kind, 'secs': round(time.time() - start), 'end': end, 'nudges': nudges, 'revived': revived, 'pin': 'pin claimed by driver=yes' in s,
         'splat': len(re.findall(r'WARNING:|BUG:|Oops|KASAN:|ODEBUG:|possible circular|Kernel panic', s))}
    for ph, body in re.findall(r'LAB: RESULT (\w+) (.*)', s): r[ph] = {a: int(b) for a, b in re.findall(r'([\w-]+)=(-?\d+)', body)}
    open(f'{out}/results.jsonl', 'a').write(json.dumps(r) + '\n'); print(kind, name, end, r['secs'], 's nudges', nudges, 'revived', revived, flush=True)
with ThreadPoolExecutor(par) as p: list(p.map(run, jobs))
print('RERUN FINISHED')

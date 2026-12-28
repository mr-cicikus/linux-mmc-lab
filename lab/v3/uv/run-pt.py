"""usage: run.py <outdir> <parallel> <images,> <machine: high|nogpio|sdhci|emmc> <values,|a:b:step> <smp> <mem> "<kernel arguments, {} = value>"
One QEMU VM per image and value. Outcome: ok (reached power off), HANG (hung-task report), OOPS, SPLAT (kernel warning), ? (time limit), exited.
Writes one log per VM and one line per VM to results.jsonl, with the measured times (LABT) and the end state (LABE) when present."""
import subprocess, sys, os, socket, time, tempfile, re, json, collections
from concurrent.futures import ThreadPoolExecutor
HT, LIMIT = os.environ.get('HT', '5'), int(os.environ.get('LIMIT', '90'))
L = os.path.expanduser('~/src/mmc-spi-lab'); out, par, imgs, dt, vals, smp, mem, app = sys.argv[1:9]; imgs = imgs.split(','); os.makedirs(out, exist_ok=True)
vals = list(range(*map(int, vals.split(':')))) if ':' in vals else [int(x) for x in vals.split(',')]; virt = dt in ('sdhci', 'emmc')
tag = os.environ.get('TAG', re.sub('[^a-z0-9]+', '_', app)[:40])
def mon(path, cmd):
    s = socket.socket(socket.AF_UNIX)
    try:
        s.settimeout(.3); s.connect(path); s.recv(4096); s.sendall(cmd + b'\n')
        while s.recv(65536): pass
    except OSError: pass
    finally: s.close()
def eject(path):
    s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(path); b = b''
    while b.count(b'(qemu)') < 1: b += s.recv(4096)
    s.sendall(b'eject -f sd0\n'); b = b''
    while b.count(b'(qemu)') < 1: b += s.recv(65536)
    s.sendall(b'info block sd0\n'); b = b''
    while b.count(b'(qemu)') < 1: b += s.recv(65536)
    s.close(); return 'yes' if b'not inserted' in b else 'FAILED'
def run(j):
    n, img, v = j; log = f'{out}/{img}-{dt}-{tag}-{n}-{v}.log'; m = tempfile.mktemp(prefix='labv3.', dir='/tmp'); a = app.replace('{}', str(v)); t00 = time.time()
    subprocess.run(['bash', '-c', f'. {L}/guard.sh; guard'], stdout=subprocess.DEVNULL)
    cmd = ['qemu-system-riscv64', '-accel', 'tcg', '-smp', smp, '-m', mem, '-display', 'none', '-serial', 'stdio', '-monitor', f'unix:{m},server,nowait', '-nic', 'none', '-no-reboot', '-kernel', f'{L}/img/{img}', '-initrd', f'{L}/v3/uv/initrd-pt.cpio']
    drv = f'file={L}/img/sdsc.img,format=raw,snapshot=on'; base = f'panic=-1 loglevel=7 sysctl.kernel.hung_task_timeout_secs={HT} '
    if virt: cmd += ['-M', 'virt', '-device', 'sdhci-pci', '-drive', drv + ',id=sd0,if=none', '-device', ('emmc' if dt == 'emmc' else 'sd-card') + ',drive=sd0', '-append', 'earlycon=sbi console=ttyS0 nospi=1 now=1 ' + base + a]
    else: cmd += ['-M', 'sifive_u', '-dtb', f'{L}/dtb/s{smp}-m{mem}-{dt}.dtb', '-drive', drv + ',if=sd', '-append', 'earlycon console=ttySIF0 ' + base + a]
    with open(log, 'wb') as f: p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    t0 = tq = time.time(); size = 0; ej = False; res = '?'
    while time.time() - t0 < LIMIT:
        time.sleep(.05); s = open(log, 'rb').read()
        if len(s) != size: size, tq = len(s), time.time()
        elif time.time() - tq > 3: mon(m, b'info version'); tq = time.time()
        if not ej and b'EJECT-NOW' in s: ej = eject(m)
        if b'blocked for more than' in s: time.sleep(1); res = 'HANG'; break
        if b'Oops' in s or b'Kernel panic' in s: time.sleep(.7); res = 'OOPS'; break
        if b'reboot: Power down' in s or b'reboot: Restarting system' in s: res = 'ok'; break
        if p.poll() is not None: res = 'exited'; break
    p.kill(); p.wait(); os.path.exists(m) and os.unlink(m); s = open(log, errors='replace').read()
    if res == 'ok' and re.search(r'WARNING:|BUG:|KASAN:|ODEBUG:|possible circular', s): res = 'SPLAT'
    r = {'img': img, 'dt': dt, 'v': v, 'res': res, 'eject_confirmed': ej, 'app': a, 'secs': round(time.time() - t0, 1), 'start': 'start state ok=yes' in s, 'log': os.path.basename(log)}
    t = re.search(r'LABT: (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) rate (\d+) (\d+)', s)
    if t: t = list(map(int, t.groups())); r['t'] = [round((x - t[3]) * t[7] / t[6]) if x else None for x in t[:6]]     # ns after the notifiers began
    e = re.search(r'LABE: (.*)', s); r['end'] = e and e.group(1); r['result'] = re.findall(r'LAB: RESULT (.*)', s); r['cover'] = re.findall(r'LAB: (race\d coverage.*)', s); r['skipped'] = 'card shutdown skipped' in s
    open(f'{out}/results.jsonl', 'a').write(json.dumps(r) + '\n'); return r
with ThreadPoolExecutor(int(par)) as x: R = list(x.map(run, [(n, i, v) for n, v in enumerate(vals) for i in imgs]))
for i in imgs:
    q = [r for r in R if r['img'] == i]; print(i, dt, app, dict(collections.Counter((r['res'], r['eject_confirmed']) for r in q)))
    for r in q[:int(os.environ.get('SHOW', '0'))]:
        for l in r['result'] + r['cover'] + [str(r['end']), str(r.get('t'))]: print('   ', r['v'], l)

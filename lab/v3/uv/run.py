"""usage: run.py <outdir> <parallel> <images,> <values, or a:b:step> "<kernel arguments, {} = value>" [repeat]
ok means the VM really powered off by itself (QEMU exited), not that a message was printed. The eject is verified through QMP."""
import subprocess, sys, os, socket, time, json, re, collections, tempfile
from concurrent.futures import ThreadPoolExecutor
L = os.path.expanduser('~/src/mmc-spi-lab'); out, par, imgs, vals, app = sys.argv[1:6]; rep = int((sys.argv[6:] or ['1'])[0]); os.makedirs(out, exist_ok=True)
vals = list(range(*map(int, vals.split(':')))) if ':' in vals else [int(x) for x in vals.split(',')]; LIMIT = int(os.environ.get('LIMIT', '60')); tag = re.sub('[^a-z0-9]+', '_', app)
def qmp(path):
    s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(path); f = s.makefile('rw'); f.readline()
    def c(o):
        f.write(json.dumps(o) + '\n'); f.flush()
        while True:
            r = json.loads(f.readline())
            if 'return' in r or 'error' in r: return r
    c({'execute': 'qmp_capabilities'}); c({'execute': 'human-monitor-command', 'arguments': {'command-line': 'eject -f sd0'}})
    r = c({'execute': 'human-monitor-command', 'arguments': {'command-line': 'info block sd0'}}); s.close(); return 'not inserted' in r.get('return', '')
def run(j):
    n, i, v = j; log = f'{out}/{i}-{tag}-{v}-{n}.log'; m = tempfile.mktemp(prefix='labuv.', dir='/tmp')
    cmd = ['qemu-system-riscv64', '-accel', 'tcg', '-smp', '4', '-m', '256M', '-display', 'none', '-serial', 'file:' + log, '-qmp', f'unix:{m},server,nowait', '-nic', 'none', '-no-reboot', '-M', 'virt',
           '-kernel', f'{L}/img/{i}', '-initrd', f'{L}/v3/uv/initrd.cpio', '-device', 'sdhci-pci', '-drive', f'file={L}/img/sdsc.img,format=raw,snapshot=on,id=sd0,if=none', '-device', 'emmc,drive=sd0',
           '-append', 'earlycon=sbi console=ttyS0 panic=-1 loglevel=7 sysctl.kernel.hung_task_timeout_secs=%s ' % os.environ.get("HT","5") + '' + app.replace('{}', str(v))]
    if os.path.exists(log): sys.exit('log exists: ' + log)
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); t = time.time(); ej = None; res = '?'; s = ''
    while time.time() - t < LIMIT:
        time.sleep(.05); s = open(log, errors='replace').read() if os.path.exists(log) else ''
        if ej is None and 'EJECT-NOW' in s: ej = qmp(m)
        if 'blocked for more than' in s: time.sleep(3); res = 'HANG'; break
        if 'Oops' in s or 'Kernel panic' in s: time.sleep(1); res = 'OOPS'; break
        if p.poll() is not None: res = 'ok'; break
    p.kill(); p.wait(); os.path.exists(m) and os.unlink(m); s = open(log, errors='replace').read()
    if res == 'ok' and 'reboot: Power down' not in s: res = 'exited'
    if res == 'ok' and re.search(r'WARNING:|BUG:|KASAN:|ODEBUG:|possible circular', s): res = 'SPLAT'
    r = {'img': i, 'app': app, 'v': v, 'res': res, 'eject_confirmed': ej, 'start': 'start state ok=yes' in s, 'removal': 'found the card gone' in s, 'uv': 'undervoltage work begins' in s, 'uv_end': 'undervoltage work ends' in s, 'overlap': sorted(set(re.findall(r'OVERLAP (.*?)\r?\n', s))), 'sus': 'emergency suspend begins' in s, 'log': os.path.basename(log)}
    open(out + '/results.jsonl', 'a').write(json.dumps(r) + '\n'); return r
with ThreadPoolExecutor(int(par)) as x: R = list(x.map(run, [(n, i, v) for n in range(rep) for v in vals for i in imgs.split(',')]))
for k, c in sorted(collections.Counter((r['img'], r['res'], 'eject=%s removal=%s uv=%s uv_end=%s' % (r['eject_confirmed'], r['removal'], r['uv'], r['uv_end']) + (' OVERLAP ' + '; '.join(r['overlap']) if r['overlap'] else '')) for r in R).items()): print(app, *k, c)

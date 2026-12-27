"""usage: pw.py <outdir> <parallel> <image,...> <delays in us, comma list or a:b:step> [dt] [smp] [mem] [extra args]
One shutdown per VM. A quiet VM gets 'info version' every 3 s, which ends QEMU stalls, so only real hangs remain.
Outcome: ok (shutdown reached its end), HANG (hung-task report from the guest), OOPS, SPLAT (warning, but finished), ?"""
import subprocess, sys, os, socket, time, tempfile, re, json, collections
from concurrent.futures import ThreadPoolExecutor
HT, LIMIT = os.environ.get('HT', '5'), int(os.environ.get('LIMIT', '90'))  # hung task alarm and time limit per VM, in seconds
L = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[1:] ; out, par, imgs, ds = a[0], int(a[1]), a[2].split(','), a[3]
dt, smp, mem, extra = (a[4:] + ['high', '5', '512M', ''][len(a[4:]):])[:4]; os.makedirs(out, exist_ok=True)
ds = list(range(*map(int, ds.split(':')))) if ':' in ds else [int(x) for x in ds.split(',')]
def mon(path, cmd):
    try:
        s = socket.socket(socket.AF_UNIX); s.settimeout(.3); s.connect(path); s.recv(4096); s.sendall(cmd + b'\n')
        while s.recv(65536): pass
    except OSError: pass
    finally: s.close()
def run(j):
    n, img, d = j; log = f'{out}/{img}-{dt}-' + (re.sub('[^a-z0-9]+', '_', extra) + '-' if extra else '') + f'{n}-{d}.log'; m = tempfile.mktemp(prefix='labpw.', dir='/tmp')
    subprocess.run(['bash', '-c', f'. {L}/guard.sh; guard'])
    virt = dt in ('sdhci', 'emmc', 'sdhci2')
    if virt: cmd = ['qemu-system-riscv64', '-accel', 'tcg', '-M', 'virt', '-smp', smp, '-m', mem, '-display', 'none', '-serial', 'stdio', '-monitor', f'unix:{m},server,nowait', '-nic', 'none', '-no-reboot',
            '-kernel', f'{L}/img/{img}', '-initrd', f'{L}/initrd.cpio', '-device', 'sdhci-pci', '-drive', f'id=sd0,file={L}/img/sdsc.img,if=none,format=raw,snapshot=on', '-device', ('emmc' if dt == 'emmc' else 'sd-card') + ',drive=sd0', *(['-device', 'sdhci-pci,id=hc1', '-drive', f'id=sd1,file={L}/img/sdsc.img,if=none,format=raw,snapshot=on', '-device', 'sd-card,drive=sd1'] if dt == 'sdhci2' else []),
            '-append', f'earlycon=sbi console=ttyS0 panic=-1 loglevel=7 sysctl.kernel.hung_task_timeout_secs={HT} {extra} nospi=1 now=1 lab=poweroff d={d}']
    with open(log, 'wb') as f:
        p = subprocess.Popen(cmd if virt else ['qemu-system-riscv64', '-accel', 'tcg', '-M', 'sifive_u', '-smp', smp, '-m', mem, '-display', 'none', '-serial', 'stdio', '-monitor', f'unix:{m},server,nowait',
            '-nic', 'none', '-no-reboot', '-dtb', f'{L}/dtb/s{smp}-m{mem}-{dt}.dtb', '-kernel', f'{L}/img/{img}', '-initrd', f'{L}/initrd.cpio', '-drive', f'file={L}/img/sdsc.img,if=sd,format=raw,snapshot=on',
            '-append', f'earlycon console=ttySIF0 panic=-1 loglevel=7 sysctl.kernel.hung_task_timeout_secs={HT} {extra} lab=poweroff d={d}'], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    t0 = tq = time.time(); size = 0; ej = False; res = '?'
    while time.time() - t0 < LIMIT:
        time.sleep(.1); s = open(log, 'rb').read()
        if len(s) != size: size, tq = len(s), time.time()
        elif time.time() - tq > 3: mon(m, b'info version'); tq = time.time()
        if not ej and b'EJECT-NOW' in s: ej = True; mon(m, b'eject -f sd0' + (b'\neject -f sd1' if dt == 'sdhci2' else b''))
        if b'blocked for more than' in s: time.sleep(1); res = 'HANG'; break
        if b'Oops' in s or b'Kernel panic' in s: time.sleep(.7); res = 'OOPS'; break
        if b'reboot: Power down' in s or b'reboot: Restarting system' in s: res = 'ok'; break
        if p.poll() is not None: res = 'exited'; break
    p.kill(); p.wait(); os.path.exists(m) and os.unlink(m); s = open(log, errors='replace').read()
    if res == 'ok' and re.search(r'WARNING:|BUG:|KASAN:|ODEBUG:|possible circular', s): res = 'SPLAT'
    r = {'img': img, 'dt': dt, 'd': d, 'res': res, 'start': 'start state ok=yes' in s, 'card_at_end': (re.findall(r'poweroff now, card=(\d)', s) or ['?'])[0], 'armed': (re.findall(r'armed card=(\d)', s) or ['?'])[0], 'secs': round(time.time() - t0, 1), 'extra': extra}
    open(f'{out}/results.jsonl', 'a').write(json.dumps(r) + '\n'); return r
jobs = [(n, i, d) for n, d in enumerate(ds) for i in imgs]
with ThreadPoolExecutor(par) as x: R = list(x.map(run, jobs))
for i in imgs:
    q = [r for r in R if r['img'] == i]; print(i, dt, extra, dict(collections.Counter(r['res'] for r in q)), 'bad start:', sum(not r['start'] for r in q), '| card still registered before the race:', sum(r['armed'] == '1' for r in q), '| still there at reboot():', sum(r['card_at_end'] == '1' for r in q))
    for k in ('HANG', 'OOPS', 'SPLAT', '?', 'exited'):
        l = sorted(r['d'] for r in q if r['res'] == k)
        if l: print('  ', k, 'at us:', l)

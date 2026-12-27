"""usage: hunt.py <outdir> <runs> <parallel> <hung_task secs>   Hunts for silent VMs; dumps CPU state when one stalls."""
import subprocess, sys, os, socket, time, tempfile, re
from concurrent.futures import ThreadPoolExecutor
L = os.path.dirname(os.path.abspath(__file__)); out, runs, par, hts = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
os.makedirs(out, exist_ok=True)
def mon(path, cmd):
    s = socket.socket(socket.AF_UNIX); s.connect(path); s.settimeout(1); s.sendall(cmd.encode() + b'\n'); b = b''
    try:
        while True:
            d = s.recv(65536)
            if not d: break
            b += d
    except socket.timeout: pass
    s.close(); return b.decode(errors='replace')
def run(i):
    tag = ('base', 'fix')[i % 2]; dt = ('high', 'low')[(i // 2) % 2]; name = f'{tag}-{dt}-{i}'; log = f'{out}/{name}.log'
    subprocess.run(['bash', '-c', f'. {L}/guard.sh; guard'])
    m = tempfile.mktemp(prefix='labhunt.', dir='/tmp')
    with open(log, 'wb') as f:
        p = subprocess.Popen(['qemu-system-riscv64', '-accel', 'tcg', '-M', 'sifive_u', '-smp', '5', '-m', '512M', '-display', 'none', '-serial', 'stdio',
            '-monitor', f'unix:{m},server,nowait', '-nic', 'none', '-dtb', f'{L}/dtb/s5-m512M-{dt}.dtb', '-kernel', f'{L}/img/fast-{tag}', '-initrd', f'{L}/initrd.cpio',
            '-drive', f'file={L}/img/sdsc.img,if=sd,format=raw,snapshot=on', '-append',
            f'earlycon console=ttySIF0 panic=-1 loglevel=7 lab=suite low={int(dt=="low")} n=40 m=10 w=300 seed={i} sysctl.kernel.hung_task_timeout_secs={hts}'],
            stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    size, t0, res, start = 0, time.time(), 'timeout', time.time()
    while time.time() - start < 170:
        time.sleep(.5); s = os.path.getsize(log)
        if b'LAB: done' in open(log, 'rb').read()[-300:]: res = 'done'; break
        if p.poll() is not None: res = 'exited'; break
        if s != size: size, t0 = s, time.time()
        elif time.time() - t0 > 12:
            res = 'STALLED'; open(f'{out}/{name}.cpu', 'w').write(mon(m, 'info registers -a') + mon(m, 'info pic'))
            time.sleep(2 * int(hts) + 8)          # leave the hung-task detector time to speak
            if os.path.getsize(log) > size + 2000: res = 'STALLED+trace'
            break
    p.kill(); p.wait(); os.path.exists(m) and os.unlink(m); print(name, res, round(time.time() - start), flush=True)
with ThreadPoolExecutor(par) as p: list(p.map(run, range(runs)))
print('HUNT FINISHED')

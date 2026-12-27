"""usage: stall.py <outdir> <parallel> <VMs>
Control for the nudge test. A VM silent for 8 s is a stall. It is left alone until 40 s of silence, then gets
'info version' (does not touch the CPUs), and 5 s later, if still silent, 'info registers -a' (kicks the CPUs)."""
import subprocess, sys, os, socket, time, tempfile, re, json
from concurrent.futures import ThreadPoolExecutor
L = os.path.dirname(os.path.abspath(__file__)); out, par, cnt = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); os.makedirs(out, exist_ok=True)
def mon(path, cmd):
    s = socket.socket(socket.AF_UNIX); s.connect(path); s.settimeout(.3); s.sendall(cmd + b'\n')
    try:
        while s.recv(65536): pass
    except socket.timeout: pass
    s.close()
def run(i):
    tag = ('base', 'fix')[i % 2]; low = (i // 2) % 2; log = f'{out}/{i}-{tag}.log'; m = tempfile.mktemp(prefix='labst.', dir='/tmp')
    subprocess.run(['bash', '-c', f'. {L}/guard.sh; guard'])
    with open(log, 'wb') as f:
        p = subprocess.Popen(['qemu-system-riscv64', '-accel', 'tcg', '-M', 'sifive_u', '-smp', '5', '-m', '512M', '-display', 'none', '-serial', 'stdio',
            '-monitor', f'unix:{m},server,nowait', '-nic', 'none', '-dtb', f"{L}/dtb/s5-m512M-{'low' if low else 'high'}.dtb", '-kernel', f'{L}/img/fast-{tag}', '-initrd', f'{L}/initrd.cpio',
            '-drive', f'file={L}/img/sdsc.img,if=sd,format=raw,snapshot=on', '-append',
            f"earlycon console=ttySIF0 panic=-1 loglevel=7 {'low=1' if low else ''} lab=suite n=40 m=10 w=300 seed={i+500}"], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    start = t0 = time.time(); size = 0; stage = 0; ev = []; end = 'timeout'; tn = 0
    while time.time() - start < 260:
        time.sleep(.05); s = os.path.getsize(log); q = time.time() - t0
        if s != size:
            if q > 8: ev.append({'silent_s': round(q, 1), 'ended_by': ('itself', 'info version', 'info registers')[stage], 'delay_after_s': round(time.time() - tn, 2) if stage else None})
            size, t0, stage = s, time.time(), 0
            with open(log, 'rb') as f: f.seek(max(0, s - 400)); tail = f.read()
            if b'LAB: done' in tail: end = 'done'; break
        elif stage == 0 and q > 40: tn = time.time(); stage = 1; mon(m, b'info version')
        elif stage == 1 and time.time() - tn > 5: tn = time.time(); stage = 2; mon(m, b'info registers -a')
        if p.poll() is not None: end = 'exited'; break
    p.kill(); p.wait(); os.path.exists(m) and os.unlink(m)
    r = {'vm': i, 'kernel': tag, 'low': low, 'end': end, 'secs': round(time.time() - start), 'stalls': ev}
    open(f'{out}/results.jsonl', 'a').write(json.dumps(r) + '\n'); print(json.dumps(r), flush=True)
with ThreadPoolExecutor(par) as x: list(x.map(run, range(cnt)))
print('STALL TEST FINISHED')

"""usage: mkdtb.py <smp> <mem> <variant> <out.dtb>
Variant: any of high,low,wp,irq,slow,nogpio joined with '+'. Starts from QEMU's own board description."""
import subprocess, sys, tempfile, os
smp, mem, variant, out = sys.argv[1:5]
v = variant.split('+')
d = tempfile.mkdtemp()
subprocess.run(['qemu-system-riscv64', '-M', f'sifive_u,dumpdtb={d}/a.dtb', '-smp', smp, '-m', mem, '-display', 'none'], check=True, capture_output=True)
s = subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', f'{d}/a.dtb'], check=True, capture_output=True, text=True).stdout
flag = 1 if 'low' in v else 0            # GPIO_ACTIVE_LOW
g = f'<&simbank 0 {flag}>' + (', <&simbank 1 0>' if 'wp' in v else '')
p = f'compatible = "mmc-spi-slot";\n gpios = {g};'
if 'nogpio' in v: p = 'compatible = "mmc-spi-slot";'   # no card-detect pin: the kernel polls
if 'irq' in v: p += '\n interrupts = <35>;'   # unused PLIC line: exercises pdata->init()/exit()
k = 'compatible = "mmc-spi-slot";'
assert s.count(k) == 1
s = s.replace(k, p)
if 'slow' in v:
    a = s.index(k); b = s.index('spi-max-frequency', a); e = s.index(';', b)
    s = s[:b] + 'spi-max-frequency = <5000000>' + s[e:]
i = s.rindex('};')
s = s[:i] + ''' gpio-sim { compatible = "gpio-simulator";
 simbank: bank0 { gpio-controller; #gpio-cells = <2>; ngpios = <8>; gpio-sim,label = "lab"; }; }; };'''
open(f'{d}/b.dts', 'w').write(s)
subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', f'{d}/b.dts', '-o', out], check=True)
for f in os.listdir(d): os.unlink(f'{d}/{f}')
os.rmdir(d)

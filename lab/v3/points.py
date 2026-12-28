"""LAB ONLY. usage: points.py <kernel tree>   (after labpatch.py)
Puts lab_point(N) in front of nearly every statement of the functions below, and prints the list "N file:function | statement".
lab_point() does nothing unless its number was chosen and armed; then the first task that gets there waits for lab_pt_ms.
Not covered: statements inside multi-line expressions, single statements below an if without braces (the point then sits in front
of the if), and code that runs with a spinlock held, where sleeping is not allowed."""
import sys, re
K = sys.argv[1]; C = 'drivers/mmc/core/'
F = {C + 'core.c': ['void mmc_rescan(', 'int _mmc_detect_card_removed(', 'void mmc_start_host(', 'void mmc_block_host_start(', 'void __mmc_stop_host(', 'void mmc_stop_host(', 'void mmc_detach_bus(', 'void mmc_attach_bus(', 'void mmc_power_off(', 'void mmc_power_up('],
     C + 'bus.c': ['static void mmc_bus_shutdown(', 'static void mmc_bus_remove(', 'static int mmc_bus_probe(', 'int mmc_add_card(', 'void mmc_remove_card('],
     C + 'host.c': ['static int mmc_host_stop_detect(', 'static int mmc_host_reboot_notify(', 'static int mmc_host_classdev_shutdown(', 'int mmc_add_host(', 'void mmc_remove_host(', 'void mmc_free_host('],
     C + 'sd.c': ['static void mmc_sd_detect(', 'static int _mmc_sd_suspend(', 'static void mmc_sd_remove(', 'int mmc_attach_sd('],
     C + 'block.c': ['static void mmc_blk_remove(', 'static void mmc_blk_remove_req(', 'static int _mmc_blk_suspend(', 'static void mmc_blk_shutdown('],
     'drivers/base/core.c': ['void device_del(', 'void device_shutdown('],
     'kernel/reboot.c': ['static void kernel_shutdown_prepare(']}
n = 0; out = []
for f, fns in F.items():
    s = open(f'{K}/{f}').read().split('\n')
    for fn in fns:
        st = [i for i, l in enumerate(s) if l.startswith(fn)]
        st = [i for i in st if not s[i].rstrip().endswith(';') and not any(s[k].rstrip().endswith(');') and not s[k].startswith('\t') for k in (i, i + 1))]
        if not st: continue                         # not in this version
        i = st[0]
        while not s[i].startswith('{'): i += 1
        i += 1; prev = '{'; com = False; spin = 0; new = s[:i]; dev = 'base/core.c' in f; gone = loop = False
        while not s[i].startswith('}'):
            l = s[i]; t = l.strip(); i += 1
            if com or t.startswith('/*'):
                com = '*/' not in t; new.append(l); continue
            if not t or t.startswith('#') or '/* lab only */' in t: new.append(l); continue
            code = re.sub(r'/\*.*?\*/', '', t).strip()
            decl = re.match(r'(static |const |unsigned |struct |bool |int |u32 |u64 |s64 |enum |char |LIST_HEAD|DEFINE_|extern )', code) and '(' not in code.split('=')[0]
            label = re.match(r'(case .*|default|\w+):$', code)
            if 'spin_unlock' in code: spin = 2      # the point goes after this line
            if code[0] != '[' and not decl and not label and not spin and prev[-1] in ';{}:' and not re.match(r'(}|else)', code) and 'lab_' not in code:
                n += 1; ind = l[:len(l) - len(l.lstrip())]
                g = 'if (lab_dev(dev)) ' if dev and not (fn.startswith('void device_shutdown') and not loop) else ''
                if gone: g = 'if (0) '         # dev may be freed here
                new.append(f'{ind}{g}lab_point({n});'); out.append(f'{n} {f.split("/")[-1]}:{fn.split("(")[0].split()[-1].lstrip("*")} | {code}')
            if re.search(r'\bspin_lock', code): spin = 1
            elif spin == 2: spin = 0
            new.append(l); prev = code
            if code.startswith('while ('): loop = True
            if dev and code == 'put_device(dev);': gone = True
            if code.startswith('dev = list_entry'): gone = False
        s = new + s[i:]
    j = max(k for k, l in enumerate(s) if l.startswith('#include') and k < 80) + 1
    open(f'{K}/{f}', 'w').write('\n'.join(s[:j] + ['struct device; extern void lab_point(int n); extern bool lab_dev(struct device *dev);	/* lab only */'] + s[j:]))
p = K + '/kernel/reboot.c'; s = open(p).read()
s = s.replace('static int lab_cut; core_param', '''int lab_pt; core_param(lab_pt, lab_pt, int, 0644);		/* chosen point */
static int lab_pt_arm; core_param(lab_pt_arm, lab_pt_arm, int, 0644);
static int lab_pt_hit; core_param(lab_pt_hit, lab_pt_hit, int, 0644);
static int lab_pt_ms = 600; core_param(lab_pt_ms, lab_pt_ms, int, 0644);
static int lab_pt_host; core_param(lab_pt_host, lab_pt_host, int, 0644);
bool lab_dev(struct device *dev)	/* the card (lab_pt_host=0) or the card reader (1), not disks and other devices */
{
	return lab_pt_host ? dev->class && !strcmp(dev->class->name, "mmc_host") : dev->bus && !strcmp(dev->bus->name, "mmc");
}
static DECLARE_BITMAP(lab_seen, 512);
void lab_point(int n)
{
	if (READ_ONCE(lab_pt_arm) && n < 512) set_bit(n, lab_seen);
	if (n != lab_pt || !READ_ONCE(lab_pt_arm) || cmpxchg(&lab_pt_hit, 0, 1)) return;
	pr_info("LAB: at point %d, %s\\n", n, current->comm); msleep(lab_pt_ms); pr_info("LAB: leaves point %d\\n", n);
}
static int lab_cut; core_param''', 1).replace('#include <asm/csr.h>', '#include <asm/csr.h>\n#include <linux/delay.h>\n#include <linux/device.h>', 1)
s = s.replace('timer_delete_sync(&lab_timer); lab_print(NULL);', 'timer_delete_sync(&lab_timer); lab_print(NULL); pr_info("LABP: %*pbl\\n", 512, lab_seen);', 1)
open(p, 'w').write(s); print('\n'.join(out))

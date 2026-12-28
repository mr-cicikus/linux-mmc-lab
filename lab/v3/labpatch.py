"""LAB ONLY. usage: labpatch.py <kernel tree> <0 original | 2 version 2 | 3 version 3>
Adds the same instruments to every version of the code: time stamps, optional pauses, an optional failing notifier,
an end-state report and labrace.c. All pauses are 0 by default; then only a few loads and stores are added."""
import sys, os
K, V = sys.argv[1], int(sys.argv[2]); L = os.path.dirname(os.path.abspath(__file__))
def sub(p, pairs):
    p = K + '/' + p; s = open(p).read()
    for a, b in pairs:
        if s.count(a) != 1: sys.exit(f'{p}: expected once, found {s.count(a)}: {a!r}')
        s = s.replace(a, b)
    open(p, 'w').write(s)
def fn(p, name, a, b):          # replace the first a after the line that starts function <name>
    p = K + '/' + p; s = open(p).read(); i = s.index(name); j = s.index(a, i); assert j < s.index('\n}\n', i), (name, a)
    open(p, 'w').write(s[:j] + b + s[j + len(a):])
C = 'drivers/mmc/core/'
sub('kernel/reboot.c', [('/*\n * this indicates whether you can reboot with ctrl-alt-del: the default is yes\n */', '''
#include <linux/moduleparam.h>
#include <linux/timekeeping.h>
#include <linux/timer.h>
#include <asm/csr.h>
/* lab only. 0 last scan began, 1 card removal began, 2 card is off the lists, 3 notifiers begin, 4 notifiers done, 5 card shutdown began */
u64 lab_ts[8]; static u64 lab_c0, lab_k0;
void lab_stamp(int i, bool again) { if (again || !lab_ts[i]) lab_ts[i] = csr_read(CSR_CYCLE); }
void __weak lab_final(void) { }
static void lab_print(struct timer_list *t)
{
	u64 c = csr_read(CSR_CYCLE), k = ktime_get_ns();

	pr_info("LABT: %llu %llu %llu %llu %llu %llu rate %llu %llu\\n", lab_ts[0], lab_ts[1], lab_ts[2], lab_ts[3], lab_ts[4], lab_ts[5], c - lab_c0, k - lab_k0);
}
static DEFINE_TIMER(lab_timer, lab_print);
static int __init lab_ts_init(void) { lab_c0 = csr_read(CSR_CYCLE); lab_k0 = ktime_get_ns(); return 0; }
late_initcall(lab_ts_init);
static int lab_cut; core_param(lab_cut, lab_cut, int, 0644);
static int lab_cut_fn(struct notifier_block *nb, unsigned long a, void *d) { return lab_cut ? NOTIFY_BAD : NOTIFY_DONE; }
static struct notifier_block lab_cut_nb = { .notifier_call = lab_cut_fn };
static int __init lab_cut_init(void) { return register_reboot_notifier(&lab_cut_nb); }
late_initcall(lab_cut_init);

/*
 * this indicates whether you can reboot with ctrl-alt-del: the default is yes
 */''')])
fn('kernel/reboot.c', 'static void kernel_shutdown_prepare(', '	blocking_notifier_call_chain(', '	mod_timer(&lab_timer, jiffies + HZ / 2);\n	lab_stamp(3, false);\n	blocking_notifier_call_chain(')
fn('kernel/reboot.c', 'static void kernel_shutdown_prepare(', '	system_state = state;', '	lab_stamp(4, false);\n	system_state = state;')
fn('kernel/reboot.c', 'void kernel_power_off(void)', '	do_kernel_power_off_prepare();', '	timer_delete_sync(&lab_timer); lab_print(NULL); lab_final();\n	do_kernel_power_off_prepare();')
D = '#define LAB_V %d\nextern void lab_stamp(int i, bool again);\n' % V
# mmc core
s = open(K + '/' + C + 'core.c').read()
i = s.index('void mmc_rescan(struct work_struct *work)'); i = s.rindex('\n\n', 0, i) + 2
s = s[:i] + D + '''struct mmc_host *lab_host; int lab_stopped, lab_scan_entered, lab_scan_passed;
static void lab_scan_hook(void);
static int lab_p1; core_param(lab_p1, lab_p1, int, 0644);	/* ms, between power up and enabling card detection */
''' + s[i:]
open(K + '/' + C + 'core.c', 'w').write(s + '\n#include "labrace.c"\n' + '''
void lab_final(void)
{
	struct mmc_host *h = lab_host;

	if (!h) return;
	pr_info("LABE: cd_irq=%d enabled=%d rescan_disable=%d pending=%d power=%d scans after the notifier=%d\\n", h->slot.cd_irq,
		h->slot.cd_irq >= 0 && !irqd_irq_disabled(irq_get_irq_data(h->slot.cd_irq)), h->rescan_disable, delayed_work_pending(&h->detect), h->ios.power_mode, lab_scan_passed);
}
''')
fn(C + 'core.c', 'void mmc_rescan(struct work_struct *work)', '	if (disabled)\n		return;\n' if V == 3 else '	if (host->rescan_disable)\n		return;\n',
   ('	if (READ_ONCE(lab_stopped)) lab_scan_entered++;\n	if (%s)\n		return;\n	if (READ_ONCE(lab_stopped)) lab_scan_passed++;\n	lab_stamp(0, true); lab_scan_hook();\n' % ('disabled' if V == 3 else 'host->rescan_disable')))
fn(C + 'core.c', 'void mmc_start_host(struct mmc_host *host)', '	host->f_init =', '	lab_host = host;\n	host->f_init =')
fn(C + 'core.c', 'void mmc_start_host(struct mmc_host *host)', '		mmc_release_host(host);\n	}\n', '		mmc_release_host(host);\n	}\n	if (lab_p1) msleep(lab_p1);\n')
fn(C + 'bus.c', 'void mmc_remove_card(struct mmc_card *card)', '		device_lock(&card->dev);' if V else '		device_del(&card->dev);', '		lab_stamp(1, false); lab_remove_hook(card);\n' + ('		device_lock(&card->dev);' if V else '		device_del(&card->dev);'))
fn(C + 'bus.c', 'void mmc_remove_card(struct mmc_card *card)', '		device_del(&card->dev);\n', '		device_del(&card->dev);\n		lab_stamp(2, false);\n')
fn(C + 'bus.c', 'static void mmc_bus_shutdown(struct device *dev)', '	int ret;\n', '	int ret;\n\n	lab_stamp(5, false);\n')
if V: fn(C + 'bus.c', 'static void mmc_bus_shutdown(struct device *dev)', '		return;\n', '	{ pr_info("LAB: card shutdown skipped\\n");\n		return; }\n')
fn(C + 'bus.c', 'int mmc_add_card(struct mmc_card *card)', '	mmc_card_set_present(card);\n', '	if (lab_p3) { pr_info("LAB: card added, not marked yet\\n"); msleep(lab_p3); }\n	mmc_card_set_present(card);\n')
sub(C + 'bus.c', [('static void mmc_bus_shutdown(struct device *dev)\n', 'extern void lab_stamp(int i, bool again); extern void lab_remove_hook(struct mmc_card *card);\nstatic int lab_p3; core_param(lab_p3, lab_p3, int, 0644);\nstatic void mmc_bus_shutdown(struct device *dev)\n'),
    ('#include <linux/export.h>\n', '#include <linux/export.h>\n#include <linux/delay.h>\n#include <linux/moduleparam.h>\n')])
if V: sub(C + 'host.c', [('static struct notifier_block mmc_host_reboot_nb = {', 'extern int lab_stopped;\nvoid lab_notify(void) { mmc_host_reboot_notify(NULL, 0, NULL); }\nstatic int lab_after(struct notifier_block *nb, unsigned long a, void *d) { WRITE_ONCE(lab_stopped, 1); return NOTIFY_DONE; }\nstatic struct notifier_block lab_after_nb = { .notifier_call = lab_after, .priority = -2 };	/* lab only */\nstatic int __init lab_after_init(void) { return register_reboot_notifier(&lab_after_nb); }\nlate_initcall(lab_after_init);\nstatic struct notifier_block mmc_host_reboot_nb = {')])
fn(C + 'host.c', 'void mmc_remove_host(struct mmc_host *host)', '	mmc_stop_host(host);', '	{ extern struct mmc_host *lab_host; if (lab_host == host) lab_host = NULL; }	/* lab only */\n	mmc_stop_host(host);')
open(K + '/' + C + 'labrace.c', 'w').write(open(L + '/labrace.c').read())

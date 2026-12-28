"""LAB ONLY. usage: uvpatch.py <kernel tree>  Adds uvlab.c and its hooks; identical for every version of the code."""
import sys, os, re
K = sys.argv[1] + '/drivers/mmc/core/'; L = os.path.dirname(os.path.abspath(__file__))
def sub(f, fn, a, b):
    s = open(K + f).read(); i = s.index(fn); j = s.index(a, i); assert j < s.index('\n}\n', i), (f, a)
    open(K + f, 'w').write(s[:j] + b + s[j + len(a):])
def decl(f, before, d):
    s = open(K + f).read(); assert s.count(before) == 1, before; open(K + f, 'w').write(s.replace(before, d + before))
sub('bus.c', '\nvoid mmc_remove_card(', '	if (mmc_card_present(card))\n', '	if (mmc_card_present(card)) lab_uv_gone();\n	if (mmc_card_present(card))\n')
sub('bus.c', '\nvoid mmc_remove_card(', '	put_device(&card->dev);', '	put_device(&card->dev); lab_uv_done();')
# QEMU's eMMC is version 4.41 and has no power-off notification: pretend it has, so that the notifier is registered
sub('bus.c', '\nint mmc_add_card(', '	mmc_card_set_present(card);\n', '	mmc_card_set_present(card);\n	if (mmc_card_mmc(card)) card->ext_csd.power_off_notification = EXT_CSD_POWER_ON;\n')
decl('bus.c', 'int mmc_add_card(struct mmc_card *card)\n', 'void lab_uv_gone(void); void lab_uv_done(void);\n')
s = open(K + 'core.c').read(); i = s.index('\nvoid mmc_rescan('); m = re.compile(r'	if \((host->rescan_)?disabled?\)\n		return;\n').search(s, i)
s = s[:m.end()] + '	lab_uv_scan();\n' + s[m.end():]; s = s[:i] + '\nvoid lab_uv_scan(void);' + s[i:]; open(K + 'core.c', 'w').write(s)
sub('regulator.c', '\nvoid mmc_undervoltage_workfn(', '	mmc_handle_undervoltage(host);', '	lab_uv_work(1); mmc_handle_undervoltage(host); lab_uv_work(0);')
decl('regulator.c', 'void mmc_undervoltage_workfn(', 'void lab_uv_work(int on); extern struct mmc_host *lab_uv_host;\n')
sub('regulator.c', '\nint mmc_regulator_get_supply(', '	int ret;\n', '	int ret;\n\n	lab_uv_host = mmc;\n')
s = open(K + 'regulator.c').read(); open(K + 'regulator.c', 'w').write(s + '\n#include "uvlab.c"\n'); open(K + 'uvlab.c', 'w').write(open(L + '/uvlab.c').read())
# second review: hooks around the teardown in a host removal
sub('core.c', '\nvoid mmc_stop_host(', '	__mmc_stop_host(host);\n', '	lab_uv_stop(0);\n	__mmc_stop_host(host);\n	lab_uv_stop(1);\n')
sub('core.c', '\nvoid mmc_stop_host(', '		host->bus_ops->remove(host);', '		lab_uv_stop(2);\n		host->bus_ops->remove(host);')
decl('core.c', '\nvoid mmc_stop_host(struct mmc_host *host)\n', '\nvoid lab_uv_stop(int pos);')
sub('bus.c', '\nvoid mmc_remove_card(', '		device_del(&card->dev);', '		lab_uv_chk("device_del");\n		device_del(&card->dev);')
sub('bus.c', '\nvoid mmc_remove_card(', '	if (host->cqe_enabled) {', '	lab_uv_chk("cqe_disable");\n	if (host->cqe_enabled) {')
decl('bus.c', 'int mmc_add_card(struct mmc_card *card)\n', 'void lab_uv_chk(const char *w);\n')
sub('mmc.c', '\nstatic int _mmc_suspend(', '	mmc_claim_host(host);\n', '	mmc_claim_host(host);\n	if (pm_type == MMC_POWEROFF_UNDERVOLTAGE) lab_uv_sus(1);\n')
sub('mmc.c', '\nstatic int _mmc_suspend(', '	mmc_release_host(host);\n', '	if (pm_type == MMC_POWEROFF_UNDERVOLTAGE) lab_uv_sus(0);\n	mmc_release_host(host);\n')
decl('mmc.c', '\nstatic int _mmc_suspend(struct mmc_host *host, enum mmc_poweroff_type pm_type)\n', '\nvoid lab_uv_sus(int on); int lab_uv_lost(int err);')
s = open(K + 'mmc.c').read(); i = s.index('\nstatic void mmc_detect('); s = s[:i] + '\nint lab_uv_lost(int err);' + s[i:]; open(K + 'mmc.c', 'w').write(s)
sub('mmc.c', '\nstatic void mmc_detect(', '	if (err) {', '	err = lab_uv_lost(err);\n	if (err) {')

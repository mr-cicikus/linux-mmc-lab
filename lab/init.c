/* PID 1 for the mmc_spi card-detect lab, built against the kernel's nolibc.
 * Command line: lab=suite|poweroff n=<tries> m=<defer tries> w=<ms> d=<us> low=0|1 wp=0|1 load=<procs> seed=<n>
 */
static char buf[16384], cmdline[2048];
static char pull[2][96], spidev[32];
static int active_low;
static unsigned int rng = 1;

static int rd(const char *p) {
	int fd = open(p, O_RDONLY), n;
	if (fd < 0) return -1;
	n = read(fd, buf, sizeof(buf) - 1); close(fd);
	if (n < 0) n = 0;
	buf[n] = 0; return n;
}
/* returns 0 or -errno */
static int wr(const char *p, const char *v) {
	int fd = open(p, O_WRONLY), n, e;
	if (fd < 0) return -errno;
	do { n = write(fd, v, strlen(v)); e = errno; if (n > 0) v += n; } while (n > 0 && *v);
	close(fd);
	return n < 0 ? -e : 0;
}
static int have(const char *p) { int fd = open(p, O_RDONLY); if (fd < 0) return 0; close(fd); return 1; }
static int arg(const char *k, int def) {
	char *s = cmdline; int l = strlen(k);
	while ((s = strstr(s, k))) { if ((s == cmdline || s[-1] == ' ') && s[l] == '=') return atoi(s + l + 1); s += l; }
	return def;
}
static unsigned int rnd(unsigned int max) { rng = rng * 1103515245 + 12345; return (rng >> 8) % max; }
static int card(void) { return have("/sys/block/mmcblk0/size"); }
static int wait_card(int want, int ms) {
	int t;
	for (t = 0; t <= ms; t += 10) { if (card() == want) return t; usleep(10000); }
	return -1;
}
static int find_pull(void) {
	char p[96]; int i, t;
	for (t = 0; t < 200; t++) {
		for (i = 0; i < 8; i++) {
			snprintf(p, sizeof(p), "/sys/devices/platform/gpio-sim/gpiochip%d/sim_gpio0/pull", i);
			if (have(p)) {
				strcpy(pull[0], p);
				snprintf(pull[1], sizeof(pull[1]), "/sys/devices/platform/gpio-sim/gpiochip%d/sim_gpio1/pull", i);
				return 0;
			}
		}
		usleep(10000);
	}
	return -1;
}
static int cd(int present) { return wr(pull[0], present ^ active_low ? "pull-up" : "pull-down"); }
static int bind(int on) { return wr(on ? "/sys/bus/spi/drivers/mmc_spi/bind" : "/sys/bus/spi/drivers/mmc_spi/unbind", spidev); }

int main(void) {
	char p[96]; int i, r, n, m, w, wp, phantom = 0, missed = 0, lost = 0, bindfail = 0, wpbad = 0, stuck = 0, eagain = 0;

	mkdir("/proc", 0755); mkdir("/sys", 0755);
	mount("proc", "/proc", "proc", 0, 0);
	mount("sysfs", "/sys", "sysfs", 0, 0);
	rd("/proc/cmdline"); strcpy(cmdline, buf);
	n = arg("n", 20); m = arg("m", 5); w = arg("w", 300); wp = arg("wp", 0);
	active_low = arg("low", 0); rng = arg("seed", 1);

	for (i = 0; i < 8; i++) {
		snprintf(p, sizeof(p), "/sys/bus/spi/devices/spi%d.0/modalias", i);
		if (rd(p) > 0 && strstr(buf, "mmc-spi-slot")) snprintf(spidev, sizeof(spidev), "spi%d.0", i);
	}
	if (!arg("nospi", 0) && (find_pull() || !spidev[0])) { printf("LAB: RESULT setup-failed\n"); goto out; }
	/* Confirm the driver really owns the pin, otherwise the run is void. */
	mount("debugfs", "/sys/kernel/debug", "debugfs", 0, 0);
	rd("/sys/kernel/debug/gpio");
	printf("LAB: pin claimed by driver=%s\n", strstr(buf, "cd)") ? "yes" : "NO");
	for (i = arg("load", 0); i > 0; i--) if (!fork()) for (;;) ;

	if (strstr(cmdline, "lab=poweroff")) {
		/* how: 0 remove the card, 1 leave it in, 2 insert it; rst=1 restarts instead of powering off */
		int how = arg("how", 0);
		if (how == 2) { cd(0); wait_card(0, 8000); r = 0; }
		else if (how == 3) r = 0;	/* the first scan is still busy, do not wait for a card */
		else { cd(1); r = wait_card(1, 8000); }
		printf("LAB: start state ok=%s\n", r >= 0 ? "yes" : "no");
		sleep(1);			/* let scans left over from the insertion finish */
		if (arg("rd", 0)) {	/* keep the disk busy with reads until the end */
			mount("devtmpfs", "/dev", "devtmpfs", 0, 0);
			if (!fork()) {
				static char b[65536] __attribute__((aligned(4096))); int fd = open("/dev/mmcblk0", O_RDONLY | O_DIRECT), k = 0;
				printf("LAB: reader fd=%d first read=%d\n", fd, (int)read(fd, b, sizeof(b)));
				for (;;) { if (k++ % 64 == 0) lseek(fd, 0, SEEK_SET); if (read(fd, b, sizeof(b)) < 0) usleep(1000); }
			}
			usleep(300000);
		}
		/* now=1: polling slot, where the kernel finds out by itself, so race straight away */
		if (how == 0) { printf("LAB: EJECT-NOW\n"); if (!arg("now", 0)) sleep(1); }
		/* the pulled card must still be registered here: nothing has told the kernel yet */
		printf("LAB: armed card=%d\n", card());
		if (how == 0) cd(0);
		if (how == 2) cd(1);
		usleep(arg("d", 0));
		printf("LAB: poweroff now, card=%d\n", card());
		reboot(arg("rst", 0) ? LINUX_REBOOT_CMD_RESTART : LINUX_REBOOT_CMD_POWER_OFF);
	}

	if (strstr(cmdline, "lab=unplug")) {
		/* mode 0: unbind the host driver, 1: remove the PCI device, 2: bind the driver late; d us after the fork,
		 * while the parent powers off after b us. gone=1: the card is pulled as well. */
		int mode = arg("mode", 0), d = arg("d", 0), b = arg("b", 20000), pci = arg("nospi", 0);
		const char *dev = pci ? "0000:00:01.0" : spidev, *un = pci ? "/sys/bus/pci/drivers/sdhci-pci/unbind" : "/sys/bus/spi/drivers/mmc_spi/unbind",
			*bi = pci ? "/sys/bus/pci/drivers/sdhci-pci/bind" : "/sys/bus/spi/drivers/mmc_spi/bind";
		if (!pci) cd(1);
		r = wait_card(1, 8000);
		printf("LAB: start state ok=%s\n", r >= 0 ? "yes" : "no");
		sleep(1);
		if (mode == 2) { r = wr(un, dev); printf("LAB: unbound=%d\n", r); usleep(300000); }
		if (arg("gone", 0)) { printf("LAB: EJECT-NOW\n"); usleep(400000); }
		printf("LAB: armed card=%d\n", card());
		if (mode == 3) {	/* the kernel waits d us between its notifiers and device_shutdown(), the reader arrives in that gap */
			char num[16]; snprintf(num, sizeof(num), "%d", d / 1000);
			printf("LAB: unbound=%d\n", wr(un, dev)); usleep(300000);
			printf("LAB: late gap=%d\n", wr("/sys/module/kernel/parameters/lab_late", num));
			if (!fork()) {
				usleep(60000); r = wr(bi, dev); printf("LAB: late bind=%d\n", r);
				r = wait_card(1, 3000); printf("LAB: late card=%d\n", r >= 0);
				if (r >= 0) printf("LAB: EJECT-NOW\n");
				for (;;) sleep(10);
			}
		} else if (!fork()) {
			usleep(d);
			r = mode == 2 ? wr(bi, dev) : mode == 1 ? wr("/sys/bus/pci/devices/0000:00:01.0/remove", "1") : wr(un, dev);
			printf("LAB: child done=%d\n", r);
			for (;;) sleep(10);
		}
		usleep(b);
		printf("LAB: poweroff now, card=%d\n", card());
		reboot(arg("rst", 0) ? LINUX_REBOOT_CMD_RESTART : LINUX_REBOOT_CMD_POWER_OFF);
	}

	if (strstr(cmdline, "lab=trace")) {
		const char *t = "/sys/kernel/tracing/"; int fd;
		mount("tracefs", t, "tracefs", 0, 0);
		bind(0); cd(0);
		wr("/sys/kernel/tracing/set_ftrace_filter", "mmc_spi_probe mmc_add_host mmc_remove_host mmc_rescan mmc_gpio_get_cd mmc_gpiod_request_cd mmc_gpiod_request_cd_irq mmc_attach_sd");
		wr("/sys/kernel/tracing/options/funcgraph-retval", "1");
		wr("/sys/kernel/tracing/options/funcgraph-abstime", "1");
		wr("/sys/kernel/tracing/options/funcgraph-proc", "1");
		printf("LAB: tracer=%d\n", wr("/sys/kernel/tracing/current_tracer", "function_graph"));
		bind(1); usleep(500000); wr("/sys/kernel/tracing/tracing_on", "0");
		printf("LAB: TRACE-BEGIN\n");
		fd = open("/sys/kernel/tracing/trace", O_RDONLY);
		while (fd >= 0 && (r = read(fd, buf, sizeof(buf))) > 0) write(1, buf, r);
		printf("LAB: TRACE-END card=%d\n", card());
		goto out;
	}
	printf("LAB: PHASE cycle\n");
	for (i = 0; i < n; i++) {
		bind(0); cd(0); if (wp) wr(pull[1], i & 1 ? "pull-up" : "pull-down");
		if (bind(1)) { bindfail++; continue; }
		if (wait_card(1, w) >= 0) phantom++;		/* slot says empty */
		cd(1);
		if (wait_card(1, 8000) < 0) { missed++; continue; }	/* real insert */
		if (wp) { rd("/sys/block/mmcblk0/ro"); if (atoi(buf) != (i & 1)) wpbad++; }
	}
	printf("LAB: RESULT cycle tries=%d phantom=%d missed-insert=%d bind-fail=%d wp-wrong=%d\n", n, phantom, missed, bindfail, wpbad);

	printf("LAB: PHASE race\n");
	for (i = 0; i < n; i++) {				/* insert at a random moment during probe */
		int us = rnd(60000), pid;
		bind(0); cd(0);
		pid = fork();
		if (!pid) { usleep(us); cd(1); _exit(0); }
		bind(1); waitpid(pid, &r, 0);
		if (wait_card(1, 8000) < 0) { lost++; printf("LAB: lost insert, delay %d us\n", us); }
	}
	printf("LAB: RESULT race tries=%d lost-insert=%d\n", n, lost);

	printf("LAB: PHASE defer\n");
	for (i = 0; i < m; i++) {				/* GPIO provider missing, then arrives */
		bind(0); wr("/sys/bus/platform/drivers/gpio-sim/unbind", "gpio-sim");
		r = bind(1); if (r == -EAGAIN) eagain++; else printf("LAB: bind without provider returned %d\n", r);
		usleep(w * 1000);
		wr("/sys/bus/platform/drivers/gpio-sim/bind", "gpio-sim"); find_pull();
		/* sysfs bind does not queue a retry, so retry once like the deferred probe worker would */
		r = bind(1);
		cd(1);
		if (r || wait_card(1, 8000) < 0) { stuck++; if (stuck < 3) printf("LAB: slot dead after deferral, retry returned %d\n", r); }
	}
	printf("LAB: RESULT defer tries=%d deferred=%d slot-dead=%d\n", m, eagain, stuck);
	printf("LAB: PHASE end\n");
out:
	printf("LAB: done\n");
	for (;;) sleep(1);
}

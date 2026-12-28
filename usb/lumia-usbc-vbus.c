// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-usbc-vbus: the cable watch (lumia-usbc-cable.c) plus the two writes Windows' UC120 driver makes in normal
 * use, to test why the UC120 (Lattice iCE5LP-2K USB-C / PD PHY) raised no CC event and no interrupt in the cable watch
 * (USBC-DESIGN.md "UC120 driver plan", step 1 result): its VBUS bit (register 5 bit 6) stayed 1 because only the
 * host writes it (Windows from the PMIC VBUS interrupts), so its attach state machine never saw a detach.
 * lumia-usbc-probe loads it once on a usbcvbus.flag boot (SPI10 bound at boot by talkman-usbc.dtb) and unloads it once
 * it says done: after duration_s, or once the cable has been unplugged `unplugs` times and the "usb" supply has then
 * been online for settle_s.
 *
 * What it does, beside the watch (registers 1, 2, 3, 4, 5, 7, 0x0D every period_ms, TLMM 95 every sample, the "usb"
 * supply's online every tenth sample, every change logged):
 *  - mirror_vbus: when the usb supply's online differs from register 5 bit 6, it writes register 5 with only bit 6
 *    changed from the value just read (Windows' VBUS write), reads it back and logs both;
 *  - clear_events: when register 2 (interrupt status, write 1 to clear) is not 0, after logging it, it writes back
 *    exactly the bits just read (Windows writes 0xFF), reads it back and logs both.
 * Limits: at most MAX_WRITES writes of each kind; a VBUS write whose read-back is wrong, or three clears in a row that
 * leave the bits set, stop that kind of write for the rest of the run. Nothing else is written: uc120_write refuses
 * any register but 2 and 5 and any value but those two forms; uc120_read refuses the command register 0x00, the FIFOs
 * 0x10/0x11 and the calibration registers 0x12-0x1B. No calibration, no init, no PD message. A reboot resets the
 * UC120 (the UEFI sets it up again).
 */
#include <linux/bits.h>
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/io.h>
#include <linux/kthread.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/power_supply.h>
#include <linux/sched.h>
#include <linux/spi/spi.h>

#define PFX "lumia-usbc-vbus: "
#define TLMM_COMPAT "qcom,msm8992-pinctrl"
#define TLMM_BASE 0xfd510000
#define TLMM_CFG_PAGE 0x1000			/* GPIO_CFGn = 0x1000 + 0x10 * n */
#define TLMM_CFG(n) (0x10 * (n))		/* offset inside the mapped page */
#define SPI_PARENT "f9966000.spi"
#define UC120_NODE "/soc@0/spi@f9966000/ice5lp2k@0"
#define UC120_MAX_HZ 5000000			/* ACPI and the boot DT: 5 MHz */
#define UC120_CMD 0x00				/* command / TX length: writing it sends */
#define UC120_TX_FIFO 0x10
#define UC120_RX_FIFO 0x11			/* reading it pops data */
#define UC120_CAL_FIRST 0x12			/* 0x12-0x1B: calibration (Windows only writes them) */
#define UC120_CAL_LAST 0x1b
#define IRQ_LINE 95
#define UC120_INT_STATUS 0x02			/* interrupt status: write 1 to clear */
#define UC120_CTRL_B 0x05			/* bit 6: VBUS present, written by the host */
#define VBUS_BIT BIT(6)
#define MAX_WRITES 200				/* per kind of write */
#define MAX_LINES 1500				/* change lines logged; after that only counted */

static unsigned int duration_s = 900;
module_param(duration_s, uint, 0444);
MODULE_PARM_DESC(duration_s, "longest watch, 10-900 s (default 900)");
static unsigned int unplugs = 2;
module_param(unplugs, uint, 0444);
MODULE_PARM_DESC(unplugs, "end early after this many unplugs and settle_s back online, 0-10 (0 = never; default 2)");
static unsigned int settle_s = 60;
module_param(settle_s, uint, 0444);
MODULE_PARM_DESC(settle_s, "seconds back online that end the watch early, 10-300 (default 60)");
static unsigned int period_ms = 25;
module_param(period_ms, uint, 0444);
MODULE_PARM_DESC(period_ms, "sample period, 10-1000 ms (default 25)");
static bool mirror_vbus = true;
module_param(mirror_vbus, bool, 0444);
MODULE_PARM_DESC(mirror_vbus, "write register 5 bit 6 from the usb supply's online (default on)");
static bool clear_events = true;
module_param(clear_events, bool, 0444);
MODULE_PARM_DESC(clear_events, "clear register 2's bits after logging them (default on)");

static const struct {
	unsigned int line;
	const char *role;
	unsigned int spi_func;			/* SPI10's function number on this pin; 0 = not an SPI10 pin */
} pins[] = {
	{ 53, "MOSI", 2 },
	{ 54, "MISO", 2 },
	{ 55, "CS0", 2 },
	{ 56, "CLK", 2 },
};

/* The registers watched: Windows reads 1, 2, 5, 7; 3, 4 and 0x0D are its control registers (readable here). */
static const u8 regs[] = { 0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x0d };
#define NREG ARRAY_SIZE(regs)
#define I_INT 1					/* regs[] index of register 2 */
#define I_CTRLB 4				/* regs[] index of register 5 */

static const char *const pulls[] = { "no pull", "pull down", "keeper", "pull up" };

static struct spi_device *spi;
static struct gpio_device *tlmm_gdev;
static struct gpio_desc *irq_desc;
static struct power_supply *usb_psy;
static struct task_struct *watcher;

static int check_pins(void)
{
	struct device_node *np;
	struct resource res = {};
	void __iomem *cfg;
	unsigned int i;
	int ok = 1, ret;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np) {
		pr_info(PFX "pins: no %s node: not read\n", TLMM_COMPAT);
		return -ENODEV;
	}
	ret = of_address_to_resource(np, 0, &res);
	of_node_put(np);
	if (ret || res.start != TLMM_BASE || resource_size(&res) < TLMM_CFG_PAGE + 0x1000) {
		pr_info(PFX "pins: TLMM resource %pR (%d) is not the expected 0x%x region: not read\n", &res, ret,
			TLMM_BASE);
		return -ENODEV;
	}
	cfg = ioremap(res.start + TLMM_CFG_PAGE, 0x1000);
	if (!cfg) {
		pr_info(PFX "pins: cannot map the TLMM CFG page: not read\n");
		return -ENOMEM;
	}
	for (i = 0; i < ARRAY_SIZE(pins); i++) {
		u32 v = readl(cfg + TLMM_CFG(pins[i].line));
		unsigned int func = (v >> 2) & 0xf;

		pr_info(PFX "pins: gpio%u (%s): CFG 0x%03x: function %u%s, %s, %u mA\n", pins[i].line, pins[i].role, v,
			func, func == pins[i].spi_func ? " (SPI10)" : " (NOT SPI10)", pulls[v & 3], (((v >> 6) & 7) + 1) * 2);
		if (func != pins[i].spi_func)
			ok = 0;
	}
	iounmap(cfg);
	return ok;
}

/* TLMM 95's descriptor, unrequested (no mux or direction change), with a reference on its gpio device. */
static void get_irq_line(void)
{
	struct device_node *np;
	struct gpio_chip *gc;
	struct gpio_desc *desc;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np)
		return;
	tlmm_gdev = gpio_device_find_by_fwnode(of_fwnode_handle(np));
	of_node_put(np);
	if (!tlmm_gdev) {
		pr_info(PFX "TLMM: no gpio device: TLMM %u not watched\n", IRQ_LINE);
		return;
	}
	gc = gpio_device_get_chip(tlmm_gdev);
	if (!gc || IRQ_LINE >= gc->ngpio || !gpiochip_line_is_valid(gc, IRQ_LINE)) {
		pr_info(PFX "TLMM %u not valid: not watched\n", IRQ_LINE);
		return;
	}
	desc = gpio_device_get_desc(tlmm_gdev, IRQ_LINE);
	if (!IS_ERR(desc))
		irq_desc = desc;
}

static int irq_level(void)
{
	return irq_desc ? gpiod_get_raw_value(irq_desc) : -1;
}

static int usb_online(void)
{
	union power_supply_propval v = {};

	if (!usb_psy || power_supply_get_property(usb_psy, POWER_SUPPLY_PROP_ONLINE, &v))
		return -1;
	return v.intval;
}

/* Find the UC120's SPI device and check it. Returns it with a reference, or NULL. */
static struct spi_device *find_uc120(void)
{
	struct device_node *np;
	struct device *dev;
	struct spi_device *s;

	np = of_find_node_by_path(UC120_NODE);
	if (!np) {
		pr_info(PFX "no %s node\n", UC120_NODE);
		return NULL;
	}
	dev = bus_find_device_by_of_node(&spi_bus_type, np);
	of_node_put(np);
	if (!dev) {
		pr_info(PFX "no SPI device for %s: the SPI controller is not bound\n", UC120_NODE);
		return NULL;
	}
	s = to_spi_device(dev);
	pr_info(PFX "SPI device %s: controller parent %s, driver %s, chip select %u, mode 0x%x, %u bits, max %u Hz\n",
		dev_name(dev), s->controller->dev.parent ? dev_name(s->controller->dev.parent) : "-",
		dev->driver ? dev->driver->name : "none", spi_get_chipselect(s, 0), s->mode, s->bits_per_word,
		s->max_speed_hz);
	if (!s->controller->dev.parent || strcmp(dev_name(s->controller->dev.parent), SPI_PARENT) ||
	    dev->driver || spi_get_chipselect(s, 0) != 0 || (s->mode & (SPI_CPOL | SPI_CPHA)) ||
	    s->bits_per_word != 8 || !s->max_speed_hz || s->max_speed_hz > UC120_MAX_HZ) {
		pr_info(PFX "the SPI device is not as expected (controller %s, no driver, CS 0, mode 0, 8 bits, <= %u Hz)\n",
			SPI_PARENT, UC120_MAX_HZ);
		put_device(dev);
		return NULL;
	}
	return s;
}

/* One register read: never a write, a FIFO, the command or a calibration register. */
static int uc120_read(u8 reg, u8 *val)
{
	u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };
	int ret;

	if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO ||
	    (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST) || (cmd & 1))
		return -EINVAL;
	ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));
	if (!ret)
		*val = rx[1];
	return ret;
}

/*
 * The only writes: register 5 with only bit 6 changed from `was` (the value just read), or register 2 with exactly
 * the bits just read (`was`, not 0: write 1 to clear).
 */
static int uc120_write(u8 reg, u8 val, u8 was)
{
	u8 tx[2], dummy;

	if (!((reg == UC120_CTRL_B && (val ^ was) == VBUS_BIT) || (reg == UC120_INT_STATUS && val && val == was)))
		return -EINVAL;
	tx[0] = (reg << 3) | 1;
	tx[1] = val;
	return spi_write_then_read(spi, tx, sizeof(tx), &dummy, 0);
}

static void decode(const char *when, const u8 *v)
{
	static const char *const rp[] = { "none", "default USB", "1.5 A", "3.0 A" };
	static const char *const ev[] = { "none", "detach", "source attach (partner 1, PD on)",
		"source attach (partner 3, PD on)", "detach", "sink attach (partner 0)", "partner 5 (audio accessory?)",
		"partner 4 (debug accessory?)", "sink attach (partner 6, PD on)" };
	u8 r2 = v[1], r4 = v[3], r5 = v[4], r7 = v[5];
	unsigned int code = (r2 >> 2) & 0xf;

	pr_info(PFX "%s decoded (USBC-DESIGN.md, interpretations): reg2 TX done %u, RX %u, CC event %u (%s), Rp change %u; reg4 bit 0 %u (interrupts on), bit 1 %u; reg5 bit 7 %u, bit 6 VBUS %u, bit 5 %u, bit 0 %u; reg7 orientation %s, partner Rp %s, bits 0-3 0x%x\n",
		when, r2 & 1, (r2 >> 1) & 1, code, code < ARRAY_SIZE(ev) ? ev[code] : "unknown", r2 >> 6, r4 & 1,
		(r4 >> 1) & 1, r5 >> 7, (r5 >> 6) & 1, (r5 >> 5) & 1, r5 & 1, r7 & BIT(6) ? "CC2" : "CC1",
		rp[(r7 >> 4) & 3], r7 & 0xf);
}

static int watch(void *unused)
{
	u8 cur[NREG], last[NREG];
	u32 seen[NREG][8];			/* 256-bit set of the values each register took */
	unsigned long samples = 0, changes = 0, errors = 0, irq_low = 0;
	int irq = irq_level(), online = usb_online(), last_irq = irq, last_online = online;
	ktime_t start = ktime_get(), next_beat = ktime_add_ms(start, 30000);
	ktime_t end = ktime_add_ms(start, (u64)duration_s * 1000);
	ktime_t online_since = start;		/* when usb online last became 1 */
	bool first = true, err_streak = false, early = false, vbus_on = mirror_vbus, clear_on = clear_events;
	bool write_failed = false;
	unsigned int i, j, unplugged = 0, vbus_writes = 0, clears = 0, clear_stuck = 0;
	char buf[160];

	memset(seen, 0, sizeof(seen));
	pr_info(PFX "watching registers 01 02 03 04 05 07 0d every %u ms for up to %u s (ends %u s after %u unplugs); TLMM %u level %d, usb online %d; VBUS mirror %s, event clear %s\n",
		period_ms, duration_s, settle_s, unplugs, IRQ_LINE, irq, online, vbus_on ? "on" : "off",
		clear_on ? "on" : "off");
	while (!kthread_should_stop() && ktime_before(ktime_get(), end)) {
		s64 ms = ktime_ms_delta(ktime_get(), start);
		int ret = 0, len = 0;

		for (i = 0; i < NREG && !ret; i++)
			ret = uc120_read(regs[i], &cur[i]);
		samples++;
		if (ret) {
			errors++;
			if (!err_streak)
				pr_info(PFX "t=%lld.%03lld s: read error %d at register 0x%02x\n", ms / 1000, ms % 1000, ret,
					regs[i - 1]);
			err_streak = true;
			msleep(period_ms);
			continue;
		}
		if (err_streak)
			pr_info(PFX "t=%lld.%03lld s: reads work again\n", ms / 1000, ms % 1000);
		err_streak = false;
		irq = irq_level();
		irq_low += irq == 0;
		if (samples % 10 == 0) {
			online = usb_online();
			if (last_online == 1 && online == 0)
				unplugged++;
			if (online == 1 && last_online != 1)
				online_since = ktime_get();
		}
		for (i = 0; i < NREG; i++)
			seen[i][cur[i] >> 5] |= BIT(cur[i] & 31);
		if (first) {
			pr_info(PFX "t=%lld.%03lld s: start: 01=%02x 02=%02x 03=%02x 04=%02x 05=%02x 07=%02x 0d=%02x, TLMM %u %d, usb online %d\n",
				ms / 1000, ms % 1000, cur[0], cur[1], cur[2], cur[3], cur[4], cur[5], cur[6], IRQ_LINE, irq,
				online);
			decode("start", cur);
		} else {
			for (i = 0; i < NREG; i++)
				if (cur[i] != last[i] && len < sizeof(buf) - 16)
					len += scnprintf(buf + len, sizeof(buf) - len, " %02x: %02x->%02x", regs[i], last[i],
							 cur[i]);
			if (irq != last_irq && len < sizeof(buf) - 24)
				len += scnprintf(buf + len, sizeof(buf) - len, " TLMM%u: %d->%d", IRQ_LINE, last_irq, irq);
			if (online != last_online && len < sizeof(buf) - 24)
				len += scnprintf(buf + len, sizeof(buf) - len, " usb online: %d->%d", last_online, online);
			if (len) {
				changes++;
				if (changes <= MAX_LINES) {
					pr_info(PFX "t=%lld.%03lld s:%s\n", ms / 1000, ms % 1000, buf);
					if (memcmp(cur, last, NREG))
						decode("now", cur);
				}
				if (changes == MAX_LINES)
					pr_info(PFX "%u change lines logged: from now on changes are only counted\n",
						MAX_LINES);
			}
		}
		/* Windows' VBUS write: register 5 bit 6 = the usb supply's online. */
		if (vbus_on && online >= 0 && !!(cur[I_CTRLB] & VBUS_BIT) != online) {
			u8 want = cur[I_CTRLB] ^ VBUS_BIT, back = 0;
			int wret = uc120_write(UC120_CTRL_B, want, cur[I_CTRLB]), rret = -1;

			if (!wret)
				rret = uc120_read(UC120_CTRL_B, &back);
			vbus_writes++;
			pr_info(PFX "t=%lld.%03lld s: VBUS write (usb online %d): reg5 0x%02x -> 0x%02x (ret %d), reads back 0x%02x (ret %d)\n",
				ms / 1000, ms % 1000, online, cur[I_CTRLB], want, wret, back, rret);
			if (wret || rret || back != want) {
				pr_info(PFX "VBUS write did not take: no more VBUS writes\n");
				vbus_on = false;
				write_failed = true;
			} else {
				cur[I_CTRLB] = back;
			}
			if (vbus_writes >= MAX_WRITES && vbus_on) {
				pr_info(PFX "%u VBUS writes: no more\n", MAX_WRITES);
				vbus_on = false;
			}
		}
		/* Windows' interrupt clear: write back the bits just read (write 1 to clear). */
		if (clear_on && cur[I_INT]) {
			u8 back = 0xff;
			int wret = uc120_write(UC120_INT_STATUS, cur[I_INT], cur[I_INT]), rret = -1;

			if (!wret)
				rret = uc120_read(UC120_INT_STATUS, &back);
			clears++;
			pr_info(PFX "t=%lld.%03lld s: event clear: reg2 0x%02x written back (ret %d), reads 0x%02x (ret %d), TLMM %u %d\n",
				ms / 1000, ms % 1000, cur[I_INT], wret, back, rret, IRQ_LINE, irq_level());
			if (wret || rret || (back & cur[I_INT])) {
				if (++clear_stuck >= 3) {
					pr_info(PFX "three clears in a row left bits set: no more clears\n");
					clear_on = false;
					write_failed = true;
				}
			} else {
				clear_stuck = 0;
			}
			if (!wret && !rret)
				cur[I_INT] = back;
			if (clears >= MAX_WRITES && clear_on) {
				pr_info(PFX "%u clears: no more\n", MAX_WRITES);
				clear_on = false;
			}
		}
		if (ktime_after(ktime_get(), next_beat)) {
			pr_info(PFX "t=%lld.%03lld s: still watching: 01=%02x 02=%02x 03=%02x 04=%02x 05=%02x 07=%02x 0d=%02x, TLMM %u %d, usb online %d, %lu samples, %lu changes, %u unplugs\n",
				ms / 1000, ms % 1000, cur[0], cur[1], cur[2], cur[3], cur[4], cur[5], cur[6], IRQ_LINE, irq,
				online, samples, changes, unplugged);
			pr_info(PFX "t=%lld.%03lld s: %u VBUS writes, %u event clears\n", ms / 1000, ms % 1000, vbus_writes,
				clears);
			next_beat = ktime_add_ms(next_beat, 30000);
		}
		memcpy(last, cur, NREG);
		last_irq = irq;
		last_online = online;
		first = false;
		if (unplugs && unplugged >= unplugs && online == 1 &&
		    ktime_ms_delta(ktime_get(), online_since) >= (s64)settle_s * 1000) {
			pr_info(PFX "t=%lld.%03lld s: %u unplugs and %u s back online: the steps are over, ending early\n",
				ms / 1000, ms % 1000, unplugged, settle_s);
			early = true;
			break;
		}
		msleep(period_ms);
	}
	for (i = 0; i < NREG; i++) {
		int len = 0;

		for (j = 0; j < 256 && len < sizeof(buf) - 4; j++)
			if (seen[i][j >> 5] & BIT(j & 31))
				len += scnprintf(buf + len, sizeof(buf) - len, " %02x", j);
		pr_info(PFX "register 0x%02x took:%s\n", regs[i], len ? buf : " (no good read)");
	}
	pr_info(PFX "%lu samples, %lu change lines, %lu read errors, TLMM %u low in %lu samples, %u unplugs, %s\n",
		samples, changes, errors, IRQ_LINE, irq_low, unplugged, early ? "ended early" : "full window");
	pr_info(PFX "%u VBUS writes, %u event clears%s\n", vbus_writes, clears,
		write_failed ? ", a write did not take" : "");
	if (samples && errors == samples)
		pr_info(PFX "done: result: READ ERRORS (every sample failed)\n");
	else if (clears || irq_low)
		pr_info(PFX "done: result: EVENTS: %u event clears, TLMM %u low in %lu samples, %u VBUS writes, %u unplugs, %lu change lines, %lu read errors%s\n",
			clears, IRQ_LINE, irq_low, vbus_writes, unplugged, changes, errors,
			write_failed ? ", a write did not take" : "");
	else
		pr_info(PFX "done: result: NO EVENTS: %u VBUS writes, %u unplugs, %lu change lines, %lu read errors%s\n",
			vbus_writes, unplugged, changes, errors, write_failed ? ", a write did not take" : "");
	/* Wait for the unload. */
	while (!kthread_should_stop())
		msleep(100);
	return 0;
}

static int __init usbc_vbus_init(void)
{
	int pins_ok;

	if (duration_s < 10 || duration_s > 900 || period_ms < 10 || period_ms > 1000 || unplugs > 10 ||
	    settle_s < 10 || settle_s > 300) {
		pr_info(PFX "done: result: SKIPPED (duration_s %u, period_ms %u, unplugs %u or settle_s %u out of range)\n",
			duration_s, period_ms, unplugs, settle_s);
		return 0;
	}
	pins_ok = check_pins();
	if (pins_ok != 1) {
		pr_info(PFX "done: result: SKIPPED (%s)\n", pins_ok < 0 ? "pins not read" :
			"gpio53-56 are not all on function 2 (SPI10): talkman-usbc.dtb sets them");
		return 0;
	}
	spi = find_uc120();
	if (!spi) {
		pr_info(PFX "done: result: SKIPPED (no usable SPI device)\n");
		return 0;
	}
	get_irq_line();
	usb_psy = power_supply_get_by_name("usb");
	pr_info(PFX "power supply \"usb\": %s\n", usb_psy ? "found" : "not found (online not watched)");
	watcher = kthread_run(watch, NULL, "lumia-usbc-vbus");
	if (IS_ERR(watcher)) {
		pr_info(PFX "done: result: SKIPPED (no thread: %ld)\n", PTR_ERR(watcher));
		watcher = NULL;
	}
	return 0;
}

static void __exit usbc_vbus_exit(void)
{
	if (watcher)
		kthread_stop(watcher);
	if (usb_psy)
		power_supply_put(usb_psy);
	if (tlmm_gdev)
		gpio_device_put(tlmm_gdev);
	if (spi)
		put_device(&spi->dev);
}

module_init(usbc_vbus_init);
module_exit(usbc_vbus_exit);
MODULE_DESCRIPTION("Lumia 950: UC120 USB-C PHY watch with Windows' VBUS write and interrupt clear");
MODULE_LICENSE("GPL");

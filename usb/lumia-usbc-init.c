// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-usbc-init: does the UC120 (Lattice iCE5LP-2K USB-C / PD PHY) answer on SPI10? USB plan, the test after the
 * first read (lumia-usbc-read: registers 1, 2, 5, 7 all 0x00, which with a pull-down on MISO can mean "not driven" or
 * "really 0"). lumia-usbc-probe loads it once on a usbcinit.flag boot, after lumia-usbc-spi bound the SPI controller
 * without DMA, and unloads it again. Two small writes, both undone before it returns:
 *
 *  1. MISO pull-up: gpio54's TLMM CFG register (TLMM + 0x1000 + 0x10 * 54) gets its pull bits (1:0) set from pull
 *     down to pull up for the reads; nothing else in the register changes. A UC120 that drives MISO still reads
 *     0x00; a floating MISO now reads 0xFF. The original register value is written back at the end and read back.
 *  2. Windows' D0 entry (ice5lp_2k.sys, USBC-DESIGN.md): register 4 = 0x06, register 5 = 0x88, register 0x0D = 0x02,
 *     in that order. No interrupt enable (registers 2, 3 are not written, register 4 bit 0 stays 0, register 5 bit 7
 *     stays set), no calibration, no PD message. Then registers 5 and 7 are read back: 0x88 in register 5 = the UC120
 *     is alive. Afterwards registers 4, 5, 0x0D are written back: to the value read before the writes if that
 *     register read back what was written (so its reads are real) and MISO was driven, else to 0x00.
 *
 * The UC120's SPI protocol (both Windows builds decoded): a write is [(reg << 3) | 1, data]; a read sends
 * [(reg << 3)] and clocks on, data from the third byte (the second is a turnaround byte). Reads go through
 * uc120_read, which refuses the FIFOs 0x10, 0x11 and the command register 0x00; writes go through uc120_write, to
 * the registers in write_regs[] only. Every step is logged; a result line at the end.
 *
 * Runs only if gpio53-56 are all on blsp_spi10, gpio54's CFG is function 3, and the SPI device spi0.0 under
 * f9966000.spi exists, has no driver, is chip select 0, mode 0, 8-bit words and at most 5 MHz.
 */
#include <linux/bits.h>
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/spi/spi.h>

#define PFX "lumia-usbc-init: "
#define TLMM_COMPAT "qcom,msm8992-pinctrl"
#define TLMM_BASE 0xfd510000
#define TLMM_CFG_PAGE 0x1000			/* GPIO_CFGn = 0x1000 + 0x10 * n */
#define TLMM_CFG(n) (0x10 * (n))		/* offset inside the mapped page */
#define MISO_LINE 54
#define MISO_FUNC 3				/* blsp_spi10 on gpio54 */
#define PULL_MASK 0x3u				/* CFG bits 1:0 */
#define PULL_UP 0x3u
#define SPI_PARENT "f9966000.spi"
#define UC120_NODE "/soc@0/spi@f9966000/ice5lp2k@0"
#define UC120_MAX_HZ 5000000			/* ACPI and the boot DT: 5 MHz */
#define UC120_CMD 0x00				/* command / TX length: writing it sends; never touched */
#define UC120_TX_FIFO 0x10
#define UC120_RX_FIFO 0x11			/* reading it pops data */

static const struct {
	unsigned int line;
	const char *role;
	unsigned int spi_func;			/* blsp_spi10's function number on this pin; 0 = not an SPI10 pin */
} pins[] = {
	{ 53, "MOSI", 3 },
	{ 54, "MISO", 3 },
	{ 55, "CS0", 2 },
	{ 56, "CLK", 2 },
	{ 67, "blsp_spi10_cs1 (DT: gpio, unused)", 0 },
};

/* Registers read in every pass: Windows reads 1, 2, 5, 7; 4 and 0x0D to see whether they read back. */
static const u8 read_regs[] = { 0x01, 0x02, 0x04, 0x05, 0x07, 0x0d };
#define NREAD ARRAY_SIZE(read_regs)
/* The only registers ever written, and Windows' D0 entry values for them, in its order. */
static const u8 write_regs[] = { 0x04, 0x05, 0x0d };
static const u8 init_vals[] = { 0x06, 0x88, 0x02 };

static const char *const pulls[] = { "no pull", "pull down", "keeper", "pull up" };

static void __iomem *tlmm_cfg;			/* the mapped TLMM CFG page */
static u32 miso_orig;				/* gpio54's CFG as found */

static int map_and_check_pins(void)
{
	struct device_node *np;
	struct resource res = {};
	unsigned int i;
	int ok = 1, ret;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np) {
		pr_info(PFX "pins: no %s node\n", TLMM_COMPAT);
		return -ENODEV;
	}
	ret = of_address_to_resource(np, 0, &res);
	of_node_put(np);
	if (ret || res.start != TLMM_BASE || resource_size(&res) < TLMM_CFG_PAGE + 0x1000) {
		pr_info(PFX "pins: TLMM resource %pR (%d) is not the expected 0x%x region\n", &res, ret, TLMM_BASE);
		return -ENODEV;
	}
	tlmm_cfg = ioremap(res.start + TLMM_CFG_PAGE, 0x1000);
	if (!tlmm_cfg) {
		pr_info(PFX "pins: cannot map the TLMM CFG page\n");
		return -ENOMEM;
	}
	for (i = 0; i < ARRAY_SIZE(pins); i++) {
		u32 v = readl(tlmm_cfg + TLMM_CFG(pins[i].line));
		unsigned int func = (v >> 2) & 0xf;

		pr_info(PFX "pins: gpio%u (%s): CFG 0x%03x: function %u%s, %s, %u mA, output enable %s\n",
			pins[i].line, pins[i].role, v, func,
			!pins[i].spi_func ? "" : func == pins[i].spi_func ? " (blsp_spi10)" : " (NOT blsp_spi10)",
			pulls[v & 3], (((v >> 6) & 7) + 1) * 2, v & BIT(9) ? "on" : "off");
		if (pins[i].spi_func && func != pins[i].spi_func)
			ok = 0;
		if (pins[i].line == MISO_LINE)
			miso_orig = v;
	}
	if (((miso_orig >> 2) & 0xf) != MISO_FUNC)
		ok = 0;
	return ok;
}

/* gpio54's CFG: only the pull bits may differ from the value found. Returns 0 if the value read back matches. */
static int miso_cfg_set(u32 v)
{
	u32 back;

	if ((v ^ miso_orig) & ~PULL_MASK) {
		pr_info(PFX "MISO CFG 0x%03x refused: only the pull bits may change from 0x%03x\n", v, miso_orig);
		return -EINVAL;
	}
	writel(v, tlmm_cfg + TLMM_CFG(MISO_LINE));
	back = readl(tlmm_cfg + TLMM_CFG(MISO_LINE));
	pr_info(PFX "MISO (gpio54) CFG written 0x%03x (%s), reads back 0x%03x\n", v, pulls[v & 3], back);
	return back == v ? 0 : -EIO;
}

static void log_irq_lines(const char *when)
{
	static const unsigned int lines[] = { 95, 22 };
	struct device_node *np;
	struct gpio_device *gdev;
	struct gpio_chip *gc;
	unsigned int i;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np)
		return;
	gdev = gpio_device_find_by_fwnode(of_fwnode_handle(np));
	of_node_put(np);
	if (!gdev) {
		pr_info(PFX "TLMM 95/22 %s: no gpio device: not read\n", when);
		return;
	}
	gc = gpio_device_get_chip(gdev);
	for (i = 0; gc && i < ARRAY_SIZE(lines); i++) {
		struct gpio_desc *desc;

		if (lines[i] >= gc->ngpio || !gpiochip_line_is_valid(gc, lines[i]))
			continue;
		desc = gpio_device_get_desc(gdev, lines[i]);
		if (!IS_ERR(desc))
			pr_info(PFX "TLMM %u %s: level %d%s\n", lines[i], when, gpiod_get_raw_value(desc),
				lines[i] == 95 ? " (UC120 interrupt, active low)" : "");
	}
	gpio_device_put(gdev);
}

/* Find the UC120's SPI device and check it. Returns it with a reference, or NULL. */
static struct spi_device *find_uc120(void)
{
	struct device_node *np;
	struct device *dev;
	struct spi_device *spi;

	np = of_find_node_by_path(UC120_NODE);
	if (!np) {
		pr_info(PFX "no %s node\n", UC120_NODE);
		return NULL;
	}
	dev = bus_find_device_by_of_node(&spi_bus_type, np);
	of_node_put(np);
	if (!dev) {
		pr_info(PFX "no SPI device for %s: the SPI controller is not bound (lumia-usbc-spi first)\n", UC120_NODE);
		return NULL;
	}
	spi = to_spi_device(dev);
	pr_info(PFX "SPI device %s: controller parent %s, driver %s, chip select %u, mode 0x%x, %u bits, max %u Hz\n",
		dev_name(dev), spi->controller->dev.parent ? dev_name(spi->controller->dev.parent) : "-",
		dev->driver ? dev->driver->name : "none", spi_get_chipselect(spi, 0), spi->mode, spi->bits_per_word,
		spi->max_speed_hz);
	if (!spi->controller->dev.parent || strcmp(dev_name(spi->controller->dev.parent), SPI_PARENT) ||
	    dev->driver || spi_get_chipselect(spi, 0) != 0 || (spi->mode & (SPI_CPOL | SPI_CPHA)) ||
	    spi->bits_per_word != 8 || !spi->max_speed_hz || spi->max_speed_hz > UC120_MAX_HZ) {
		pr_info(PFX "the SPI device is not as expected (controller %s, no driver, CS 0, mode 0, 8 bits, <= %u Hz)\n",
			SPI_PARENT, UC120_MAX_HZ);
		put_device(dev);
		return NULL;
	}
	return spi;
}

/* One register read: data in *val, the turnaround byte in *ta. */
static int uc120_read(struct spi_device *spi, u8 reg, u8 *val, u8 *ta)
{
	u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };
	int ret;

	if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO || (cmd & 1)) {
		pr_info(PFX "read of register 0x%02x refused\n", reg);
		return -EINVAL;
	}
	ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));
	*ta = rx[0];
	*val = rx[1];
	return ret;
}

/* One register write, to write_regs[idx] only. */
static int uc120_write(struct spi_device *spi, unsigned int idx, u8 val)
{
	u8 tx[2], dummy;
	int ret;

	if (idx >= ARRAY_SIZE(write_regs)) {
		pr_info(PFX "write %u refused\n", idx);
		return -EINVAL;
	}
	tx[0] = (write_regs[idx] << 3) | 1;
	tx[1] = val;
	ret = spi_write_then_read(spi, tx, sizeof(tx), &dummy, 0);
	pr_info(PFX "write: register 0x%02x = 0x%02x (bytes 0x%02x 0x%02x), ret %d\n", write_regs[idx], val, tx[0],
		tx[1], ret);
	return ret;
}

/* One pass over read_regs[]. Returns the first error, 0 if all reads worked. */
static int read_pass(struct spi_device *spi, const char *name, u8 *val)
{
	unsigned int i;
	int bad = 0;

	for (i = 0; i < NREAD; i++) {
		u8 ta = 0;
		int ret = uc120_read(spi, read_regs[i], &val[i], &ta);

		pr_info(PFX "%s: register 0x%02x: value 0x%02x, turnaround byte 0x%02x, ret %d\n", name, read_regs[i],
			val[i], ta, ret);
		if (ret && !bad)
			bad = ret;
	}
	return bad;
}

static unsigned int rd_index(u8 reg)
{
	unsigned int i;

	for (i = 0; i < NREAD; i++)
		if (read_regs[i] == reg)
			return i;
	return 0;
}

static void decode(const char *name, const u8 *val)
{
	static const char *const rp[] = { "none", "default USB", "1.5 A", "3.0 A" };
	u8 r1 = val[rd_index(0x01)], r2 = val[rd_index(0x02)], r5 = val[rd_index(0x05)], r7 = val[rd_index(0x07)];

	pr_info(PFX "%s decoded (USBC-DESIGN.md, interpretations): reg1 status code %u, length %u; reg2 interrupts: TX done %u, RX %u, CC event %u, Rp change %u; reg5 0x%02x (bit 7 %u, bit 6 VBUS %u, bit 5 %u, bit 2 %u, bit 0 %u); reg7 orientation %s, partner Rp %s\n",
		name, r1 >> 5, r1 & 0x1f, r2 & 1, (r2 >> 1) & 1, (r2 >> 2) & 0xf, r2 >> 6, r5, r5 >> 7, (r5 >> 6) & 1,
		(r5 >> 5) & 1, (r5 >> 2) & 1, r5 & 1, r7 & BIT(6) ? "CC2" : "CC1", rp[(r7 >> 4) & 3]);
}

static void hex6(char *buf, size_t len, const u8 *v)
{
	snprintf(buf, len, "%02x %02x %02x %02x %02x %02x", v[0], v[1], v[2], v[3], v[4], v[5]);
}

static int __init usbc_init_init(void)
{
	struct spi_device *spi;
	u8 found[NREAD] = { 0 }, up[NREAD] = { 0 }, after[NREAD] = { 0 }, later[NREAD] = { 0 }, rest[NREAD] = { 0 };
	char s1[24], s2[24], s3[24], s4[24];
	bool driven, alive, pull_restored;
	int pins_ok, err = 0, ret;
	unsigned int i, ff = 0;
	u32 pullup;

	BUILD_BUG_ON(NREAD != 6 || ARRAY_SIZE(write_regs) != ARRAY_SIZE(init_vals));
	pins_ok = map_and_check_pins();
	log_irq_lines("before");
	if (pins_ok != 1) {
		pr_info(PFX "done: result: SKIPPED (%s)\n", pins_ok < 0 ? "pins not read" :
			"gpio53-56 are not all on blsp_spi10");
		if (tlmm_cfg)
			iounmap(tlmm_cfg);
		return 0;
	}
	spi = find_uc120();
	if (!spi) {
		pr_info(PFX "done: result: SKIPPED (no usable SPI device)\n");
		iounmap(tlmm_cfg);
		return 0;
	}

	/* Pass 1: MISO pull as found (as lumia-usbc-read read it). */
	ret = read_pass(spi, "pull as found", found);
	if (ret) {
		pr_info(PFX "done: result: ERROR %d (reads failed before anything was written)\n", ret);
		goto out;
	}

	/* Pass 2: MISO pull-up. */
	pullup = (miso_orig & ~PULL_MASK) | PULL_UP;
	if (pullup != miso_orig && miso_cfg_set(pullup)) {
		miso_cfg_set(miso_orig);
		pr_info(PFX "done: result: ERROR (the MISO pull-up did not take; nothing written to the UC120)\n");
		goto out;
	}
	udelay(50);
	err = read_pass(spi, "pull-up", up);
	log_irq_lines("after the pull-up");
	if (err) {
		pull_restored = pullup == miso_orig || !miso_cfg_set(miso_orig);
		pr_info(PFX "done: result: ERROR %d (reads with the pull-up failed; nothing written to the UC120)%s\n", err,
			pull_restored ? "" : "; MISO PULL NOT RESTORED");
		goto out;
	}
	for (i = 0; i < NREAD; i++)
		ff += up[i] == 0xff;
	driven = ff != NREAD;
	pr_info(PFX "pull-up reads: %s\n", driven ? "not all 0xFF: MISO is driven by the UC120" :
		"all 0xFF: MISO floats (the UC120 does not drive it)");
	decode("pull-up", up);

	/* Windows' D0 entry: registers 4, 5, 0x0D, in its order. */
	for (i = 0; i < ARRAY_SIZE(write_regs); i++) {
		ret = uc120_write(spi, i, init_vals[i]);
		if (ret && !err)
			err = ret;
	}
	ret = read_pass(spi, "after the init writes", after);
	if (ret && !err)
		err = ret;
	msleep(100);
	ret = read_pass(spi, "100 ms later", later);
	if (ret && !err)
		err = ret;
	log_irq_lines("after the init writes");
	decode("after the init writes", after);
	decode("100 ms later", later);
	alive = after[rd_index(0x05)] == 0x88;

	/* Undo: each written register back to its value before the writes if its reads are real, else 0x00. */
	for (i = 0; i < ARRAY_SIZE(write_regs); i++) {
		unsigned int r = rd_index(write_regs[i]);
		bool real = driven && after[r] == init_vals[i];
		u8 v = real ? up[r] : 0x00;

		pr_info(PFX "restore register 0x%02x: %s -> 0x%02x\n", write_regs[i],
			real ? "reads back what was written: value before the writes" : "reads not real: 0x00", v);
		ret = uc120_write(spi, i, v);
		if (ret && !err)
			err = ret;
	}
	ret = read_pass(spi, "after the restore", rest);
	if (ret && !err)
		err = ret;

	/* MISO pull back as found. */
	pull_restored = pullup == miso_orig || !miso_cfg_set(miso_orig);
	log_irq_lines("after");

	hex6(s1, sizeof(s1), up);
	hex6(s2, sizeof(s2), after);
	hex6(s3, sizeof(s3), later);
	hex6(s4, sizeof(s4), rest);
	pr_info(PFX "summary (regs 01 02 04 05 07 0d): pull-up %s; after init %s; 100 ms later %s; after restore %s; MISO pull restored: %s\n",
		s1, s2, s3, s4, pull_restored ? "yes" : "NO");
	if (err)
		pr_info(PFX "done: result: ERROR %d (a transfer failed; see the lines above)%s\n", err,
			pull_restored ? "" : "; MISO PULL NOT RESTORED");
	else if (alive)
		pr_info(PFX "done: result: ALIVE: reg5 reads back 0x88 after the init writes; reg7 0x%02x, 100 ms later 0x%02x%s\n",
			after[rd_index(0x07)], later[rd_index(0x07)], pull_restored ? "" : "; MISO PULL NOT RESTORED");
	else if (!driven)
		pr_info(PFX "done: result: NO ANSWER: MISO not driven (all 0xFF with the pull-up), reg5 0x%02x after writing 0x88%s\n",
			after[rd_index(0x05)], pull_restored ? "" : "; MISO PULL NOT RESTORED");
	else
		pr_info(PFX "done: result: DRIVEN, NO READ-BACK: MISO is driven (not all 0xFF with the pull-up) but reg5 reads 0x%02x after writing 0x88%s\n",
			after[rd_index(0x05)], pull_restored ? "" : "; MISO PULL NOT RESTORED");
out:
	put_device(&spi->dev);
	iounmap(tlmm_cfg);
	return 0;
}

static void __exit usbc_init_exit(void)
{
}

module_init(usbc_init_init);
module_exit(usbc_init_exit);
MODULE_DESCRIPTION("Lumia 950: UC120 USB-C PHY answer test over SPI10 (MISO pull-up, Windows' D0 init writes, undone)");
MODULE_LICENSE("GPL");

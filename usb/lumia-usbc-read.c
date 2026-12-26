// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-usbc-read: the first read from the UC120 (Lattice iCE5LP-2K USB-C / PD PHY) over SPI10. Read-only. USB plan,
 * the step after lumia-usbc-spi bound the SPI controller without DMA. lumia-usbc-probe loads it once on a
 * usbcread.flag boot, after lumia-usbc-spi, and unloads it again.
 *
 * The UC120's SPI protocol, from Windows' ice5lp_2k.sys (Microsoft's ARM32 original and the WOA ARM64 rewrite, both
 * decoded; USBC-DESIGN.md): a write is [(reg << 3) | 1, data...]; a read sends [(reg << 3)] and clocks on, and the
 * data comes back from the third byte (the second is a turnaround byte). spi_write_then_read with a 1-byte command
 * and a 2-byte receive buffer clocks exactly that: rx[0] = turnaround, rx[1] = the register.
 *
 * What it does, once:
 *  1. reads the TLMM CFG register of gpio53-56 and 67 (TLMM + 0x1000 + 0x10 * n; the same registers the GPIO
 *     driver's get_direction reads) through a mapping of that one page, and decodes the pin function. SPI10 is
 *     gpio53 MOSI, 54 MISO, 55 CS0, 56 CLK (pinctrl-msm8994.c; 55/56 are also blsp_i2c10 SDA/SCL). On the MSM8992
 *     SPI10 is function 2 on all four (Windows' PEP; the pins-and-clock test 2026-12-26: on function 3, which the
 *     kernel's msm8994 table calls blsp_spi10 on 53/54, every read was 0x00). talkman-usbc.dtb sets 53/54 to
 *     function 2 (named pci_e0 in that table) and 55/56 to blsp_spi10; the older DTBs leave 53/54 on 3.
 *  2. logs TLMM 95 (the UC120 interrupt, active low: Windows wires it so) and TLMM 22: level, through the GPIO
 *     driver on unrequested descriptors.
 *  3. only if all four SPI10 pins are on function 2, and the SPI device spi0.0 under f9966000.spi exists, has no
 *     driver, is chip select 0, mode 0, 8-bit words and at most 5 MHz: reads registers 1, 2, 5 and 7, twice each.
 *     These are the registers Windows reads; none is a FIFO (0x11, the receive FIFO, is never read). Nothing is
 *     written to the UC120: every command byte has bit 0 clear.
 *  4. logs TLMM 95 and 22 again and a result line.
 */
#include <linux/bits.h>
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/spi/spi.h>

#define PFX "lumia-usbc-read: "
#define TLMM_COMPAT "qcom,msm8992-pinctrl"
#define TLMM_BASE 0xfd510000
#define TLMM_CFG_PAGE 0x1000			/* GPIO_CFGn = 0x1000 + 0x10 * n */
#define TLMM_CFG(n) (0x10 * (n))		/* offset inside the mapped page */
#define SPI_PARENT "f9966000.spi"
#define UC120_NODE "/soc@0/spi@f9966000/ice5lp2k@0"
#define UC120_MAX_HZ 5000000			/* ACPI and the boot DT: 5 MHz */
#define UC120_RX_FIFO 0x11			/* reading it pops data: never read here */

static const struct {
	unsigned int line;
	const char *role;
	unsigned int spi_func;			/* SPI10's function number on this pin; 0 = not an SPI10 pin */
} pins[] = {
	{ 53, "MOSI", 2 },
	{ 54, "MISO", 2 },
	{ 55, "CS0", 2 },
	{ 56, "CLK", 2 },
	{ 67, "blsp_spi10_cs1 (DT: gpio, unused)", 0 },
};

/* The registers Windows' driver reads (USBC-DESIGN.md). */
static const u8 regs[] = { 0x01, 0x02, 0x05, 0x07 };

static const char *const pulls[] = { "no pull", "pull down", "keeper", "pull up" };

/* Read and decode the pins' CFG registers. Returns 1 if gpio53-56 are all on SPI10 (function 2), 0 if not,
 * < 0 if unread. */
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

		pr_info(PFX "pins: gpio%u (%s): CFG 0x%03x: function %u%s, %s, %u mA, output enable %s\n",
			pins[i].line, pins[i].role, v, func,
			!pins[i].spi_func ? "" : func == pins[i].spi_func ? " (SPI10)" : " (NOT SPI10)",
			pulls[v & 3], (((v >> 6) & 7) + 1) * 2, v & BIT(9) ? "on" : "off");
		if (pins[i].spi_func && func != pins[i].spi_func)
			ok = 0;
	}
	iounmap(cfg);
	return ok;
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

static int read_regs(struct spi_device *spi, u8 *val)
{
	unsigned int pass, i;
	int bad = 0;

	for (pass = 1; pass <= 2; pass++) {
		for (i = 0; i < ARRAY_SIZE(regs); i++) {
			u8 cmd = regs[i] << 3, rx[2] = { 0xa5, 0xa5 };
			int ret;

			/* Never a write (bit 0) and never the receive FIFO. */
			if (regs[i] > 0x1f || regs[i] == UC120_RX_FIFO || (cmd & 1)) {
				pr_info(PFX "register 0x%02x refused\n", regs[i]);
				return -EINVAL;
			}
			ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));
			pr_info(PFX "read %u: register 0x%02x (command 0x%02x): value 0x%02x, turnaround byte 0x%02x, ret %d\n",
				pass, regs[i], cmd, rx[1], rx[0], ret);
			if (ret) {
				bad = ret;
				continue;
			}
			if (pass == 1)
				val[i] = rx[1];
			else if (val[i] != rx[1])
				pr_info(PFX "register 0x%02x changed between reads: 0x%02x -> 0x%02x\n", regs[i], val[i],
					rx[1]);
		}
	}
	return bad;
}

static void decode(const u8 *val)
{
	static const char *const rp[] = { "none", "default USB", "1.5 A", "3.0 A" };
	u8 r1 = val[0], r2 = val[1], r5 = val[2], r7 = val[3];

	pr_info(PFX "decoded (USBC-DESIGN.md, interpretations): reg1 status code %u, length %u; reg2 interrupts: TX done %u, RX %u, CC event %u, Rp change %u; reg5 0x%02x (bit 7 %u, bit 6 VBUS %u, bit 5 %u, bit 2 %u, bit 0 %u); reg7 orientation %s, partner Rp %s\n",
		r1 >> 5, r1 & 0x1f, r2 & 1, (r2 >> 1) & 1, (r2 >> 2) & 0xf, r2 >> 6, r5, r5 >> 7, (r5 >> 6) & 1,
		(r5 >> 5) & 1, (r5 >> 2) & 1, r5 & 1, r7 & BIT(6) ? "CC2" : "CC1", rp[(r7 >> 4) & 3]);
}

static int __init usbc_read_init(void)
{
	struct spi_device *spi;
	u8 val[ARRAY_SIZE(regs)] = { 0 };
	int pins_ok, ret;
	unsigned int i, zero = 0, ff = 0;

	pins_ok = check_pins();
	log_irq_lines("before");
	if (pins_ok != 1) {
		pr_info(PFX "done: result: READS SKIPPED (%s)\n", pins_ok < 0 ? "pins not read" :
			"gpio53-56 are not all on function 2 (SPI10): talkman-usbc.dtb sets them");
		return 0;
	}
	spi = find_uc120();
	if (!spi) {
		pr_info(PFX "done: result: READS SKIPPED (no usable SPI device)\n");
		return 0;
	}
	ret = read_regs(spi, val);
	put_device(&spi->dev);
	log_irq_lines("after");
	if (ret) {
		pr_info(PFX "done: result: READ ERROR %d\n", ret);
		return 0;
	}
	for (i = 0; i < ARRAY_SIZE(regs); i++) {
		zero += val[i] == 0x00;
		ff += val[i] == 0xff;
	}
	decode(val);
	pr_info(PFX "done: result: %s: reg1 0x%02x reg2 0x%02x reg5 0x%02x reg7 0x%02x\n",
		zero == ARRAY_SIZE(regs) ? "NO ANSWER (all 0x00)" : ff == ARRAY_SIZE(regs) ? "NO ANSWER (all 0xFF)" :
		"ANSWERS", val[0], val[1], val[2], val[3]);
	return 0;
}

static void __exit usbc_read_exit(void)
{
}

module_init(usbc_read_init);
module_exit(usbc_read_exit);
MODULE_DESCRIPTION("Lumia 950: first read-only register read from the UC120 USB-C PHY over SPI10");
MODULE_LICENSE("GPL");

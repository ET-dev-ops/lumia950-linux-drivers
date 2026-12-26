// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-usbc-spi: let spi-qup bind the UC120's SPI controller (BLSP2 QUP, SPI10, 0xf9966000) without DMA. USB plan,
 * the step after the read-only probe. lumia-usbc-probe loads it once on a usbcspi.flag boot and unloads it again.
 *
 * Why the controller has no driver: its DT node names the BLSP2 BAM (f9944000) in "dmas", and both BLSP BAMs fail to
 * probe on this phone ("probe with driver bam-dma-engine failed with error -22" at 0.5 s). With a bam_clk in the DT
 * the 7.3.8 bam_dma driver takes the number of execution environments from BAM_REVISION, which reads 0 here, and
 * never reads the DT's qcom,num-ees. So spi-qup's dma_request_chan() returns -EPROBE_DEFER on every try and the
 * controller stays deferred ("deferred probe pending: (reason unknown)" at 27.6 s). Without "dmas",
 * dma_request_chan() returns -ENODEV and spi-qup moves data through its FIFOs (PIO), as the I2C controllers already
 * do (scripts/patch-dtb-i2c-pio.py took "dmas" off theirs in the DTB).
 *
 * What it does, once:
 *  1. checks the node (SPI_NODE, qcom,spi-qup-v2.2.1, available), its platform device (present, no driver bound) and
 *     the DMA controller its "dmas" names (no driver bound). If any check fails it changes nothing.
 *  2. logs TLMM 53-56 and 67, the SPI10 pins: direction and level, read through the GPIO driver on unrequested
 *     descriptors (one CTL and one IO register read each), as lumia-usbcprobe's tlmm part does.
 *  3. removes "dmas" and "dma-names" from the node in the live device tree (of_remove_property). The DTB on disk is
 *     not touched: the next boot is as before.
 *  4. device_attach(): spi-qup probes. Its probe resets and sets up the QUP (registers inside 0xf9966000 only),
 *     enables its core and interface clocks, requests its interrupt and registers the SPI bus. The bus adds the DT's
 *     UC120 node as an SPI device and deasserts its chip select (a QUP register). Nothing is sent on the bus: no
 *     driver matches the device ("lattice,ice40-fpga-mgr": CONFIG_FPGA_MGR_ICE40_SPI is not set, spidev does not
 *     list it), and this module makes no SPI call. The pins get the node's "default" pin state, which the driver
 *     core already applies on every boot before spi-qup defers (the deferral comes from the driver's own probe,
 *     which runs after the driver core has set the pins).
 *  5. logs the result: the driver, the SPI bus and its devices, and the pins again.
 */
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>

#define PFX "lumia-usbc-spi: "
#define SPI_NODE "/soc@0/spi@f9966000"
#define SPI_COMPAT "qcom,spi-qup-v2.2.1"

/*
 * SPI10's pins. The msm8994 pin driver lists gpio53-56 for blsp_spi10 and gpio67 for blsp_spi10_cs1; the usual
 * Qualcomm order is MOSI, MISO, CS_N, CLK. The boot DT muxes 53-55 to blsp_spi10 and 67 to plain GPIO (its
 * "cs-pins"), not 56. Windows' ACPI puts the UC120 on chip select 0.
 */
static const struct {
	unsigned int line;
	const char *role;
} spi_pins[] = {
	{ 53, "blsp_spi10 pin 1 (MOSI in the usual order)" },
	{ 54, "blsp_spi10 pin 2 (MISO)" },
	{ 55, "blsp_spi10 pin 3 (CS0)" },
	{ 56, "blsp_spi10 pin 4 (CLK); not in the DT's pin state" },
	{ 67, "blsp_spi10_cs1; the DT's cs-pins, function gpio" },
};

static void log_pins(const char *when)
{
	struct device_node *np;
	struct gpio_device *gdev;
	struct gpio_chip *gc;
	unsigned int i;

	np = of_find_compatible_node(NULL, NULL, "qcom,msm8992-pinctrl");
	if (!np) {
		pr_info(PFX "pins %s: no qcom,msm8992-pinctrl node: not read\n", when);
		return;
	}
	gdev = gpio_device_find_by_fwnode(of_fwnode_handle(np));
	of_node_put(np);
	if (!gdev) {
		pr_info(PFX "pins %s: no gpio device for the TLMM: not read\n", when);
		return;
	}
	gc = gpio_device_get_chip(gdev);
	if (!gc) {
		pr_info(PFX "pins %s: the TLMM gpio device has no chip: not read\n", when);
		gpio_device_put(gdev);
		return;
	}
	for (i = 0; i < ARRAY_SIZE(spi_pins); i++) {
		unsigned int line = spi_pins[i].line;
		struct gpio_desc *desc;
		int dir, v;

		if (line >= gc->ngpio || !gpiochip_line_is_valid(gc, line)) {
			pr_info(PFX "pins %s: gpio%u: not a valid line: not read\n", when, line);
			continue;
		}
		desc = gpio_device_get_desc(gdev, line);
		if (IS_ERR(desc)) {
			pr_info(PFX "pins %s: gpio%u: no descriptor: %ld\n", when, line, PTR_ERR(desc));
			continue;
		}
		dir = gpiod_get_direction(desc);
		v = gpiod_get_raw_value(desc);
		pr_info(PFX "pins %s: gpio%u (%s): output enable %s, level %d\n", when, line, spi_pins[i].role,
			dir == GPIO_LINE_DIRECTION_OUT ? "on" : dir == GPIO_LINE_DIRECTION_IN ? "off" : "?", v);
	}
	gpio_device_put(gdev);
}

static int show_dev(struct device *dev, void *data)
{
	int depth = *(int *)data, next = depth + 1;

	pr_info(PFX "  %*s%s: %s %s, driver %s\n", depth * 2, "", dev_name(dev),
		dev->bus ? "bus" : dev->class ? "class" : "type",
		dev->bus ? dev->bus->name : dev->class ? dev->class->name : "-",
		dev->driver ? dev->driver->name : "none");
	if (depth < 2)
		device_for_each_child(dev, &next, show_dev);
	return 0;
}

/* Remove one property from the live tree. Returns 1 if removed, 0 if absent, < 0 on error. */
static int drop_prop(struct device_node *np, const char *name)
{
	struct property *pp = of_find_property(np, name, NULL);
	int ret;

	if (!pp) {
		pr_info(PFX "  %s: not in the node\n", name);
		return 0;
	}
	ret = of_remove_property(np, pp);
	pr_info(PFX "  %s: %s (%d)\n", name, ret ? "NOT removed" : "removed from the live tree", ret);
	return ret ? ret : 1;
}

static int bind_spi(void)
{
	struct device_node *np, *dnp;
	struct platform_device *pdev, *dpdev;
	int ret, depth = 0;

	np = of_find_node_by_path(SPI_NODE);
	if (!np) {
		pr_info(PFX "no %s node: nothing changed\n", SPI_NODE);
		return -ENODEV;
	}
	if (!of_device_is_compatible(np, SPI_COMPAT) || !of_device_is_available(np)) {
		pr_info(PFX "%pOF is not an available %s: nothing changed\n", np, SPI_COMPAT);
		of_node_put(np);
		return -ENODEV;
	}
	pdev = of_find_device_by_node(np);
	if (!pdev) {
		pr_info(PFX "no platform device for %pOF: nothing changed\n", np);
		of_node_put(np);
		return -ENODEV;
	}
	if (pdev->dev.driver) {
		pr_info(PFX "%s is already bound to %s: nothing changed\n", dev_name(&pdev->dev), pdev->dev.driver->name);
		ret = 0;
		goto out;
	}
	pr_info(PFX "%s: no driver bound\n", dev_name(&pdev->dev));

	dnp = of_parse_phandle(np, "dmas", 0);
	if (dnp) {
		dpdev = of_find_device_by_node(dnp);
		pr_info(PFX "its DMA controller %pOF: %s\n", dnp, !dpdev ? "no device" :
			dpdev->dev.driver ? dpdev->dev.driver->name : "no driver bound");
		if (dpdev && dpdev->dev.driver) {
			pr_info(PFX "the DMA controller is bound, so the deferral is not the DMA's: nothing changed\n");
			put_device(&dpdev->dev);
			of_node_put(dnp);
			ret = -EBUSY;
			goto out;
		}
		if (dpdev)
			put_device(&dpdev->dev);
		of_node_put(dnp);
	} else {
		pr_info(PFX "%pOF names no DMA controller\n", np);
	}

	log_pins("before");

	pr_info(PFX "removing the node's DMA properties:\n");
	ret = drop_prop(np, "dmas");
	if (ret < 0)
		goto out;
	ret = drop_prop(np, "dma-names");
	if (ret < 0)
		goto out;

	ret = device_attach(&pdev->dev);
	pr_info(PFX "device_attach(%s): %d, driver now %s\n", dev_name(&pdev->dev), ret,
		pdev->dev.driver ? pdev->dev.driver->name : "none");
	pr_info(PFX "%s and its children:\n", dev_name(&pdev->dev));
	show_dev(&pdev->dev, &depth);

	log_pins("after");
	ret = pdev->dev.driver ? 0 : -EPROBE_DEFER;
out:
	put_device(&pdev->dev);
	of_node_put(np);
	return ret;
}

static int __init usbc_spi_init(void)
{
	int ret = bind_spi();

	pr_info(PFX "done (%d): %s\n", ret, ret ? "SPI controller NOT bound" : "SPI controller bound");
	return 0;
}

static void __exit usbc_spi_exit(void)
{
}

module_init(usbc_spi_init);
module_exit(usbc_spi_exit);
MODULE_DESCRIPTION("Lumia 950: bind the UC120's SPI controller (spi-qup) without the BAM DMA that never probes");
MODULE_LICENSE("GPL");

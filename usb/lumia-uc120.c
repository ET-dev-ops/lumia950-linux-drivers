// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-uc120: USB-C port driver for the Lumia 950's UC120 (a Lattice iCE5LP-2K running Microsoft's USB-C / PD PHY,
 * on BLSP2 SPI10), core part: cable attach and detach, the plug's orientation and the partner's current, reported to
 * the USB Type-C class (/sys/class/typec). USBC-DESIGN.md "Driver core design".
 *
 * What the phone showed (lumia-usbc-cable and lumia-usbc-vbus, 2026-12-27): the UC120 runs its own CC state machine;
 * register 7 bits 0-3 are its attach state (0 unattached, 1 partner seen, 2 attached), bit 6 the orientation (CC2),
 * bits 4-5 the partner's Rp (1 default USB, 2 1.5 A, 3 3.0 A). It only leaves "attached" when the host clears the
 * VBUS bit (register 5 bit 6; Windows writes it from the PMIC's VBUS interrupts) and only attaches again when the host
 * sets it; each attach then raises CC event 5 (register 2 = 0x14) and pulls TLMM 95 low until register 2 is cleared
 * (write 1 to clear). There is no detach event: VBUS going away is the detach.
 *
 * So the driver: mirrors the "usb" power supply's online into the VBUS bit (on the supply's change notification, and
 * on a 1 s poll as a safety net while external power is present: on battery nothing can attach to a sink-only port,
 * so the phone is not woken every second), takes TLMM 95's falling edge as its interrupt (only if TLMM 95 is already
 * a GPIO input, so requesting it changes nothing; otherwise the poll finds the attach), clears register 2's bits
 * after logging them, and registers a partner when the UC120 says attached with VBUS present, and unregisters it
 * when VBUS goes away. Tested on the phone 2026-12-27 (lumia-usbc-probe mode uc120: WORKING).
 * The port is a sink / device (UFP) port for now: no role swaps, no 5 V out, no PD messages.
 *
 * Writes: only the two kinds the VBUS-mirror test ran on the phone: register 5 with only bit 6 changed from the
 * value just read, and register 2 with exactly the bits just read. uc120_write refuses anything else; uc120_read
 * refuses the command register 0x00, the FIFOs 0x10/0x11 and the calibration registers 0x12-0x1B.
 * Binding: no of_match (nothing binds by itself); lumia-usbnet starts lumia-uc120 (the script) at boot, which binds
 * spi0.0 through sysfs (the device's override, then bind), unless D:\linux\nouc120.flag or a USB-C test runs.
 */
#include <linux/bits.h>
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/interrupt.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/power_supply.h>
#include <linux/spi/spi.h>
#include <linux/usb/typec.h>
#include <linux/workqueue.h>

#define TLMM_COMPAT "qcom,msm8992-pinctrl"
#define TLMM_BASE 0xfd510000
#define TLMM_CFG_PAGE 0x1000			/* GPIO_CFGn = 0x1000 + 0x10 * n */
#define TLMM_CFG(n) (0x10 * (n))		/* offset inside the mapped page */
#define TLMM_FUNC(v) (((v) >> 2) & 0xf)
#define TLMM_OE BIT(9)
#define SPI_PARENT "f9966000.spi"
#define UC120_NODE "/soc@0/spi@f9966000/ice5lp2k@0"
#define UC120_MAX_HZ 5000000			/* ACPI and the boot DT: 5 MHz */
#define UC120_CMD 0x00				/* command / TX length: writing it sends */
#define UC120_INT_STATUS 0x02			/* interrupt status: write 1 to clear */
#define UC120_CTRL_B 0x05			/* bit 6: VBUS present, written by the host */
#define UC120_CC_STATUS 0x07
#define UC120_TX_FIFO 0x10
#define UC120_RX_FIFO 0x11			/* reading it pops data */
#define UC120_CAL_FIRST 0x12			/* 0x12-0x1B: calibration (Windows only writes them) */
#define UC120_CAL_LAST 0x1b
#define VBUS_BIT BIT(6)
#define CC_CC2 BIT(6)
#define CC_RP(v) (((v) >> 4) & 3)
#define CC_STATE(v) ((v) & 0xf)
#define CC_ATTACHED 2
#define INT_CC_EVENT(v) (((v) >> 2) & 0xf)
#define IRQ_LINE 95
#define POLL_MS 1000
#define RP_STABLE 3				/* syncs in a row a new Rp must be seen on */
#define CLEAR_ROUNDS 4
#define CLEAR_FAILS 3

struct uc120 {
	struct spi_device *spi;
	struct device *dev;
	struct mutex lock;
	struct typec_port *port;
	struct typec_partner *partner;
	struct power_supply *usb_psy;
	struct notifier_block psy_nb;
	struct work_struct sync_work;
	struct delayed_work poll_work;
	int irq;
	bool vbus_broken, clear_broken;
	unsigned int clear_fails;
	u8 last_st;				/* last event logged once clears have stopped */
	u8 rp, rp_new;				/* reported Rp; candidate new Rp */
	unsigned int rp_seen;
	unsigned long n_irq, n_vbus_writes, n_clears, n_attach, n_detach;
};

static const char *const rp_names[] = { "none", "default USB", "1.5 A", "3.0 A" };
static const char *const cc_events[] = { "none", "detach", "source attach (partner 1, PD on)",
	"source attach (partner 3, PD on)", "detach", "sink attach", "audio accessory?", "debug accessory?",
	"sink attach (PD on)" };

/* ---- core: the register access and the sync logic (also built by the PC simulation) ---- */

/* One register read: never a write, a FIFO, the command or a calibration register. */
static int uc120_read(struct uc120 *uc, u8 reg, u8 *val)
{
	u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };
	int ret;

	if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO ||
	    (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST) || (cmd & 1))
		return -EINVAL;
	ret = spi_write_then_read(uc->spi, &cmd, 1, rx, sizeof(rx));
	if (!ret)
		*val = rx[1];
	return ret;
}

/*
 * The only writes: register 5 with only bit 6 changed from `was` (the value just read), or register 2 with exactly
 * the bits just read (`was`, not 0: write 1 to clear).
 */
static int uc120_write(struct uc120 *uc, u8 reg, u8 val, u8 was)
{
	u8 tx[2], dummy;

	if (!((reg == UC120_CTRL_B && (val ^ was) == VBUS_BIT) || (reg == UC120_INT_STATUS && val && val == was)))
		return -EINVAL;
	tx[0] = (reg << 3) | 1;
	tx[1] = val;
	return spi_write_then_read(uc->spi, tx, sizeof(tx), &dummy, 0);
}

static int usb_online(struct uc120 *uc)
{
	union power_supply_propval v = {};

	if (power_supply_get_property(uc->usb_psy, POWER_SUPPLY_PROP_ONLINE, &v))
		return -1;
	return !!v.intval;
}

static enum typec_pwr_opmode rp_opmode(u8 rp)
{
	return rp == 3 ? TYPEC_PWR_MODE_3_0A : rp == 2 ? TYPEC_PWR_MODE_1_5A : TYPEC_PWR_MODE_USB;
}

static void uc120_detach(struct uc120 *uc, const char *why)
{
	typec_unregister_partner(uc->partner);
	uc->partner = NULL;
	typec_set_orientation(uc->port, TYPEC_ORIENTATION_NONE);
	typec_set_pwr_opmode(uc->port, TYPEC_PWR_MODE_USB);
	uc->n_detach++;
	dev_info(uc->dev, "detach (%s): VBUS gone; %lu attaches, %lu detaches, %lu interrupts, %lu VBUS writes, %lu event clears\n",
		 why, uc->n_attach, uc->n_detach, uc->n_irq, uc->n_vbus_writes, uc->n_clears);
}

static void uc120_attach(struct uc120 *uc, u8 cc, const char *why)
{
	struct typec_partner_desc desc = { .usb_pd = 0, .accessory = TYPEC_ACCESSORY_NONE };
	struct typec_partner *p;

	uc->rp = CC_RP(cc);
	uc->rp_seen = 0;
	typec_set_pwr_role(uc->port, TYPEC_SINK);
	typec_set_data_role(uc->port, TYPEC_DEVICE);
	typec_set_orientation(uc->port, cc & CC_CC2 ? TYPEC_ORIENTATION_REVERSE : TYPEC_ORIENTATION_NORMAL);
	typec_set_pwr_opmode(uc->port, rp_opmode(uc->rp));
	p = typec_register_partner(uc->port, &desc);
	if (IS_ERR(p)) {
		dev_info(uc->dev, "attach (%s): reg7 0x%02x, but the partner was not registered (%ld)\n", why, cc,
			 PTR_ERR(p));
		return;
	}
	uc->partner = p;
	uc->n_attach++;
	dev_info(uc->dev, "attach (%s): reg7 0x%02x: we are the sink, orientation %s, partner Rp %s\n", why, cc,
		 cc & CC_CC2 ? "reverse (CC2)" : "normal (CC1)", rp_names[uc->rp]);
}

/* One pass: VBUS mirror, detach on VBUS off, CC events, attach and Rp. Called with uc->lock held. */
static void uc120_sync(struct uc120 *uc, const char *why)
{
	int online = usb_online(uc);
	unsigned int round;
	u8 v, st, back, cc;

	/* VBUS mirror: register 5 bit 6 = the usb supply's online (Windows' VBUS write). */
	if (online >= 0 && !uc->vbus_broken && !uc120_read(uc, UC120_CTRL_B, &v) && !!(v & VBUS_BIT) != online) {
		u8 want = v ^ VBUS_BIT;
		int ret = uc120_write(uc, UC120_CTRL_B, want, v);

		back = 0;
		if (!ret)
			ret = uc120_read(uc, UC120_CTRL_B, &back);
		uc->n_vbus_writes++;
		if (ret || back != want) {
			dev_info(uc->dev, "VBUS write (%s): reg5 0x%02x -> 0x%02x did not take (ret %d, reads 0x%02x): no more VBUS writes\n",
				 why, v, want, ret, back);
			uc->vbus_broken = true;
		} else {
			dev_info(uc->dev, "VBUS %s (%s): reg5 0x%02x -> 0x%02x\n", online ? "on" : "off", why, v, want);
		}
	}
	if (online == 0 && uc->partner)
		uc120_detach(uc, why);
	/* CC events: log, then clear exactly the bits read (write 1 to clear). */
	for (round = 0; round < CLEAR_ROUNDS && !uc120_read(uc, UC120_INT_STATUS, &st) && st; round++) {
		unsigned int code = INT_CC_EVENT(st);
		int ret;

		if (uc->clear_broken && st == uc->last_st)
			break;
		dev_info(uc->dev, "event (%s): reg2 0x%02x: CC event %u (%s)%s%s%s\n", why, st, code,
			 code < ARRAY_SIZE(cc_events) ? cc_events[code] : "unknown", st & BIT(0) ? ", TX done" : "",
			 st & BIT(1) ? ", RX" : "", st >> 6 ? ", Rp change" : "");
		if (uc->clear_broken) {
			uc->last_st = st;
			break;
		}
		back = st;
		ret = uc120_write(uc, UC120_INT_STATUS, st, st);
		if (!ret)
			ret = uc120_read(uc, UC120_INT_STATUS, &back);
		uc->n_clears++;
		if (!ret && !(back & st)) {
			uc->clear_fails = 0;
			continue;
		}
		dev_info(uc->dev, "event clear (%s): reg2 0x%02x written back, reads 0x%02x (ret %d)\n", why, st, back, ret);
		if (++uc->clear_fails >= CLEAR_FAILS) {
			dev_info(uc->dev, "%u clears in a row left bits set: no more clears\n", CLEAR_FAILS);
			uc->clear_broken = true;
		}
		break;
	}
	if (uc120_read(uc, UC120_CC_STATUS, &cc))
		return;
	if (online == 1 && CC_STATE(cc) == CC_ATTACHED && !uc->partner) {
		uc120_attach(uc, cc, why);
	} else if (uc->partner && CC_STATE(cc) == CC_ATTACHED && CC_RP(cc) && CC_RP(cc) != uc->rp) {
		/* A new Rp counts once seen on RP_STABLE syncs in a row (a PD charger's messages dip it for ~25 ms). */
		if (CC_RP(cc) == uc->rp_new) {
			uc->rp_seen++;
		} else {
			uc->rp_new = CC_RP(cc);
			uc->rp_seen = 1;
		}
		if (uc->rp_seen >= RP_STABLE) {
			dev_info(uc->dev, "partner Rp %s -> %s (%s)\n", rp_names[uc->rp], rp_names[uc->rp_new], why);
			uc->rp = uc->rp_new;
			uc->rp_seen = 0;
			typec_set_pwr_opmode(uc->port, rp_opmode(uc->rp));
		}
	} else if (uc->partner) {
		uc->rp_seen = 0;
	}
}

/* ---- glue: probe, interrupt, notifier, works ---- */

/* The 1 s poll runs while external power is present (or its state is unknown); on battery it stops. */
static void uc120_poll_if_powered(struct uc120 *uc)
{
	if (usb_online(uc) != 0)
		schedule_delayed_work(&uc->poll_work, msecs_to_jiffies(POLL_MS));
}

static void uc120_sync_work(struct work_struct *work)
{
	struct uc120 *uc = container_of(work, struct uc120, sync_work);

	mutex_lock(&uc->lock);
	uc120_sync(uc, "vbus");
	mutex_unlock(&uc->lock);
	uc120_poll_if_powered(uc);
}

static void uc120_poll_work(struct work_struct *work)
{
	struct uc120 *uc = container_of(to_delayed_work(work), struct uc120, poll_work);

	mutex_lock(&uc->lock);
	uc120_sync(uc, "poll");
	mutex_unlock(&uc->lock);
	uc120_poll_if_powered(uc);
}

static irqreturn_t uc120_irq(int irq, void *data)
{
	struct uc120 *uc = data;

	mutex_lock(&uc->lock);
	uc->n_irq++;
	uc120_sync(uc, "irq");
	mutex_unlock(&uc->lock);
	return IRQ_HANDLED;
}

static int uc120_psy_notify(struct notifier_block *nb, unsigned long event, void *data)
{
	struct uc120 *uc = container_of(nb, struct uc120, psy_nb);

	if (event == PSY_EVENT_PROP_CHANGED && data == uc->usb_psy)
		schedule_work(&uc->sync_work);
	return NOTIFY_OK;
}

/* gpio53-56 on SPI10 (function 2), and TLMM 95's CFG. Returns 1 if the SPI pins are right, 0 if not, < 0 on error. */
static int read_tlmm(struct uc120 *uc, u32 *cfg95)
{
	static const unsigned int spi_pins[] = { 53, 54, 55, 56 };
	struct device_node *np;
	struct resource res = {};
	void __iomem *cfg;
	unsigned int i;
	int ok = 1, ret;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np)
		return -ENODEV;
	ret = of_address_to_resource(np, 0, &res);
	of_node_put(np);
	if (ret || res.start != TLMM_BASE || resource_size(&res) < TLMM_CFG_PAGE + 0x1000)
		return -ENODEV;
	cfg = ioremap(res.start + TLMM_CFG_PAGE, 0x1000);
	if (!cfg)
		return -ENOMEM;
	for (i = 0; i < ARRAY_SIZE(spi_pins); i++)
		if (TLMM_FUNC(readl(cfg + TLMM_CFG(spi_pins[i]))) != 2)
			ok = 0;
	*cfg95 = readl(cfg + TLMM_CFG(IRQ_LINE));
	iounmap(cfg);
	return ok;
}

/* TLMM 95's interrupt, only if the line is already a GPIO input (requesting it then changes nothing). */
static void uc120_request_irq(struct uc120 *uc, u32 cfg95)
{
	struct device_node *np;
	struct gpio_device *gdev;
	struct gpio_desc *desc;
	int irq, ret;

	uc->irq = -1;
	if (TLMM_FUNC(cfg95) != 0 || (cfg95 & TLMM_OE)) {
		dev_info(uc->dev, "TLMM %u CFG 0x%03x is not a GPIO input: no interrupt, only the poll\n", IRQ_LINE, cfg95);
		return;
	}
	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	gdev = np ? gpio_device_find_by_fwnode(of_fwnode_handle(np)) : NULL;
	of_node_put(np);
	if (!gdev) {
		dev_info(uc->dev, "no TLMM gpio device: no interrupt, only the %u ms poll\n", POLL_MS);
		return;
	}
	desc = gpio_device_get_desc(gdev, IRQ_LINE);
	irq = IS_ERR(desc) ? PTR_ERR(desc) : gpiod_to_irq(desc);
	gpio_device_put(gdev);
	if (irq <= 0) {
		dev_info(uc->dev, "TLMM %u has no interrupt (%d): only the %u ms poll\n", IRQ_LINE, irq, POLL_MS);
		return;
	}
	ret = request_threaded_irq(irq, NULL, uc120_irq, IRQF_TRIGGER_FALLING | IRQF_ONESHOT, "lumia-uc120", uc);
	if (ret) {
		dev_info(uc->dev, "TLMM %u interrupt %d not requested (%d): only the %u ms poll\n", IRQ_LINE, irq, ret,
			 POLL_MS);
		return;
	}
	uc->irq = irq;
	dev_info(uc->dev, "TLMM %u (CFG 0x%03x, a GPIO input) is interrupt %d, falling edge\n", IRQ_LINE, cfg95, irq);
}

static int uc120_probe(struct spi_device *spi)
{
	struct device *dev = &spi->dev;
	struct typec_capability cap = {
		.type = TYPEC_PORT_SNK,
		.data = TYPEC_PORT_UFP,
		.revision = 0x0120,
		.accessory = { TYPEC_ACCESSORY_NONE },
		.orientation_aware = 1,
	};
	static const u8 regs[] = { 0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x0d };
	struct device_node *np;
	struct uc120 *uc;
	u8 v[ARRAY_SIZE(regs)];
	unsigned int i;
	u32 cfg95 = 0;
	int ret;

	np = of_find_node_by_path(UC120_NODE);
	of_node_put(np);
	if (!np || dev->of_node != np || !spi->controller->dev.parent ||
	    strcmp(dev_name(spi->controller->dev.parent), SPI_PARENT) || spi_get_chipselect(spi, 0) != 0 ||
	    (spi->mode & (SPI_CPOL | SPI_CPHA)) || spi->bits_per_word != 8 || !spi->max_speed_hz ||
	    spi->max_speed_hz > UC120_MAX_HZ) {
		dev_info(dev, "not the UC120 as expected (%s on %s, CS 0, mode 0, 8 bits, <= %u Hz): not bound\n",
			 UC120_NODE, SPI_PARENT, UC120_MAX_HZ);
		return -ENODEV;
	}
	uc = devm_kzalloc(dev, sizeof(*uc), GFP_KERNEL);
	if (!uc)
		return -ENOMEM;
	uc->spi = spi;
	uc->dev = dev;
	mutex_init(&uc->lock);
	INIT_WORK(&uc->sync_work, uc120_sync_work);
	INIT_DELAYED_WORK(&uc->poll_work, uc120_poll_work);
	ret = read_tlmm(uc, &cfg95);
	if (ret != 1) {
		dev_info(dev, "gpio53-56 are not all on function 2 (SPI10) (%d): talkman-usbc.dtb sets them; not bound\n",
			 ret);
		return -ENODEV;
	}
	for (i = 0; i < ARRAY_SIZE(regs); i++) {
		ret = uc120_read(uc, regs[i], &v[i]);
		if (ret) {
			dev_info(dev, "register 0x%02x not read (%d): not bound\n", regs[i], ret);
			return ret;
		}
	}
	dev_info(dev, "UC120: 01=%02x 02=%02x 03=%02x 04=%02x 05=%02x 07=%02x 0d=%02x\n", v[0], v[1], v[2], v[3],
		 v[4], v[5], v[6]);
	uc->usb_psy = power_supply_get_by_name("usb");
	if (!uc->usb_psy)
		return dev_err_probe(dev, -EPROBE_DEFER, "no \"usb\" power supply yet\n");
	uc->port = typec_register_port(dev, &cap);
	if (IS_ERR(uc->port)) {
		ret = PTR_ERR(uc->port);
		dev_info(dev, "typec port not registered (%d)\n", ret);
		goto put_psy;
	}
	spi_set_drvdata(spi, uc);
	uc->psy_nb.notifier_call = uc120_psy_notify;
	ret = power_supply_reg_notifier(&uc->psy_nb);
	if (ret) {
		dev_info(dev, "power supply notifier not registered (%d)\n", ret);
		goto unreg_port;
	}
	uc120_request_irq(uc, cfg95);
	mutex_lock(&uc->lock);
	uc120_sync(uc, "probe");
	mutex_unlock(&uc->lock);
	uc120_poll_if_powered(uc);
	dev_info(dev, "USB-C port registered (sink, device; %s while on external power)\n",
		 uc->irq > 0 ? "interrupt + 1 s poll" : "1 s poll");
	return 0;

unreg_port:
	typec_unregister_port(uc->port);
put_psy:
	power_supply_put(uc->usb_psy);
	return ret;
}

static void uc120_remove(struct spi_device *spi)
{
	struct uc120 *uc = spi_get_drvdata(spi);

	if (uc->irq > 0)
		free_irq(uc->irq, uc);
	power_supply_unreg_notifier(&uc->psy_nb);
	cancel_work_sync(&uc->sync_work);
	cancel_delayed_work_sync(&uc->poll_work);
	if (uc->partner)
		typec_unregister_partner(uc->partner);
	typec_unregister_port(uc->port);
	power_supply_put(uc->usb_psy);
	dev_info(&spi->dev, "removed: %lu attaches, %lu detaches, %lu interrupts, %lu VBUS writes, %lu event clears\n",
		 uc->n_attach, uc->n_detach, uc->n_irq, uc->n_vbus_writes, uc->n_clears);
}

static const struct spi_device_id uc120_ids[] = {
	{ "lumia-uc120" },
	{ }
};

static struct spi_driver uc120_driver = {
	.driver = { .name = "lumia-uc120" },
	.id_table = uc120_ids,
	.probe = uc120_probe,
	.remove = uc120_remove,
};
module_spi_driver(uc120_driver);

MODULE_DESCRIPTION("Lumia 950: UC120 USB-C port (attach, orientation, partner current) for the Type-C class");
MODULE_LICENSE("GPL");

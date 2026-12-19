// SPDX-License-Identifier: GPL-2.0
/*
 * lumia-usb-hsphy: the high-speed USB PHY of the MSM8992/8994 USB3 controller (DWC3 at 0xf9200000), Lumia 950.
 *
 * The PHY is the Synopsys 28 nm HS PHY that the controller's QSCRATCH block (0xf92f8800) drives; it is not the
 * QUSB2 PHY at 0xf9b39000 (that one belongs to the HSUSB host). Upstream Linux has no driver or node for it, and the
 * dwc3-qcom glue only forces the controller-side session-valid bits (UTMI_OTG_VBUS_VALID, SW_SESSVLD_SEL). The PHY
 * itself turns its D+ pull-up on only when it sees VBUS valid, and on this board its VBUS input is not wired (VBUS
 * goes to the PMI8994 charger): the vendor driver selects the external VBUS-valid input (VBUSVLDEXTSEL0) and drives
 * it (VBUSVLDEXT0, "Enable D+ pull-up resistor") when a cable is attached. Without that the gadget binds but the PC
 * never sees a device (boot 4 and every boot since: UDC "not attached", link state Suspend).
 *
 * Register sequence from the vendor driver (LineageOS bullhead lineage-16.0, drivers/usb/phy/phy-msm-hsusb.c,
 * msm_hsphy_init / msm_hsphy_set_suspend(0) / msm_hsphy_notify_connect and _disconnect, device mode) and the
 * msm8992.dtsi "hsphy0" node; reimplemented, not copied. What this driver does NOT do: the PHY block reset (the
 * vendor resets it through the sleep clock's BCR, which upstream gcc-msm8994 does not expose), retention and
 * power collapse on suspend (the phy_csr block is never touched), host mode beyond the one-boot role=host below,
 * VBUS out.
 *
 * Supplies: PM8994 L6 (1.8 V) and L24 (3.075 V) through the RPM (RPM votes, not PMIC writes), as the vendor's
 * vdda18 / vdda33; the digital supplies (CX, MX) are always on. Clock: gcc_usb2_hs_phy_sleep_clk.
 *
 * When to pull D+ up ("vbus" parameter, writable at run time):
 *   auto (default): follow the "usb" power supply of lumia-pmi8994-battery.ko: on when USB is present and the
 *        PMI8994's charger detection says SDP or CDP (a PC port), off when absent or DCP (a wall charger), and on
 *        anyway if the type is still unknown 10 s after the cable came (no BC1.2 answer). The vendor also waits for
 *        the charger detection, so the pull-up never disturbs it. Without that power supply: on.
 *   pc: the strict form of auto, for every boot: on only while the "usb" power supply says SDP or CDP; off when
 *        absent, DCP, still unknown (no time-out) or unreadable, and while that power supply does not exist. So a wall
 *        charger never sees the pull-up, and neither does the BC1.2 detection.
 *   on / off: forced.
 * "init" (load time, default 1): the vendor's PHY init (UTMI clock, clamps, no retention, PLL settings, tuning) at
 * probe; init=0 only switches the rails and clock on and sets the VBUS-valid bits. "reinit" (write 1): run the
 * full init now, between a disconnect and a reconnect. "tune" (default 1): write qcom,hsphy-init (0x00d191a4, the
 * MSM8992 value) to PARAMETER_OVERRIDE_X as part of the init.
 *
 * "tune_val" (writable, default 0 = qcom,hsphy-init): another PARAMETER_OVERRIDE_X value for the next init, e.g.
 * 0x00d191a7, the value Windows' ACPI (URS0 PHYC) gives its Qualcomm filter driver.
 *
 * The primary-port PHY switch (test 1 found the PHY set up and the D+ pull-up bits on, yet the DWC3 saw no bus at
 * all): TCSR 0xfd4ab000 bit 0 routes the primary USB port's HS PHY to the DWC3. The vendor kernel writes 0x1 there in
 * dwc3_msm_probe() ("Enable USB3 on the primary USB port", the dwc3-msm node's second reg <0xfd4ab000 0x4>), and
 * Windows' QcUsbFnSsFilter8994.sys sets bit 0 (read-modify-write) as its only hardware init; Linux never writes it.
 * "tcsr" (load time, default 0): 0 only reads and logs the register; 1 sets bit 0 at probe (read-modify-write, only
 * if it is clear), before the PHY init and the pull-up, and the driver puts the UEFI's value back on removal.
 *
 * The node comes from usb/talkman-usb.dtso: this module applies it as a DT overlay at load time (the dtbo is built
 * in by scripts/build-usb-hsphy.sh) unless the boot DTB already has a "lumia,msm8994-usb-hsphy" node.
 * Status: /sys/bus/platform/drivers/lumia-usb-hsphy/<dev>/{status,regs}.
 *
 * "role" (load time, default "device"). "host" (one boot, D:\linux\usbhost.flag): before anything else, apply
 * usb/talkman-usb-host.dtso, which sets dr_mode = "host" on the dwc3 core node (usb@f9200000; the base DT says
 * "peripheral"). dwc3 reads dr_mode only at probe, so lumia-usbnet then rebinds the dwc3 core's driver (the glue
 * stays bound and clocked) and upstream brings up xhci-hcd. In host role this driver does what it does every boot
 * (TCSR bit 0, sleep clock, L6/L24), then clears the device-mode bits (VBUSVLDEXT0, UTMI_OTG_VBUS_VALID,
 * SW_SESSVLD_SEL), as the vendor's host mode leaves them (phy-msm-hsusb.c: notify_connect returns early for
 * PHY_HOST_MODE), and never pulls D+ up, whatever "vbus" says; no PHY init, no reinit. It never drives VBUS: the
 * dock powers its own ports. With role=device (the default) nothing here changes from earlier builds.
 */
#include <linux/clk.h>
#include <linux/delay.h>
#include <linux/io.h>
#include <linux/jiffies.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include <linux/power_supply.h>
#include <linux/regulator/consumer.h>
#include <linux/string.h>
#include <linux/sysfs.h>
#include <linux/workqueue.h>

#include "talkman-usb-dtbo.h"	/* lumia_usb_dtbo[]: usb/talkman-usb.dtso compiled by scripts/build-usb-hsphy.sh */
#include "talkman-usb-host-dtbo.h"	/* lumia_usb_host_dtbo[]: usb/talkman-usb-host.dtso (dr_mode = "host") */

#define DWC3_CORE_PATH		"/soc@0/usb@f92f8800/usb@f9200000"

/* QSCRATCH offsets (vendor dwc3-msm.c / phy-msm-hsusb.c) */
#define QS_CORE_VER		0x00
#define QS_CTRL			0x04
#define QS_GENERAL_CFG		0x08
#define QS_HS_PHY_CTRL		0x10
#define QS_PARAM_OVERRIDE_X	0x14
#define QS_CHG_DET_CTRL		0x18
#define QS_CHG_DET_OUTPUT	0x1c
#define QS_ALT_INTERRUPT_EN	0x20
#define QS_HS_PHY_IRQ_STAT	0x24
#define QS_CGCTL		0x28
#define QS_SS_PHY_CTRL		0x30
#define QS_PWR_EVNT_IRQ_STAT	0x58
#define QS_PWR_EVNT_IRQ_MASK	0x5c
#define QS_HS_PHY_CTRL_COMMON	0xec	/* core version >= 1.20 */

#define MSM_CORE_VER_120	0x10020061

/* HS_PHY_CTRL bits */
#define RETENABLEN		BIT(1)
#define OTGDISABLE0		BIT(12)
#define VBUSVLDEXT0		BIT(13)
#define VBUSVLDEXTSEL0		BIT(14)
#define UTMI_OTG_VBUS_VALID	BIT(20)
#define USB2_UTMI_CLK_EN	BIT(21)
#define USB2_SUSPEND_N_SEL	BIT(23)
#define CLAMP_MPM_DPSE_DMSE_EN_N BIT(26)
#define SW_SESSVLD_SEL		BIT(28)

/* HS_PHY_CTRL_COMMON bits */
#define COMMON_PLLBTUNE		BIT(15)
#define COMMON_CLKCORE		BIT(14)
#define COMMON_VBUSVLDEXTSEL0	BIT(12)
#define COMMON_OTGDISABLE0	BIT(11)
#define COMMON_OTGTUNE0_DEFAULT	(0x4 << 8)
#define COMMON_COMMONONN	BIT(7)
#define COMMON_FSEL		(0x7 << 4)
#define COMMON_FSEL_DEFAULT	(0x3 << 4)
#define COMMON_RETENABLEN	BIT(3)

/* ALT_INTERRUPT_EN / HS_PHY_IRQ_STAT */
#define LINESTATE_INTEN		BIT(12)
#define DPDMHV_INT_MASK		0xfc0
#define ALT_INTERRUPT_MASK	0x1fff

/* TCSR register at 0xfd4ab000 (the vendor dwc3-msm node's second reg) */
#define TCSR_USB_PRIMARY_DWC3	BIT(0)	/* primary USB port's HS PHY -> the DWC3 (USB3) controller */

#define PARAM_OVERRIDE_MASK	0x03ffffff
#define VDDA18_LOAD_UA		19000
#define VDDA33_LOAD_UA		16000

#define TYPE_WAIT_MS		10000	/* USB present, charger type still unknown: pull up anyway after this */
#define RECHECK_MS		1000	/* while waiting for the charger type */
#define POLL_MS			10000	/* safety poll in auto and pc modes (the notifier does the real work) */

enum { VBUS_AUTO, VBUS_ON, VBUS_OFF, VBUS_PC };
static const char * const vbus_names[] = { "auto", "on", "off", "pc" };

struct hsphy {
	struct device *dev;
	void __iomem *qs;
	void __iomem *tcsr;		/* NULL if the node has no "tcsr" range */
	u32 tcsr_uefi;			/* the TCSR word as the UEFI left it */
	bool tcsr_changed;		/* this driver set bit 0; put tcsr_uefi back on removal */
	struct platform_device *glue;
	struct regulator *vdda18, *vdda33;
	u32 core_ver, tune;
	bool new_layout, pllbtune;
	struct mutex lock;		/* QSCRATCH writes and the state below */
	struct delayed_work work;
	struct notifier_block psy_nb;
	int connected;			/* -1 unknown, 0 pull-up off, 1 on */
	bool reinit_req;
	unsigned long unknown_since;	/* jiffies when USB came with an unknown type, 0 if not waiting */
	char why[96];
};

static DEFINE_MUTEX(phy_ptr_lock);
static struct hsphy *the_phy;
static int ovcs_id;
static int ovcs_host_id;
static bool host_role;			/* role=host */
static char *role = "device";
module_param(role, charp, 0444);
MODULE_PARM_DESC(role, "device (default) or host: one-boot USB host mode (dr_mode = \"host\" overlay, no D+ pull-up)");

static int vbus_mode = VBUS_AUTO;
static bool do_init = true;
module_param_named(init, do_init, bool, 0444);
MODULE_PARM_DESC(init, "Run the vendor PHY init at probe (default 1; 0: rails, clock and VBUS-valid bits only)");
static bool do_tune = true;
module_param_named(tune, do_tune, bool, 0644);
MODULE_PARM_DESC(tune, "Write qcom,hsphy-init to PARAMETER_OVERRIDE_X during the init (default 1)");
static uint tune_val;
module_param(tune_val, uint, 0644);
MODULE_PARM_DESC(tune_val, "PARAMETER_OVERRIDE_X value for the next init (default 0: qcom,hsphy-init; Windows: 0x00d191a7)");
static bool do_tcsr;
module_param_named(tcsr, do_tcsr, bool, 0444);
MODULE_PARM_DESC(tcsr, "Set TCSR 0xfd4ab000 bit 0 at probe: the primary port's HS PHY to the DWC3 (default 0: read only)");
static bool overlay = true;
module_param(overlay, bool, 0444);
MODULE_PARM_DESC(overlay, "Apply the built-in device tree overlay when the boot DTB has no PHY node (default 1)");

static void hsphy_kick(bool reinit)
{
	mutex_lock(&phy_ptr_lock);
	if (the_phy) {
		if (reinit) {
			mutex_lock(&the_phy->lock);
			the_phy->reinit_req = true;
			mutex_unlock(&the_phy->lock);
		}
		mod_delayed_work(system_dfl_wq, &the_phy->work, 0);
	}
	mutex_unlock(&phy_ptr_lock);
}

static int vbus_set(const char *val, const struct kernel_param *kp)
{
	int i = sysfs_match_string(vbus_names, val);

	if (i < 0)
		return -EINVAL;
	vbus_mode = i;
	hsphy_kick(false);
	return 0;
}

static int vbus_get(char *buf, const struct kernel_param *kp)
{
	return scnprintf(buf, PAGE_SIZE, "%s\n", vbus_names[vbus_mode]);
}

static const struct kernel_param_ops vbus_ops = { .set = vbus_set, .get = vbus_get };
module_param_cb(vbus, &vbus_ops, NULL, 0644);
MODULE_PARM_DESC(vbus, "When to pull D+ up: auto (follow the usb power supply, default), pc (only SDP/CDP), on, off");

static int reinit_set(const char *val, const struct kernel_param *kp)
{
	bool b;

	if (kstrtobool(val, &b))
		return -EINVAL;
	if (b && host_role)
		return -EPERM;		/* the vendor init is the device-mode one; not in host role */
	if (b)
		hsphy_kick(true);
	return 0;
}

static int reinit_get(char *buf, const struct kernel_param *kp)
{
	return scnprintf(buf, PAGE_SIZE, "0\n");
}

static const struct kernel_param_ops reinit_ops = { .set = reinit_set, .get = reinit_get };
module_param_cb(reinit, &reinit_ops, NULL, 0644);
MODULE_PARM_DESC(reinit, "Write 1: run the full PHY init now (disconnect, init, reconnect)");

static u32 qs_rd(struct hsphy *p, u32 off)
{
	return readl(p->qs + off);
}

/* masked write with read-back, like the vendor's msm_usb_write_readback() */
static void qs_rmw(struct hsphy *p, u32 off, u32 mask, u32 val)
{
	u32 v = (readl(p->qs + off) & ~mask) | val;

	writel(v, p->qs + off);
	v = readl(p->qs + off);
	if ((v & mask) != val)
		dev_warn(p->dev, "QSCRATCH 0x%02x: wrote 0x%08x under mask 0x%08x, reads back 0x%08x\n",
			 off, val, mask, v & mask);
}

static int regs_show_buf(struct hsphy *p, char *buf, size_t n)
{
	return scnprintf(buf, n,
		"ver %08x ctrl %08x cfg %08x hs_phy_ctrl %08x override_x %08x chg_det_ctrl %08x chg_det_out %08x "
		"alt_int_en %08x hs_phy_irq %08x cgctl %08x ss_phy_ctrl %08x pwr_evnt_irq %08x/%08x common %08x",
		qs_rd(p, QS_CORE_VER), qs_rd(p, QS_CTRL), qs_rd(p, QS_GENERAL_CFG), qs_rd(p, QS_HS_PHY_CTRL),
		qs_rd(p, QS_PARAM_OVERRIDE_X), qs_rd(p, QS_CHG_DET_CTRL), qs_rd(p, QS_CHG_DET_OUTPUT),
		qs_rd(p, QS_ALT_INTERRUPT_EN), qs_rd(p, QS_HS_PHY_IRQ_STAT), qs_rd(p, QS_CGCTL),
		qs_rd(p, QS_SS_PHY_CTRL), qs_rd(p, QS_PWR_EVNT_IRQ_STAT), qs_rd(p, QS_PWR_EVNT_IRQ_MASK),
		p->new_layout ? qs_rd(p, QS_HS_PHY_CTRL_COMMON) : 0);
}

static void regs_log(struct hsphy *p, const char *when)
{
	char buf[384];

	regs_show_buf(p, buf, sizeof(buf));
	dev_info(p->dev, "QSCRATCH %s: %s\n", when, buf);
}

static void write_tuning(struct hsphy *p)
{
	u32 t = tune_val ?: p->tune;

	if (do_tune && t)
		qs_rmw(p, QS_PARAM_OVERRIDE_X, PARAM_OVERRIDE_MASK, t & PARAM_OVERRIDE_MASK);
}

/* msm_hsphy_init() without the block reset, then msm_hsphy_set_suspend(0) for device mode (not retained) */
static void hsphy_full_init(struct hsphy *p)
{
	u32 v;

	v = qs_rd(p, QS_HS_PHY_CTRL) | USB2_UTMI_CLK_EN | CLAMP_MPM_DPSE_DMSE_EN_N | RETENABLEN;
	writel(v, p->qs + QS_HS_PHY_CTRL);
	usleep_range(2000, 2200);

	if (p->new_layout) {
		v = qs_rd(p, QS_HS_PHY_CTRL_COMMON) | COMMON_OTGDISABLE0 | COMMON_OTGTUNE0_DEFAULT |
		    COMMON_COMMONONN | COMMON_FSEL_DEFAULT | COMMON_RETENABLEN;
		if (p->pllbtune) {
			v |= COMMON_PLLBTUNE | COMMON_CLKCORE;
			v &= ~COMMON_FSEL;
		}
		writel(v, p->qs + QS_HS_PHY_CTRL_COMMON);
	}
	write_tuning(p);

	/* resume: reference clock select, interrupts off, PHY out of suspend, OTG block on */
	if (p->new_layout)
		qs_rmw(p, QS_HS_PHY_CTRL_COMMON, COMMON_FSEL, p->pllbtune ? 0 : COMMON_FSEL_DEFAULT);
	writel(ALT_INTERRUPT_MASK, p->qs + QS_HS_PHY_IRQ_STAT);
	qs_rmw(p, QS_ALT_INTERRUPT_EN, p->new_layout ? LINESTATE_INTEN : DPDMHV_INT_MASK, 0);
	qs_rmw(p, QS_HS_PHY_CTRL, USB2_SUSPEND_N_SEL, 0);
	if (p->new_layout)
		qs_rmw(p, QS_HS_PHY_CTRL_COMMON, COMMON_OTGDISABLE0, 0);
	else
		qs_rmw(p, QS_HS_PHY_CTRL, OTGDISABLE0, 0);
	write_tuning(p);
}

/* msm_hsphy_notify_connect / _disconnect (device mode, qcom,vbus-valid-override) */
static void hsphy_set_connect(struct hsphy *p, bool on)
{
	if (on) {
		if (p->new_layout)
			qs_rmw(p, QS_HS_PHY_CTRL_COMMON, COMMON_VBUSVLDEXTSEL0, COMMON_VBUSVLDEXTSEL0);
		else
			qs_rmw(p, QS_HS_PHY_CTRL, VBUSVLDEXTSEL0, VBUSVLDEXTSEL0);
		qs_rmw(p, QS_HS_PHY_CTRL, VBUSVLDEXT0, VBUSVLDEXT0);		/* D+ pull-up */
		qs_rmw(p, QS_HS_PHY_CTRL, UTMI_OTG_VBUS_VALID, UTMI_OTG_VBUS_VALID);
		if (p->new_layout)
			qs_rmw(p, QS_HS_PHY_CTRL, SW_SESSVLD_SEL, SW_SESSVLD_SEL);
	} else {
		qs_rmw(p, QS_HS_PHY_CTRL, UTMI_OTG_VBUS_VALID, 0);
		qs_rmw(p, QS_HS_PHY_CTRL, VBUSVLDEXT0, 0);
		if (p->new_layout)
			qs_rmw(p, QS_HS_PHY_CTRL, SW_SESSVLD_SEL, 0);
	}
}

/* Decide whether D+ should be pulled up; *next: when to look again (0 = the normal poll) */
static bool hsphy_want(struct hsphy *p, char *why, size_t n, unsigned long *next)
{
	union power_supply_propval online = {}, type = {};
	struct power_supply *psy;
	int ret;

	*next = 0;
	if (host_role) {
		scnprintf(why, n, "host role: never pulled up");
		return false;
	}
	if (vbus_mode == VBUS_ON) {
		scnprintf(why, n, "vbus=on");
		return true;
	}
	if (vbus_mode == VBUS_OFF) {
		scnprintf(why, n, "vbus=off");
		return false;
	}
	psy = power_supply_get_by_name("usb");
	if (!psy) {
		p->unknown_since = 0;
		if (vbus_mode == VBUS_PC) {
			scnprintf(why, n, "no usb power supply (battery driver not loaded): off until it reports a PC port");
			return false;
		}
		scnprintf(why, n, "no usb power supply (battery driver not loaded): VBUS assumed");
		return true;
	}
	ret = power_supply_get_property(psy, POWER_SUPPLY_PROP_ONLINE, &online) ?:
	      power_supply_get_property(psy, POWER_SUPPLY_PROP_USB_TYPE, &type);
	power_supply_put(psy);
	if (ret) {
		p->unknown_since = 0;
		if (vbus_mode == VBUS_PC) {
			scnprintf(why, n, "usb power supply unreadable (%d): off", ret);
			return false;
		}
		scnprintf(why, n, "usb power supply unreadable (%d): VBUS assumed", ret);
		return true;
	}
	if (!online.intval) {
		p->unknown_since = 0;
		scnprintf(why, n, "USB absent");
		return false;
	}
	switch (type.intval) {
	case POWER_SUPPLY_USB_TYPE_SDP:
	case POWER_SUPPLY_USB_TYPE_CDP:
		p->unknown_since = 0;
		scnprintf(why, n, "USB present, %s (a host port)",
			  type.intval == POWER_SUPPLY_USB_TYPE_SDP ? "SDP" : "CDP");
		return true;
	case POWER_SUPPLY_USB_TYPE_DCP:
		p->unknown_since = 0;
		scnprintf(why, n, "USB present, DCP (a charger, no host)");
		return false;
	}
	if (vbus_mode == VBUS_PC) {
		p->unknown_since = 0;
		scnprintf(why, n, "USB present, type not (yet) SDP/CDP: off");
		return false;
	}
	if (!p->unknown_since)
		p->unknown_since = jiffies ?: 1;
	if (time_after_eq(jiffies, p->unknown_since + msecs_to_jiffies(TYPE_WAIT_MS))) {
		scnprintf(why, n, "USB present, type still unknown after %d s", TYPE_WAIT_MS / 1000);
		return true;
	}
	*next = msecs_to_jiffies(RECHECK_MS);
	scnprintf(why, n, "USB present, waiting for the charger detection");
	return false;
}

static void hsphy_work(struct work_struct *w)
{
	struct hsphy *p = container_of(to_delayed_work(w), struct hsphy, work);
	unsigned long next;
	char why[96];
	bool want;

	mutex_lock(&p->lock);
	if (p->reinit_req) {
		p->reinit_req = false;
		hsphy_set_connect(p, false);
		hsphy_full_init(p);
		p->connected = -1;
		regs_log(p, "after reinit");
	}
	want = hsphy_want(p, why, sizeof(why), &next);
	if (p->connected != want || strcmp(why, p->why)) {
		if (p->connected != want) {
			hsphy_set_connect(p, want);
			p->connected = want;
			dev_info(p->dev, "D+ pull-up %s: %s\n", want ? "ON (VBUS valid)" : "off", why);
			regs_log(p, want ? "connected" : "disconnected");
		} else {
			dev_info(p->dev, "D+ pull-up stays %s: %s\n", want ? "on" : "off", why);
		}
		strscpy(p->why, why, sizeof(p->why));
	}
	mutex_unlock(&p->lock);
	if (next)
		queue_delayed_work(system_dfl_wq, &p->work, next);
	else if (!host_role && (vbus_mode == VBUS_AUTO || vbus_mode == VBUS_PC))
		queue_delayed_work(system_dfl_wq, &p->work, msecs_to_jiffies(POLL_MS));
}

static int hsphy_psy_notify(struct notifier_block *nb, unsigned long event, void *data)
{
	struct hsphy *p = container_of(nb, struct hsphy, psy_nb);
	struct power_supply *psy = data;

	if (event == PSY_EVENT_PROP_CHANGED && psy && psy->desc && psy->desc->name &&
	    !strcmp(psy->desc->name, "usb"))
		mod_delayed_work(system_dfl_wq, &p->work, 0);
	return NOTIFY_OK;
}

static ssize_t regs_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct hsphy *p = dev_get_drvdata(dev);
	int n;

	mutex_lock(&p->lock);
	n = regs_show_buf(p, buf, PAGE_SIZE - 1);
	mutex_unlock(&p->lock);
	buf[n++] = '\n';
	return n;
}
static DEVICE_ATTR_RO(regs);

static ssize_t status_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct hsphy *p = dev_get_drvdata(dev);
	ssize_t n;

	mutex_lock(&p->lock);
	n = sysfs_emit(buf, "vbus=%s init=%d tune=%d tune_val=%08x core_ver=%08x pllbtune=%d pull-up=%s (%s) "
		       "vdda18=%d uV vdda33=%d uV tcsr=%d tcsr_reg=%08x (UEFI %08x)%s\n",
		       vbus_names[vbus_mode], do_init, do_tune, tune_val ?: p->tune, p->core_ver, p->pllbtune,
		       p->connected < 0 ? "?" : p->connected ? "on" : "off", p->why,
		       regulator_get_voltage(p->vdda18), regulator_get_voltage(p->vdda33), do_tcsr,
		       p->tcsr ? readl(p->tcsr) : 0, p->tcsr_uefi, host_role ? " role=host" : "");
	mutex_unlock(&p->lock);
	return n;
}
static DEVICE_ATTR_RO(status);

static struct attribute *hsphy_attrs[] = { &dev_attr_regs.attr, &dev_attr_status.attr, NULL };
ATTRIBUTE_GROUPS(hsphy);

static void hsphy_glue_put(void *data)
{
	struct platform_device *glue = data;

	pm_runtime_put(&glue->dev);
	put_device(&glue->dev);
}

static void hsphy_reg_disable(void *data)
{
	regulator_disable(data);
}

static int hsphy_rail_on(struct device *dev, const char *name, int load, struct regulator **out)
{
	struct regulator *r = devm_regulator_get(dev, name);
	int ret;

	if (IS_ERR(r))
		return dev_err_probe(dev, PTR_ERR(r), "%s supply\n", name);
	ret = regulator_set_load(r, load);
	if (ret)
		dev_warn(dev, "%s: set_load %d uA failed (%d)\n", name, load, ret);
	ret = regulator_enable(r);
	if (ret)
		return dev_err_probe(dev, ret, "enabling %s\n", name);
	ret = devm_add_action_or_reset(dev, hsphy_reg_disable, r);
	if (ret)
		return ret;
	*out = r;
	return 0;
}

static int hsphy_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct device_node *gnp;
	struct resource *res;
	struct hsphy *p;
	struct clk *clk;
	int ret;

	p = devm_kzalloc(dev, sizeof(*p), GFP_KERNEL);
	if (!p)
		return -ENOMEM;
	p->dev = dev;
	p->connected = -1;
	mutex_init(&p->lock);
	INIT_DELAYED_WORK(&p->work, hsphy_work);

	/* the glue keeps the controller clocks QSCRATCH needs; hold it active while this driver is bound */
	gnp = of_parse_phandle(dev->of_node, "lumia,usb-controller", 0);
	if (!gnp)
		return dev_err_probe(dev, -EINVAL, "no lumia,usb-controller\n");
	p->glue = of_find_device_by_node(gnp);
	of_node_put(gnp);
	if (!p->glue)
		return dev_err_probe(dev, -EPROBE_DEFER, "USB controller not created yet\n");
	if (!p->glue->dev.driver) {
		put_device(&p->glue->dev);
		return dev_err_probe(dev, -EPROBE_DEFER, "USB controller glue not bound yet\n");
	}
	ret = pm_runtime_resume_and_get(&p->glue->dev);
	if (ret < 0) {
		put_device(&p->glue->dev);
		return dev_err_probe(dev, ret, "resuming the USB controller glue\n");
	}
	ret = devm_add_action_or_reset(dev, hsphy_glue_put, p->glue);
	if (ret)
		return ret;

	/* QSCRATCH is also the glue's register range: map it without claiming it */
	res = platform_get_resource_byname(pdev, IORESOURCE_MEM, "qscratch");
	if (!res)
		return dev_err_probe(dev, -EINVAL, "no qscratch range\n");
	p->qs = devm_ioremap(dev, res->start, resource_size(res));
	if (!p->qs)
		return -ENOMEM;

	p->core_ver = qs_rd(p, QS_CORE_VER);
	if (!p->core_ver || p->core_ver == ~0u)
		return dev_err_probe(dev, -ENODEV, "QSCRATCH core version 0x%08x: not touching the PHY\n",
				     p->core_ver);
	p->new_layout = p->core_ver >= MSM_CORE_VER_120;
	p->pllbtune = of_property_read_bool(dev->of_node, "qcom,set-pllbtune");
	of_property_read_u32(dev->of_node, "qcom,hsphy-init", &p->tune);
	regs_log(p, "as the UEFI left it");

	clk = devm_clk_get_enabled(dev, "sleep");
	if (IS_ERR(clk))
		return dev_err_probe(dev, PTR_ERR(clk), "sleep clock\n");

	ret = hsphy_rail_on(dev, "vdda18", VDDA18_LOAD_UA, &p->vdda18) ?:
	      hsphy_rail_on(dev, "vdda33", VDDA33_LOAD_UA, &p->vdda33);
	if (ret)
		return ret;
	dev_info(dev, "rails on: vdda18 (L6) %d uV, vdda33 (L24) %d uV; core version %08x (%s layout), pllbtune %d\n",
		 regulator_get_voltage(p->vdda18), regulator_get_voltage(p->vdda33), p->core_ver,
		 p->new_layout ? "1.20+" : "old", p->pllbtune);

	/* the primary port's HS PHY switch, before the PHY init and the pull-up (the vendor: before USB register init) */
	res = platform_get_resource_byname(pdev, IORESOURCE_MEM, "tcsr");
	if (res) {
		const char *what;
		u32 now;

		p->tcsr = devm_ioremap(dev, res->start, resource_size(res));
		if (!p->tcsr)
			return -ENOMEM;
		p->tcsr_uefi = readl(p->tcsr);
		if (!do_tcsr) {
			what = "tcsr=0: read only";
		} else if (p->tcsr_uefi & TCSR_USB_PRIMARY_DWC3) {
			what = "bit 0 already set: not written";
		} else {
			writel(p->tcsr_uefi | TCSR_USB_PRIMARY_DWC3, p->tcsr);
			mb();	/* complete before any further USB register access, as the vendor driver does */
			p->tcsr_changed = true;
			what = "bit 0 set: primary port HS PHY -> DWC3";
		}
		now = readl(p->tcsr);
		dev_info(dev, "TCSR %pa: %08x as the UEFI left it, %08x now (%s)\n", &res->start, p->tcsr_uefi, now,
			 what);
		if (do_tcsr && !(now & TCSR_USB_PRIMARY_DWC3))
			dev_warn(dev, "TCSR bit 0 does not read back set\n");
	} else {
		dev_info(dev, "no tcsr range in the node: the primary-port PHY switch is not touched\n");
	}

	mutex_lock(&p->lock);
	if (do_init && host_role)
		dev_info(dev, "host role: the vendor PHY init (device mode) is skipped\n");
	if (do_init && !host_role) {
		hsphy_full_init(p);
		regs_log(p, "after init");
	}
	mutex_unlock(&p->lock);

	platform_set_drvdata(pdev, p);
	p->psy_nb.notifier_call = hsphy_psy_notify;
	ret = power_supply_reg_notifier(&p->psy_nb);
	if (ret)
		return dev_err_probe(dev, ret, "power supply notifier\n");

	mutex_lock(&phy_ptr_lock);
	the_phy = p;
	mutex_unlock(&phy_ptr_lock);
	queue_delayed_work(system_dfl_wq, &p->work, 0);
	return 0;
}

static void hsphy_remove(struct platform_device *pdev)
{
	struct hsphy *p = platform_get_drvdata(pdev);

	mutex_lock(&phy_ptr_lock);
	the_phy = NULL;
	mutex_unlock(&phy_ptr_lock);
	power_supply_unreg_notifier(&p->psy_nb);
	cancel_delayed_work_sync(&p->work);
	/* pull-up off; leave the controller-side session bits as the dwc3-qcom glue set them (host role: cleared) */
	mutex_lock(&p->lock);
	qs_rmw(p, QS_HS_PHY_CTRL, VBUSVLDEXT0, 0);
	if (!host_role)
		qs_rmw(p, QS_HS_PHY_CTRL, UTMI_OTG_VBUS_VALID | SW_SESSVLD_SEL,
		       UTMI_OTG_VBUS_VALID | SW_SESSVLD_SEL);
	if (p->tcsr_changed) {
		writel(p->tcsr_uefi, p->tcsr);
		mb();
	}
	mutex_unlock(&p->lock);
	if (p->tcsr_changed)
		dev_info(&pdev->dev, "removed: D+ pull-up off, TCSR back to %08x\n", p->tcsr_uefi);
	else
		dev_info(&pdev->dev, "removed: D+ pull-up off\n");
}

static const struct of_device_id hsphy_match[] = {
	{ .compatible = "lumia,msm8994-usb-hsphy" },
	{}
};
MODULE_DEVICE_TABLE(of, hsphy_match);

static struct platform_driver hsphy_driver = {
	.probe = hsphy_probe,
	.remove = hsphy_remove,
	.driver = {
		.name = "lumia-usb-hsphy",
		.of_match_table = hsphy_match,
		.dev_groups = hsphy_groups,
	},
};

/* role=host: dr_mode "peripheral" -> "host" on the dwc3 core node, only if it says "peripheral" now */
static int __init hsphy_apply_host(void)
{
	struct device_node *np = of_find_node_by_path(DWC3_CORE_PATH);
	const char *mode = NULL;
	bool ok;
	int ret;

	if (!np) {
		pr_err("lumia-usb-hsphy: role=host: no %s node; not switching\n", DWC3_CORE_PATH);
		return -ENODEV;
	}
	of_property_read_string(np, "dr_mode", &mode);
	ok = mode && !strcmp(mode, "peripheral");
	if (!ok)
		pr_err("lumia-usb-hsphy: role=host: %s dr_mode is \"%s\", not \"peripheral\"; not switching\n",
		       DWC3_CORE_PATH, mode ?: "(none)");
	of_node_put(np);
	if (!ok)
		return -EINVAL;
	ret = of_overlay_fdt_apply(lumia_usb_host_dtbo, sizeof(lumia_usb_host_dtbo), &ovcs_host_id, NULL);
	if (ret) {
		pr_err("lumia-usb-hsphy: role=host: applying the dr_mode overlay failed: %d\n", ret);
		if (ovcs_host_id)
			of_overlay_remove(&ovcs_host_id);
		return ret;
	}
	pr_info("lumia-usb-hsphy: role=host: %s dr_mode \"peripheral\" -> \"host\" (changeset %d); rebind the dwc3 core to switch\n",
		DWC3_CORE_PATH, ovcs_host_id);
	return 0;
}

static void hsphy_remove_host(void)
{
	if (ovcs_host_id)
		of_overlay_remove(&ovcs_host_id);
}

static int __init hsphy_mod_init(void)
{
	struct device_node *np;
	bool in_dtb;
	int ret;

	if (!strcmp(role, "host")) {
		host_role = true;
	} else if (strcmp(role, "device")) {
		pr_err("lumia-usb-hsphy: role=%s: use device or host\n", role);
		return -EINVAL;
	}
	if (host_role) {
		ret = hsphy_apply_host();
		if (ret)
			return ret;
	}
	np = of_find_compatible_node(NULL, NULL, "lumia,msm8994-usb-hsphy");
	in_dtb = np;
	of_node_put(np);
	ret = platform_driver_register(&hsphy_driver);
	if (ret) {
		hsphy_remove_host();
		return ret;
	}
	if (in_dtb) {
		pr_info("lumia-usb-hsphy: the boot device tree has the PHY node; built-in overlay not applied\n");
		return 0;
	}
	if (!overlay) {
		pr_info("lumia-usb-hsphy: overlay=0 and no PHY node: nothing to bind\n");
		return 0;
	}
	ret = of_overlay_fdt_apply(lumia_usb_dtbo, sizeof(lumia_usb_dtbo), &ovcs_id, NULL);
	if (ret) {
		pr_err("lumia-usb-hsphy: applying the device tree overlay failed: %d\n", ret);
		if (ovcs_id)
			of_overlay_remove(&ovcs_id);
		platform_driver_unregister(&hsphy_driver);
		hsphy_remove_host();
		return ret;
	}
	pr_info("lumia-usb-hsphy: device tree overlay applied (changeset %d)\n", ovcs_id);
	return 0;
}
module_init(hsphy_mod_init);

/* host role: the dwc3 core stays a host until it is rebound (a reboot); only the live DT property goes back */
static void __exit hsphy_mod_exit(void)
{
	platform_driver_unregister(&hsphy_driver);
	if (ovcs_id)
		of_overlay_remove(&ovcs_id);
	hsphy_remove_host();
}
module_exit(hsphy_mod_exit);

MODULE_DESCRIPTION("Lumia 950 (MSM8992) USB3 controller high-speed PHY: rails, init, VBUS-valid / D+ pull-up, host role");
MODULE_LICENSE("GPL");

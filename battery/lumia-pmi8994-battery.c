// SPDX-License-Identifier: GPL-2.0-only
/*
 * Lumia 950 (Talkman, MSM8992) battery: status of the PMI8994's charger (SMBCHG) and fuel gauge (FG), as the
 * power supplies "battery", "usb" and "wireless".
 *
 * Charger settings (module parameter charger=0 leaves them alone): the bootloader configures the charger only when
 * it boots on a charger (battery survey 2: float voltage 4.35 V, fast-charge current 2000 mA, the Nexus 5X's values
 * too); booted on battery it left 3.6 V and 300 mA (charger survey, 2026-12-15), so the charger stopped at 3.65 V
 * ("full" at 3 %). The driver sets 4.35 V and 2000 mA when they differ, and the USB input limit by the detected
 * charger as qpnp-smbcharger and the msm USB driver do: 1500 mA for a wall charger (DCP, "other") or charging port
 * (CDP), 900 mA for a PC port (SDP, see input_limit), 500 mA for an undetected source and after removal. The USB
 * source-detect interrupt makes the change at once (a PC port must not get the higher limit); the 10 s poll checks
 * it again. The charge enable and the temperature limits stay as they are; AICL is set up as the vendor does
 * (see "AICL" below).
 *
 * The fuel gauge's memory interface (FG_MEMIF: access request, control, address) is written to read the battery's
 * voltage, current and temperature from the gauge's memory every 30 s, as qpnp-fg.c does (sram=0 turns that off).
 *
 * While a charger or PC port is connected, the input limit actually in effect (ICL_STS_1, after AICL) and the
 * charger state are logged every input_log seconds (default 30, 0 = off), with the battery current: reads only,
 * of the registers the probe-time input line already reads. Added 2026-12-19 when a PC port stopped charging.
 *
 * Also reads only (2026-12-23, after charging stopped about a minute into two warm boots with every fault flag
 * clear and stayed off until a power cycle): the input lines carry the MISC interrupt status (bit 2: the vendor
 * DT's safety-timeout interrupt), the charger watchdog setting the UEFI leaves on (MISC 0xf1, 0x41 in every
 * survey; Windows pets it, Linux never has) and the latched interrupt status of CHGR, BAT_IF and MISC (interrupts
 * that fired since they were last cleared, which Linux never does for these three); and a charge cycle that ends
 * or starts again while the input stays the same gets a full input line, so a stop is logged within one poll.
 *
 * The charger watchdog (2026-12-26, approved by the user): that logging named the stop on 2026-12-25. The UEFI leaves
 * the watchdog on; booted with the battery at about 8 % or less it sets WD_CFG 0x47 (0x41 otherwise), and then the
 * watchdog expired 49-57 s into each boot (MISC RT_STS bit 2) and charging stopped until a power cycle, battery cool.
 * With 0x41 RT_STS bit 2 never set. Windows pets it (qcpmic8994.sys PET_WDOG), Linux never had. The driver now pets
 * it at probe and at every poll, as Windows does (wdog_pet; wdog=0 turns it off, independent of charger=), and
 * restarts charging once if it finds a stop the watchdog caused anyway (wdog_check). It is not turned off: it still
 * stops charging if Linux hangs.
 *
 * Register meanings from the Nexus 5X (bullhead, MSM8992 + PMI8994) vendor drivers qpnp-smbcharger.c and
 * qpnp-fg.c; the status logic follows theirs (get_prop_batt_status, is_usb_present, is_dc_present, the FG's
 * capacity scaling). Peripherals come from the device tree node (one "reg" per peripheral, by name), and each
 * one's type and subtype is checked at probe: reading a PMIC address with no peripheral behind it reset the
 * phone (battery survey 1), so nothing outside the listed peripherals is ever read.
 *
 * USB Power Delivery (2026-12-28, USBC-DESIGN.md "The PD contract's 2 A to the charger"): on a PD test boot the
 * USB-C driver lumia-uc120 registers the power supply "lumia-uc120-source" with supplied_to "usb". Each change it
 * makes runs the poll at once (usb_external_power_changed), and input_limit raises the limit to the contract's
 * current (the largest ilim_ma step not above it; 2000 mA, the table's top, for the dock's 5 V 2 A) while the
 * source is online with USB type PD, once the BC1.2 detection has a result. That is how Windows charges on a
 * contract (tyc.dll reports it to UcmCx; qcbattmngr8994.sys caps it only by a thermal IusbMax, unset on the
 * Talkman). Without that supply or a contract nothing changes; removal still drops to 500 mA; AICL stays on.
 *
 * AICL (2026-12-29, USBC-DESIGN.md "Why it does not charge faster"): the charger charged only on boots where its
 * AICL had finished (ICL_STS_2 bits 5:4 = 0, high-current mode); on the rest the input stayed near the USB 500 mA
 * level whatever IL_CFG said. qpnp-smbcharger's hw_init hands the USB mode to the CMD_IL bits (CHGPTH_CFG bits 2:1
 * = 0), which this driver never did; the UEFI leaves them set (CHGPTH_CFG 0x0f). The driver now clears those two
 * bits as the vendor does and reruns AICL after each input-limit change (smbchg_rerun_aicl: USB_AICL_CFG bit 2 off,
 * 50 ms, on), logging the AICL state around it (aicl_update). Test boot 2026-12-29 on the dock: high-current mode at
 * once, AICL done within 1 s of each rerun, the battery +330 mA at 900 mA and +980 mA on the 2 A contract (baseline
 * boot -97 mA). On by default since; aicl=0 (lumia-battery: noaicl.flag) leaves CHGPTH_CFG and AICL alone. The
 * input line logs CHGPTH_CFG, USBIN_CHGR_CFG and FV_STS (reads).
 *
 * Linux 7.3.8 has no PMI8994 charger or fuel gauge driver (upstream has PM8941 SMBB and PMI8998 SMB2 only).
 */
#include <linux/bitfield.h>
#include <linux/bits.h>
#include <linux/delay.h>
#include <linux/interrupt.h>
#include <linux/kernel.h>
#include <linux/math64.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/power_supply.h>
#include <linux/regmap.h>
#include <linux/workqueue.h>

/* Common peripheral registers */
#define PERPH_TYPE		0x04
#define PERPH_SUBTYPE		0x05
#define RT_STS			0x10
#define INT_LATCHED_STS		0x18		/* interrupts that fired since the last INT_LATCHED_CLR (0x14) */

/* CHGR */
#define FV_STS			0x0c
#define  AICL_INPUT_STS		BIT(6)		/* the input is limited by AICL (qpnp-smbcharger) */
#define CHGR_STS		0x0e
#define  CHGR_STS_HOLD_OFF	BIT(3)
#define  CHGR_STS_TYPE		GENMASK(2, 1)
#define   CHG_TYPE_NONE		0
#define   CHG_TYPE_PRE		1
#define   CHG_TYPE_FAST		2
#define   CHG_TYPE_TAPER	3
#define  CHGR_RT_TCC_REACHED	BIT(7)		/* in RT_STS: charge terminated */
#define  CHGR_RT_INHIBIT	BIT(1)
#define FCC_CFG			0xf2
#define  FCC_MASK		GENMASK(4, 0)
#define VFLOAT_CFG		0xf4
#define  VFLOAT_MASK		GENMASK(5, 0)
#define  VFLOAT_4350MV		0x2b		/* battery survey 2 (bootloader on a charger); vendor float-voltage-mv */
#define  FCC_2000MA		25		/* ilim_ma index; survey 2 0x19; vendor fastchg-current-ma */
#define CHGR_CFG2		0xfc		/* survey 2 (charging): 0x0b */
#define  CHG_EN_SRC_PIN		BIT(7)		/* 1: an enable pin, not BAT_IF CMD_CHG, starts charging */
#define  CHG_EN_ACTIVE_LOW	BIT(6)		/* CMD_CHG's enable bit is active low (the Nexus 5X); Lumia: 0 */
#define SFT_CFG			0xfd		/* safety timers; survey 2: 0x0f */
#define SEC_ACCESS		0xd0		/* in each SMBCHG peripheral: 0xa5 unlocks the next secured write */
#define  SEC_ACCESS_VALUE	0xa5

/* BAT_IF */
#define BAT_PRES_STATUS		0x08
#define CMD_CHG			0x42		/* survey 2 (charging): 0x02 */
#define  EN_BAT_CHG		BIT(1)		/* charge enable; polarity from CHGR_CFG2 */
#define  BAT_PRES		BIT(7)
#define  BAT_RT_HOT_HARD	BIT(0)		/* in RT_STS */
#define  BAT_RT_HOT_SOFT	BIT(1)
#define  BAT_RT_COLD_HARD	BIT(2)
#define  BAT_RT_COLD_SOFT	BIT(3)
#define  BAT_RT_OV		BIT(4)

/* USB_CHGPTH */
#define ICL_STS_1		0x07
#define  ICL_STS_MASK		GENMASK(4, 0)
#define  AICL_STS		BIT(5)		/* AICL done (qpnp-smbcharger smbchg_is_aicl_complete) */
#define ICL_STS_2		0x09
#define  ICL_MODE		GENMASK(5, 4)	/* 0: high-current mode, AICL runs; else USB 100/500 mA ("AICL not enabled") */
#define  USBIN_ACTIVE_PWR_SRC	BIT(1)
#define INPUT_STS		0x0d
#define  USBIN_9V		BIT(5)
#define  USBIN_UNREG		BIT(4)
#define  USBIN_LV		BIT(3)
#define  USB_RT_OV		BIT(1)		/* in RT_STS */
#define  USB_RT_SRC_DET		BIT(2)
#define USBIN_HVDCP_STS		0x0c
#define CMD_IL			0x40		/* bootloader: 0x07 on a charger, 0x06 on battery, 0x05 after the UEFI charged */
#define  USBIN_HC_MODE		BIT(0)		/* high-current mode: the limit is IL_CFG (else 100/500 mA by bit 1) */
#define  USB51_500MA		BIT(1)		/* USB 500 mA mode (0 = 100 mA); 1 after a PMIC reset */
#define IL_CFG			0xf2		/* USB input current limit, index into ilim_ma (secured); bootloader: 4 */
#define  IL_MASK		GENMASK(4, 0)
#define  IL_500MA		4
#define  IL_900MA		9
#define  IL_1500MA		16
#define USBIN_CHGR_CFG		0xf1		/* adapter allowance (read only) */
#define USB_AICL_CFG		0xf3		/* bit 2: AICL on (bootloader: 0x0c); secured */
#define  AICL_EN		BIT(2)
#define CHGPTH_CFG		0xf4		/* secured; qpnp-smbcharger hw_init clears bits 2:1 */
#define  USB51_COMMAND_POL	BIT(2)		/* the 100/500 mA polarity of CMD_IL bit 1 */
#define  USB51AC_CTRL		BIT(1)		/* 1: the USB mode is not taken from the CMD_IL bits (vendor: 0) */

/* DC_CHGPTH (the wireless charging input) */
#define  DC_RT_UV		BIT(0)		/* in RT_STS */
#define  DC_RT_OV		BIT(1)

/* MISC */
#define IDEV_STS		0x08		/* automatic power source detection result, bits 7:4 */
#define  MISC_RT_WDOG		BIT(2)		/* in RT_STS: charger watchdog expired (vendor DT: safety-timeout) */
#define WDOG_PET		0x40		/* secured; bit 7 pets the charger watchdog (Windows PET_WDOG); reads 00 */
#define  WDOG_PET_BIT		BIT(7)
#define WD_CFG			0xf1		/* charger watchdog: bit 0 on, bits 6:5 timeout (Windows driver); read only */
#define  WD_EN			BIT(0)

/* FG_SOC */
#define SOC_MONOTONIC_SOC	0x09
#define FULL_SOC_RAW		0xff

/* FG_MEMIF: the fuel gauge's memory, read as qpnp-fg.c fg_mem_read does (PMI8994 offsets, qpnp-fg.c offset[0]) */
#define  MEM_AVAIL		BIT(0)		/* in RT_STS: access granted */
#define MEM_INTF_CFG		0x40
#define  RIF_MEM_ACCESS_REQ	BIT(7)
#define MEM_INTF_CTL		0x41		/* 0: single reads (no burst, no write) */
#define MEM_INTF_ADDR_LSB	0x42		/* MSB at 0x43 */
#define MEM_INTF_RD_DATA0	0x4c		/* the addressed 4-byte word */
#define MEM_ACCESS_TIMEOUT_MS	3000		/* the vendor waits up to 5 s for MEM_AVAIL */

/* Fuel gauge memory words (qpnp-fg.c fg_data) */
#define SRAM_BATT_TEMP		0x550		/* bytes 2-3: 0.625 K per bit */
#define SRAM_VOLTAGE_CURRENT	0x5cc		/* bytes 1-2: voltage; byte 3 and the next word's byte 0: current */
#define LSB_16B_NUM		152587		/* voltage and current: 152.587 uV, uA per bit */
#define LSB_16B_DEN		1000
#define SRAM_PERIOD_MS		30000		/* the vendor's fg_sram_update_period_ms */
#define DRAIN_UA		50000		/* battery losing more than this while the charger runs: "not charging" */

static bool charger = true;
module_param(charger, bool, 0444);
MODULE_PARM_DESC(charger, "set the float voltage, charge current and USB input limit (default on)");

static bool sram = true;
module_param(sram, bool, 0444);
MODULE_PARM_DESC(sram, "read voltage, current and temperature from the fuel gauge's memory (default on)");

static unsigned int input_log = 30;
module_param(input_log, uint, 0444);
MODULE_PARM_DESC(input_log, "seconds between input-limit log lines while a charger or PC port is connected (0 = off)");

static bool aicl = true;
module_param(aicl, bool, 0444);
MODULE_PARM_DESC(aicl, "USB mode by the CMD_IL bits as qpnp-smbcharger, AICL rerun after each input-limit change (default on; needs charger)");

static bool wdog = true;
module_param(wdog, bool, 0444);
MODULE_PARM_DESC(wdog, "pet the charger watchdog the UEFI leaves on, as Windows does, and restart charging once after it expires (default on)");

enum { CHGR, BAT_IF, USB_CHGPTH, DC_CHGPTH, MISC, FG_SOC, FG_MEMIF, NUM_PERPH };

static const struct {
	const char *name;
	u8 type, subtype;
} perph[NUM_PERPH] = {
	[CHGR]		= { "chgr", 0x02, 0x01 },
	[BAT_IF]	= { "bat-if", 0x02, 0x03 },
	[USB_CHGPTH]	= { "usb-chgpth", 0x02, 0x04 },
	[DC_CHGPTH]	= { "dc-chgpth", 0x02, 0x05 },
	[MISC]		= { "misc", 0x02, 0x07 },
	[FG_SOC]	= { "fg-soc", 0x0d, 0x09 },
	[FG_MEMIF]	= { "fg-memif", 0x0d, 0x0c },
};

/* SMBCHG current settings (input limit and fast-charge current), qpnp-smbcharger.c ilim_ma_table */
static const int ilim_ma[] = {
	300, 400, 450, 475, 500, 550, 600, 650, 700, 900, 950, 1000, 1100, 1200, 1400, 1450, 1500, 1600, 1800,
	1850, 1880, 1910, 1930, 1950, 1970, 2000,
};

#define POLL_MS			10000

struct lumia_batt {
	struct device *dev;
	struct regmap *map;
	u16 base[NUM_PERPH];
	struct power_supply *batt, *usb, *dc;
	struct delayed_work poll;
	bool poll_ready;	/* usb_external_power_changed may queue the poll (set at the end of probe) */
	bool aicl_cfg_done;	/* aicl: CHGPTH_CFG checked (first poll) */
	bool aicl_rerun;	/* aicl: rerun AICL at the next poll with a detected source */
	int last_status, last_capacity, last_usb, last_dc, last_type;
	bool last_cycle;	/* a charge cycle was running at the last poll (CHGR_STS charge type not none) */
	unsigned int detect_polls;	/* 1 s polls spent waiting for the charger detection */
	int full_design_uah, full_design_uwh;	/* monitored-battery, read once (each lookup allocates) */
	/* from the fuel gauge's memory, updated by the poll work every SRAM_PERIOD_MS */
	bool sram_ok;
	bool log_sram;	/* log the next reading: the input changed (charger survey) */
	bool draining;	/* last reading, taken since the last input change, shows the battery losing charge */
	int voltage_uv, current_ua, temp_dc;
	unsigned long sram_next;
	unsigned int sram_errors;
	unsigned long input_next;	/* next periodic input-limit line (input_log) */
	/* charger watchdog (wdog_pet, wdog_check) */
	u8 wd_cfg;		/* WD_CFG at the last pet */
	bool wd_logged;		/* the first pet, or the watchdog being off, was logged */
	unsigned int wd_errors;	/* failed pets */
	bool wd_expired;	/* MISC RT_STS bit 2 at the last poll */
	bool wd_stuck;		/* input present, no charge cycle, watchdog expired: since wd_stuck_at */
	bool wd_restarted;	/* charging was restarted once in this stop, at wd_restart_at */
	bool wd_reported;	/* the restart's outcome was logged */
	unsigned long wd_stuck_at, wd_restart_at;
};

static int rd(struct lumia_batt *lb, int p, u8 off, u8 *val)
{
	unsigned int v;
	int ret = regmap_read(lb->map, lb->base[p] + off, &v);

	if (ret)
		return ret;
	*val = v;
	return 0;
}

static bool usb_present(struct lumia_batt *lb)
{
	u8 rt, in;

	if (rd(lb, USB_CHGPTH, RT_STS, &rt) || !(rt & USB_RT_SRC_DET) || (rt & USB_RT_OV))
		return false;
	if (rd(lb, USB_CHGPTH, INPUT_STS, &in))
		return false;
	return in & (USBIN_9V | USBIN_UNREG | USBIN_LV);
}

static bool dc_present(struct lumia_batt *lb)
{
	u8 rt;

	return !rd(lb, DC_CHGPTH, RT_STS, &rt) && !(rt & (DC_RT_UV | DC_RT_OV));
}

static int capacity(struct lumia_batt *lb, int *pct);

/* A secured SMBCHG register: unlock, then the masked write (qpnp-smbcharger.c smbchg_sec_masked_write) */
static int sec_write(struct lumia_batt *lb, int p, u8 off, u8 mask, u8 val)
{
	return regmap_write(lb->map, lb->base[p] + SEC_ACCESS, SEC_ACCESS_VALUE) ?:
	       regmap_update_bits(lb->map, lb->base[p] + off, mask, val);
}

/* IDEV_STS bits 7:4, lowest set bit: SDP, other (DCP), DCP, CDP (qpnp-smbcharger.c usb_type_enum) */
static int usb_type(struct lumia_batt *lb)
{
	u8 v;

	if (!usb_present(lb) || rd(lb, MISC, IDEV_STS, &v))
		return POWER_SUPPLY_USB_TYPE_UNKNOWN;
	if (v & BIT(4))
		return POWER_SUPPLY_USB_TYPE_SDP;
	if (v & (BIT(5) | BIT(6)))
		return POWER_SUPPLY_USB_TYPE_DCP;
	if (v & BIT(7))
		return POWER_SUPPLY_USB_TYPE_CDP;
	return POWER_SUPPLY_USB_TYPE_UNKNOWN;
}

static int batt_status(struct lumia_batt *lb)
{
	u8 rt, sts;

	if (!usb_present(lb) && !dc_present(lb))
		return POWER_SUPPLY_STATUS_DISCHARGING;
	if (rd(lb, CHGR, RT_STS, &rt) || rd(lb, CHGR, CHGR_STS, &sts))
		return POWER_SUPPLY_STATUS_UNKNOWN;
	/*
	 * Charge done or inhibited. The vendor reports "full"; below 95 % that is a charger setting stopping the charge
	 * (charger survey: float voltage 3.6 V, "full" at 3 %), so "not charging".
	 */
	if (rt & (CHGR_RT_TCC_REACHED | CHGR_RT_INHIBIT)) {
		int pct;

		if (!capacity(lb, &pct) && pct < 95)
			return POWER_SUPPLY_STATUS_NOT_CHARGING;
		return POWER_SUPPLY_STATUS_FULL;
	}
	if (sts & CHGR_STS_HOLD_OFF)
		return POWER_SUPPLY_STATUS_NOT_CHARGING;
	/* The vendor driver reports "discharging" with a charger present but no charge cycle running */
	if (FIELD_GET(CHGR_STS_TYPE, sts) == CHG_TYPE_NONE)
		return POWER_SUPPLY_STATUS_DISCHARGING;
	/*
	 * Not the vendor's: a charge cycle running while the gauge measures the battery losing charge (the input
	 * limit is below the load: driver test 2, a PC port (SDP), 500 mA, -617 mA at the battery; 2026-12-16 at 81 %,
	 * -55 mA) is "not charging" (Plasma: "plugged in, not charging"), not "charging" with the level falling.
	 * "Discharging" was tried first, for UPower's time-to-empty estimate, but read as the charger not working.
	 */
	if (lb->draining)
		return POWER_SUPPLY_STATUS_NOT_CHARGING;
	return POWER_SUPPLY_STATUS_CHARGING;
}

static int charge_type(struct lumia_batt *lb)
{
	u8 sts;

	if (rd(lb, CHGR, CHGR_STS, &sts))
		return POWER_SUPPLY_CHARGE_TYPE_UNKNOWN;
	switch (FIELD_GET(CHGR_STS_TYPE, sts)) {
	case CHG_TYPE_PRE:	return POWER_SUPPLY_CHARGE_TYPE_TRICKLE;
	case CHG_TYPE_FAST:	return POWER_SUPPLY_CHARGE_TYPE_FAST;
	case CHG_TYPE_TAPER:	return POWER_SUPPLY_CHARGE_TYPE_STANDARD;	/* constant voltage */
	default:		return POWER_SUPPLY_CHARGE_TYPE_NONE;
	}
}

/* The FG's monotonic state of charge, 0-255, scaled as qpnp-fg.c does: 0 and 255 exact, 1-254 to 1-99 % */
static int capacity(struct lumia_batt *lb, int *pct)
{
	u8 a, b;
	int tries;

	for (tries = 0; tries < 5; tries++) {	/* two equal reads, as the vendor driver does */
		if (rd(lb, FG_SOC, SOC_MONOTONIC_SOC, &a) || rd(lb, FG_SOC, SOC_MONOTONIC_SOC, &b))
			return -EIO;
		if (a == b)
			break;
	}
	if (a != b)
		return -EAGAIN;
	if (a == 0)
		*pct = 0;
	else if (a == FULL_SOC_RAW)
		*pct = 100;
	else
		*pct = DIV_ROUND_CLOSEST((a - 1) * (100 - 2), FULL_SOC_RAW - 2) + 1;
	return 0;
}

static int health(struct lumia_batt *lb)
{
	u8 rt;

	if (rd(lb, BAT_IF, RT_STS, &rt))
		return POWER_SUPPLY_HEALTH_UNKNOWN;
	if (rt & BAT_RT_HOT_HARD)
		return POWER_SUPPLY_HEALTH_OVERHEAT;
	if (rt & BAT_RT_COLD_HARD)
		return POWER_SUPPLY_HEALTH_COLD;
	if (rt & BAT_RT_OV)
		return POWER_SUPPLY_HEALTH_OVERVOLTAGE;
	if (rt & BAT_RT_HOT_SOFT)
		return POWER_SUPPLY_HEALTH_WARM;
	if (rt & BAT_RT_COLD_SOFT)
		return POWER_SUPPLY_HEALTH_COOL;
	return POWER_SUPPLY_HEALTH_GOOD;
}

/* SMBCHG float voltage setting (qpnp-smbcharger.c smbchg_float_voltage_set, in reverse), in mV */
static int vfloat_mv(u8 v)
{
	v &= VFLOAT_MASK;
	if (v >= 0x2c)
		return 4360 + (v - 0x2c) * 20;
	if (v >= 0x2a)
		return 4340 + (v - 0x2a) * 10;
	return 3600 + ((int)v - 0x05) * 20;
}

static int ilim_ua(u8 idx)
{
	return idx < ARRAY_SIZE(ilim_ma) ? ilim_ma[idx] * 1000 : -EINVAL;
}

/*
 * Fuel gauge memory words, read as qpnp-fg.c fg_mem_read does: request access (MEM_INTF_CFG bit 7) unless it is
 * already granted, wait for MEM_AVAIL (polled here; the vendor waits for its interrupt), single reads
 * (MEM_INTF_CTL 0), for each word its address then its 4 data bytes, and the request cleared again whatever
 * happened. The gauge holds back its own memory updates while access is granted, so access is held only for
 * these reads. Battery survey 2 found the request clear and the address register at 0x05cc, the word the
 * firmware reads last.
 */
static int fg_sram_read(struct lumia_batt *lb, const u16 *addr, u8 (*buf)[4], int n)
{
	unsigned int cfg = lb->base[FG_MEMIF] + MEM_INTF_CFG;
	int i, ret, ret2, waited;
	u8 sts, req;

	ret = rd(lb, FG_MEMIF, RT_STS, &sts) ?: rd(lb, FG_MEMIF, MEM_INTF_CFG, &req);
	if (ret)
		return ret;
	if (!((sts & MEM_AVAIL) && (req & RIF_MEM_ACCESS_REQ))) {
		ret = regmap_update_bits(lb->map, cfg, RIF_MEM_ACCESS_REQ, RIF_MEM_ACCESS_REQ);
		for (waited = 0; !ret; waited += 20) {
			ret = rd(lb, FG_MEMIF, RT_STS, &sts);
			if (ret || (sts & MEM_AVAIL))
				break;
			if (waited >= MEM_ACCESS_TIMEOUT_MS)
				ret = -ETIMEDOUT;
			else
				msleep(20);
		}
	}
	if (!ret)
		ret = regmap_write(lb->map, lb->base[FG_MEMIF] + MEM_INTF_CTL, 0);
	for (i = 0; !ret && i < n; i++) {
		u8 a[2] = { addr[i] & 0xff, addr[i] >> 8 };

		ret = regmap_bulk_write(lb->map, lb->base[FG_MEMIF] + MEM_INTF_ADDR_LSB, a, 2) ?:
		      regmap_bulk_read(lb->map, lb->base[FG_MEMIF] + MEM_INTF_RD_DATA0, buf[i], 4);
	}
	ret2 = regmap_update_bits(lb->map, cfg, RIF_MEM_ACCESS_REQ, 0);
	return ret ?: ret2;
}

/* Voltage, current and temperature, converted as qpnp-fg.c update_sram_data does */
static void fg_sram_update(struct lumia_batt *lb)
{
	static const u16 addr[] = { SRAM_VOLTAGE_CURRENT, SRAM_VOLTAGE_CURRENT + 4, SRAM_BATT_TEMP };
	u8 b[ARRAY_SIZE(addr)][4];
	int uv, ua, dc, ret;

	ret = fg_sram_read(lb, addr, b, ARRAY_SIZE(addr));
	if (ret) {
		if (!lb->sram_errors++)
			dev_warn(lb->dev, "fuel gauge memory read failed: %d\n", ret);
		lb->sram_ok = false;
		lb->draining = false;
		return;
	}
	uv = div_u64((u64)(u16)(b[0][1] | b[0][2] << 8) * LSB_16B_NUM, LSB_16B_DEN);
	/* the gauge counts discharge as positive; qpnp-smbcharger.c reports -1 times it, as Linux expects */
	ua = -(int)div_s64((s64)(s16)(b[0][3] | b[1][0] << 8) * LSB_16B_NUM, LSB_16B_DEN);
	dc = (int)(b[2][2] | b[2][3] << 8) * 625 / 1000 - 2730;
	if (uv < 2500000 || uv > 4600000 || dc < -400 || dc > 900) {	/* not a battery reading: report nothing */
		if (!lb->sram_errors++)
			dev_warn(lb->dev, "fuel gauge memory: implausible %d uV, %d uA, %d dC (%*ph %*ph %*ph)\n",
				 uv, ua, dc, 4, b[0], 4, b[1], 4, b[2]);
		lb->sram_ok = false;
		lb->draining = false;
		return;
	}
	if (!lb->sram_ok || lb->log_sram)
		dev_info(lb->dev, "fuel gauge memory: %d uV, %d uA, %d.%d C (%*ph %*ph %*ph)\n", uv, ua, dc / 10,
			 abs(dc % 10), 4, b[0], 4, b[1], 4, b[2]);
	lb->log_sram = false;
	lb->voltage_uv = uv;
	lb->current_ua = ua;
	lb->temp_dc = dc;
	lb->sram_ok = true;
	lb->draining = ua < -DRAIN_UA;
}

static const enum power_supply_property batt_props[] = {
	POWER_SUPPLY_PROP_STATUS,
	POWER_SUPPLY_PROP_CHARGE_TYPE,
	POWER_SUPPLY_PROP_HEALTH,
	POWER_SUPPLY_PROP_PRESENT,
	POWER_SUPPLY_PROP_TECHNOLOGY,
	POWER_SUPPLY_PROP_CAPACITY,
	POWER_SUPPLY_PROP_CHARGE_FULL_DESIGN,
	POWER_SUPPLY_PROP_ENERGY_FULL_DESIGN,
	POWER_SUPPLY_PROP_ENERGY_FULL,
	POWER_SUPPLY_PROP_CONSTANT_CHARGE_CURRENT_MAX,
	POWER_SUPPLY_PROP_CONSTANT_CHARGE_VOLTAGE_MAX,
	POWER_SUPPLY_PROP_VOLTAGE_NOW,
	POWER_SUPPLY_PROP_CURRENT_NOW,
	POWER_SUPPLY_PROP_POWER_NOW,
	POWER_SUPPLY_PROP_TEMP,
};

static int batt_get(struct power_supply *psy, enum power_supply_property prop, union power_supply_propval *val)
{
	struct lumia_batt *lb = power_supply_get_drvdata(psy);
	u8 v;
	int ret;

	switch (prop) {
	case POWER_SUPPLY_PROP_STATUS:
		val->intval = batt_status(lb);
		return 0;
	case POWER_SUPPLY_PROP_CHARGE_TYPE:
		val->intval = charge_type(lb);
		return 0;
	case POWER_SUPPLY_PROP_HEALTH:
		val->intval = health(lb);
		return 0;
	case POWER_SUPPLY_PROP_PRESENT:
		ret = rd(lb, BAT_IF, BAT_PRES_STATUS, &v);
		val->intval = !ret && (v & BAT_PRES);
		return ret;
	case POWER_SUPPLY_PROP_TECHNOLOGY:
		val->intval = POWER_SUPPLY_TECHNOLOGY_LION;
		return 0;
	case POWER_SUPPLY_PROP_CAPACITY:
		return capacity(lb, &val->intval);
	case POWER_SUPPLY_PROP_CHARGE_FULL_DESIGN:
		if (lb->full_design_uah <= 0)
			return -ENODATA;
		val->intval = lb->full_design_uah;
		return 0;
	/*
	 * UPower takes the battery's energy from energy_full when there is one; otherwise it multiplies charge_full
	 * by a design voltage, 10 V when the driver gives none (30 Wh for this 3000 mAh battery, driver test 1).
	 * No capacity learning yet, so the full energy is the design energy.
	 */
	case POWER_SUPPLY_PROP_ENERGY_FULL_DESIGN:
	case POWER_SUPPLY_PROP_ENERGY_FULL:
		if (lb->full_design_uwh <= 0)
			return -ENODATA;
		val->intval = lb->full_design_uwh;
		return 0;
	case POWER_SUPPLY_PROP_CONSTANT_CHARGE_CURRENT_MAX:
		ret = rd(lb, CHGR, FCC_CFG, &v);
		if (ret)
			return ret;
		val->intval = ilim_ua(v & FCC_MASK);
		return val->intval < 0 ? val->intval : 0;
	case POWER_SUPPLY_PROP_CONSTANT_CHARGE_VOLTAGE_MAX:
		ret = rd(lb, CHGR, VFLOAT_CFG, &v);
		if (ret)
			return ret;
		val->intval = vfloat_mv(v) * 1000;
		return 0;
	case POWER_SUPPLY_PROP_VOLTAGE_NOW:
	case POWER_SUPPLY_PROP_CURRENT_NOW:
	case POWER_SUPPLY_PROP_TEMP:
		if (!lb->sram_ok)
			return -ENODATA;
		val->intval = prop == POWER_SUPPLY_PROP_VOLTAGE_NOW ? lb->voltage_uv :
			      prop == POWER_SUPPLY_PROP_CURRENT_NOW ? lb->current_ua : lb->temp_dc;
		return 0;
	/*
	 * UPower takes the energy rate (and so its time estimates) from power_now once the battery reports its
	 * energy; it does not multiply current by voltage then (driver test 2: energy-rate 0 W).
	 */
	case POWER_SUPPLY_PROP_POWER_NOW:
		if (!lb->sram_ok)
			return -ENODATA;
		val->intval = div_s64((s64)lb->voltage_uv * lb->current_ua, 1000000);
		return 0;
	default:
		return -EINVAL;
	}
}

static const enum power_supply_property usb_props[] = {
	POWER_SUPPLY_PROP_ONLINE,
	POWER_SUPPLY_PROP_USB_TYPE,
	POWER_SUPPLY_PROP_INPUT_CURRENT_LIMIT,
};

static int usb_get(struct power_supply *psy, enum power_supply_property prop, union power_supply_propval *val)
{
	struct lumia_batt *lb = power_supply_get_drvdata(psy);
	u8 v, w;
	int ret;

	switch (prop) {
	case POWER_SUPPLY_PROP_ONLINE:
		val->intval = usb_present(lb);
		return 0;
	case POWER_SUPPLY_PROP_USB_TYPE:
		val->intval = usb_type(lb);
		return 0;
	case POWER_SUPPLY_PROP_INPUT_CURRENT_LIMIT:
		/* the limit in effect (after AICL), while USB is the active input */
		ret = rd(lb, USB_CHGPTH, ICL_STS_2, &w) ?: rd(lb, USB_CHGPTH, ICL_STS_1, &v);
		if (ret)
			return ret;
		val->intval = (w & USBIN_ACTIVE_PWR_SRC) ? ilim_ua(v & ICL_STS_MASK) : 0;
		return val->intval < 0 ? val->intval : 0;
	default:
		return -EINVAL;
	}
}

static const enum power_supply_property dc_props[] = {
	POWER_SUPPLY_PROP_ONLINE,
};

static int dc_get(struct power_supply *psy, enum power_supply_property prop, union power_supply_propval *val)
{
	if (prop != POWER_SUPPLY_PROP_ONLINE)
		return -EINVAL;
	val->intval = dc_present(power_supply_get_drvdata(psy));
	return 0;
}

static const struct power_supply_desc batt_desc = {
	.name = "battery",
	.type = POWER_SUPPLY_TYPE_BATTERY,
	.properties = batt_props,
	.num_properties = ARRAY_SIZE(batt_props),
	.get_property = batt_get,
};

/* lumia-uc120-source (supplied_to "usb") changed: a contract came or went; run the poll now (input limit first) */
static void usb_external_power_changed(struct power_supply *psy)
{
	struct lumia_batt *lb = power_supply_get_drvdata(psy);

	if (lb && READ_ONCE(lb->poll_ready))
		mod_delayed_work(system_wq, &lb->poll, 0);
}

static const struct power_supply_desc usb_desc = {
	.name = "usb",
	.type = POWER_SUPPLY_TYPE_USB,
	.usb_types = BIT(POWER_SUPPLY_USB_TYPE_UNKNOWN) | BIT(POWER_SUPPLY_USB_TYPE_SDP) |
		     BIT(POWER_SUPPLY_USB_TYPE_DCP) | BIT(POWER_SUPPLY_USB_TYPE_CDP),
	.properties = usb_props,
	.num_properties = ARRAY_SIZE(usb_props),
	.get_property = usb_get,
	.external_power_changed = usb_external_power_changed,
};

static const struct power_supply_desc dc_desc = {
	.name = "wireless",
	.type = POWER_SUPPLY_TYPE_WIRELESS,
	.properties = dc_props,
	.num_properties = ARRAY_SIZE(dc_props),
	.get_property = dc_get,
};

/* The float voltage and fast-charge current the bootloader sets when it boots on a charger */
static void charger_config(struct lumia_batt *lb)
{
	u8 v;

	if (!rd(lb, CHGR, VFLOAT_CFG, &v) && (v & VFLOAT_MASK) != VFLOAT_4350MV &&
	    !sec_write(lb, CHGR, VFLOAT_CFG, VFLOAT_MASK, VFLOAT_4350MV))
		dev_info(lb->dev, "float voltage %d mV -> %d mV\n", vfloat_mv(v), vfloat_mv(VFLOAT_4350MV));
	if (!rd(lb, CHGR, FCC_CFG, &v) && (v & FCC_MASK) != FCC_2000MA &&
	    !sec_write(lb, CHGR, FCC_CFG, FCC_MASK, FCC_2000MA))
		dev_info(lb->dev, "fast-charge current %d mA -> %d mA\n", ilim_ua(v & FCC_MASK) / 1000,
			 ilim_ua(FCC_2000MA) / 1000);
}

/*
 * Charging enabled, as qpnp-smbcharger.c smbchg_hw_init does ("if charger is disabled, enable it"), with the
 * polarity the bootloader configured (the vendor's code assumes active low; the Lumia's is active high: survey 2,
 * charging with CMD_CHG 0x02, CHGR_CFG2 0x0b). Booted on battery, the charger did not start a charge cycle even
 * at 1500 mA input with 4.35 V / 2000 mA set (charger test 1; the cause was CMD_IL bit 1, see input_limit).
 * Left alone if a pin, not the command, controls it.
 */
static void charge_enable(struct lumia_batt *lb)
{
	u8 cfg2, cmd, want;

	if (rd(lb, CHGR, CHGR_CFG2, &cfg2) || rd(lb, BAT_IF, CMD_CHG, &cmd) || (cfg2 & CHG_EN_SRC_PIN))
		return;
	want = (cfg2 & CHG_EN_ACTIVE_LOW) ? 0 : EN_BAT_CHG;
	if ((cmd & EN_BAT_CHG) != want &&
	    !regmap_update_bits(lb->map, lb->base[BAT_IF] + CMD_CHG, EN_BAT_CHG, want))
		dev_info(lb->dev, "charging was disabled (CMD_CHG 0x%02x, CHGR_CFG2 0x%02x): enabled\n", cmd, cfg2);
}

/*
 * USB input limit by the detected charger (vendor end state: IL_CFG, then high-current mode). Lowering comes first
 * whatever happens; an undetected source (detection takes about a second) gets 500 mA until it is known.
 * A PC port (SDP) gets 900 mA, the USB 3 port rating, not the vendor's 500 mA (USB 2, after enumeration): the phone
 * does not enumerate under Linux, so it cannot tell USB 2 from 3, and 500 mA did not cover the desktop's load
 * (2026-12-16: -55 mA at the battery, 81 %). AICL (on, USB_AICL_CFG bit 2) lowers it on a port whose voltage sags.
 * CMD_IL bit 1 (USB 500 mA mode) is set too: the vendor driver never clears it in high-current mode, so it stays at
 * its reset value 1. The UEFI's charging setup leaves it 0 (CMD_IL 0x05), and every boot with that state (charger
 * tests 1-3, 2026-12-15) never enabled charging on insertion, while every boot with it set did.
 */
/*
 * The PD contract's limit as an ilim_ma index, or -1: lumia-uc120-source (supplied_to "usb") online with USB type PD,
 * the largest step not above its current_max (2000 mA, the table's top, for the dock's 2 A).
 */
static int pd_limit(struct lumia_batt *lb)
{
	union power_supply_propval on = {}, type = {}, ua = {};
	int i;

	if (power_supply_get_property_from_supplier(lb->usb, POWER_SUPPLY_PROP_ONLINE, &on) || !on.intval ||
	    power_supply_get_property_from_supplier(lb->usb, POWER_SUPPLY_PROP_USB_TYPE, &type) ||
	    type.intval != POWER_SUPPLY_USB_TYPE_PD ||
	    power_supply_get_property_from_supplier(lb->usb, POWER_SUPPLY_PROP_CURRENT_MAX, &ua))
		return -1;
	for (i = ARRAY_SIZE(ilim_ma) - 1; i >= 0 && ilim_ma[i] * 1000 > ua.intval; i--)
		;
	return i;
}

static void input_limit(struct lumia_batt *lb, int type)
{
	u8 want = (type == POWER_SUPPLY_USB_TYPE_DCP || type == POWER_SUPPLY_USB_TYPE_CDP) ? IL_1500MA :
		  type == POWER_SUPPLY_USB_TYPE_SDP ? IL_900MA : IL_500MA;
	const u8 mode = USBIN_HC_MODE | USB51_500MA;
	int pd = type == POWER_SUPPLY_USB_TYPE_UNKNOWN ? -1 : pd_limit(lb);	/* removed or not detected yet: no PD */
	u8 il, cmd;

	if (pd > want)
		want = pd;
	if (rd(lb, USB_CHGPTH, IL_CFG, &il) || rd(lb, USB_CHGPTH, CMD_IL, &cmd))
		return;
	if ((il & IL_MASK) != want) {
		if (sec_write(lb, USB_CHGPTH, IL_CFG, IL_MASK, want))
			return;
		dev_info(lb->dev, "USB input limit %d mA -> %d mA (type %d%s)\n", ilim_ua(il & IL_MASK) / 1000,
			 ilim_ua(want) / 1000, type, pd == want ? ", PD contract" : "");
		lb->aicl_rerun = true;
	}
	if ((cmd & mode) != mode && !regmap_update_bits(lb->map, lb->base[USB_CHGPTH] + CMD_IL, mode, mode)) {
		dev_info(lb->dev, "USB input mode (CMD_IL) 0x%02x -> 0x%02x\n", cmd, (u8)(cmd | mode));
		lb->aicl_rerun = true;
	}
}

/* The AICL state (reads only): ICL_STS_1 bit 5 done, ICL_STS_2 bits 5:4 the mode, RT_STS bit 5, FV_STS bit 6 */
static void aicl_state(struct lumia_batt *lb, char *buf, size_t len)
{
	u8 c1, c2, rt, fv, cfg;

	if (rd(lb, USB_CHGPTH, ICL_STS_1, &c1) || rd(lb, USB_CHGPTH, ICL_STS_2, &c2) ||
	    rd(lb, USB_CHGPTH, RT_STS, &rt) || rd(lb, CHGR, FV_STS, &fv) || rd(lb, USB_CHGPTH, CHGPTH_CFG, &cfg)) {
		scnprintf(buf, len, "read failed");
		return;
	}
	scnprintf(buf, len, "icl1 %02x icl2 %02x usb_rt %02x fv_sts %02x chgpth_cfg %02x (%s, AICL %s, limit in effect %d mA)",
		  c1, c2, rt, fv, cfg, FIELD_GET(ICL_MODE, c2) ? "not high-current" : "high-current",
		  (c1 & AICL_STS) ? "done" : "not done", ilim_ua(c1 & ICL_STS_MASK) / 1000);
}

/*
 * aicl (default on): at the first poll, after the input limit is set, hand the USB mode to the CMD_IL bits as
 * qpnp-smbcharger's hw_init does ("control USB suspend via command bits and set correct 100/500mA polarity":
 * CHGPTH_CFG USB51_COMMAND_POL | USB51AC_CTRL = 0); then, with a detected source, after each input-limit change,
 * rerun AICL as smbchg_rerun_aicl does (USB_AICL_CFG bit 2 off, 50 ms, on), logging the state before and 1 s after.
 */
static void aicl_update(struct lumia_batt *lb)
{
	char before[200], after[200];
	u8 cfg;
	int ret;

	if (!aicl)
		return;
	if (!lb->aicl_cfg_done) {
		lb->aicl_cfg_done = true;
		lb->aicl_rerun = true;
		if (rd(lb, USB_CHGPTH, CHGPTH_CFG, &cfg)) {
			dev_info(lb->dev, "AICL: CHGPTH_CFG not read\n");
		} else if (cfg & (USB51_COMMAND_POL | USB51AC_CTRL)) {
			ret = sec_write(lb, USB_CHGPTH, CHGPTH_CFG, USB51_COMMAND_POL | USB51AC_CTRL, 0);
			dev_info(lb->dev, "AICL: CHGPTH_CFG 0x%02x -> 0x%02x (%d): USB mode by the CMD_IL bits, as qpnp-smbcharger\n",
				 cfg, (u8)(cfg & ~(USB51_COMMAND_POL | USB51AC_CTRL)), ret);
		} else {
			dev_info(lb->dev, "AICL: CHGPTH_CFG 0x%02x: the CMD_IL bits already set the USB mode\n", cfg);
		}
	}
	if (!lb->aicl_rerun || !usb_present(lb) || usb_type(lb) == POWER_SUPPLY_USB_TYPE_UNKNOWN)
		return;
	lb->aicl_rerun = false;
	aicl_state(lb, before, sizeof(before));
	ret = sec_write(lb, USB_CHGPTH, USB_AICL_CFG, AICL_EN, 0);
	if (ret) {
		dev_info(lb->dev, "AICL: off failed (%d), no rerun\n", ret);
		return;
	}
	msleep(50);
	ret = sec_write(lb, USB_CHGPTH, USB_AICL_CFG, AICL_EN, AICL_EN);
	if (ret)	/* AICL must not stay off */
		ret = sec_write(lb, USB_CHGPTH, USB_AICL_CFG, AICL_EN, AICL_EN);
	msleep(1000);
	aicl_state(lb, after, sizeof(after));
	dev_info(lb->dev, "AICL rerun (on again: %d): before: %s; 1 s after: %s\n", ret, before, after);
}

/*
 * Charger survey (reads only): how the input was detected and limited, logged at probe and at each input change.
 * IDEV_STS bits 7:4 = SDP, other, DCP, CDP (lowest set bit wins); HVDCP_STS: high-voltage (QC) charger seen.
 */
static void log_input(struct lumia_batt *lb)
{
	static const struct { int p; u8 off; const char *name; } r[] = {
		{ MISC, IDEV_STS, "idev" }, { USB_CHGPTH, RT_STS, "usb_rt" }, { USB_CHGPTH, INPUT_STS, "input" },
		{ USB_CHGPTH, ICL_STS_1, "icl1" }, { USB_CHGPTH, ICL_STS_2, "icl2" },
		{ USB_CHGPTH, USBIN_HVDCP_STS, "hvdcp" }, { USB_CHGPTH, CMD_IL, "cmd_il" },
		{ USB_CHGPTH, IL_CFG, "il_cfg" }, { USB_CHGPTH, USB_AICL_CFG, "aicl_cfg" },
		{ USB_CHGPTH, CHGPTH_CFG, "chgpth_cfg" }, { USB_CHGPTH, USBIN_CHGR_CFG, "usbin_cfg" },
		{ CHGR, FV_STS, "fv_sts" },
		{ CHGR, CHGR_STS, "chgr_sts" }, { CHGR, RT_STS, "chgr_rt" }, { CHGR, CHGR_CFG2, "cfg2" },
		{ CHGR, SFT_CFG, "sft" }, { CHGR, VFLOAT_CFG, "vfloat" }, { CHGR, FCC_CFG, "fcc" },
		{ BAT_IF, CMD_CHG, "cmd_chg" }, { BAT_IF, RT_STS, "bat_rt" },
		{ MISC, RT_STS, "misc_rt" }, { MISC, WD_CFG, "wd_cfg" }, { CHGR, INT_LATCHED_STS, "chgr_lat" },
		{ BAT_IF, INT_LATCHED_STS, "bat_lat" }, { MISC, INT_LATCHED_STS, "misc_lat" },
	};
	char buf[400];
	int i, n = 0;
	u8 v;

	for (i = 0; i < ARRAY_SIZE(r); i++)
		n += scnprintf(buf + n, sizeof(buf) - n, rd(lb, r[i].p, r[i].off, &v) ? " %s ?" : " %s %02x",
			       r[i].name, v);
	dev_info(lb->dev, "input:%s\n", buf);
}

/*
 * Periodic input check (reads only, input_log seconds): the input current limit in effect after AICL (ICL_STS_1
 * bits 4:0, an ilim_ma index; AICL lowers it when the source's voltage sags), the configured limit (IL_CFG), and
 * the charger state, with the fuel gauge's last battery current. icl2 = ICL_STS_2 (bit 1: USB is the active source).
 * bat_rt, misc_rt and wd (MISC WD_CFG) as in log_input; the battery temperature with the current.
 */
static void log_input_now(struct lumia_batt *lb)
{
	u8 icl1, icl2, in, il, chg, chg_rt, bat_rt, misc_rt, wd;

	if (rd(lb, USB_CHGPTH, ICL_STS_1, &icl1) || rd(lb, USB_CHGPTH, ICL_STS_2, &icl2) ||
	    rd(lb, USB_CHGPTH, INPUT_STS, &in) || rd(lb, USB_CHGPTH, IL_CFG, &il) ||
	    rd(lb, CHGR, CHGR_STS, &chg) || rd(lb, CHGR, RT_STS, &chg_rt) || rd(lb, BAT_IF, RT_STS, &bat_rt) ||
	    rd(lb, MISC, RT_STS, &misc_rt) || rd(lb, MISC, WD_CFG, &wd))
		return;
	if (lb->sram_ok)
		dev_info(lb->dev, "input now: limit in effect %d mA (icl1 %02x, icl2 %02x), set %d mA, input %02x, chgr_sts %02x, chgr_rt %02x, bat_rt %02x, misc_rt %02x, wd %02x; battery %d mA, %d mV, %d.%d C\n",
			 ilim_ua(icl1 & ICL_STS_MASK) / 1000, icl1, icl2, ilim_ua(il & IL_MASK) / 1000, in, chg, chg_rt,
			 bat_rt, misc_rt, wd, lb->current_ua / 1000, lb->voltage_uv / 1000, lb->temp_dc / 10,
			 abs(lb->temp_dc % 10));
	else
		dev_info(lb->dev, "input now: limit in effect %d mA (icl1 %02x, icl2 %02x), set %d mA, input %02x, chgr_sts %02x, chgr_rt %02x, bat_rt %02x, misc_rt %02x, wd %02x\n",
			 ilim_ua(icl1 & ICL_STS_MASK) / 1000, icl1, icl2, ilim_ua(il & IL_MASK) / 1000, in, chg, chg_rt,
			 bat_rt, misc_rt, wd);
}

/* A charge cycle is running: CHGR_STS charge type pre, fast or taper (taper stays after a full charge ends) */
static bool charge_cycle(struct lumia_batt *lb)
{
	u8 sts;

	return !rd(lb, CHGR, CHGR_STS, &sts) && FIELD_GET(CHGR_STS_TYPE, sts) != CHG_TYPE_NONE;
}

/*
 * Pet the charger watchdog when it is on (WD_CFG bit 0), as Windows does (qcpmic8994.sys PET_WDOG): unlock the MISC
 * peripheral (SEC_ACCESS 0xa5), then bit 7 of MISC 0x40, written even if it reads back set (regmap_write_bits; a
 * skipped write would leave the unlock armed). At probe and at every poll (10 s, 1 s while the charger detection
 * runs); the watchdog expired about 50 s into the boots that did not pet it.
 */
static void wdog_pet(struct lumia_batt *lb)
{
	u8 cfg;
	int ret;

	if (!wdog || rd(lb, MISC, WD_CFG, &cfg))
		return;
	if (!(cfg & WD_EN)) {
		if (!lb->wd_logged || cfg != lb->wd_cfg)
			dev_info(lb->dev, "charger watchdog off (WD_CFG 0x%02x): not petted\n", cfg);
		lb->wd_logged = true;
		lb->wd_cfg = cfg;
		return;
	}
	ret = regmap_write(lb->map, lb->base[MISC] + SEC_ACCESS, SEC_ACCESS_VALUE) ?:
	      regmap_write_bits(lb->map, lb->base[MISC] + WDOG_PET, WDOG_PET_BIT, WDOG_PET_BIT);
	if (ret) {
		if (!lb->wd_errors++)
			dev_warn(lb->dev, "charger watchdog: pet failed (%d)\n", ret);
		return;
	}
	if (!lb->wd_logged || cfg != lb->wd_cfg)
		dev_info(lb->dev, "charger watchdog on (WD_CFG 0x%02x): petted at every poll (MISC 0x40 bit 7)\n", cfg);
	lb->wd_logged = true;
	lb->wd_cfg = cfg;
}

/*
 * Charge enable off for 200 ms and on again (BAT_IF CMD_CHG, polarity from CHGR_CFG2 as in charge_enable; charger
 * test 3 did the same). charge_enable puts it back at the next poll if the second write fails.
 */
static int charge_restart(struct lumia_batt *lb)
{
	u8 cfg2, on;
	int ret;

	ret = rd(lb, CHGR, CHGR_CFG2, &cfg2);
	if (ret)
		return ret;
	if (cfg2 & CHG_EN_SRC_PIN)
		return -EPERM;
	on = (cfg2 & CHG_EN_ACTIVE_LOW) ? 0 : EN_BAT_CHG;
	ret = regmap_update_bits(lb->map, lb->base[BAT_IF] + CMD_CHG, EN_BAT_CHG, on ^ EN_BAT_CHG);
	if (ret)
		return ret;
	msleep(200);
	return regmap_update_bits(lb->map, lb->base[BAT_IF] + CMD_CHG, EN_BAT_CHG, on);
}

#define WDOG_RESTART_MS		15000

/*
 * After the poll's pet: log the watchdog's expired status (MISC RT_STS bit 2) when it changes. A stop it caused
 * anyway (input present, no charge cycle, bit 2 set; on 2026-12-23 and 25 such a stop lasted through re-plugs until
 * a power cycle) gets one charging restart 15 s later if the pets have not brought charging back, only with no
 * battery temperature or voltage fault, no termination and no inhibit (and charger=1); its outcome is logged 15 s
 * after that. Once per stop: a new stop needs a charge cycle or the input's removal first.
 */
static void wdog_check(struct lumia_batt *lb, bool input, bool cycle)
{
	u8 misc_rt, chgr_rt, bat_rt, cfg = 0;
	bool expired;
	int ret;

	if (rd(lb, MISC, RT_STS, &misc_rt))
		return;
	expired = misc_rt & MISC_RT_WDOG;
	if (expired != lb->wd_expired)
		dev_info(lb->dev, rd(lb, MISC, WD_CFG, &cfg) ? "charger watchdog %s (misc_rt 0x%02x)\n" :
			 "charger watchdog %s (misc_rt 0x%02x, WD_CFG 0x%02x)\n",
			 expired ? "expired" : "no longer expired", misc_rt, cfg);
	lb->wd_expired = expired;

	if (!input || cycle) {
		if (lb->wd_restarted && !lb->wd_reported)
			dev_info(lb->dev, "charger watchdog: charging %s after the restart\n",
				 cycle ? "running again" : "input removed");
		lb->wd_stuck = lb->wd_restarted = lb->wd_reported = false;
		return;
	}
	if (!expired && !lb->wd_stuck)
		return;
	if (!lb->wd_stuck) {
		lb->wd_stuck = true;
		lb->wd_stuck_at = jiffies;
		return;
	}
	if (!lb->wd_restarted) {
		if (!wdog || !charger || time_before(jiffies, lb->wd_stuck_at + msecs_to_jiffies(WDOG_RESTART_MS)))
			return;
		if (rd(lb, CHGR, RT_STS, &chgr_rt) || rd(lb, BAT_IF, RT_STS, &bat_rt))
			return;
		lb->wd_restarted = true;
		lb->wd_restart_at = jiffies;
		if ((bat_rt & (BAT_RT_HOT_HARD | BAT_RT_HOT_SOFT | BAT_RT_COLD_HARD | BAT_RT_COLD_SOFT | BAT_RT_OV)) ||
		    (chgr_rt & (CHGR_RT_TCC_REACHED | CHGR_RT_INHIBIT))) {
			lb->wd_reported = true;
			dev_info(lb->dev, "charger watchdog: charging stopped, not restarted (chgr_rt 0x%02x, bat_rt 0x%02x)\n",
				 chgr_rt, bat_rt);
			return;
		}
		ret = charge_restart(lb);
		dev_info(lb->dev, "charger watchdog: charging stopped for %u s with the input present: charge enable cycled (%d)\n",
			 jiffies_to_msecs(jiffies - lb->wd_stuck_at) / 1000, ret);
		return;
	}
	if (!lb->wd_reported && time_after_eq(jiffies, lb->wd_restart_at + msecs_to_jiffies(WDOG_RESTART_MS))) {
		lb->wd_reported = true;
		dev_warn(lb->dev, "charger watchdog: charging did not start again after the restart\n");
		log_input(lb);
	}
}

/*
 * No interrupts yet: every 10 s, a change of status, capacity or input is announced to userspace (UPower); every
 * 30 s the voltage, current and temperature are read from the fuel gauge's memory.
 */
static void lumia_batt_poll(struct work_struct *work)
{
	struct lumia_batt *lb = container_of(to_delayed_work(work), struct lumia_batt, poll);
	int status, usb = usb_present(lb), dc = dc_present(lb), type = usb_type(lb), cap = -1;
	unsigned long next = msecs_to_jiffies(POLL_MS);
	bool cycle;

	wdog_pet(lb);
	if (charger) {
		input_limit(lb, type);
		aicl_update(lb);
		charger_config(lb);
		charge_enable(lb);
		if (usb && type == POWER_SUPPLY_USB_TYPE_UNKNOWN && lb->detect_polls++ < 10)
			next = msecs_to_jiffies(1000);	/* detection still running: look again soon */
		else if (!usb || type != POWER_SUPPLY_USB_TYPE_UNKNOWN)
			lb->detect_polls = 0;
	}
	if (usb != lb->last_usb || dc != lb->last_dc || type != lb->last_type) {
		/* the last reading is from before the input changed: read again at the next poll, once it settles */
		lb->draining = false;
		lb->sram_next = jiffies + msecs_to_jiffies(POLL_MS / 2);
		lb->log_sram = true;
		log_input(lb);
		/* first periodic line once AICL has had time to settle */
		lb->input_next = jiffies + msecs_to_jiffies(input_log * 1000);
	}
	if (sram && time_after_eq(jiffies, lb->sram_next)) {
		fg_sram_update(lb);
		lb->sram_next = jiffies + msecs_to_jiffies(SRAM_PERIOD_MS);
	}
	if (input_log && (usb || dc) && time_after_eq(jiffies, lb->input_next)) {
		log_input_now(lb);
		lb->input_next = jiffies + msecs_to_jiffies(input_log * 1000);
	}
	/*
	 * A charge cycle ending or starting again while the input stays the same (an input change is logged above):
	 * every register of the input line at that moment (reads only). 2026-12-23: two boots stopped charging this
	 * way about a minute in, and a full line was only logged at the next input change, too late to see why.
	 */
	cycle = (usb || dc) && charge_cycle(lb);
	if ((usb || dc) && cycle != lb->last_cycle && usb == lb->last_usb && dc == lb->last_dc &&
	    type == lb->last_type) {
		int pct = -1;

		capacity(lb, &pct);
		if (lb->sram_ok)
			dev_info(lb->dev, "charge cycle %s, input unchanged: capacity %d%%, battery %d mA, %d mV, %d.%d C\n",
				 cycle ? "running again" : "ended", pct, lb->current_ua / 1000, lb->voltage_uv / 1000,
				 lb->temp_dc / 10, abs(lb->temp_dc % 10));
		else
			dev_info(lb->dev, "charge cycle %s, input unchanged: capacity %d%%\n",
				 cycle ? "running again" : "ended", pct);
		log_input(lb);
	}
	wdog_check(lb, usb || dc, cycle);
	lb->last_cycle = cycle;
	status = batt_status(lb);
	capacity(lb, &cap);
	if (usb != lb->last_usb)
		power_supply_changed(lb->usb);
	if (dc != lb->last_dc)
		power_supply_changed(lb->dc);
	if (status != lb->last_status || cap != lb->last_capacity || usb != lb->last_usb || dc != lb->last_dc)
		power_supply_changed(lb->batt);
	if (status != lb->last_status || usb != lb->last_usb || dc != lb->last_dc)
		dev_info(lb->dev, "status %d, capacity %d%%, usb %d, wireless %d\n", status, cap, usb, dc);
	lb->last_status = status;
	lb->last_capacity = cap;
	lb->last_usb = usb;
	lb->last_dc = dc;
	lb->last_type = type;
	schedule_delayed_work(&lb->poll, next);
}

/* USB source detected or removed: run the poll now (input limit first) */
static irqreturn_t lumia_batt_usb_irq(int irq, void *data)
{
	struct lumia_batt *lb = data;

	mod_delayed_work(system_wq, &lb->poll, 0);
	return IRQ_HANDLED;
}

static void lumia_batt_stop(void *data)
{
	struct lumia_batt *lb = data;

	disable_delayed_work_sync(&lb->poll);	/* not cancel: a late usb_external_power_changed queues nothing */
	if (charger)	/* whatever is plugged in next must start at 500 mA */
		input_limit(lb, POWER_SUPPLY_USB_TYPE_UNKNOWN);
}

static int lumia_batt_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct power_supply_config cfg = { .fwnode = dev_fwnode(dev) };
	struct power_supply_battery_info *info;
	struct lumia_batt *lb;
	int i, irq, ret, cap = -1;
	u8 t, s;

	lb = devm_kzalloc(dev, sizeof(*lb), GFP_KERNEL);
	if (!lb)
		return -ENOMEM;
	lb->dev = dev;
	lb->map = dev_get_regmap(dev->parent, NULL);
	if (!lb->map)
		return dev_err_probe(dev, -ENODEV, "no PMIC regmap\n");

	for (i = 0; i < NUM_PERPH; i++) {
		u32 base;
		int idx = of_property_match_string(dev->of_node, "reg-names", perph[i].name);

		if (idx < 0 || of_property_read_u32_index(dev->of_node, "reg", idx, &base))
			return dev_err_probe(dev, -EINVAL, "no \"%s\" peripheral in the device tree\n", perph[i].name);
		lb->base[i] = base;
		ret = rd(lb, i, PERPH_TYPE, &t) ?: rd(lb, i, PERPH_SUBTYPE, &s);
		if (ret)
			return dev_err_probe(dev, ret, "%s at 0x%04x: read failed\n", perph[i].name, base);
		if (t != perph[i].type || s != perph[i].subtype)
			return dev_err_probe(dev, -ENODEV, "%s at 0x%04x: type 0x%02x subtype 0x%02x, expected 0x%02x 0x%02x\n",
					     perph[i].name, base, t, s, perph[i].type, perph[i].subtype);
	}

	wdog_pet(lb);	/* first, before the watchdog can expire (about 50 s into the boot when nothing petted it) */

	cfg.drv_data = lb;
	lb->batt = devm_power_supply_register(dev, &batt_desc, &cfg);
	if (IS_ERR(lb->batt))
		return dev_err_probe(dev, PTR_ERR(lb->batt), "battery power supply\n");
	if (!power_supply_get_battery_info(lb->batt, &info)) {	/* the device tree's monitored-battery node */
		lb->full_design_uah = info->charge_full_design_uah;
		lb->full_design_uwh = info->energy_full_design_uwh;
	}
	cfg.fwnode = NULL;	/* the battery node is the battery's only */
	lb->usb = devm_power_supply_register(dev, &usb_desc, &cfg);
	if (IS_ERR(lb->usb))
		return dev_err_probe(dev, PTR_ERR(lb->usb), "usb power supply\n");
	lb->dc = devm_power_supply_register(dev, &dc_desc, &cfg);
	if (IS_ERR(lb->dc))
		return dev_err_probe(dev, PTR_ERR(lb->dc), "wireless power supply\n");

	lb->last_status = batt_status(lb);
	capacity(lb, &cap);
	lb->last_capacity = cap;
	lb->last_usb = usb_present(lb);
	lb->last_dc = dc_present(lb);
	lb->last_cycle = (lb->last_usb || lb->last_dc) && charge_cycle(lb);
	INIT_DELAYED_WORK(&lb->poll, lumia_batt_poll);
	lb->last_type = usb_type(lb);
	ret = devm_add_action_or_reset(dev, lumia_batt_stop, lb);
	if (ret)
		return ret;
	/* after the stop action, so that the interrupt is freed before the work is cancelled */
	irq = platform_get_irq_byname_optional(pdev, "usbin-src-det");
	if (irq > 0) {
		ret = devm_request_threaded_irq(dev, irq, NULL, lumia_batt_usb_irq, IRQF_ONESHOT,
						"lumia-battery-usbin", lb);
		if (ret)
			return dev_err_probe(dev, ret, "usbin-src-det interrupt\n");
	} else if (charger) {
		dev_warn(dev, "no usbin-src-det interrupt: input limit checked every %d s only\n", POLL_MS / 1000);
	}
	lb->sram_next = jiffies;
	lb->input_next = jiffies + msecs_to_jiffies(input_log * 1000);	/* 0 would read as "in the future" for 5 min */
	log_input(lb);
	WRITE_ONCE(lb->poll_ready, true);	/* every field the poll uses is set */
	schedule_delayed_work(&lb->poll, msecs_to_jiffies(2000));	/* the first memory read off the probe path */

	dev_info(dev, "PMI8994 charger and fuel gauge: status %d, capacity %d%%, usb %d, wireless %d, "
		 "design capacity %d uAh, %d uWh\n", lb->last_status, cap, lb->last_usb, lb->last_dc, lb->full_design_uah,
		 lb->full_design_uwh);
	return 0;
}

static const struct of_device_id lumia_batt_of_match[] = {
	{ .compatible = "lumia,pmi8994-battery" },
	{ }
};
MODULE_DEVICE_TABLE(of, lumia_batt_of_match);

static struct platform_driver lumia_batt_driver = {
	.probe = lumia_batt_probe,
	.driver = {
		.name = "lumia-pmi8994-battery",
		.of_match_table = lumia_batt_of_match,
	},
};
module_platform_driver(lumia_batt_driver);

MODULE_DESCRIPTION("Lumia 950 PMI8994 charger and fuel gauge status");
MODULE_LICENSE("GPL");

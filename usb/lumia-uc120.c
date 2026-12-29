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
 * The port is a sink (never 5 V out) and a device (UFP) port; only pd_log=3 (below) makes it the USB host.
 *
 * Writes: only the two kinds the VBUS-mirror test ran on the phone: register 5 with only bit 6 changed from the
 * value just read, and register 2 with exactly the bits just read. uc120_write refuses anything else; uc120_read
 * refuses the command register 0x00, the FIFOs 0x10/0x11 and the calibration registers 0x12-0x1B. (pd_log adds
 * uc120_pd_write and uc120_pd_read, below; both refuse everything unless pd_log is set.)
 * SPI clock: 4.8 MHz, set at probe (spi->max_speed_hz, which every transfer takes). The DT's 5 MHz ran at 9.6 MHz:
 * the clock driver rounds a rate up to its table (0.96, 4.8, 9.6 MHz, ...), and at 9.6 MHz long RX FIFO reads lost
 * a byte (dock test 2b run 2: 4 of 5 Discover Identity ACKs). Windows clocks the UC120 at 4.5 MHz. The probe reads
 * its registers at the DT's clock (as every boot before), then again at 4.8 MHz, and keeps 4.8 MHz only if both agree.
 * The RX FIFO's framing depends on the clock (uc120_pd_read): at 4.8 MHz it is Windows' framing.
 * Binding: no of_match (nothing binds by itself); lumia-usbnet starts lumia-uc120 (the script) at boot, which binds
 * spi0.0 through sysfs (the device's override, then bind), unless D:\linux\nouc120.flag or a USB-C test runs.
 *
 * pd_log=1 (dock test 1, D:\linux\pdlog.flag, one boot; USBC-DESIGN.md "Dock test 1"; off by default): listen to the
 * Power Delivery messages a dock or charger sends, and log them decoded. Nothing is ever sent and the UC120's own
 * GoodCRC answers stay off (register 4 bit 7, Windows' EnableGoodCRC), so the partner never sees a PD partner: it
 * repeats its Source_Capabilities and gives up, and keeps offering its Type-C current. Stage A, at probe: register 3
 * 0xfc -> 0xff (the TX-done and RX interrupts on, as Windows has them). If the first attach after that brings no
 * message, stage B at the following detach: Windows' D0-entry and interrupt-enable writes (4 = 0x06, 5 = 0x88,
 * 0x0D = 0x02, 2 = 0xff, 3 = 0xff, 4 = 0x07, 5 = 0x08). Messages are read from the RX FIFO (0x11) only after register
 * 1 gave their length. Also logged at probe: the calibration registers 0x12-0x1B (read only). Nothing is put back:
 * the settings stay until the next boot. uc120_pd_write refuses everything but those pairs.
 *
 * pd_log=2 (dock test 2a, D:\linux\pdsink.flag, one boot; USBC-DESIGN.md "Dock tests"): the same stages, and at each
 * attach PD on the way Windows has it for a sink (uc120_pd_on: register 4 bit 1 off, register 5 bit 2 = UFP, register
 * 4 bit 7 = the UC120's own GoodCRC; all back at detach), so the partner sees a PD sink, and the answers of a 5 V-only sink (Windows' tyc.dll formats): Source_Capabilities whose first object is the fixed 5 V
 * supply -> Request for object 1 (5 V, at most 3 A; never another object); Get_Sink_Cap -> Sink_Capabilities (Windows'
 * 5 V 3 A object); Soft_Reset -> Accept; Get_Source_Cap, DR_Swap, PR_Swap, VCONN_Swap -> Reject; with a contract,
 * the structured VDM requests get Windows' UFP answers (uc120_pd_vdm: Discover Identity -> ACK with Windows'
 * identity, Discover Modes for DisplayPort -> ACK with Windows' DP mode, the other discovery, Enter Mode and Exit Mode
 * -> NAK); the rest is logged only. uc120_pd_tx is the only writer of the TX FIFO (0x10) and register 0 (the TX
 * length; never 0x20, Hard Reset) and sends only those messages. After 2 Hard Resets from the partner PD goes off for
 * the rest of the boot.
 *
 * pd_log=3 (dock test 2b, D:\linux\pdsink.flag with the word host on a D:\linux\usbhost.flag boot, one boot;
 * USBC-DESIGN.md "Dock test 2b design"): pd_log=2, and, only if the dwc3 core is a USB host this boot (its dr_mode
 * reads "host": usb/talkman-usb-host.dtso; else pd_log=2), the first DR_Swap of a contract is accepted, as Windows'
 * Handle_DR_SWAP_PD_Message: after the Accept's GoodCRC register 5 bit 2 off (data role DFP, uc120_pd_set_role), the
 * Type-C class's data role host, our headers DFP, and 5 ms later Discover Identity to the partner (its answer is
 * logged). A second DR_Swap, PR_Swap and VCONN_Swap: Reject; VDM requests while DFP: not answered. A Hard Reset or a
 * detach: UFP again. The power role never changes (sink): nothing here drives VBUS, the dock powers the port.
 * pd_log >= 2: stage B at probe when nothing is attached (else at the first detach, the probe's attach included), so
 * the first plug-in is answered (dock runs 3 and 4: every stage-A attach was unreadable).
 * pd_log >= 2 also registers the power supply "lumia-uc120-source" (USBC-DESIGN.md "The PD contract's 2 A to the
 * charger"), as TCPM's tcpm-source-psy: online while a partner is attached, USB type PD with the contract's current
 * as current_max (C and 0 without a contract), 5 V; supplied_to "usb", so the battery driver (lumia-pmi8994-battery)
 * hears each change and sets the charger's input limit from the contract, as Windows charges at the contract's
 * current (tyc.dll ReportPDContract -> UcmCx). Read-only; only on those test boots.
 */
#include <linux/bits.h>
#include <linux/delay.h>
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
#define UC120_SPI_HZ 4800000			/* the clock table's step below 5 MHz (Windows: 4.5 MHz) */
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
/* pd_log (dock test 1) */
#define UC120_RX_STATUS 0x01			/* after RX / TX done: bits 5-7 code, bits 0-4 RX length */
#define UC120_INT_ENABLE 0x03			/* the UEFI leaves 0xfc (TX done and RX off), Windows writes 0xff */
#define UC120_CTRL_A 0x04			/* bit 0 interrupt line on; bit 7 automatic GoodCRC (left off) */
#define UC120_CONFIG 0x0d			/* low 2 bits = 2 in Windows' D0 entry */
#define INT_TX_DONE BIT(0)
#define INT_RX BIT(1)
#define RX_CODE(v) ((v) >> 5)
#define RX_LEN(v) ((v) & 0x1f)
#define PD_MAX_MSG 30				/* a header and 7 data objects */
#define PD_FULL_LOGS 12				/* messages per stage logged in full even when repeated */
#define PD_CLEAR_ROUNDS 8
/* pd_log=2 (dock test 2a) */
#define CTRL_A_GOODCRC BIT(7)
#define CTRL_A_DETACHED BIT(1)			/* set while detached; Windows clears it at each attach */
#define CTRL_B_UFP BIT(2)			/* data role, set = UFP (tyc: IOCTL 0x22c00d with 0) */
#define CTRL_B_PD_OK (BIT(2) | BIT(3) | VBUS_BIT)	/* the register 5 bits uc120_pd_on works with */
#define PD_HDR_FIXED_MASK 0x81f0		/* extended, power role, spec revision, data role, type bit 4 */
#define PD_HDR_FIXED 0x0040			/* what we send: not extended, sink, rev 2.0, UFP */
#define PD_HDR_DFP BIT(5)			/* data role DFP: pd_log=3 after an accepted DR_Swap only */
#define PD_CTRL_ACCEPT 3
#define PD_CTRL_REJECT 4
#define PD_CTRL_PS_RDY 6
#define PD_CTRL_GET_SOURCE_CAP 7
#define PD_CTRL_GET_SINK_CAP 8
#define PD_CTRL_DR_SWAP 9
#define PD_CTRL_PR_SWAP 10
#define PD_CTRL_VCONN_SWAP 11
#define PD_CTRL_WAIT 12
#define PD_CTRL_SOFT_RESET 13
#define PD_DATA_SOURCE_CAP 1
#define PD_DATA_REQUEST 2
#define PD_DATA_SINK_CAP 4
#define PD_DATA_VDM 15
#define VDM_STRUCTURED BIT(15)
#define VDM_SVID_PD 0xff00
#define VDM_SVID_DP 0xff01
#define VDM_DISCOVER_IDENTITY 1
#define VDM_DISCOVER_MODES 3
#define VDM_EXIT_MODE 5			/* commands 1-5: Discover Identity, SVIDs, Modes, Enter Mode, Exit Mode */
#define VDM_TYPE_NAK 2
/* Windows' VDM answers as a UFP (tyc.dll SendDiscoverIdentityAckResponse, SendDiscovermodesAckResponse) */
#define VDM_ID_ACK 0xff008041			/* PD SVID, structured, VDM 1.0, ACK, Discover Identity */
#define VDM_ID_REQUEST 0xff008001		/* the same, request: what Windows sends as the new DFP */
#define VDM_ACK_MASK 0xffff80df			/* SVID, structured, command type, command */
#define VDM_ID_HEADER 0xd400045e		/* USB host + device, peripheral, modal operation, VID 0x045e */
#define VDM_CERT_STAT 0x00000000		/* XID 0 */
#define VDM_PRODUCT 0x0a000000			/* PID 0x0a00, bcdDevice 0 */
#define VDM_MODES_ACK 0xff018043		/* DisplayPort SVID, structured, VDM 1.0, ACK, Discover Modes */
#define VDM_DP_MODE 0x00001446			/* DFP_D (DP source), DP 1.3 signalling, receptacle, pins C and E */
#define PD_TX_LEN_MAX 18			/* the identity ACK: a header and 4 objects */
#define PD_SINK_PDO 0x2601912c			/* Windows' sink object: fixed 5 V 3 A, dual-role power + data, USB */
#define PD_REQ_MAX_MA 3000
#define PD_TX_POLLS 40				/* about 25 ms of 0.5-0.7 ms waits for TX done (Windows: 20 ms) */
#define PD_TX_MAX 60				/* messages sent per boot */
#define PD_REQUESTS_MAX 4			/* Requests per attach */
#define PD_HARD_RESETS_MAX 2			/* then PD off for the rest of the boot */
#define DWC3_NODE "/soc@0/usb@f92f8800/usb@f9200000"	/* pd_log=3: its dr_mode must read "host" */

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
	/* pd_log (dock test 1) */
	unsigned int pd_stage;			/* 0 off, 1 A (interrupts on), 2 B (Windows' init), 3 done */
	unsigned int pd_stage_attaches, pd_stage_rx, pd_repeats;
	unsigned long pd_attach_jiffies;
	u8 pd_last[PD_MAX_MSG], pd_last_len;
	unsigned long n_rx, n_rx_discarded, n_hard_resets, n_tx_done, n_rx_unread;
	/* pd_log=2 (dock test 2a) */
	bool pd_on, pd_touched, pd_stop, pd_requested, pd_contract;
	u8 pd_tx_id, pd_rx_id;			/* next message ID to send; last ID received (0xff: none yet) */
	unsigned int pd_tx_count, pd_requests, pd_req_ma;
	unsigned long n_tx_ok, n_tx_fail;
	/* pd_log=3 (dock test 2b) */
	bool pd_dfp;				/* we are the DFP (USB host) after an accepted DR_Swap */
	u8 rx_skip;				/* uc120_pd_read: bytes before the data (1 at 4.8 MHz, 2 at 9.6) */
	/* pd_log >= 2: lumia-uc120-source, read by the battery driver (lockless: READ_ONCE/WRITE_ONCE) */
	struct power_supply *src_psy;
	bool src_online;			/* a partner is attached */
	unsigned int src_ma;			/* the contract's current, 0 without one */
};

static unsigned int pd_log;
module_param(pd_log, uint, 0444);
MODULE_PARM_DESC(pd_log, "1: dock test 1, log the partner's PD messages (receive only); 2: dock test 2a, also answer a source as a 5 V sink; 3: dock test 2b, also accept DR_Swap on a USB host boot (USBC-DESIGN.md)");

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

/*
 * pd_log only: the test's writes, exactly the (register, value) pairs of stage A and stage B (Windows' D0 entry and
 * interrupt enable), the TX-done and RX clears, and (pd_log >= 2 only) register 4 with bit 1 off and GoodCRC (bit 7)
 * on, or back (uc120_pd_on). Never the command register, a FIFO or calibration.
 */
static int uc120_pd_write(struct uc120 *uc, u8 reg, u8 val)
{
	static const u8 allowed[][2] = {
		{ UC120_INT_ENABLE, 0xff }, { UC120_CTRL_A, 0x06 }, { UC120_CTRL_B, 0x88 }, { UC120_CONFIG, 0x02 },
		{ UC120_INT_STATUS, 0xff }, { UC120_CTRL_A, 0x07 }, { UC120_CTRL_B, 0x08 },
		{ UC120_INT_STATUS, INT_TX_DONE }, { UC120_INT_STATUS, INT_RX },
		{ UC120_CTRL_A, 0x01 }, { UC120_CTRL_A, 0x05 }, { UC120_CTRL_A, 0x81 }, { UC120_CTRL_A, 0x85 },
		{ UC120_CTRL_A, 0x03 },
	};
	u8 tx[2], dummy;
	unsigned int i;

	if (!pd_log)
		return -EPERM;
	if (reg == UC120_CTRL_A && (val & CTRL_A_GOODCRC) && pd_log < 2)
		return -EPERM;
	if (reg == UC120_CTRL_A && !(val & CTRL_A_DETACHED) && pd_log < 2)
		return -EPERM;
	for (i = 0; i < ARRAY_SIZE(allowed) && !(allowed[i][0] == reg && allowed[i][1] == val); i++)
		;
	if (i == ARRAY_SIZE(allowed))
		return -EINVAL;
	tx[0] = (reg << 3) | 1;
	tx[1] = val;
	return spi_write_then_read(uc->spi, tx, sizeof(tx), &dummy, 0);
}

/*
 * pd_log >= 2 only: register 5 with only bit 2 (data role, set = UFP) changed from `was`, the value just read
 * (uc120_pd_on at attach and detach; uc120_pd_set_role for pd_log=3's DR_Swap and the Hard Reset after it).
 */
static int uc120_pd_role_write(struct uc120 *uc, u8 val, u8 was)
{
	u8 tx[2], dummy;

	if (pd_log < 2 || (val ^ was) != CTRL_B_UFP || (val & ~CTRL_B_PD_OK))
		return -EPERM;
	tx[0] = (UC120_CTRL_B << 3) | 1;
	tx[1] = val;
	return spi_write_then_read(uc->spi, tx, sizeof(tx), &dummy, 0);
}

/*
 * pd_log only: a calibration register (0x12-0x1B, one byte, read only), or `len` bytes of the RX FIFO (0x11), which
 * the caller reads only after register 1 said a message of that length is there: the command byte, then uc->rx_skip
 * + len bytes, the data after the first uc->rx_skip. Windows (Ice5Lp FUN_1400035f0, a full-duplex transfer of len + 2
 * bytes, the data from its third byte, the first clocked during the command) is rx_skip 1, and that is what the UC120
 * does at 4.8 MHz (the RX read fix run: rx_skip 2 read the Source_Capabilities 61 11 c8 90 01 1e as 11 c8 90 01 1e 55,
 * twice). At 9.6 MHz (the DT's 5 MHz rounded up, every boot before the fix) the FIFO's first byte came twice (dock
 * test 2a run 2: 61 61 11 c8 90 01 with rx_skip 1), so runs 3 to 2b used rx_skip 2, and long messages slipped a byte
 * now and then (2b run 2). The probe sets rx_skip from the clock it keeps.
 */
static int uc120_pd_read(struct uc120 *uc, u8 reg, u8 *buf, unsigned int len)
{
	u8 cmd = reg << 3, rx[PD_MAX_MSG + 2];
	int ret;

	if (!pd_log)
		return -EPERM;
	if (!((reg == UC120_RX_FIFO && len >= 1 && len <= PD_MAX_MSG) ||
	      (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST && len == 1)) || (uc->rx_skip != 1 && uc->rx_skip != 2))
		return -EINVAL;
	memset(rx, 0xa5, sizeof(rx));
	ret = spi_write_then_read(uc->spi, &cmd, 1, rx, uc->rx_skip + len);
	if (!ret)
		memcpy(buf, rx + uc->rx_skip, len);
	return ret;
}

static u32 pd_le32(const u8 *p)
{
	return p[0] | p[1] << 8 | p[2] << 16 | (u32)p[3] << 24;
}

/*
 * pd_log >= 2 only: start sending one of the sink answers: Accept or Reject, a Request for object position 1 (the
 * fixed 5 V supply), our Sink_Capabilities (PD_SINK_PDO), and, as the UFP only, Windows' Discover Identity ACK or
 * DisplayPort Discover Modes ACK (exactly those objects) or a NAK to a structured VDM command 1-5; header: not
 * extended, sink, rev 2.0, UFP. pd_log=3 as the DFP (after an accepted DR_Swap, uc->pd_dfp): the same control and
 * power messages and Discover Identity (the request, exactly), header DFP. The message goes into the TX FIFO (0x10),
 * then its length into register 0, which starts sending (never 0x20, the Hard Reset command).
 */
static int uc120_pd_tx(struct uc120 *uc, const u8 *msg, unsigned int len)
{
	unsigned int h, type, ndo, dfp;
	u8 tx[PD_TX_LEN_MAX + 1], dummy;
	int ret;

	if (pd_log < 2)
		return -EPERM;
	if (len < 2 || len > PD_TX_LEN_MAX)
		return -EINVAL;
	h = msg[0] | msg[1] << 8;
	type = h & 0xf;
	ndo = (h >> 12) & 7;
	dfp = h & PD_HDR_DFP;
	if (len != 2 + 4 * ndo || (h & PD_HDR_FIXED_MASK) != (PD_HDR_FIXED | dfp))
		return -EINVAL;
	if (dfp && (pd_log != 3 || !uc->pd_dfp))
		return -EINVAL;
	if (!(ndo == 0 && (type == PD_CTRL_ACCEPT || type == PD_CTRL_REJECT)) &&
	    !(ndo == 1 && type == PD_DATA_REQUEST && (msg[5] >> 4) == 1) &&
	    !(ndo == 1 && type == PD_DATA_SINK_CAP && (msg[2] | msg[3] << 8 | msg[4] << 16 | (u32)msg[5] << 24) == PD_SINK_PDO) &&
	    !(!dfp && ndo == 4 && type == PD_DATA_VDM && pd_le32(msg + 2) == VDM_ID_ACK && pd_le32(msg + 6) == VDM_ID_HEADER &&
	      pd_le32(msg + 10) == VDM_CERT_STAT && pd_le32(msg + 14) == VDM_PRODUCT) &&
	    !(!dfp && ndo == 2 && type == PD_DATA_VDM && pd_le32(msg + 2) == VDM_MODES_ACK && pd_le32(msg + 6) == VDM_DP_MODE) &&
	    !(!dfp && ndo == 1 && type == PD_DATA_VDM && msg[2] >= 0x81 && msg[2] <= 0x80 + VDM_EXIT_MODE && (msg[3] & 0x80)) &&
	    !(dfp && ndo == 1 && type == PD_DATA_VDM && pd_le32(msg + 2) == VDM_ID_REQUEST))
		return -EINVAL;
	tx[0] = (UC120_TX_FIFO << 3) | 1;
	memcpy(tx + 1, msg, len);
	ret = spi_write_then_read(uc->spi, tx, len + 1, &dummy, 0);
	if (ret)
		return ret;
	tx[0] = (UC120_CMD << 3) | 1;
	tx[1] = len;
	return spi_write_then_read(uc->spi, tx, 2, &dummy, 0);
}

static const char *const pd_tx_codes[8] = { [0] = "sent, GoodCRC received", [1] = "failed", [2] = "timeout, no GoodCRC",
	[6] = "discarded (a message came in)" };

static const char *const pd_ctrl_names[16] = { [1] = "GoodCRC", [2] = "GotoMin", [3] = "Accept", [4] = "Reject",
	[5] = "Ping", [6] = "PS_RDY", [7] = "Get_Source_Cap", [8] = "Get_Sink_Cap", [9] = "DR_Swap",
	[10] = "PR_Swap", [11] = "VCONN_Swap", [12] = "Wait", [13] = "Soft_Reset" };
static const char *const pd_data_names[16] = { [1] = "Source_Capabilities", [2] = "Request", [3] = "BIST",
	[4] = "Sink_Capabilities", [15] = "Vendor_Defined" };

static void uc120_pd_log_pdo(struct uc120 *uc, unsigned int i, u32 d)
{
	switch (d >> 30) {
	case 0:
		dev_info(uc->dev, "  PDO %u: fixed %u mV, %u mA%s%s%s%s%s\n", i, ((d >> 10) & 0x3ff) * 50,
			 (d & 0x3ff) * 10, d & BIT(29) ? ", dual-role power" : "", d & BIT(28) ? ", USB suspend" : "",
			 d & BIT(27) ? ", unconstrained power" : "", d & BIT(26) ? ", USB communications" : "",
			 d & BIT(25) ? ", dual-role data (DR_Swap)" : "");
		break;
	case 1:
		dev_info(uc->dev, "  PDO %u: battery %u-%u mV, %u mW\n", i, ((d >> 10) & 0x3ff) * 50,
			 ((d >> 20) & 0x3ff) * 50, (d & 0x3ff) * 250);
		break;
	case 2:
		dev_info(uc->dev, "  PDO %u: variable %u-%u mV, %u mA\n", i, ((d >> 10) & 0x3ff) * 50,
			 ((d >> 20) & 0x3ff) * 50, (d & 0x3ff) * 10);
		break;
	default:
		dev_info(uc->dev, "  PDO %u: augmented 0x%08x (PPS %u-%u mV, %u mA)\n", i, d, ((d >> 8) & 0xff) * 100,
			 ((d >> 17) & 0xff) * 100, (d & 0x7f) * 50);
		break;
	}
}

/* Log one received message, decoded; repeats (the same bytes but the message ID) are counted, not logged. */
static void uc120_pd_log_msg(struct uc120 *uc, const u8 *m, unsigned int len, unsigned int code)
{
	unsigned int h, type, ndo, i;
	const char *name;
	bool same, id_ack;

	same = len >= 2 && len == uc->pd_last_len && m[0] == uc->pd_last[0] &&
	       (m[1] & ~0x0e) == (uc->pd_last[1] & ~0x0e) && !memcmp(m + 2, uc->pd_last + 2, len - 2);
	uc->n_rx++;
	if (++uc->pd_stage_rx > PD_FULL_LOGS && same) {
		if (++uc->pd_repeats % 50 == 0)
			dev_info(uc->dev, "PD RX: the same message %u more times so far\n", uc->pd_repeats);
		return;
	}
	if (uc->pd_repeats)
		dev_info(uc->dev, "PD RX: the previous message came %u more times\n", uc->pd_repeats);
	uc->pd_repeats = 0;
	memcpy(uc->pd_last, m, len);
	uc->pd_last_len = len;
	if (len < 2) {
		dev_info(uc->dev, "PD RX (code %u, %u ms after attach): %u byte %*ph: too short for a header\n", code,
			 jiffies_to_msecs(jiffies - uc->pd_attach_jiffies), len, len, m);
		return;
	}
	h = m[0] | m[1] << 8;
	type = h & 0xf;
	ndo = (h >> 12) & 7;
	name = ndo ? pd_data_names[type] : pd_ctrl_names[type];
	dev_info(uc->dev, "PD RX (code %u, %u ms after attach): %u bytes %*ph: %s%s (type %u), ID %u, %u data objects, rev %u.0, from a %s / %s%s\n",
		 code, jiffies_to_msecs(jiffies - uc->pd_attach_jiffies), len, len, m, ndo ? "data " : "control ",
		 name ? name : "?", type, (h >> 9) & 7, ndo, ((h >> 6) & 3) + 1, h & BIT(8) ? "source" : "sink",
		 h & BIT(5) ? "DFP" : "UFP", h & BIT(15) ? ", extended" : "");
	if (len != 2 + 4 * ndo)
		dev_info(uc->dev, "  length %u, %u expected for %u data objects%s\n", len, 2 + 4 * ndo, ndo,
			 len == 6 + 4 * ndo ? " (the CRC included?)" : "");
	id_ack = type == PD_DATA_VDM && ndo >= 4 && len >= 18 && (pd_le32(m + 2) & VDM_ACK_MASK) == VDM_ID_ACK;
	for (i = 0; i < ndo && 6 + 4 * i <= len; i++) {
		u32 d = pd_le32(m + 2 + 4 * i);

		if (type == 1)
			uc120_pd_log_pdo(uc, i + 1, d);
		else if (type == 15 && i == 0)
			dev_info(uc->dev, "  VDM header 0x%08x: SVID 0x%04x, %s, command %u, command type %u\n", d, d >> 16,
				 d & BIT(15) ? "structured" : "unstructured", d & 0x1f, (d >> 6) & 3);
		else if (id_ack && i == 1)
			dev_info(uc->dev, "  ID header 0x%08x: VID 0x%04x, USB host %s, USB device %s, product type %u%s\n", d,
				 d & 0xffff, d & BIT(31) ? "yes" : "no", d & BIT(30) ? "yes" : "no", (d >> 27) & 7,
				 d & BIT(26) ? ", modal operation (alternate modes)" : "");
		else if (id_ack && i == 3)
			dev_info(uc->dev, "  Product VDO 0x%08x: PID 0x%04x, bcdDevice 0x%04x\n", d, d >> 16, d & 0xffff);
		else
			dev_info(uc->dev, "  object %u: 0x%08x\n", i + 1, d);
	}
}

/* pd_log=2: send `msg` with the next message ID, wait for TX done; 0 when register 1 says the partner's GoodCRC came. */
static int uc120_pd_send(struct uc120 *uc, u8 *msg, unsigned int len, const char *what)
{
	u8 st = 0, s = 0;
	unsigned int i = 0;
	int ret, code = -1;

	if (uc->pd_tx_count >= PD_TX_MAX) {
		dev_info(uc->dev, "PD TX %s: not sent, %u messages sent this boot already\n", what, PD_TX_MAX);
		return -ENOSPC;
	}
	uc->pd_tx_count++;
	msg[1] = (msg[1] & 0xf1) | uc->pd_tx_id << 1;
	ret = uc120_pd_tx(uc, msg, len);
	for (; !ret && i < PD_TX_POLLS; i++) {
		usleep_range(500, 700);
		ret = uc120_read(uc, UC120_INT_STATUS, &st);
		if (!ret && (st & INT_TX_DONE))
			break;
	}
	if (!ret && (st & INT_TX_DONE)) {
		ret = uc120_read(uc, UC120_RX_STATUS, &s);
		if (!ret)
			code = RX_CODE(s);
		uc120_pd_write(uc, UC120_INT_STATUS, INT_TX_DONE);
	}
	dev_info(uc->dev, "PD TX %s: %u bytes %*ph: %s (reg2 0x%02x, reg1 0x%02x, %u polls, ret %d)\n", what, len,
		 len, msg, code < 0 ? "no TX done" : pd_tx_codes[code] ? pd_tx_codes[code] : "unknown code", st, s, i,
		 ret);
	if (code == 0) {
		uc->pd_tx_id = (uc->pd_tx_id + 1) & 7;
		uc->n_tx_ok++;
		return 0;
	}
	uc->n_tx_fail++;
	return -EIO;
}

/*
 * pd_log=2: PD on or off the way Windows has it for a sink (RE 2026-12-28; dock test 2a run 1 had GoodCRC alone and
 * received nothing). On, at attach: register 4 bit 1 off (Ice5Lp's CC handler clears it at every attach and sets it at
 * detach), then register 5 bit 2 on (tyc's InitializeUfpRole: data role UFP, IOCTL 0x22c00d), then register 4 bit 7
 * on (GoodCRC, IOCTL 0x22c019): 4 = 0x03/0x07 -> 0x01/0x05 -> 0x81/0x85, 5 |= 0x04. Off (detach, remove, Hard
 * Resets): 4 back to 0x03/0x07, 5 bit 2 off. Only from register 4 = 0x03/0x07 or one of the on values, and register 5
 * with no bits but 2, 3 and 6.
 */
static void uc120_pd_on(struct uc120 *uc, bool on, const char *why)
{
	u8 r4 = 0, r5 = 0, base, w4a, w4, w5, b4 = 0, b5 = 0;
	int ret;

	ret = uc120_read(uc, UC120_CTRL_A, &r4);
	if (!ret)
		ret = uc120_read(uc, UC120_CTRL_B, &r5);
	base = (r4 & ~CTRL_A_GOODCRC) | CTRL_A_DETACHED;
	if (ret || (base != 0x03 && base != 0x07) || (r5 & ~CTRL_B_PD_OK)) {
		dev_info(uc->dev, "PD %s (%s): registers 4 0x%02x, 5 0x%02x (%d), not 0x03/0x07 and bits 2, 3, 6: not changed, no answers this boot\n",
			 on ? "on" : "off", why, r4, r5, ret);
		uc->pd_on = false;
		uc->pd_stop = true;
		return;
	}
	w4a = on ? base & ~CTRL_A_DETACHED : base;
	w5 = on ? r5 | CTRL_B_UFP : r5 & ~CTRL_B_UFP;
	w4 = on ? w4a | CTRL_A_GOODCRC : w4a;
	if (on)
		uc->pd_touched = true;
	ret = w4a == r4 ? 0 : uc120_pd_write(uc, UC120_CTRL_A, w4a);
	if (!ret && w5 != r5)
		ret = uc120_pd_role_write(uc, w5, r5);
	if (!ret && w4 != w4a)
		ret = uc120_pd_write(uc, UC120_CTRL_A, w4);
	if (!ret)
		ret = uc120_read(uc, UC120_CTRL_A, &b4);
	if (!ret)
		ret = uc120_read(uc, UC120_CTRL_B, &b5);
	dev_info(uc->dev, "PD %s (%s): register 4 0x%02x -> 0x%02x, register 5 0x%02x -> 0x%02x (ret %d, reads 0x%02x 0x%02x)\n",
		 on ? "on" : "off", why, r4, w4, r5, w5, ret, b4, b5);
	uc->pd_on = on && !ret && b4 == w4 && b5 == w5;
	if (!on && !ret && b4 == w4 && b5 == w5)
		uc->pd_touched = false;
	if (ret || b4 != w4 || b5 != w5)
		uc->pd_stop = true;
}

/*
 * lumia-uc120-source (pd_log >= 2): what it says changed, so the battery driver (supplied_to "usb") is told.
 * uc120_pd_contract is the only writer of pd_contract: ma = the contract's current, 0 = no contract.
 */
static void uc120_src_set(struct uc120 *uc, bool online, unsigned int ma)
{
	if (READ_ONCE(uc->src_online) == online && READ_ONCE(uc->src_ma) == ma)
		return;
	WRITE_ONCE(uc->src_online, online);
	WRITE_ONCE(uc->src_ma, ma);
	if (uc->src_psy)
		power_supply_changed(uc->src_psy);
}

static void uc120_pd_contract(struct uc120 *uc, unsigned int ma)
{
	uc->pd_contract = ma != 0;
	uc120_src_set(uc, READ_ONCE(uc->src_online), ma);
}

/* pd_log=2, at each attach: message IDs from 0, PD on (only with the interrupt: answers must go within 24 ms). */
static void uc120_pd_attach(struct uc120 *uc)
{
	uc->pd_tx_id = 0;
	uc->pd_rx_id = 0xff;
	uc->pd_requests = 0;
	uc->pd_requested = false;
	uc120_pd_contract(uc, 0);
	uc->pd_dfp = false;
	if (uc->pd_stop || !uc->pd_stage)
		return;
	if (uc->irq <= 0) {
		dev_info(uc->dev, "PD: no interrupt, so the answers would be too late: PD stays off\n");
		uc->pd_stop = true;
		return;
	}
	uc120_pd_on(uc, true, "attach");
}

/*
 * pd_log=3: our data role, register 5 bit 2 (set = UFP; Windows' ReportNewDataRole, IOCTL 0x22c00d: 0 UFP, 1 DFP),
 * only that bit changed, and the Type-C class's data role. 0 when register 5 reads back as written; else no more PD
 * answers this boot (the UC120's GoodCRCs would carry a data role we do not know) and we count as the UFP.
 */
static int uc120_pd_set_role(struct uc120 *uc, bool dfp, const char *why)
{
	u8 r5 = 0, w5, b5 = 0;
	int ret;

	ret = uc120_read(uc, UC120_CTRL_B, &r5);
	w5 = dfp ? r5 & ~CTRL_B_UFP : r5 | CTRL_B_UFP;
	if (!ret && w5 != r5)
		ret = uc120_pd_role_write(uc, w5, r5);
	if (!ret)
		ret = uc120_read(uc, UC120_CTRL_B, &b5);
	dev_info(uc->dev, "PD data role %s (%s): register 5 0x%02x -> 0x%02x (ret %d, reads 0x%02x)\n",
		 dfp ? "DFP, USB host" : "UFP, USB device", why, r5, w5, ret, b5);
	if (ret || b5 != w5) {
		dev_info(uc->dev, "PD: the data role did not take: no more answers this boot\n");
		uc->pd_stop = true;
		dfp = false;
	}
	uc->pd_dfp = dfp;
	typec_set_data_role(uc->port, dfp ? TYPEC_HOST : TYPEC_DEVICE);
	return uc->pd_stop ? -EIO : 0;
}

/*
 * pd_log=3, once our Accept to the partner's DR_Swap got its GoodCRC: we are the DFP. As Windows'
 * Handle_DR_SWAP_PD_Message: register 5 bit 2 off (ReportNewDataRole(1)), then 5 ms later Discover Identity to the
 * partner (SendDiscoverIdentityCommand: Sleep(5), header 0x106f). Our headers say DFP from here on. The dwc3 core is
 * already a USB host on this boot (the probe checked its dr_mode); nothing here touches it, VBUS or the power role.
 */
static void uc120_pd_become_dfp(struct uc120 *uc)
{
	u8 out[6];

	if (uc120_pd_set_role(uc, true, "DR_Swap accepted"))
		return;
	dev_info(uc->dev, "PD: we are the DFP (USB host) now, %u ms after attach; Discover Identity to the partner in 5 ms\n",
		 jiffies_to_msecs(jiffies - uc->pd_attach_jiffies));
	usleep_range(5000, 6000);
	out[0] = PD_HDR_FIXED | PD_HDR_DFP | PD_DATA_VDM;
	out[1] = 0x10;
	out[2] = VDM_ID_REQUEST & 0xff;
	out[3] = (VDM_ID_REQUEST >> 8) & 0xff;
	out[4] = (VDM_ID_REQUEST >> 16) & 0xff;
	out[5] = VDM_ID_REQUEST >> 24;
	uc120_pd_send(uc, out, 6, "Discover Identity (as the DFP)");
}

/*
 * pd_log=2, with a contract: answer a structured VDM request (`vdm`, the VDM header) as Windows' tyc.dll does as a UFP
 * (RE 2026-12-28, ReceiveHandlerDataMessageUFPRole): Discover Identity for the PD SVID -> ACK with Windows' identity
 * (Microsoft, USB host + device, peripheral, modal operation); Discover Modes for DisplayPort at object position 0 ->
 * ACK with Windows' DP mode; Discover Identity or Modes for another SVID, Discover SVIDs, Enter Mode, Exit Mode ->
 * NAK (the request's header with the NAK type). ACKs, NAKs and BUSYs from the partner, Attention, the SVID-specific
 * commands and unstructured VDMs: nothing, as Windows. The header says sink, UFP (Windows' NAKs and Modes ACK say
 * source, its Enter Mode NAK DFP: not copied; the roles are what our GoodCRCs say). As the DFP (pd_log=3): nothing.
 */
static void uc120_pd_vdm(struct uc120 *uc, u32 vdm)
{
	unsigned int cmd = vdm & 0x1f, svid = vdm >> 16, n, i;
	u32 obj[4];
	u8 out[PD_TX_LEN_MAX];
	const char *what;

	if (!(vdm & VDM_STRUCTURED) || ((vdm >> 6) & 3) || cmd < VDM_DISCOVER_IDENTITY || cmd > VDM_EXIT_MODE)
		return;
	if (uc->pd_dfp) {
		dev_info(uc->dev, "PD: VDM command %u from the UFP while we are the DFP: not answered\n", cmd);
		return;
	}
	if (!uc->pd_contract) {
		dev_info(uc->dev, "PD: VDM command %u without a contract: not answered\n", cmd);
		return;
	}
	if (cmd == VDM_DISCOVER_IDENTITY && svid == VDM_SVID_PD) {
		obj[0] = VDM_ID_ACK;
		obj[1] = VDM_ID_HEADER;
		obj[2] = VDM_CERT_STAT;
		obj[3] = VDM_PRODUCT;
		n = 4;
		what = "Discover Identity ACK (Windows' identity)";
	} else if (cmd == VDM_DISCOVER_MODES && svid == VDM_SVID_DP && !((vdm >> 8) & 7)) {
		obj[0] = VDM_MODES_ACK;
		obj[1] = VDM_DP_MODE;
		n = 2;
		what = "Discover Modes ACK (DisplayPort)";
	} else {
		obj[0] = (vdm & ~0xe0u) | VDM_TYPE_NAK << 6;
		n = 1;
		what = "VDM NAK";
	}
	out[0] = PD_HDR_FIXED | PD_DATA_VDM;
	out[1] = n << 4;
	for (i = 0; i < n; i++) {
		out[2 + 4 * i] = obj[i];
		out[3 + 4 * i] = obj[i] >> 8;
		out[4 + 4 * i] = obj[i] >> 16;
		out[5 + 4 * i] = obj[i] >> 24;
	}
	uc120_pd_send(uc, out, 2 + 4 * n, what);
}

/*
 * pd_log >= 2: answer one received message (`m`, `len` bytes, register 1 code `code`) as a 5 V-only sink; our header
 * says DFP once pd_log=3 has accepted a DR_Swap.
 */
static void uc120_pd_answer(struct uc120 *uc, const u8 *m, unsigned int len, unsigned int code)
{
	unsigned int h = m[0] | m[1] << 8, type = h & 0xf, ndo = (h >> 12) & 7, id = (h >> 9) & 7, ma;
	u8 out[6];
	u32 d, rdo;

	if (!uc->pd_on || uc->pd_stop || len < 2 || len != 2 + 4 * ndo || (h & BIT(15)))
		return;
	if (!(ndo == 0 && type == PD_CTRL_SOFT_RESET) && id == uc->pd_rx_id) {
		dev_info(uc->dev, "PD: message ID %u again (a retry): not answered\n", id);
		return;
	}
	uc->pd_rx_id = id;
	out[0] = PD_HDR_FIXED | (uc->pd_dfp ? PD_HDR_DFP : 0);
	out[1] = 0;
	if (ndo && type == PD_DATA_SOURCE_CAP) {
		d = pd_le32(m + 2);
		if (d >> 30 || ((d >> 10) & 0x3ff) * 50 != 5000) {
			dev_info(uc->dev, "PD: object 1 is 0x%08x, not the fixed 5 V supply: no Request\n", d);
			return;
		}
		if (uc->pd_requests >= PD_REQUESTS_MAX) {
			dev_info(uc->dev, "PD: %u Requests this attach already: no more\n", PD_REQUESTS_MAX);
			return;
		}
		ma = min((d & 0x3ff) * 10, (u32)PD_REQ_MAX_MA);
		/* object position 1, no USB suspend, USB communications; operating = maximum current (10 mA units) */
		rdo = 1u << 28 | BIT(25) | BIT(24) | (ma / 10) << 10 | ma / 10;
		out[0] |= PD_DATA_REQUEST;
		out[1] = 0x10;
		out[2] = rdo;
		out[3] = rdo >> 8;
		out[4] = rdo >> 16;
		out[5] = rdo >> 24;
		uc->pd_requests++;
		uc->pd_req_ma = ma;
		uc->pd_requested = !uc120_pd_send(uc, out, 6, "Request (object 1, 5 V)");
		return;
	}
	if (ndo && type == PD_DATA_VDM) {
		if (code == 0)	/* code 7 is not known to be SOP: no VDM answers to it */
			uc120_pd_vdm(uc, pd_le32(m + 2));
		return;
	}
	if (ndo)	/* BIST and the rest: nothing to answer */
		return;
	switch (type) {
	case PD_CTRL_ACCEPT:
		if (uc->pd_requested)
			dev_info(uc->dev, "PD: the Request was accepted, PS_RDY next\n");
		break;
	case PD_CTRL_PS_RDY:
		if (uc->pd_requested) {
			uc120_pd_contract(uc, uc->pd_req_ma);
			typec_set_pwr_opmode(uc->port, TYPEC_PWR_MODE_PD);
			dev_info(uc->dev, "PD: contract: 5 V, %u mA (%u ms after attach)%s\n", uc->pd_req_ma,
				 jiffies_to_msecs(jiffies - uc->pd_attach_jiffies),
				 uc->src_psy ? "; lumia-uc120-source tells the charger" : "");
		}
		uc->pd_requested = false;
		break;
	case PD_CTRL_REJECT:
	case PD_CTRL_WAIT:
		if (uc->pd_requested)
			dev_info(uc->dev, "PD: %s to the Request\n", type == PD_CTRL_WAIT ? "Wait" : "Reject");
		uc->pd_requested = false;
		break;
	case PD_CTRL_GET_SINK_CAP:
		out[0] |= PD_DATA_SINK_CAP;
		out[1] = 0x10;
		out[2] = PD_SINK_PDO & 0xff;
		out[3] = (PD_SINK_PDO >> 8) & 0xff;
		out[4] = (PD_SINK_PDO >> 16) & 0xff;
		out[5] = PD_SINK_PDO >> 24;
		uc120_pd_send(uc, out, 6, "Sink_Capabilities");
		break;
	case PD_CTRL_SOFT_RESET:
		uc->pd_tx_id = 0;
		uc->pd_requested = false;
		uc120_pd_contract(uc, 0);
		out[0] |= PD_CTRL_ACCEPT;
		uc120_pd_send(uc, out, 2, "Accept (Soft_Reset)");
		break;
	case PD_CTRL_DR_SWAP:
		/* pd_log=3 (a USB host boot): the first DR_Swap of a contract is accepted, as Windows does; else Reject */
		if (pd_log == 3 && uc->pd_contract && !uc->pd_dfp) {
			out[0] |= PD_CTRL_ACCEPT;
			if (!uc120_pd_send(uc, out, 2, "Accept (DR_Swap)"))
				uc120_pd_become_dfp(uc);
			break;
		}
		out[0] |= PD_CTRL_REJECT;
		uc120_pd_send(uc, out, 2, "Reject (DR_Swap)");
		break;
	case PD_CTRL_GET_SOURCE_CAP:
	case PD_CTRL_PR_SWAP:
	case PD_CTRL_VCONN_SWAP:
		out[0] |= PD_CTRL_REJECT;
		uc120_pd_send(uc, out, 2, "Reject");
		break;
	default:	/* GoodCRC, GotoMin, Ping and the rest: nothing to answer */
		break;
	}
}

/*
 * pd_log >= 2: a Hard Reset from the partner: message IDs from 0, the data roles back to the defaults (the sink is
 * the UFP); after PD_HARD_RESETS_MAX, PD off for the boot.
 */
static void uc120_pd_hard_reset(struct uc120 *uc)
{
	uc->pd_tx_id = 0;
	uc->pd_rx_id = 0xff;
	uc->pd_requested = false;
	uc120_pd_contract(uc, 0);
	if (uc->pd_dfp && uc->n_hard_resets < PD_HARD_RESETS_MAX && !uc->pd_stop) {
		uc120_pd_set_role(uc, false, "Hard Reset");
	} else if (uc->pd_dfp) {	/* PD goes off (register 5 bit 2 stays off) or is off already */
		uc->pd_dfp = false;
		typec_set_data_role(uc->port, TYPEC_DEVICE);
	}
	if (uc->n_hard_resets < PD_HARD_RESETS_MAX || uc->pd_stop)
		return;
	dev_info(uc->dev, "PD: %lu Hard Resets: PD off and no more answers this boot\n", uc->n_hard_resets);
	if (uc->pd_touched)
		uc120_pd_on(uc, false, "Hard Resets");
	uc->pd_stop = true;
}

/*
 * The TX-done and RX interrupt bits of register 2 (`st`): register 1, then the message from the RX FIFO; each bit is
 * cleared here once handled (a message that comes in meanwhile sets it again). pd_log >= 2 answers before logging.
 */
static void uc120_pd_rx(struct uc120 *uc, u8 st)
{
	u8 s = 0, m[PD_MAX_MSG];
	unsigned int code, len;
	int ret;

	ret = uc120_read(uc, UC120_RX_STATUS, &s);
	if (ret)
		dev_info(uc->dev, "PD: reg2 0x%02x, register 1 not read (%d)\n", st, ret);
	if (st & INT_TX_DONE) {
		uc->n_tx_done++;
		dev_info(uc->dev, "PD: TX done without a send? reg2 0x%02x, reg1 0x%02x\n", st, s);
		uc120_pd_write(uc, UC120_INT_STATUS, INT_TX_DONE);
	}
	if (!(st & INT_RX))
		return;
	code = RX_CODE(s);
	len = RX_LEN(s);
	if (ret) {
		uc120_pd_write(uc, UC120_INT_STATUS, INT_RX);
	} else if (code == 5) {
		uc120_pd_write(uc, UC120_INT_STATUS, INT_RX);
		uc->n_hard_resets++;
		dev_info(uc->dev, "PD RX: Hard Reset received (reg1 0x%02x, %u ms after attach)\n", s,
			 jiffies_to_msecs(jiffies - uc->pd_attach_jiffies));
		if (pd_log >= 2)
			uc120_pd_hard_reset(uc);
	} else if (code == 6) {
		uc120_pd_write(uc, UC120_INT_STATUS, INT_RX);
		if (++uc->n_rx_discarded <= 10 || uc->n_rx_discarded % 50 == 0)
			dev_info(uc->dev, "PD RX: discarded (reg1 0x%02x; %lu so far)\n", s, uc->n_rx_discarded);
	} else if ((code == 0 || code == 7) && len >= 1 && len <= PD_MAX_MSG) {
		ret = uc120_pd_read(uc, UC120_RX_FIFO, m, len);
		uc120_pd_write(uc, UC120_INT_STATUS, INT_RX);
		if (ret) {
			dev_info(uc->dev, "PD RX: reg1 0x%02x, the FIFO not read (%d)\n", s, ret);
		} else {
			if (pd_log >= 2)
				uc120_pd_answer(uc, m, len, code);
			uc120_pd_log_msg(uc, m, len, code);
		}
	} else {
		uc120_pd_write(uc, UC120_INT_STATUS, INT_RX);
		if (++uc->n_rx_unread <= 10 || uc->n_rx_unread % 100 == 0)	/* run 3: ~900 code 3 in 18 s before stage B */
			dev_info(uc->dev, "PD RX: reg1 0x%02x (code %u, length %u): nothing read (%lu so far)\n", s, code, len,
				 uc->n_rx_unread);
	}
}

/* Stage A, at probe: the TX-done and RX interrupts on (register 3 0xfc -> 0xff), if register 3 reads 0xfc. */
static void uc120_pd_stage_a(struct uc120 *uc)
{
	u8 cal[UC120_CAL_LAST - UC120_CAL_FIRST + 1], r3 = 0, back = 0;
	unsigned int i;
	int ret = 0;

	for (i = 0; i < ARRAY_SIZE(cal) && !ret; i++)
		ret = uc120_pd_read(uc, UC120_CAL_FIRST + i, &cal[i], 1);
	if (ret)
		dev_info(uc->dev, "PD: calibration register 0x%02x not read (%d)\n", UC120_CAL_FIRST + i - 1, ret);
	else
		dev_info(uc->dev, "PD: calibration registers 0x12-0x1b: %*ph\n", (int)sizeof(cal), cal);
	ret = uc120_read(uc, UC120_INT_ENABLE, &r3);
	if (ret || r3 != 0xfc) {
		dev_info(uc->dev, "PD stage A not started: register 3 reads 0x%02x (%d), not 0xfc\n", r3, ret);
		uc->pd_stage = 3;
		uc->pd_stop = true;
		return;
	}
	ret = uc120_pd_write(uc, UC120_INT_ENABLE, 0xff);
	if (!ret)
		ret = uc120_read(uc, UC120_INT_ENABLE, &back);
	dev_info(uc->dev, "PD stage A: register 3 0xfc -> 0xff (ret %d, reads 0x%02x); %s; replug the dock\n", ret, back,
		 pd_log >= 2 ? "PD on at each attach (4 bit 1 off, 5 bit 2, GoodCRC)" : "GoodCRC off");
	uc->pd_stage = 1;
}

/*
 * Stage B, at a detach after a stage-A attach that brought no message: Windows' D0 entry and interrupt enable, only
 * if the registers hold what the UEFI leaves (4 = 0x03, 5 = 0x00 with VBUS off, 0x0D = 0x00).
 */
static void uc120_pd_stage_b(struct uc120 *uc)
{
	static const u8 seq[][2] = {
		{ UC120_CTRL_A, 0x06 }, { UC120_CTRL_B, 0x88 }, { UC120_CONFIG, 0x02 },
		{ UC120_INT_STATUS, 0xff }, { UC120_INT_ENABLE, 0xff }, { UC120_CTRL_A, 0x07 }, { UC120_CTRL_B, 0x08 },
	};
	u8 r4 = 0, r5 = 0, rd = 0, back[ARRAY_SIZE(seq)] = {};
	unsigned int i;
	int ret;

	ret = uc120_read(uc, UC120_CTRL_A, &r4);
	if (!ret)
		ret = uc120_read(uc, UC120_CTRL_B, &r5);
	if (!ret)
		ret = uc120_read(uc, UC120_CONFIG, &rd);
	if (ret || r4 != 0x03 || r5 != 0x00 || rd != 0x00) {
		dev_info(uc->dev, "PD stage B not started: registers 4 0x%02x, 5 0x%02x, 0x0d 0x%02x (%d), not 0x03 0x00 0x00\n",
			 r4, r5, rd, ret);
		uc->pd_stage = 3;
		uc->pd_stop = true;
		return;
	}
	for (i = 0; i < ARRAY_SIZE(seq) && !ret; i++) {
		ret = uc120_pd_write(uc, seq[i][0], seq[i][1]);
		if (!ret)
			ret = uc120_read(uc, seq[i][0], &back[i]);
	}
	dev_info(uc->dev, "PD stage B: Windows' init (4 06, 5 88, 0d 02, 2 ff, 3 ff, 4 07, 5 08), read back %*ph (ret %d); replug the dock\n",
		 (int)ARRAY_SIZE(back), back, ret);
	uc->pd_stage = ret ? 3 : 2;
	if (ret)
		uc->pd_stop = true;
	uc->pd_stage_attaches = 0;
	uc->pd_stage_rx = 0;
}

/*
 * At each detach: the data role back to UFP, the repeat count, and stage B if the stage-A attach brought nothing
 * (pd_log >= 2: also when that was the probe's attach; dock run 4 booted on the PC cable, so stage B never came at
 * its unplug and the first dock plug-in was unreadable).
 */
static void uc120_pd_detach(struct uc120 *uc)
{
	uc->pd_requested = false;
	uc120_pd_contract(uc, 0);
	if (uc->pd_dfp) {
		uc->pd_dfp = false;
		typec_set_data_role(uc->port, TYPEC_DEVICE);
	}
	if (pd_log >= 2 && uc->pd_touched)
		uc120_pd_on(uc, false, "detach");
	if (uc->pd_repeats)
		dev_info(uc->dev, "PD RX: the previous message came %u more times\n", uc->pd_repeats);
	uc->pd_repeats = 0;
	uc->pd_last_len = 0;
	dev_info(uc->dev, "PD stage %c: %u attaches, %u messages; in all %lu messages, %lu discarded, %lu unread, %lu Hard Resets, %lu TX done\n",
		 uc->pd_stage == 1 ? 'A' : uc->pd_stage == 2 ? 'B' : '-', uc->pd_stage_attaches, uc->pd_stage_rx,
		 uc->n_rx, uc->n_rx_discarded, uc->n_rx_unread, uc->n_hard_resets, uc->n_tx_done);
	if (uc->pd_stage != 1 || (!uc->pd_stage_attaches && pd_log < 2))
		return;
	if (uc->pd_stage_rx) {
		dev_info(uc->dev, "PD: stage A received messages: stage B is not needed\n");
		uc->pd_stage = 3;
		return;
	}
	uc120_pd_stage_b(uc);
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

/*
 * At probe, pd_log only: stage A; and with pd_log >= 2, when there is no external power (nothing attached) and the
 * registers hold what stage B wants, stage B right away, so the first plug-in is answered. Else stage B comes at the
 * first detach.
 */
static void uc120_pd_start(struct uc120 *uc)
{
	u8 r4 = 0, r5 = 0, rd = 0;

	uc120_pd_stage_a(uc);
	if (pd_log < 2 || uc->pd_stage != 1 || usb_online(uc) != 0)
		return;
	if (uc120_read(uc, UC120_CTRL_A, &r4) || uc120_read(uc, UC120_CTRL_B, &r5) || uc120_read(uc, UC120_CONFIG, &rd) ||
	    r4 != 0x03 || r5 != 0x00 || rd != 0x00) {
		dev_info(uc->dev, "PD: no external power, but registers 4 0x%02x, 5 0x%02x, 0x0d 0x%02x: stage B at the first detach\n",
			 r4, r5, rd);
		return;
	}
	dev_info(uc->dev, "PD: no external power at probe: stage B now\n");
	uc120_pd_stage_b(uc);
}

static void uc120_detach(struct uc120 *uc, const char *why)
{
	typec_unregister_partner(uc->partner);
	uc->partner = NULL;
	typec_set_orientation(uc->port, TYPEC_ORIENTATION_NONE);
	typec_set_pwr_opmode(uc->port, TYPEC_PWR_MODE_USB);
	uc120_src_set(uc, false, 0);	/* offline with no current at once (uc120_pd_detach clears the contract) */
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
	uc120_src_set(uc, true, 0);
	uc->n_attach++;
	uc->pd_attach_jiffies = jiffies;
	if (pd_log && strcmp(why, "probe"))
		uc->pd_stage_attaches++;
	dev_info(uc->dev, "attach (%s): reg7 0x%02x: we are the sink, orientation %s, partner Rp %s\n", why, cc,
		 cc & CC_CC2 ? "reverse (CC2)" : "normal (CC1)", rp_names[uc->rp]);
}

/* One pass: VBUS mirror, detach on VBUS off, CC events, attach and Rp. Called with uc->lock held. */
static void uc120_sync(struct uc120 *uc, const char *why)
{
	int online = usb_online(uc);
	unsigned int round, rounds = pd_log ? PD_CLEAR_ROUNDS : CLEAR_ROUNDS;
	u8 v, st, back, cc, pd_bits = pd_log && uc->pd_stage ? INT_RX | INT_TX_DONE : 0;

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
	if (online == 0 && uc->partner) {
		uc120_detach(uc, why);
		if (pd_log)
			uc120_pd_detach(uc);
	}
	/*
	 * CC events: log, then clear exactly the bits read (write 1 to clear). pd_log: the TX-done and RX bits are
	 * handled and cleared by uc120_pd_rx; only the other bits are cleared and checked here.
	 */
	for (round = 0; round < rounds && !uc120_read(uc, UC120_INT_STATUS, &st) && st; round++) {
		unsigned int code = INT_CC_EVENT(st);
		u8 cc_bits = st & ~pd_bits;
		int ret;

		if (uc->clear_broken && st == uc->last_st)
			break;
		if (cc_bits)
			dev_info(uc->dev, "event (%s): reg2 0x%02x: CC event %u (%s)%s%s%s\n", why, st, code,
				 code < ARRAY_SIZE(cc_events) ? cc_events[code] : "unknown", st & BIT(0) ? ", TX done" : "",
				 st & BIT(1) ? ", RX" : "", st >> 6 ? ", Rp change" : "");
		if (st & pd_bits)
			uc120_pd_rx(uc, st);
		if (!cc_bits)
			continue;
		if (uc->clear_broken) {
			uc->last_st = st;
			break;
		}
		back = cc_bits;
		ret = uc120_write(uc, UC120_INT_STATUS, cc_bits, cc_bits);
		if (!ret)
			ret = uc120_read(uc, UC120_INT_STATUS, &back);
		uc->n_clears++;
		if (!ret && !(back & cc_bits)) {
			uc->clear_fails = 0;
			continue;
		}
		dev_info(uc->dev, "event clear (%s): reg2 0x%02x written back, reads 0x%02x (ret %d)\n", why, cc_bits, back,
			 ret);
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
		if (pd_log >= 2 && uc->partner)
			uc120_pd_attach(uc);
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

/* lumia-uc120-source (pd_log >= 2): read-only, from the fields uc120_src_set writes */
static const enum power_supply_property uc120_src_props[] = {
	POWER_SUPPLY_PROP_ONLINE, POWER_SUPPLY_PROP_USB_TYPE, POWER_SUPPLY_PROP_CURRENT_MAX,
	POWER_SUPPLY_PROP_VOLTAGE_MAX,
};

static int uc120_src_get(struct power_supply *psy, enum power_supply_property psp, union power_supply_propval *val)
{
	struct uc120 *uc = power_supply_get_drvdata(psy);
	bool online = READ_ONCE(uc->src_online);
	unsigned int ma = online ? READ_ONCE(uc->src_ma) : 0;

	switch (psp) {
	case POWER_SUPPLY_PROP_ONLINE:
		val->intval = online;
		break;
	case POWER_SUPPLY_PROP_USB_TYPE:
		val->intval = ma ? POWER_SUPPLY_USB_TYPE_PD : POWER_SUPPLY_USB_TYPE_C;
		break;
	case POWER_SUPPLY_PROP_CURRENT_MAX:
		val->intval = ma * 1000;
		break;
	case POWER_SUPPLY_PROP_VOLTAGE_MAX:
		val->intval = online ? 5000000 : 0;	/* the only voltage it ever requests */
		break;
	default:
		return -EINVAL;
	}
	return 0;
}

static char *uc120_src_supplied_to[] = { "usb" };

static const struct power_supply_desc uc120_src_desc = {
	.name = "lumia-uc120-source",
	.type = POWER_SUPPLY_TYPE_USB,
	.usb_types = BIT(POWER_SUPPLY_USB_TYPE_C) | BIT(POWER_SUPPLY_USB_TYPE_PD),
	.properties = uc120_src_props,
	.num_properties = ARRAY_SIZE(uc120_src_props),
	.get_property = uc120_src_get,
};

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

/* pd_log=3 only on a USB host boot: the dwc3 core's dr_mode reads "host" (usb/talkman-usb-host.dtso, usbhost.flag). */
static bool dwc3_is_host(struct device *dev)
{
	struct device_node *np = of_find_node_by_path(DWC3_NODE);
	const char *mode = NULL;
	bool host;

	host = np && !of_property_read_string(np, "dr_mode", &mode) && mode && !strcmp(mode, "host");
	if (!host)
		dev_info(dev, "pd_log=3 needs the USB host boot (%s dr_mode \"%s\"): pd_log=2, no DR_Swap accepted\n",
			 DWC3_NODE, mode ? mode : "?");
	of_node_put(np);
	return host;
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
	u8 v[ARRAY_SIZE(regs)], v2[ARRAY_SIZE(regs)];
	unsigned int i;
	u32 cfg95 = 0, dt_hz;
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
	dt_hz = spi->max_speed_hz;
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
	spi->max_speed_hz = UC120_SPI_HZ;
	for (i = 0; i < ARRAY_SIZE(regs); i++) {
		ret = uc120_read(uc, regs[i], &v2[i]);
		if (ret) {
			spi->max_speed_hz = dt_hz;
			dev_info(dev, "register 0x%02x not read at %u Hz (%d): not bound\n", regs[i], UC120_SPI_HZ, ret);
			return ret;
		}
	}
	if (memcmp(v, v2, sizeof(v))) {
		dev_info(dev, "SPI: the registers read %*ph at %u Hz but %*ph at %u Hz: staying at %u Hz\n",
			 (int)sizeof(v), v, dt_hz, (int)sizeof(v2), v2, spi->max_speed_hz, dt_hz);
		spi->max_speed_hz = dt_hz;
	}
	uc->rx_skip = spi->max_speed_hz == UC120_SPI_HZ ? 1 : 2;
	dev_info(dev, "UC120: 01=%02x 02=%02x 03=%02x 04=%02x 05=%02x 07=%02x 0d=%02x (SPI %u Hz, was %u: 5 MHz ran at 9.6; FIFO skip %u)\n",
		 v[0], v[1], v[2], v[3], v[4], v[5], v[6], spi->max_speed_hz, dt_hz, uc->rx_skip);
	uc->usb_psy = power_supply_get_by_name("usb");
	if (!uc->usb_psy)
		return dev_err_probe(dev, -EPROBE_DEFER, "no \"usb\" power supply yet\n");
	if (pd_log > 3) {
		dev_info(dev, "pd_log=%u is not a test: off\n", pd_log);
		pd_log = 0;
	}
	if (pd_log == 3 && !dwc3_is_host(dev))
		pd_log = 2;
	if (pd_log == 3)
		cap.data = TYPEC_PORT_DRD;	/* device, host after an accepted DR_Swap */
	uc->port = typec_register_port(dev, &cap);
	if (IS_ERR(uc->port)) {
		ret = PTR_ERR(uc->port);
		dev_info(dev, "typec port not registered (%d)\n", ret);
		goto put_psy;
	}
	if (pd_log >= 2) {	/* only where a contract can happen; no fwnode: nothing of the DT node is its */
		struct power_supply_config pcfg = { .drv_data = uc, .supplied_to = uc120_src_supplied_to,
						    .num_supplicants = ARRAY_SIZE(uc120_src_supplied_to) };

		uc->src_psy = power_supply_register(dev, &uc120_src_desc, &pcfg);
		if (IS_ERR(uc->src_psy)) {
			dev_info(dev, "lumia-uc120-source not registered (%ld): the charger keeps its own input limit\n",
				 PTR_ERR(uc->src_psy));
			uc->src_psy = NULL;
		}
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
	if (pd_log)
		uc120_pd_start(uc);
	uc120_sync(uc, "probe");
	mutex_unlock(&uc->lock);
	uc120_poll_if_powered(uc);
	dev_info(dev, "USB-C port registered (sink, device; %s while on external power)%s\n",
		 uc->irq > 0 ? "interrupt + 1 s poll" : "1 s poll",
		 pd_log == 3 ? "; pd_log=3: dock test 2b (5 V sink answers, DR_Swap accepted: USB host)" :
		 pd_log == 2 ? "; pd_log=2: dock test 2a (5 V sink answers)" : pd_log ? "; pd_log=1: dock test 1" : "");
	return 0;

unreg_port:
	if (uc->src_psy)
		power_supply_unregister(uc->src_psy);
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
	/* nothing answers once the driver is gone, so the UC120 must not GoodCRC either */
	if (pd_log >= 2 && uc->pd_touched)
		uc120_pd_on(uc, false, "remove");
	/* the battery driver's 10 s poll then finds no supplier: back to its own limit */
	if (uc->src_psy)
		power_supply_unregister(uc->src_psy);
	if (uc->partner)
		typec_unregister_partner(uc->partner);
	typec_unregister_port(uc->port);
	power_supply_put(uc->usb_psy);
	dev_info(&spi->dev, "removed: %lu attaches, %lu detaches, %lu interrupts, %lu VBUS writes, %lu event clears\n",
		 uc->n_attach, uc->n_detach, uc->n_irq, uc->n_vbus_writes, uc->n_clears);
	if (pd_log)
		dev_info(&spi->dev, "pd_log=%u: %lu messages, %lu discarded, %lu unread, %lu Hard Resets, %lu TX done; sent %lu, %lu failed (settings stay until the next boot)\n",
			 pd_log, uc->n_rx, uc->n_rx_discarded, uc->n_rx_unread, uc->n_hard_resets, uc->n_tx_done, uc->n_tx_ok,
			 uc->n_tx_fail);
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

#!/bin/sh
# Build lumia-uc120.ko (usb/lumia-uc120.c: the UC120 USB-C port driver, core part: attach/detach, orientation and the
# partner's current for the Type-C class; USBC-DESIGN.md "Driver core design") against linux-aarch64 7.3.8-2 and check
# it: vermagic, every undefined symbol resolves against Module.symvers, the only UC120 writes are the two in uc120_write
# (the VBUS bit and the interrupt-status clear, run on the phone by lumia-uc120; guard and call sites checked line
# by line), the reads refuse 0x00, 0x10, 0x11, 0x12-0x1B; with pd_log=1 only (dock test 1, off by default) also
# uc120_pd_write's fixed (register, value) pairs (stage A: 3 = 0xff; stage B: Windows' D0 entry and interrupt enable;
# never the command register, a FIFO, calibration or the GoodCRC bit) and uc120_pd_read (the RX FIFO after register 1
# gave the length, the calibration registers one byte each; rx_skip + len bytes read, data after rx_skip: 1 at 4.8 MHz as Windows, 2 at 9.6 MHz); with pd_log=2 only (dock test 2a) also register 4 with
# bit 1 off and the GoodCRC bit on (0x01/0x05/0x81/0x85) or back (0x03/0x07), register 5 with only bit 2 (data role)
# changed (uc120_pd_role_write), and uc120_pd_tx, the only TX FIFO / register 0 writer, which sends only Accept, Reject, a
# Request for object 1 (5 V), the 5 V Sink_Capabilities, Windows' Discover Identity ACK and DisplayPort Discover Modes
# ACK (exactly those objects) or a NAK to a VDM command 1-5 (header: sink, UFP, rev 2.0; register 0 = the length, never
# the 0x20 Hard Reset command); with pd_log=3 only (dock test 2b, a USB host boot: the probe reads the dwc3 core's
# dr_mode) also the DFP header after an accepted DR_Swap (uc->pd_dfp) with the same control and power messages and
# exactly Windows' Discover Identity request, the data role written only by uc120_pd_set_role (register 5 bit 2) after
# the Accept's GoodCRC or at a Hard Reset; no other register write (no writel: TLMM is only read), no
# GPIO request, direction or set call, no pinctrl, DT, regmap or power-supply write (the one power supply it registers,
# lumia-uc120-source, only with pd_log >= 2, is read-only: no set_property; changed only by uc120_src_set), and the
# state-changing symbols are exactly the expected set (SPI transfer, TLMM CFG page map, the IRQ request on TLMM 95, the
# Type-C class, the power supply notifier and lumia-uc120-source, the SPI driver registration). The headers come from the cached package in /root/lumia-cache.
set -eu
export LC_ALL=C
S=/tmp/lumia-uc120build
H=/tmp/lumia-hdr
B=$H/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
PKG=/root/lumia-cache/linux-aarch64-headers-7.3.8-2-aarch64.pkg.tar.xz
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out
SYMV=$B/Module.symvers
if [ ! -f $SYMV ]; then
    echo "headers: unpacking $PKG"
    echo "188792d94c223954e3297b4f7b024860d9b19359fd1076f33d9d13f4b8e92dbb  $PKG" | sha256sum -c -
    rm -rf $H && mkdir -p $H && tar -xJf $PKG -C $H
fi
# Host build helpers: the package ships them compiled for aarch64 (as scripts/build-rmi-i2c.sh does).
if ! file -b $B/scripts/basic/fixdep | grep -q x86-64; then
    (cd $B && gcc -O2 -I scripts/include -o scripts/basic/fixdep scripts/basic/fixdep.c &&
        gcc -O2 -I scripts/include -o scripts/mod/modpost \
            scripts/mod/modpost.c scripts/mod/file2alias.c scripts/mod/sumversion.c scripts/mod/symsearch.c)
    file -b $B/scripts/basic/fixdep $B/scripts/mod/modpost | cut -c1-40
fi
rm -rf $S && mkdir -p $S
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/usb/lumia-uc120.c > $S/lumia-uc120.c
cd $S
F=lumia-uc120.c
fail() { echo "CHECK FAILED: $*" >&2; exit 1; }
has() { grep -q -x -F -- "$1" $F || fail "line changed or missing: $1"; }
T="$(printf '\t')"
if grep -n -E '\b(writel[a-z_]*|writeq|writew|writeb|iowrite[0-9]*|__raw_write[bwlq]|regmap_[a-z_]*|gpiod_set_[a-z_]*|gpiod_direction_[a-z_]*|gpio_request|gpiod_get|devm_gpiod_get|gpiochip_request_own_desc|pinctrl_[a-z_]*|spi_sync[a-z_]*|spi_async|spi_write|spi_read|spi_w8r8|spi_w8r16[a-z]*|spi_setup|spi_new_device|spi_add_device|of_add_property|of_update_property|of_remove_property|of_overlay_[a-z_]*|device_attach|device_release_driver|device_reprobe|device_driver_attach|driver_override|clk_[a-z_]*|pm_runtime_[a-z_]*|qcom_scm_[a-z_]*|power_supply_set_[a-z_]*|set_property|property_is_writeable)\b' $F |
    grep -v -E 'gpiod_get_raw_value|gpiod_to_irq'; then
    fail "write, request, transfer or other state change in the source"
fi
[ "$(grep -c 'spi_write_then_read(' $F)" = 7 ] || fail "spi_write_then_read must appear 7 times (uc120_read, uc120_write, uc120_pd_write, uc120_pd_role_write, uc120_pd_read, uc120_pd_tx x2)"
has "${T}ret = spi_write_then_read(uc->spi, &cmd, 1, rx, sizeof(rx));"
# SPI clock (dock test 2b run 2: 5 MHz ran at 9.6 MHz and long FIFO reads lost a byte): 4.8 MHz, set once at probe
has "#define UC120_SPI_HZ 4800000${T}${T}${T}/* the clock table's step below 5 MHz (Windows: 4.5 MHz) */"
has "${T}spi->max_speed_hz = UC120_SPI_HZ;"
has "${T}${T}spi->max_speed_hz = dt_hz;"
has "${T}${T}${T}spi->max_speed_hz = dt_hz;"
has "${T}if (memcmp(v, v2, sizeof(v))) {"
[ "$(grep -c 'max_speed_hz = ' $F)" = 3 ] || fail "spi->max_speed_hz: set to UC120_SPI_HZ once (probe, after the reads at the DT's clock), back to dt_hz twice"
has "${T}return spi_write_then_read(uc->spi, tx, sizeof(tx), &dummy, 0);"
has "${T}if (!((reg == UC120_CTRL_B && (val ^ was) == VBUS_BIT) || (reg == UC120_INT_STATUS && val && val == was)))"
has "${T}tx[0] = (reg << 3) | 1;"
# pd_log (dock test 1): the two pd functions refuse everything without pd_log, the write only takes the table's pairs,
# the read only the RX FIFO (1-30 bytes) or one calibration byte; the callers are exactly these.
[ "$(grep -c -x -F "${T}if (!pd_log)" $F)" = 2 ] || fail "the two pd_log guards changed"
[ "$(grep -c -x -F "${T}${T}return -EPERM;" $F)" = 6 ] || fail "the pd_log guards changed (pd_write 3, pd_role_write, pd_read, pd_tx)"
has "${T}${T}{ UC120_INT_ENABLE, 0xff }, { UC120_CTRL_A, 0x06 }, { UC120_CTRL_B, 0x88 }, { UC120_CONFIG, 0x02 },"
has "${T}${T}{ UC120_INT_STATUS, 0xff }, { UC120_CTRL_A, 0x07 }, { UC120_CTRL_B, 0x08 },"
has "${T}${T}{ UC120_INT_STATUS, INT_TX_DONE }, { UC120_INT_STATUS, INT_RX },"
has "${T}${T}{ UC120_CTRL_A, 0x01 }, { UC120_CTRL_A, 0x05 }, { UC120_CTRL_A, 0x81 }, { UC120_CTRL_A, 0x85 },"
has "${T}${T}{ UC120_CTRL_A, 0x03 },"
has "${T}if (reg == UC120_CTRL_A && (val & CTRL_A_GOODCRC) && pd_log < 2)"
has "${T}if (reg == UC120_CTRL_A && !(val & CTRL_A_DETACHED) && pd_log < 2)"
# uc120_pd_role_write: register 5, only bit 2 changed from the value just read, only bits 2, 3, 6, pd_log >= 2 only
has "#define CTRL_A_DETACHED BIT(1)${T}${T}${T}/* set while detached; Windows clears it at each attach */"
has "#define CTRL_B_UFP BIT(2)${T}${T}${T}/* data role, set = UFP (tyc: IOCTL 0x22c00d with 0) */"
has "#define CTRL_B_PD_OK (BIT(2) | BIT(3) | VBUS_BIT)${T}/* the register 5 bits uc120_pd_on works with */"
has "${T}if (pd_log < 2 || (val ^ was) != CTRL_B_UFP || (val & ~CTRL_B_PD_OK))"
has "${T}tx[0] = (UC120_CTRL_B << 3) | 1;"
[ "$(grep -o 'uc120_pd_role_write([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_pd_role_write(struct uc120 *uc, u8 val, u8 was) uc120_pd_role_write(uc, w5, r5) uc120_pd_role_write(uc, w5, r5) " ] ||
    fail "uc120_pd_role_write is called from somewhere other than uc120_pd_on and uc120_pd_set_role"
has "${T}w5 = on ? r5 | CTRL_B_UFP : r5 & ~CTRL_B_UFP;"
has "${T}w5 = dfp ? r5 & ~CTRL_B_UFP : r5 | CTRL_B_UFP;"
# pd_log=3 (dock test 2b): the data role changes only after our Accept to DR_Swap got its GoodCRC (to DFP) and at a
# Hard Reset (back to UFP); the DR_Swap Accept only with pd_log=3, a contract, and not already DFP; pd_log=3 only when
# the probe read dr_mode "host"
[ "$(grep -o 'uc120_pd_set_role([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_pd_set_role(struct uc120 *uc, bool dfp, const char *why) uc120_pd_set_role(uc, false, \"Hard Reset\") uc120_pd_set_role(uc, true, \"DR_Swap accepted\") " ] ||
    fail "uc120_pd_set_role is called from somewhere other than uc120_pd_become_dfp and uc120_pd_hard_reset"
[ "$(grep -o 'uc120_pd_become_dfp([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_pd_become_dfp(struct uc120 *uc) uc120_pd_become_dfp(uc) " ] ||
    fail "uc120_pd_become_dfp is called from somewhere other than the DR_Swap Accept"
has "${T}${T}if (pd_log == 3 && uc->pd_contract && !uc->pd_dfp) {"
has "${T}${T}${T}if (!uc120_pd_send(uc, out, 2, \"Accept (DR_Swap)\"))"
has "${T}${T}${T}${T}uc120_pd_become_dfp(uc);"
has "${T}if (uc120_pd_set_role(uc, true, \"DR_Swap accepted\"))"
has "${T}if (uc->pd_dfp && uc->n_hard_resets < PD_HARD_RESETS_MAX && !uc->pd_stop) {"
has "${T}out[0] = PD_HDR_FIXED | PD_HDR_DFP | PD_DATA_VDM;"
has "#define PD_HDR_DFP BIT(5)${T}${T}${T}/* data role DFP: pd_log=3 after an accepted DR_Swap only */"
has "#define VDM_ID_REQUEST 0xff008001${T}${T}/* the same, request: what Windows sends as the new DFP */"
has "#define DWC3_NODE \"/soc@0/usb@f92f8800/usb@f9200000\"${T}/* pd_log=3: its dr_mode must read \"host\" */"
has "${T}host = np && !of_property_read_string(np, \"dr_mode\", &mode) && mode && !strcmp(mode, \"host\");"
has "${T}if (pd_log == 3 && !dwc3_is_host(dev))"
has "${T}if (pd_log > 3) {"
[ "$(grep -c 'pd_log == 3\|pd_log != 3' $F)" = 5 ] || fail "pd_log=3 is checked somewhere new (expected: uc120_pd_tx, the DR_Swap case, the probe's dr_mode check and DRD, the probe log)"
has "${T}for (i = 0; i < ARRAY_SIZE(allowed) && !(allowed[i][0] == reg && allowed[i][1] == val); i++)"
has "${T}${T}{ UC120_CTRL_A, 0x06 }, { UC120_CTRL_B, 0x88 }, { UC120_CONFIG, 0x02 },"
has "${T}${T}{ UC120_INT_STATUS, 0xff }, { UC120_INT_ENABLE, 0xff }, { UC120_CTRL_A, 0x07 }, { UC120_CTRL_B, 0x08 },"
[ "$(grep -c -F '{ UC120_' $F)" = 7 ] || fail "a (register, value) table changed"
has "#define UC120_INT_ENABLE 0x03${T}${T}${T}/* the UEFI leaves 0xfc (TX done and RX off), Windows writes 0xff */"
has "#define UC120_CTRL_A 0x04${T}${T}${T}/* bit 0 interrupt line on; bit 7 automatic GoodCRC (left off) */"
# pd_log=2 (dock test 2a): uc120_pd_tx, the only writer of the TX FIFO and register 0, with its message filter
has "#define CTRL_A_GOODCRC BIT(7)"
has "#define PD_HDR_FIXED_MASK 0x81f0${T}${T}/* extended, power role, spec revision, data role, type bit 4 */"
has "#define PD_HDR_FIXED 0x0040${T}${T}${T}/* what we send: not extended, sink, rev 2.0, UFP */"
has "#define PD_SINK_PDO 0x2601912c${T}${T}${T}/* Windows' sink object: fixed 5 V 3 A, dual-role power + data, USB */"
has "#define PD_REQ_MAX_MA 3000"
has "#define PD_CTRL_ACCEPT 3"
has "#define PD_CTRL_REJECT 4"
has "#define PD_DATA_REQUEST 2"
has "#define PD_DATA_SINK_CAP 4"
[ "$(grep -c -x -F "${T}if (pd_log < 2)" $F)" = 1 ] || fail "the pd_log >= 2 guard of uc120_pd_tx changed"
has "${T}if (len < 2 || len > PD_TX_LEN_MAX)"
has "${T}dfp = h & PD_HDR_DFP;"
has "${T}if (len != 2 + 4 * ndo || (h & PD_HDR_FIXED_MASK) != (PD_HDR_FIXED | dfp))"
has "${T}if (dfp && (pd_log != 3 || !uc->pd_dfp))"
has "${T}if (!(ndo == 0 && (type == PD_CTRL_ACCEPT || type == PD_CTRL_REJECT)) &&"
has "${T}    !(ndo == 1 && type == PD_DATA_REQUEST && (msg[5] >> 4) == 1) &&"
has "${T}    !(ndo == 1 && type == PD_DATA_SINK_CAP && (msg[2] | msg[3] << 8 | msg[4] << 16 | (u32)msg[5] << 24) == PD_SINK_PDO) &&"
has "${T}    !(!dfp && ndo == 4 && type == PD_DATA_VDM && pd_le32(msg + 2) == VDM_ID_ACK && pd_le32(msg + 6) == VDM_ID_HEADER &&"
has "${T}      pd_le32(msg + 10) == VDM_CERT_STAT && pd_le32(msg + 14) == VDM_PRODUCT) &&"
has "${T}    !(!dfp && ndo == 2 && type == PD_DATA_VDM && pd_le32(msg + 2) == VDM_MODES_ACK && pd_le32(msg + 6) == VDM_DP_MODE) &&"
has "${T}    !(!dfp && ndo == 1 && type == PD_DATA_VDM && msg[2] >= 0x81 && msg[2] <= 0x80 + VDM_EXIT_MODE && (msg[3] & 0x80)) &&"
has "${T}    !(dfp && ndo == 1 && type == PD_DATA_VDM && pd_le32(msg + 2) == VDM_ID_REQUEST))"
has "${T}u8 tx[PD_TX_LEN_MAX + 1], dummy;"
has "#define PD_TX_LEN_MAX 18${T}${T}${T}/* the identity ACK: a header and 4 objects */"
has "#define PD_DATA_VDM 15"
has "#define VDM_EXIT_MODE 5${T}${T}${T}/* commands 1-5: Discover Identity, SVIDs, Modes, Enter Mode, Exit Mode */"
has "#define VDM_ID_ACK 0xff008041${T}${T}${T}/* PD SVID, structured, VDM 1.0, ACK, Discover Identity */"
has "#define VDM_ID_HEADER 0xd400045e${T}${T}/* USB host + device, peripheral, modal operation, VID 0x045e */"
has "#define VDM_CERT_STAT 0x00000000${T}${T}/* XID 0 */"
has "#define VDM_PRODUCT 0x0a000000${T}${T}${T}/* PID 0x0a00, bcdDevice 0 */"
has "#define VDM_MODES_ACK 0xff018043${T}${T}/* DisplayPort SVID, structured, VDM 1.0, ACK, Discover Modes */"
has "#define VDM_DP_MODE 0x00001446${T}${T}${T}/* DFP_D (DP source), DP 1.3 signalling, receptacle, pins C and E */"
# uc120_pd_vdm: requests only, with a contract, SOP (code 0) only; the NAK keeps the request but the type
has "${T}if (!(vdm & VDM_STRUCTURED) || ((vdm >> 6) & 3) || cmd < VDM_DISCOVER_IDENTITY || cmd > VDM_EXIT_MODE)"
has "${T}if (!uc->pd_contract) {"
# lumia-uc120-source (the PD contract to the charger): registered once, only with pd_log >= 2, read-only; changed only
# in uc120_src_set; unregistered in the probe's error path and in remove
[ "$(grep -c 'power_supply_register(' $F)" = 1 ] || fail "power_supply_register must appear once (lumia-uc120-source)"
has "${T}if (pd_log >= 2) {${T}/* only where a contract can happen; no fwnode: nothing of the DT node is its */"
has "${T}${T}uc->src_psy = power_supply_register(dev, &uc120_src_desc, &pcfg);"
[ "$(grep -c 'power_supply_changed(' $F)" = 1 ] || fail "power_supply_changed must appear once (uc120_src_set)"
has "${T}${T}power_supply_changed(uc->src_psy);"
[ "$(grep -c 'power_supply_unregister(' $F)" = 2 ] || fail "power_supply_unregister: the probe's error path and remove"
has "static char *uc120_src_supplied_to[] = { \"usb\" };"
has "${T}.name = \"lumia-uc120-source\","
[ "$(grep -c 'uc->pd_contract = ' $F)" = 1 ] || fail "pd_contract is written only by uc120_pd_contract"
has "${T}uc->pd_contract = ma != 0;"
has "${T}${T}obj[0] = (vdm & ~0xe0u) | VDM_TYPE_NAK << 6;"
has "${T}${T}if (code == 0)${T}/* code 7 is not known to be SOP: no VDM answers to it */"
[ "$(grep -o 'uc120_pd_vdm([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_pd_vdm(struct uc120 *uc, u32 vdm) uc120_pd_vdm(uc, pd_le32(m + 2) " ] ||
    fail "uc120_pd_vdm is called from somewhere other than uc120_pd_answer"
has "${T}tx[0] = (UC120_TX_FIFO << 3) | 1;"
has "${T}ret = spi_write_then_read(uc->spi, tx, len + 1, &dummy, 0);"
has "${T}tx[0] = (UC120_CMD << 3) | 1;"
has "${T}tx[1] = len;"
has "${T}return spi_write_then_read(uc->spi, tx, 2, &dummy, 0);"
[ "$(grep -c 'UC120_TX_FIFO << 3\|UC120_CMD << 3' $F)" = 2 ] || fail "the TX FIFO or register 0 is written outside uc120_pd_tx"
[ "$(grep -o 'uc120_pd_tx([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_pd_tx(struct uc120 *uc, const u8 *msg, unsigned int len) uc120_pd_tx(uc, msg, len) " ] ||
    fail "uc120_pd_tx is called from somewhere other than uc120_pd_send"
has "${T}${T}if (d >> 30 || ((d >> 10) & 0x3ff) * 50 != 5000) {"
has "${T}${T}rdo = 1u << 28 | BIT(25) | BIT(24) | (ma / 10) << 10 | ma / 10;"
has "${T}${T}ma = min((d & 0x3ff) * 10, (u32)PD_REQ_MAX_MA);"
has "${T}if (uc->n_hard_resets < PD_HARD_RESETS_MAX || uc->pd_stop)"
has "${T}if (pd_log >= 2 && uc->pd_touched)"
has "${T}${T}uc120_pd_on(uc, false, \"remove\");"
has "#define UC120_CONFIG 0x0d${T}${T}${T}/* low 2 bits = 2 in Windows' D0 entry */"
has "${T}ret = spi_write_then_read(uc->spi, &cmd, 1, rx, uc->rx_skip + len);"
has "${T}${T}memcpy(buf, rx + uc->rx_skip, len);"
has "${T}      (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST && len == 1)) || (uc->rx_skip != 1 && uc->rx_skip != 2))"
has "${T}uc->rx_skip = spi->max_speed_hz == UC120_SPI_HZ ? 1 : 2;"
[ "$(grep -c 'rx_skip = ' $F)" = 1 ] || fail "rx_skip is set once (probe, from the clock kept)"
has "${T}u8 cmd = reg << 3, rx[PD_MAX_MSG + 2];"
has "${T}if (!((reg == UC120_RX_FIFO && len >= 1 && len <= PD_MAX_MSG) ||"
has "#define PD_MAX_MSG 30${T}${T}${T}${T}/* a header and 7 data objects */"
has "static unsigned int pd_log;"
has "module_param(pd_log, uint, 0444);"
[ "$(grep -o 'uc120_pd_write([^)]*)' $F | sort -u | tr '\n' ' ')" = "uc120_pd_write(struct uc120 *uc, u8 reg, u8 val) uc120_pd_write(uc, UC120_CTRL_A, w4) uc120_pd_write(uc, UC120_CTRL_A, w4a) uc120_pd_write(uc, UC120_INT_ENABLE, 0xff) uc120_pd_write(uc, UC120_INT_STATUS, INT_RX) uc120_pd_write(uc, UC120_INT_STATUS, INT_TX_DONE) uc120_pd_write(uc, seq[i][0], seq[i][1]) " ] ||
    fail "uc120_pd_write is called with something other than stage A and the stage B table"
[ "$(grep -o 'uc120_pd_read([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_pd_read(struct uc120 *uc, u8 reg, u8 *buf, unsigned int len) uc120_pd_read(uc, UC120_CAL_FIRST + i, &cal[i], 1) uc120_pd_read(uc, UC120_RX_FIFO, m, len) " ] ||
    fail "uc120_pd_read is called with something other than a calibration byte and the RX FIFO"
has "${T}} else if ((code == 0 || code == 7) && len >= 1 && len <= PD_MAX_MSG) {"
has "#define UC120_INT_STATUS 0x02${T}${T}${T}/* interrupt status: write 1 to clear */"
has "#define UC120_CTRL_B 0x05${T}${T}${T}/* bit 6: VBUS present, written by the host */"
has "#define VBUS_BIT BIT(6)"
has "${T}${T}u8 want = v ^ VBUS_BIT;"
[ "$(grep -o 'uc120_write([^)]*)' $F | sort | tr '\n' ' ')" = "uc120_write(struct uc120 *uc, u8 reg, u8 val, u8 was) uc120_write(uc, UC120_CTRL_B, want, v) uc120_write(uc, UC120_INT_STATUS, cc_bits, cc_bits) " ] ||
    fail "uc120_write is called with something other than the VBUS write and the clear"
[ "$(grep -c 'readl(' $F)" = 2 ] || fail "readl must appear twice (the SPI pins, TLMM 95)"
grep -q -E '\bwritel|iowrite|regmap_|gpiod_set|gpiod_direction|gpiod_get\(|devm_gpiod|gpio_request|pinctrl_' $F && fail "a write or GPIO request in the source"
has "${T}if (TLMM_FUNC(cfg95) != 0 || (cfg95 & TLMM_OE)) {"
has "${T}ret = request_threaded_irq(irq, NULL, uc120_irq, IRQF_TRIGGER_FALLING | IRQF_ONESHOT, \"lumia-uc120\", uc);"
grep -q 'of_match_table' $F && fail "an of_match_table would bind by itself"
has "${T}u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };"
has "${T}if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO ||"
has "${T}    (reg >= UC120_CAL_FIRST && reg <= UC120_CAL_LAST) || (cmd & 1))"
has "#define UC120_CMD 0x00${T}${T}${T}${T}/* command / TX length: writing it sends */"
has "#define UC120_TX_FIFO 0x10"
has "#define UC120_RX_FIFO 0x11${T}${T}${T}/* reading it pops data */"
has "#define UC120_CAL_FIRST 0x12${T}${T}${T}/* 0x12-0x1B: calibration (Windows only writes them) */"
has "#define UC120_CAL_LAST 0x1b"
has "${T}static const u8 regs[] = { 0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x0d };"
[ "$(grep -o 'uc120_read([^)]*)' $F | sort -u | tr '\n' ' ')" = "uc120_read(struct uc120 *uc, u8 reg, u8 *val) uc120_read(uc, UC120_CC_STATUS, &cc) uc120_read(uc, UC120_CONFIG, &rd) uc120_read(uc, UC120_CTRL_A, &b4) uc120_read(uc, UC120_CTRL_A, &r4) uc120_read(uc, UC120_CTRL_B, &b5) uc120_read(uc, UC120_CTRL_B, &back) uc120_read(uc, UC120_CTRL_B, &r5) uc120_read(uc, UC120_CTRL_B, &v) uc120_read(uc, UC120_INT_ENABLE, &back) uc120_read(uc, UC120_INT_ENABLE, &r3) uc120_read(uc, UC120_INT_STATUS, &back) uc120_read(uc, UC120_INT_STATUS, &st) uc120_read(uc, UC120_RX_STATUS, &s) uc120_read(uc, regs[i], &v2[i]) uc120_read(uc, regs[i], &v[i]) uc120_read(uc, seq[i][0], &back[i]) " ] ||
    fail "uc120_read is called with something other than the register list"
[ "$(grep -c 'ioremap(' $F)" = 1 ] || fail "ioremap must appear once"
echo "source checks: passed"
echo 'obj-m := lumia-uc120.o' > Kbuild
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 W=1 modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using' > build.log || true
tail -20 build.log
echo "compiler warnings: $(grep -c 'warning:' build.log || true)"
[ -f lumia-uc120.ko ] || { echo "NO MODULE BUILT" >&2; exit 1; }
modinfo lumia-uc120.ko | grep -E '^(vermagic|depends|parm)' || true
missing=0
for s in $(aarch64-linux-gnu-nm -u lumia-uc120.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] || exit 1
echo "all $(aarch64-linux-gnu-nm -u lumia-uc120.ko | wc -l) undefined symbols resolve: $(aarch64-linux-gnu-nm -u lumia-uc120.ko | awk '{print $2}' | tr '\n' ' ')"
changes=$(aarch64-linux-gnu-nm -u lumia-uc120.ko | awk '{print $2}' | grep -v -x -E '_printk|_dev_info|__fentry__|of_find_node_opts_by_path|of_property_read_string|of_find_compatible_node|of_address_to_resource|of_node_put|of_fwnode_ops|gpio_device_find_by_fwnode|gpio_device_put|gpio_device_get_desc|gpiod_to_irq|strcmp|arm64_use_ng_mappings|alt_cb_patch_nops|__stack_chk_fail|__stack_chk_guard|power_supply_get_by_name|power_supply_get_property|power_supply_get_drvdata|power_supply_put|devm_kmalloc|__mutex_init|mutex_init_generic|timer_init_key|mutex_lock|mutex_unlock|dev_err_probe|init_timer_key|delayed_work_timer_fn|queue_work_on|queue_delayed_work_on|cancel_work_sync|cancel_delayed_work_sync|system_wq|system_percpu_wq|msecs_to_jiffies|__msecs_to_jiffies|kmalloc_caches|kmalloc_trace_noprof|__kmalloc_cache_noprof|memset|kfree|memcpy|memcmp|jiffies|param_ops_uint|usleep_range_state' | sort | tr '\n' ' ')
echo "state-changing calls: $changes"
want="__ioremap_prot __spi_register_driver driver_unregister free_irq iounmap power_supply_changed power_supply_reg_notifier power_supply_register power_supply_unreg_notifier power_supply_unregister request_threaded_irq spi_write_then_read typec_register_partner typec_register_port typec_set_data_role typec_set_orientation typec_set_pwr_opmode typec_set_pwr_role typec_unregister_partner typec_unregister_port "
[ "$changes" = "$want" ] || { echo "UNEXPECTED CALLS (expected exactly: $want)" >&2; exit 1; }
cp lumia-uc120.ko $OUT/
ls -l $OUT/lumia-uc120.ko
sha256sum $OUT/lumia-uc120.ko | cut -c1-16

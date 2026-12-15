// SPDX-License-Identifier: GPL-2.0-only
/*
 * Lumia 950 (Talkman) 1440x2560 AMOLED, dual-DSI command mode.
 *
 * The panel's initialisation sequence is not known (both the WOA UEFI and the stock firmware ship only a
 * Qualcomm placeholder config). The stock bootloader powers the panel up and leaves it running in
 * command mode, so this driver does not power, reset or initialise it: it only describes the mode and
 * attaches to both DSI hosts (DSI0 = left half, DSI1 = right half), keeping the bootloader's state.
 * The panel's regulators and reset GPIO are deliberately not described.
 *
 * Brightness and screen off use standard DCS commands only (no vendor commands):
 *   - a backlight device ("talkman-backlight") writes DCS 0x51 (set_display_brightness) and reads it back with
 *     0x52 (actual_brightness in sysfs is the panel's own answer, not a cached value); brightness control is
 *     switched on with 0x53 (write_control_display, BCTRL bit 5), keeping the other bits the bootloader set;
 *   - bl_power off sends set_display_off and on sends set_display_on: the panel goes dark while the MDP and DSI
 *     keep running, so nothing the bootloader set up is lost;
 *   - when DRM switches the pipeline off (DPMS, modeset, shutdown), disable() sends set_display_off and, with
 *     sleep_cmds=1, unprepare() enter_sleep_mode; the next enable() sends exit_sleep_mode and set_display_on.
 * Panel test 3 (2026-12-15, with msm patches #35/#36): brightness steps and screen off/on work on the hardware,
 * so dcs_writes is on by default (dcs_writes=0 = read only). Panel test 4: enter/exit_sleep_mode around the
 * rotation modeset and around 10 s of X DPMS off (whole pipeline down, full DSI setup on the way back) work, so
 * sleep_cmds is on by default too. Reads (power mode, brightness, control display) are logged at the first
 * enable; so far every read gets an invalid response.
 * (Panel tests 1/2 sent random bytes: msm's DSI DMA read its buffer at a wrong, IOMMU address; fixed by #36.)
 *
 * Writes go to both links: with qcom,sync-dual-dsi msm sends a write given to DSI0 nowhere and one given to DSI1
 * on both links at once; without it each link sends its own. Both links is right either way. Reads use DSI0.
 *
 * Module parameters:
 *   clock_khz   total pixel clock of the mode (both halves); must match the DSI PLL rate the bootloader set
 *   send_on     1 = send exit_sleep_mode + set_display_on in every enable()
 *   dcs_writes  1 (default) = send the brightness and display on/off commands above; 0 = read only
 *   sleep_cmds  1 (default) = also send enter/exit_sleep_mode around a pipeline off/on (needs dcs_writes=1)
 *   bl_bytes    1 = DCS 0x51 takes one byte (0-255), 2 = two bytes, big-endian (0-bl_max)
 *   bl_max      largest brightness value
 */
#include <linux/backlight.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/of_graph.h>
#include <video/mipi_display.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_modes.h>
#include <drm/drm_panel.h>
#include <drm/drm_probe_helper.h>

static unsigned int clock_khz = 276625;	/* 2 x 138.3125 MHz: DSI0 PLL as the bootloader set it */
module_param(clock_khz, uint, 0444);
MODULE_PARM_DESC(clock_khz, "Mode pixel clock in kHz (both DSI links together)");

static bool send_on;
module_param(send_on, bool, 0444);
MODULE_PARM_DESC(send_on, "Send exit_sleep_mode and set_display_on in every enable()");

static bool dcs_writes = true;	/* panel test 3 (2026-12-15): brightness and screen off/on work */
module_param(dcs_writes, bool, 0444);
MODULE_PARM_DESC(dcs_writes, "Send DCS brightness, display on/off and sleep commands (0 = read only)");

static bool sleep_cmds = true;	/* panel test 4 (2026-12-15): sleep in/out around DPMS and modesets works */
module_param(sleep_cmds, bool, 0444);
MODULE_PARM_DESC(sleep_cmds, "With dcs_writes: enter_sleep_mode in unprepare() and exit_sleep_mode in the next enable()");

static unsigned int bl_bytes = 1;
module_param(bl_bytes, uint, 0444);
MODULE_PARM_DESC(bl_bytes, "Bytes of the DCS 0x51 brightness value: 1, or 2 (big-endian)");

static unsigned int bl_max = 255;
module_param(bl_max, uint, 0444);
MODULE_PARM_DESC(bl_max, "Largest brightness value");

#define TALKMAN_W	1440
#define TALKMAN_H	2560
#define TALKMAN_VFP	1
#define TALKMAN_VSA	1
#define TALKMAN_VBP	3
#define TALKMAN_HSA	8
#define TALKMAN_HBP	52
#define TALKMAN_HZ	60

#define DCS_CTRL_BCTRL	BIT(5)	/* write_control_display: brightness control block on */

struct talkman {
	struct drm_panel panel;
	struct mipi_dsi_device *dsi[2];
	struct backlight_device *bl;
	struct mutex lock;	/* DSI traffic and the state below */
	bool enabled;		/* DSI hosts powered: commands can be sent */
	bool display_on;	/* the panel shows the image (not set_display_off) */
	bool asleep;		/* enter_sleep_mode sent by unprepare() */
	bool probed_regs;	/* first-enable readout done */
};

static inline struct talkman *to_talkman(struct drm_panel *panel)
{
	return container_of(panel, struct talkman, panel);
}

static int talkman_write(struct talkman *ctx, const void *data, size_t len)
{
	int i, ret;

	if (!dcs_writes)
		return 0;
	for (i = 0; i < 2; i++) {
		ret = mipi_dsi_dcs_write_buffer(ctx->dsi[i], data, len);
		if (ret < 0) {
			dev_err(ctx->panel.dev, "DCS 0x%02x on DSI%d failed: %d\n", *(const u8 *)data, i, ret);
			return ret;
		}
	}
	return 0;
}

static int talkman_cmd(struct talkman *ctx, u8 cmd)
{
	return talkman_write(ctx, &cmd, 1);
}

/* DCS read on DSI0. Returns the number of bytes read or a negative error. */
static int talkman_read(struct talkman *ctx, u8 cmd, u8 *buf, size_t len)
{
	return mipi_dsi_dcs_read(ctx->dsi[0], cmd, buf, len);
}

static int talkman_read_brightness(struct talkman *ctx)
{
	u8 b[2] = { 0, 0 };
	int n = talkman_read(ctx, MIPI_DCS_GET_DISPLAY_BRIGHTNESS, b, bl_bytes);

	if (n < 0)
		return n;
	if (n < (int)bl_bytes)
		return -EIO;
	return bl_bytes == 2 ? (b[0] << 8) | b[1] : b[0];
}

static int talkman_write_brightness(struct talkman *ctx, unsigned int v)
{
	u8 b[3] = { MIPI_DCS_SET_DISPLAY_BRIGHTNESS };

	if (bl_bytes == 2) {
		b[1] = v >> 8;
		b[2] = v & 0xff;
	} else {
		b[1] = v;
	}
	return talkman_write(ctx, b, 1 + bl_bytes);
}

/*
 * First enable: log what the bootloader left in the panel, take its brightness as the starting value and switch
 * the brightness control block on. 0x51 goes first, so turning BCTRL on can never apply a brightness of 0.
 */
static void talkman_first_enable(struct talkman *ctx)
{
	struct device *dev = ctx->panel.dev;
	u8 mode = 0, ctrl = 0;
	int rm, rc, br, start;

	rm = talkman_read(ctx, MIPI_DCS_GET_POWER_MODE, &mode, 1);
	br = talkman_read_brightness(ctx);
	rc = talkman_read(ctx, MIPI_DCS_GET_CONTROL_DISPLAY, &ctrl, 1);
	dev_info(dev, "bootloader state: power mode %s0x%02x (rc %d), brightness %d, control display %s0x%02x (rc %d)\n",
		 rm == 1 ? "" : "?", mode, rm, br, rc == 1 ? "" : "?", ctrl, rc);

	start = br > 0 && br <= (int)bl_max ? br : bl_max;
	if (ctx->bl)
		ctx->bl->props.brightness = start;
	if (!dcs_writes) {
		dev_info(dev, "dcs_writes=0: brightness and screen off are read only\n");
		return;
	}
	talkman_write_brightness(ctx, start);
	if (!(rc == 1 && (ctrl & DCS_CTRL_BCTRL))) {
		u8 b[2] = { MIPI_DCS_WRITE_CONTROL_DISPLAY, (rc == 1 ? ctrl : 0) | DCS_CTRL_BCTRL };

		talkman_write(ctx, b, 2);
	}
	dev_info(dev, "brightness control on, start %d of %u (%u-byte 0x51); read back %d\n",
		 start, bl_max, bl_bytes, talkman_read_brightness(ctx));
}

static int talkman_enable(struct drm_panel *panel)
{
	struct talkman *ctx = to_talkman(panel);
	int ret = 0;

	mutex_lock(&ctx->lock);
	ctx->enabled = true;
	if (send_on || ctx->asleep) {
		ret = talkman_cmd(ctx, MIPI_DCS_EXIT_SLEEP_MODE);
		if (!ret) {
			msleep(120);
			ctx->asleep = false;
		}
		dev_info(panel->dev, "exit_sleep_mode: %d\n", ret);
	}
	/* After a modeset's disable() (set_display_off) the panel stays dark until set_display_on. */
	if (!ret && (send_on || !ctx->display_on)) {
		ret = talkman_cmd(ctx, MIPI_DCS_SET_DISPLAY_ON);
		dev_info(panel->dev, "set_display_on: %d\n", ret);
	}
	if (!ret)
		ctx->display_on = true;
	if (!ctx->probed_regs) {
		ctx->probed_regs = true;
		talkman_first_enable(ctx);
	}
	mutex_unlock(&ctx->lock);
	return ret;
}

static int talkman_disable(struct drm_panel *panel)
{
	struct talkman *ctx = to_talkman(panel);
	int ret = 0;

	mutex_lock(&ctx->lock);
	if (ctx->display_on) {
		ret = talkman_cmd(ctx, MIPI_DCS_SET_DISPLAY_OFF);
		if (!ret)
			ctx->display_on = false;
	}
	mutex_unlock(&ctx->lock);
	return ret;
}

static int talkman_unprepare(struct drm_panel *panel)
{
	struct talkman *ctx = to_talkman(panel);
	int ret = 0;

	mutex_lock(&ctx->lock);
	if (ctx->enabled && dcs_writes && sleep_cmds && !ctx->asleep) {
		ret = talkman_cmd(ctx, MIPI_DCS_ENTER_SLEEP_MODE);
		if (!ret) {
			msleep(120);	/* sleep-in must finish before the link stops */
			ctx->asleep = true;
		}
		dev_info(panel->dev, "enter_sleep_mode: %d\n", ret);
	}
	ctx->enabled = false;
	mutex_unlock(&ctx->lock);
	return ret;
}

static int talkman_get_modes(struct drm_panel *panel, struct drm_connector *connector)
{
	unsigned int vtotal = TALKMAN_H + TALKMAN_VFP + TALKMAN_VSA + TALKMAN_VBP;
	unsigned int htotal = DIV_ROUND_CLOSEST(clock_khz * 1000u, vtotal * TALKMAN_HZ);
	unsigned int hfp;
	struct drm_display_mode *mode;

	if (htotal < TALKMAN_W + TALKMAN_HSA + TALKMAN_HBP + 2) {
		dev_err(panel->dev, "clock_khz=%u too low for %ux%u@%u\n",
			clock_khz, TALKMAN_W, TALKMAN_H, TALKMAN_HZ);
		return 0;
	}
	hfp = htotal - TALKMAN_W - TALKMAN_HSA - TALKMAN_HBP;

	mode = drm_mode_create(connector->dev);
	if (!mode)
		return 0;
	mode->clock = clock_khz;
	mode->hdisplay = TALKMAN_W;
	mode->hsync_start = TALKMAN_W + hfp;
	mode->hsync_end = TALKMAN_W + hfp + TALKMAN_HSA;
	mode->htotal = htotal;
	mode->vdisplay = TALKMAN_H;
	mode->vsync_start = TALKMAN_H + TALKMAN_VFP;
	mode->vsync_end = TALKMAN_H + TALKMAN_VFP + TALKMAN_VSA;
	mode->vtotal = vtotal;
	mode->width_mm = 65;
	mode->height_mm = 115;
	mode->type = DRM_MODE_TYPE_DRIVER | DRM_MODE_TYPE_PREFERRED;
	drm_mode_set_name(mode);
	drm_mode_probed_add(connector, mode);

	connector->display_info.width_mm = mode->width_mm;
	connector->display_info.height_mm = mode->height_mm;
	dev_info(panel->dev, "mode " DRM_MODE_FMT " (send_on=%d dcs_writes=%d)\n",
		 DRM_MODE_ARG(mode), send_on, dcs_writes);
	return 1;
}

static const struct drm_panel_funcs talkman_funcs = {
	.enable = talkman_enable,
	.disable = talkman_disable,
	.unprepare = talkman_unprepare,
	.get_modes = talkman_get_modes,
};

/* bl_power on/off = set_display_on/off (the pipeline keeps running); brightness = DCS 0x51. */
static int talkman_bl_update_status(struct backlight_device *bl)
{
	struct talkman *ctx = bl_get_data(bl);
	bool on = !backlight_is_blank(bl);
	int ret = 0;

	mutex_lock(&ctx->lock);
	if (!ctx->enabled || ctx->asleep)
		goto out;	/* applied by the next enable */
	if (on != ctx->display_on) {
		ret = talkman_cmd(ctx, on ? MIPI_DCS_SET_DISPLAY_ON : MIPI_DCS_SET_DISPLAY_OFF);
		if (ret)
			goto out;
		if (dcs_writes)
			ctx->display_on = on;
	}
	if (on)
		ret = talkman_write_brightness(ctx, bl->props.brightness);
out:
	mutex_unlock(&ctx->lock);
	return ret;
}

/*
 * The panel's own answer (DCS 0x52), so a write the panel ignored shows up in actual_brightness. If the read
 * fails, report the last value set instead of an error: systemd-backlight reads actual_brightness at boot and
 * fails its unit on an error (panel test 1, 2026-12-15: every 0x52 read failed, -EIO).
 */
static int talkman_bl_get_brightness(struct backlight_device *bl)
{
	struct talkman *ctx = bl_get_data(bl);
	int v = bl->props.brightness;

	mutex_lock(&ctx->lock);
	if (ctx->enabled && !ctx->asleep) {
		int r = talkman_read_brightness(ctx);

		if (r >= 0)
			v = r;
		else
			dev_warn_once(ctx->panel.dev, "brightness readback failed (%d): reporting the value set\n", r);
	}
	mutex_unlock(&ctx->lock);
	return v;
}

static const struct backlight_ops talkman_bl_ops = {
	.update_status = talkman_bl_update_status,
	.get_brightness = talkman_bl_get_brightness,
};

static const struct mipi_dsi_device_info talkman_dsi1_info = {
	.type = "talkman-dsi1",
	.channel = 0,
	.node = NULL,
};

static int talkman_probe(struct mipi_dsi_device *dsi)
{
	struct device *dev = &dsi->dev;
	struct backlight_properties props = {
		.type = BACKLIGHT_RAW,
		.scale = BACKLIGHT_SCALE_NON_LINEAR,
	};
	struct device_node *dsi1_np;
	struct mipi_dsi_host *dsi1_host;
	struct talkman *ctx;
	int i, ret;

	if (bl_bytes != 1 && bl_bytes != 2)
		return dev_err_probe(dev, -EINVAL, "bl_bytes must be 1 or 2\n");
	if (!bl_max || bl_max > (bl_bytes == 1 ? 0xffu : 0xffffu))
		return dev_err_probe(dev, -EINVAL, "bl_max %u out of range\n", bl_max);

	ctx = devm_drm_panel_alloc(dev, struct talkman, panel, &talkman_funcs, DRM_MODE_CONNECTOR_DSI);
	if (IS_ERR(ctx))
		return PTR_ERR(ctx);
	ctx->panel.prepare_prev_first = true;
	ctx->display_on = true;		/* the bootloader leaves the panel showing its image */
	ret = devm_mutex_init(dev, &ctx->lock);
	if (ret)
		return ret;

	/* port@1 of the panel node links to DSI1, which drives the right half. */
	dsi1_np = of_graph_get_remote_node(dev->of_node, 1, -1);
	if (!dsi1_np)
		return dev_err_probe(dev, -ENODEV, "no DSI1 link (panel port@1)\n");
	dsi1_host = of_find_mipi_dsi_host_by_node(dsi1_np);
	of_node_put(dsi1_np);
	if (!dsi1_host)
		return dev_err_probe(dev, -EPROBE_DEFER, "DSI1 host not ready\n");

	ctx->dsi[1] = devm_mipi_dsi_device_register_full(dev, dsi1_host, &talkman_dsi1_info);
	if (IS_ERR(ctx->dsi[1]))
		return dev_err_probe(dev, PTR_ERR(ctx->dsi[1]), "cannot register DSI1 device\n");
	ctx->dsi[0] = dsi;
	mipi_dsi_set_drvdata(dsi, ctx);

	/* The bootloader's brightness is read at the first enable; until then report the maximum. */
	props.max_brightness = bl_max;
	props.brightness = bl_max;
	ctx->bl = devm_backlight_device_register(dev, "talkman-backlight", dev, ctx, &talkman_bl_ops, &props);
	if (IS_ERR(ctx->bl))
		return dev_err_probe(dev, PTR_ERR(ctx->bl), "cannot register backlight\n");
	ctx->panel.backlight = ctx->bl;

	drm_panel_add(&ctx->panel);

	for (i = 0; i < 2; i++) {
		ctx->dsi[i]->lanes = 4;
		ctx->dsi[i]->format = MIPI_DSI_FMT_RGB888;
		ctx->dsi[i]->mode_flags = MIPI_DSI_CLOCK_NON_CONTINUOUS | MIPI_DSI_MODE_LPM;
		ret = devm_mipi_dsi_attach(dev, ctx->dsi[i]);
		if (ret < 0) {
			drm_panel_remove(&ctx->panel);
			return dev_err_probe(dev, ret, "cannot attach to DSI%d host\n", i);
		}
	}
	dev_info(dev, "attached to both DSI hosts (no panel power/reset/init: bootloader state kept); backlight %s\n",
		 dcs_writes ? "on DCS 0x51" : "read only");
	return 0;
}

static void talkman_remove(struct mipi_dsi_device *dsi)
{
	struct talkman *ctx = mipi_dsi_get_drvdata(dsi);

	drm_panel_remove(&ctx->panel);
}

static const struct of_device_id talkman_of_match[] = {
	{ .compatible = "microsoft,talkman-panel" },
	{ }
};
MODULE_DEVICE_TABLE(of, talkman_of_match);

static struct mipi_dsi_driver talkman_driver = {
	.probe = talkman_probe,
	.remove = talkman_remove,
	.driver = {
		.name = "panel-lumia-talkman",
		.of_match_table = talkman_of_match,
	},
};
module_mipi_dsi_driver(talkman_driver);

MODULE_DESCRIPTION("Lumia 950 (Talkman) dual-DSI command-mode panel, bootloader-initialised");
MODULE_LICENSE("GPL");

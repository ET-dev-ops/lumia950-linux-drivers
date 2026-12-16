// SPDX-License-Identifier: GPL-2.0-only
/*
 * Lumia 950 (MSM8992): interconnect providers for memory clock scaling.
 *
 * Upstream has no MSM8994/8992 interconnect driver, so the DDR clock (the RPM's /clk/bimc, MEM_CLK 0) stays at
 * the INT_MAX vote clk-smd-rpm sends at boot: 931 MHz all the time. Bus test 1 (2026-12-16) measured about
 * 95 mA less at 300 MHz on the idle desktop. This module registers two providers with the kernel's built-in
 * RPM interconnect code (icc-rpm, qnoc_probe), so the GPU (OPP bandwidth per level), the display (MDSS while
 * powered) and later the CPU ask for what they need and icc-rpm sends the RPM the highest need:
 *   bimc: CPU, GPU and multimedia-NoC masters to DDR (slv_ebi: 2 channels x 8 bytes), bus clock /clk/bimc;
 *   mnoc: MDP ports 0/1 to the BIMC, topology only (its AXI clock belongs to mmcc and is not scaled here).
 * Topology and widths from the vendor MSM8992 tree (LineageOS bullhead msm8992-bus.dtsi): rate in kHz = peak
 * kBps / 8, so the vendor GPU table (2400000 kBps at 180 MHz ... 7448000 at 600 MHz) gives DDR 300 ... 931 MHz.
 * No QoS registers are written (as before: ap_owned is false, qos_mode invalid, no regmap) and no RPM bus
 * master/slave votes are sent (mas/slv_rpm_id = -1): only the bimc clock rate changes. pnoc, snoc and cnoc
 * keep clk-smd-rpm's boot vote (bus test 1: lowering them made no clear difference).
 *
 * Boot floor: the interconnect core keeps every node at INT_MAX (init_avg/init_peak) until icc_sync_state(), but
 * icc-rpm computes the bus rate from its own per-node sums, which that floor does not reach: memory test 1 went to
 * 200 MHz at 18 s, as soon as every bimc node had one request. lumia_pre_aggregate() puts the floor into those
 * sums. icc_sync_state() comes sync_ms after the driver core reports that every consumer (GPU, MDSS, CPU path) has
 * probed, so the desktop is up before anything drops; sync_ms=-1 waits for a write to "release".
 *
 * CPU: the "lumia,msm8992-cpu-bw" node is the CPU's path (apps_proc to DDR). Step 1 votes a fixed value from the
 * cpu_kbps parameter (0 by default; 7448000 = DDR at its maximum, the memory test's fallback and comparison);
 * the load-based CPU vote (devfreq) is step 2.
 *
 * Parameters (/sys/module/qnoc_msm8992/parameters): bimc_khz (the active-set rate last sent to the RPM),
 * changes, fails, synced, stats (kHz, milliseconds and entries per rate since the last reset; write anything to
 * reset), release (write: release the boot floor now), cpu_kbps (the CPU path's peak vote, writable).
 *
 * The module cannot be unloaded (consumers hold paths into it).
 */
#include <linux/device.h>
#include <linux/interconnect-provider.h>
#include <linux/jiffies.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/moduleparam.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/spinlock.h>
#include <linux/workqueue.h>

#include "icc-rpm.h"
#include "lumia,msm8992-icc.h"

/* Global node ids (unique among all providers; nothing else registers interconnect nodes on this phone) */
enum {
	ID_MAS_APPS_PROC = 8992,
	ID_MAS_OXILI,
	ID_MAS_MNOC_BIMC,
	ID_SLV_EBI,
	ID_MAS_MDP_P0,
	ID_MAS_MDP_P1,
	ID_SLV_MNOC_BIMC,
};

#define LUMIA_NODE(_var, _id, _width, ...)					\
	static const u16 _var##_links[] = { __VA_ARGS__ };			\
	static struct qcom_icc_node _var = {					\
		.name = #_var,							\
		.id = _id,							\
		.buswidth = _width,						\
		.mas_rpm_id = -1,						\
		.slv_rpm_id = -1,						\
		.links = _var##_links,						\
		.num_links = ARRAY_SIZE(_var##_links),				\
	}

/* BIMC */
LUMIA_NODE(mas_apps_proc, ID_MAS_APPS_PROC, 8, ID_SLV_EBI);
LUMIA_NODE(mas_oxili, ID_MAS_OXILI, 8, ID_SLV_EBI);
LUMIA_NODE(mas_mnoc_bimc, ID_MAS_MNOC_BIMC, 16, ID_SLV_EBI);

static struct qcom_icc_node slv_ebi = {
	.name = "slv_ebi",
	.id = ID_SLV_EBI,
	.buswidth = 8,
	.channels = 2,
	.mas_rpm_id = -1,
	.slv_rpm_id = -1,
};

/* MNOC */
LUMIA_NODE(mas_mdp_p0, ID_MAS_MDP_P0, 16, ID_SLV_MNOC_BIMC);
LUMIA_NODE(mas_mdp_p1, ID_MAS_MDP_P1, 16, ID_SLV_MNOC_BIMC);
LUMIA_NODE(slv_mnoc_bimc, ID_SLV_MNOC_BIMC, 16, ID_MAS_MNOC_BIMC);

static struct qcom_icc_node * const msm8992_bimc_nodes[] = {
	[MSM8992_BIMC_MAS_APPS_PROC] = &mas_apps_proc,
	[MSM8992_BIMC_MAS_OXILI] = &mas_oxili,
	[MSM8992_BIMC_MAS_MNOC_BIMC] = &mas_mnoc_bimc,
	[MSM8992_BIMC_SLV_EBI] = &slv_ebi,
};

static const struct qcom_icc_desc msm8992_bimc = {
	.type = QCOM_ICC_BIMC,
	.nodes = msm8992_bimc_nodes,
	.num_nodes = ARRAY_SIZE(msm8992_bimc_nodes),
	.bus_clk_desc = &bimc_clk,
	.keep_alive = true,
};

static struct qcom_icc_node * const msm8992_mnoc_nodes[] = {
	[MSM8992_MNOC_MAS_MDP_P0] = &mas_mdp_p0,
	[MSM8992_MNOC_MAS_MDP_P1] = &mas_mdp_p1,
	[MSM8992_MNOC_SLV_MNOC_BIMC] = &slv_mnoc_bimc,
};

static const struct qcom_icc_desc msm8992_mnoc = {
	.type = QCOM_ICC_NOC,
	.nodes = msm8992_mnoc_nodes,
	.num_nodes = ARRAY_SIZE(msm8992_mnoc_nodes),
};

/* bimc rate statistics: icc-rpm's set callback, wrapped */
#define LUMIA_NRATES 16

static DEFINE_SPINLOCK(lumia_stat_lock);
static struct {
	u32 khz;
	u32 count;
	u64 ns;
} lumia_rates[LUMIA_NRATES];
static u32 lumia_cur_khz;
static ktime_t lumia_since;
static unsigned int lumia_changes, lumia_fails, lumia_logged;
static struct qcom_icc_provider *lumia_bimc;
static int (*lumia_qcom_set)(struct icc_node *src, struct icc_node *dst);
static void (*lumia_qcom_pre_aggregate)(struct icc_node *node);

/* The core's boot floor (zeroed by icc_sync_state()) into icc-rpm's per-node sums, which set the bus rate */
static void lumia_pre_aggregate(struct icc_node *node)
{
	struct qcom_icc_node *qn = node->data;
	int i;

	lumia_qcom_pre_aggregate(node);
	for (i = 0; i < QCOM_SMD_RPM_STATE_NUM; i++) {
		qn->sum_avg[i] = node->init_avg;
		qn->max_peak[i] = node->init_peak;
	}
}

static void lumia_account(ktime_t now, bool entry)	/* lumia_stat_lock held */
{
	int i;

	if (!lumia_cur_khz)
		return;
	for (i = 0; i < LUMIA_NRATES; i++) {
		if (lumia_rates[i].khz != lumia_cur_khz && lumia_rates[i].khz)
			continue;
		lumia_rates[i].khz = lumia_cur_khz;
		lumia_rates[i].ns += ktime_to_ns(ktime_sub(now, lumia_since));
		if (entry)
			lumia_rates[i].count++;
		break;
	}
	lumia_since = now;
}

static int lumia_bimc_set(struct icc_node *src, struct icc_node *dst)
{
	int ret = lumia_qcom_set(src, dst);
	u32 khz = READ_ONCE(lumia_bimc->bus_clk_rate[QCOM_SMD_RPM_ACTIVE_STATE]);
	unsigned long flags;
	bool log = false;

	if (ret) {
		lumia_fails++;
		dev_warn_ratelimited(lumia_bimc->provider.dev, "Lumia ICC: RPM bimc request failed: %d\n", ret);
	}
	spin_lock_irqsave(&lumia_stat_lock, flags);
	if (khz != lumia_cur_khz) {
		lumia_account(ktime_get(), false);
		lumia_cur_khz = khz;
		lumia_account(lumia_since, true);	/* counts the entry, adds no time */
		lumia_changes++;
		log = lumia_logged < 40;
		if (log)
			lumia_logged++;
	}
	spin_unlock_irqrestore(&lumia_stat_lock, flags);
	if (log)
		dev_info(lumia_bimc->provider.dev, "Lumia ICC: bimc %u kHz (request from %s)\n", khz,
			 src->name ? src->name : "?");
	return ret;
}

static int lumia_get_bimc_khz(char *buf, const struct kernel_param *kp)
{
	return sysfs_emit(buf, "%u\n", READ_ONCE(lumia_cur_khz));
}

static int lumia_get_stats(char *buf, const struct kernel_param *kp)
{
	unsigned long flags;
	int i, n = 0;

	spin_lock_irqsave(&lumia_stat_lock, flags);
	lumia_account(ktime_get(), false);
	for (i = 0; i < LUMIA_NRATES && lumia_rates[i].khz; i++)
		n += sysfs_emit_at(buf, n, "%u kHz: %llu ms, %u entries\n", lumia_rates[i].khz,
				   div_u64(lumia_rates[i].ns, NSEC_PER_MSEC), lumia_rates[i].count);
	spin_unlock_irqrestore(&lumia_stat_lock, flags);
	return n;
}

static int lumia_set_stats(const char *val, const struct kernel_param *kp)
{
	unsigned long flags;

	spin_lock_irqsave(&lumia_stat_lock, flags);
	memset(lumia_rates, 0, sizeof(lumia_rates));
	lumia_since = ktime_get();
	spin_unlock_irqrestore(&lumia_stat_lock, flags);
	return 0;
}

static const struct kernel_param_ops lumia_bimc_khz_ops = { .get = lumia_get_bimc_khz };
module_param_cb(bimc_khz, &lumia_bimc_khz_ops, NULL, 0444);
MODULE_PARM_DESC(bimc_khz, "DDR (bimc) active-set rate last sent to the RPM, kHz");
static const struct kernel_param_ops lumia_stats_ops = { .get = lumia_get_stats, .set = lumia_set_stats };
module_param_cb(stats, &lumia_stats_ops, NULL, 0644);
MODULE_PARM_DESC(stats, "Time per bimc rate since the last reset (write anything to reset)");
module_param_named(changes, lumia_changes, uint, 0444);
module_param_named(fails, lumia_fails, uint, 0444);

/* Boot floor: icc_sync_state() once per provider, sync_ms after its consumers have probed */
static int sync_ms = 10000;
module_param(sync_ms, int, 0444);
MODULE_PARM_DESC(sync_ms, "Keep the boot floor (maximum) this long after all consumers probed; -1: until 'release'");

static DEFINE_MUTEX(lumia_sync_lock);
static struct device *lumia_sync_dev[2];
static bool lumia_sync_done[2];
static int lumia_nsync;
static bool lumia_released;

static void lumia_release_locked(void)
{
	int i;

	for (i = 0; i < lumia_nsync; i++) {
		if (lumia_sync_done[i])
			continue;
		lumia_sync_done[i] = true;
		icc_sync_state(lumia_sync_dev[i]);
		dev_info(lumia_sync_dev[i], "Lumia ICC: boot floor released, bimc %u kHz\n", READ_ONCE(lumia_cur_khz));
	}
}

static void lumia_sync_fn(struct work_struct *work)
{
	mutex_lock(&lumia_sync_lock);
	lumia_released = true;
	lumia_release_locked();
	mutex_unlock(&lumia_sync_lock);
}

static DECLARE_DELAYED_WORK(lumia_sync_work, lumia_sync_fn);

static void lumia_sync_state(struct device *dev)
{
	mutex_lock(&lumia_sync_lock);
	if (lumia_nsync < ARRAY_SIZE(lumia_sync_dev))
		lumia_sync_dev[lumia_nsync++] = dev;
	if (lumia_released) {
		lumia_release_locked();
	} else if (sync_ms >= 0) {
		dev_info(dev, "Lumia ICC: all consumers probed, boot floor kept %d ms more\n", sync_ms);
		mod_delayed_work(system_dfl_wq, &lumia_sync_work, msecs_to_jiffies(sync_ms));
	} else {
		dev_info(dev, "Lumia ICC: all consumers probed, boot floor kept until 'release' is written\n");
	}
	mutex_unlock(&lumia_sync_lock);
}

static int lumia_set_release(const char *val, const struct kernel_param *kp)
{
	cancel_delayed_work_sync(&lumia_sync_work);
	lumia_sync_fn(NULL);
	return 0;
}

static int lumia_get_synced(char *buf, const struct kernel_param *kp)
{
	bool all;
	int i;

	mutex_lock(&lumia_sync_lock);
	all = lumia_released && lumia_nsync == ARRAY_SIZE(lumia_sync_dev);
	for (i = 0; i < lumia_nsync; i++)
		all = all && lumia_sync_done[i];
	mutex_unlock(&lumia_sync_lock);
	return sysfs_emit(buf, "%d\n", all);
}

static const struct kernel_param_ops lumia_release_ops = { .set = lumia_set_release };
module_param_cb(release, &lumia_release_ops, NULL, 0200);
MODULE_PARM_DESC(release, "Release the boot floor now");
static const struct kernel_param_ops lumia_synced_ops = { .get = lumia_get_synced };
module_param_cb(synced, &lumia_synced_ops, NULL, 0444);
MODULE_PARM_DESC(synced, "1 once both providers have left the boot floor");

/* The CPU's path: a fixed peak vote (cpu_kbps) for now */
static struct icc_path *lumia_cpu_path;
static unsigned int lumia_cpu_kbps;

static int lumia_set_cpu_kbps(const char *val, const struct kernel_param *kp)
{
	struct icc_path *path = READ_ONCE(lumia_cpu_path);
	unsigned int v;
	int ret = kstrtouint(val, 0, &v);

	if (ret)
		return ret;
	lumia_cpu_kbps = v;
	return path ? icc_set_bw(path, 0, v) : 0;
}

static const struct kernel_param_ops lumia_cpu_kbps_ops = { .set = lumia_set_cpu_kbps, .get = param_get_uint };
module_param_cb(cpu_kbps, &lumia_cpu_kbps_ops, &lumia_cpu_kbps, 0644);
MODULE_PARM_DESC(cpu_kbps, "CPU to DDR peak vote, kBps (7448000 = DDR maximum; 0 = none)");

static int lumia_cpubw_probe(struct platform_device *pdev)
{
	struct icc_path *path = devm_of_icc_get(&pdev->dev, NULL);
	int ret;

	if (IS_ERR_OR_NULL(path))
		return dev_err_probe(&pdev->dev, path ? PTR_ERR(path) : -ENODEV, "Lumia ICC: no CPU path\n");
	ret = icc_set_bw(path, 0, lumia_cpu_kbps);
	WRITE_ONCE(lumia_cpu_path, path);
	dev_info(&pdev->dev, "Lumia ICC: CPU path to DDR, fixed peak vote %u kBps (%d)\n", lumia_cpu_kbps, ret);
	return 0;
}

static const struct of_device_id lumia_cpubw_match[] = {
	{ .compatible = "lumia,msm8992-cpu-bw" },
	{ }
};
MODULE_DEVICE_TABLE(of, lumia_cpubw_match);

static struct platform_driver lumia_cpubw_driver = {
	.probe = lumia_cpubw_probe,
	.driver = {
		.name = "lumia-msm8992-cpu-bw",
		.of_match_table = lumia_cpubw_match,
		.suppress_bind_attrs = true,
	},
};

static int lumia_qnoc_probe(struct platform_device *pdev)
{
	const struct qcom_icc_desc *desc = of_device_get_match_data(&pdev->dev);
	struct qcom_icc_provider *qp;
	unsigned long flags;
	int ret;

	ret = qnoc_probe(pdev);
	if (ret)
		return dev_err_probe(&pdev->dev, ret, "Lumia ICC: qnoc_probe failed\n");
	qp = platform_get_drvdata(pdev);

	if (desc == &msm8992_bimc) {
		/* No consumer can reach the provider before this probe returns (fw_devlink waits for it) */
		spin_lock_irqsave(&lumia_stat_lock, flags);
		lumia_cur_khz = qp->bus_clk_rate[QCOM_SMD_RPM_ACTIVE_STATE];
		lumia_since = ktime_get();
		spin_unlock_irqrestore(&lumia_stat_lock, flags);
		lumia_bimc = qp;
		lumia_qcom_set = qp->provider.set;
		lumia_qcom_pre_aggregate = qp->provider.pre_aggregate;
		smp_wmb();
		WRITE_ONCE(qp->provider.pre_aggregate, lumia_pre_aggregate);
		WRITE_ONCE(qp->provider.set, lumia_bimc_set);
		dev_info(&pdev->dev, "Lumia ICC: bimc provider, %zu nodes, RPM bus clock /clk/bimc; %u kHz (boot floor)\n",
			 desc->num_nodes, READ_ONCE(lumia_cur_khz));
	} else {
		dev_info(&pdev->dev, "Lumia ICC: mnoc provider, %zu nodes, no bus clock\n", desc->num_nodes);
	}
	return 0;
}

static const struct of_device_id lumia_qnoc_match[] = {
	{ .compatible = "lumia,msm8992-bimc", .data = &msm8992_bimc },
	{ .compatible = "lumia,msm8992-mnoc", .data = &msm8992_mnoc },
	{ }
};
MODULE_DEVICE_TABLE(of, lumia_qnoc_match);

static struct platform_driver lumia_qnoc_driver = {
	.probe = lumia_qnoc_probe,
	.driver = {
		.name = "qnoc-msm8992",
		.of_match_table = lumia_qnoc_match,
		.sync_state = lumia_sync_state,
		.suppress_bind_attrs = true,
	},
};

static int __init lumia_qnoc_init(void)
{
	int ret = platform_driver_register(&lumia_qnoc_driver);

	if (ret)
		return ret;
	ret = platform_driver_register(&lumia_cpubw_driver);
	if (ret)
		platform_driver_unregister(&lumia_qnoc_driver);
	return ret;
}
module_init(lumia_qnoc_init);
/* No module_exit: consumers hold paths into these providers, so the module stays loaded. */

MODULE_DESCRIPTION("Lumia 950 (MSM8992) interconnect providers: DDR clock scaling through the RPM");
MODULE_LICENSE("GPL");

#!/bin/bash
# Read-only: DPU core-perf clock choice and debugfs knobs; DSI FIFO/error status bit names.
M=/tmp/lumia-msmtree/drivers/gpu/drm/msm
f=$M/disp/dpu1/dpu_core_perf.c
grep -n -E 'perf_mode|PERF_MODE|fix_core_clk_rate|max_core_clk_rate|debugfs_create|dev_pm_opp_set_rate|_dpu_core_perf_get_core_clk_rate|clk_inefficiency|static u64 _dpu_core_perf_calc_clk' $f | head -60
n=$(grep -n '^static u64 _dpu_core_perf_get_core_clk_rate' $f | cut -d: -f1); [ -n "$n" ] && sed -n "$n,$((n+30))p" $f
n=$(grep -n '_dpu_core_perf_calc_clk' $f | head -1 | cut -d: -f1); [ -n "$n" ] && sed -n "$n,$((n+30))p" $f
grep -n -E 'perf =|clk_inefficiency|bw_inefficiency|max_mdp_clk|perf_data' $M/disp/dpu1/catalog/dpu_1_10_msm8992.h | head
grep -n -E 'debugfs_create_dir\("debug"|dpu_core_perf_debugfs_init' $M/disp/dpu1/*.c | head
grep -n -E 'define DSI_FIFO_STATUS|define REG_DSI_FIFO_STATUS|define REG_DSI_ACK_ERR|define REG_DSI_TIMEOUT_STATUS|define REG_DSI_DLN0_PHY_ERR|define REG_DSI_STATUS0|define DSI_ERR_STATE' $M/generated/dsi.xml.h $M/dsi/dsi_host.c | head -40

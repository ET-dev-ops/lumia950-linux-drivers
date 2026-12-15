#!/bin/bash
# Read-only: where DPU enables the PP tear check, and how dsi_host builds CMD_CFG0.
d=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm
grep -n -E 'enable_tearcheck|disable_tearcheck' $d/disp/dpu1/*.c | head
echo =====
n=$(grep -n 'static void dpu_encoder_phys_cmd_tearcheck_config' $d/disp/dpu1/dpu_encoder_phys_cmd.c | cut -d: -f1)
sed -n "$((n+60)),$((n+80))p" $d/disp/dpu1/dpu_encoder_phys_cmd.c
echo =====
grep -n -E 'INTERLEAVE_MAX|REG_DSI_CMD_CFG0' $d/dsi/dsi_host.c
n=$(grep -n 'REG_DSI_CMD_CFG0' $d/dsi/dsi_host.c | head -1 | cut -d: -f1)
sed -n "$((n-12)),$((n+2))p" $d/dsi/dsi_host.c

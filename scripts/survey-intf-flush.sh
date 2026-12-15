#!/bin/bash
# Read-only: does command mode flush the INTF timing bits (CTL_FLUSH bits 28-31)? vendor vs MDP5 vs DPU.
echo "== vendor"
grep -n -E 'BIT\(31\) >>|flush_bits \|= BIT\(3[01]\)|TIMING|intf_num - MDSS_MDP_INTF0' /tmp/lumia-downstream/mdss/*.c | head -20
echo "== upstream mdp5"
M=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/mdp5
grep -n -B3 -A12 'static u32 mdp_ctl_flush_mask_encoder' $M/mdp5_ctl.c | head -30
grep -n -E 'flush_mask_encoder|MODE_COMMAND' $M/mdp5_ctl.c $M/mdp5_cmd_encoder.c $M/mdp5_encoder.c | head -20
echo "== DPU"
D=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1
grep -n -A10 'static void dpu_hw_ctl_update_pending_flush_intf(' $D/dpu_hw_ctl.c
grep -n -E 'update_pending_flush_intf' $D/*.c | head

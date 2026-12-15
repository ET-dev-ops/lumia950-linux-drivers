#!/bin/bash
# Read-only: DPU autorefresh helpers and the command-mode kickoff/trigger path.
D=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1
grep -n -E 'autorefresh' $D/dpu_hw_pingpong.c $D/dpu_hw_pingpong.h | head -20
n=$(grep -n 'static void dpu_hw_pp_setup_autorefresh_config' $D/dpu_hw_pingpong.c | cut -d: -f1)
[ -n "$n" ] && sed -n "$n,$((n+20))p" $D/dpu_hw_pingpong.c
echo ===== phys_cmd autorefresh / trigger
grep -n -E 'autorefresh|trigger_start|static void dpu_encoder_phys_cmd_prepare_for_kickoff|_dpu_encoder_phys_cmd_wait_for_autorefresh' $D/dpu_encoder_phys_cmd.c | head -30
n=$(grep -n '^static void dpu_encoder_phys_cmd_prepare_for_kickoff' $D/dpu_encoder_phys_cmd.c | cut -d: -f1)
sed -n "$n,$((n+45))p" $D/dpu_encoder_phys_cmd.c
echo ===== helper trigger start
grep -n -A22 '^void dpu_encoder_helper_trigger_start' $D/dpu_encoder.c
grep -n -B2 -A20 '^static void _dpu_encoder_trigger_start' $D/dpu_encoder.c

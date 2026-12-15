#!/bin/bash
# Read-only: does DPU ever touch an RGB pipe's scaler (MDP5 SCALE_CONFIG at pipe+0x204)?
d=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp
grep -n -E 'QSEED2|qseed2|SCALE_CONFIG|0x204|scaler_blk|setup_scaler' $d/dpu1/dpu_hw_sspp.c $d/dpu1/dpu_plane.c | head -30
echo ===== msm8996 rgb sblk in catalog
grep -n -E 'rgb_sblk|_RGB_SBLK|RGB_SBLK' -A12 $d/dpu1/dpu_hw_catalog.c | head -40
echo ===== my catalog
grep -n -E 'RGB|sblk' /mnt/c/Users/USER/Desktop/LumiaLinux/display/dpu_1_10_msm8992.h | head -20
echo ===== mdp5 scale regs
grep -n -E 'REG_MDP5_PIPE_SCALE_CONFIG|REG_MDP5_PIPE_SCALE_PHASE_STEP_X|REG_MDP5_PIPE_SCALE_PHASE_STEP_Y|REG_MDP5_PIPE_SCALE_INIT' -A2 $d/mdp5/mdp5.xml.h | grep -E 'return|define' | head -12
grep -n -E 'SCALE_CONFIG' $d/mdp5/mdp5_plane.c | head

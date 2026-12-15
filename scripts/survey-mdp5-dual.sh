#!/bin/bash
# Read-only: how MDP5 (written for MSM8994/8996-era hardware) drives two mixers.
d=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp/mdp5
grep -n -E 'need_right_hwpipe|r_mixer|SPLIT_LEFT_RIGHT|r_stage|max_width|src_split|r_hwpipe' \
    $d/mdp5_plane.c $d/mdp5_crtc.c $d/mdp5_ctl.c | head -60
echo =====
n=$(grep -n 'static int mdp5_plane_atomic_check_with_state' $d/mdp5_plane.c | cut -d: -f1)
sed -n "$n,$((n+75))p" $d/mdp5_plane.c | grep -n -E 'right|max_width|src_w|hwpipe|caps'
echo =====
n=$(grep -n 'static void blend_setup' $d/mdp5_crtc.c | cut -d: -f1)
sed -n "$n,$((n+90))p" $d/mdp5_crtc.c | grep -n -E 'stage|r_mixer|RIGHT|LEFT|SPLIT'
echo =====
grep -n -B3 -A25 'static int mdp5_plane_mode_set' $d/mdp5_plane.c | grep -n -E 'right|r_hwpipe|crtc_x|src_w|src_x'

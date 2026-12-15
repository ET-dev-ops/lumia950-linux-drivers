#!/bin/bash
# Read-only reference: the vendor MDSS display driver from LineageOS bullhead (Nexus 5X = MSM8992, MDP 1.10),
# the same tree the device-tree reference came from. Used to learn the command-mode split-display
# sequence; nothing from it is built or copied into the phone image.
mkdir -p /tmp/lumia-downstream/mdss && cd /tmp/lumia-downstream/mdss || exit 1
R=https://raw.githubusercontent.com/LineageOS/android_kernel_lge_bullhead/lineage-16.0/drivers/video/msm/mdss
for f in mdss_mdp_intf_cmd.c mdss_mdp_ctl.c mdss_mdp_hwio.h mdss_mdp_pipe.c mdss_mdp_splash_logo.c \
         mdss_dsi_host.c mdss_dsi.c mdss_mdp_util.c mdss_mdp.h mdss_dsi.h; do
    curl -fsSL --max-time 60 -o "$f" "$R/$f" && echo "got $f ($(wc -c < "$f") bytes)" || echo "FAILED $f"
done
du -ch . | tail -1

#!/bin/bash
# Read-only: what the upstream 20nm DSI PHY driver writes to the lanes, and the register offsets.
f=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/dsi/phy/dsi_phy_20nm.c
n=$(grep -n 'static int dsi_20nm_phy_enable' $f | cut -d: -f1)
sed -n "$n,$((n+60))p" $f
echo ===== regulator
n=$(grep -n 'static void dsi_20nm_phy_regulator_ctrl' $f | cut -d: -f1)
sed -n "$n,$((n+30))p" $f
echo ===== offsets
h=$(find /tmp/lumia-ksrc/linux-7.3.8 /tmp/lumia-hdr -name 'dsi_phy_20nm.xml.h' 2>/dev/null | head -1)
[ -z "$h" ] && h=$(find /tmp/lumia-msmtree -name '*.xml.h' 2>/dev/null | xargs grep -l 'DSI_20nm_PHY_LN_CFG' 2>/dev/null | head -1)
echo "header: $h"
[ -n "$h" ] && grep -n -E 'define REG_DSI_20nm_PHY_(LN|LNCK|STRENGTH|CTRL|GLBL|REGULATOR|TIMING_CTRL_0)' -A1 "$h" | grep -E 'define|return' | head -60

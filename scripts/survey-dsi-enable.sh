#!/bin/bash
# Read-only: the (patched) 20nm DSI PHY enable/regulator sequence, dsi_timing_setup and the host power-on
# path in the msm build tree.
f=$(find /tmp/lumia-msm /tmp/lumia-msmtree -name dsi_phy_20nm.c 2>/dev/null | head -1)
echo "== $f"
n=$(grep -n '^static int dsi_20nm_phy_enable' "$f" | cut -d: -f1); sed -n "$n,$((n+75))p" "$f"
n=$(grep -n '^static void dsi_20nm_phy_regulator_ctrl' "$f" | cut -d: -f1); sed -n "$n,$((n+40))p" "$f"
h=$(dirname "$(dirname "$f")")/dsi_host.c
echo "== $h"
n=$(grep -n '^static void dsi_timing_setup' "$h" | cut -d: -f1); sed -n "$n,$((n+20))p" "$h"
n=$(grep -n '^int msm_dsi_host_power_on' "$h" | cut -d: -f1); sed -n "$n,$((n+75))p" "$h"

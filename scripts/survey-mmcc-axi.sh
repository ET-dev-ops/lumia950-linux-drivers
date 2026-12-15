#!/bin/bash
# Read-only: msm8994 mmcc AXI parent map / freq table, and the PLL setup at probe.
f=/tmp/lumia-ksrc/linux-7.3.8/drivers/clk/qcom/mmcc-msm8994.c
grep -n -A6 'parent_map mmcc_xo_gpll0_mmpll1_map\[\]' $f
grep -n -A8 'ftbl_axi_clk_src\[\] = ' $f
sed -n '90,110p;2570,2604p' $f
echo ===== our mmcc patch
grep -rln 'locked by bootloader' /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/ 2>/dev/null | head -3

#!/bin/bash
# Read-only: flags of the MDSS core/link branch clocks in upstream mmcc-msm8994.c.
f=/tmp/lumia-ksrc/linux-7.3.8/drivers/clk/qcom/mmcc-msm8994.c
for c in mdss_mdp_clk mdss_vsync_clk mdss_byte0_clk mdss_byte1_clk mdss_pclk0_clk mdss_pclk1_clk mdss_esc0_clk mdss_esc1_clk; do
  n=$(grep -n "^static struct clk_branch $c = {" $f | cut -d: -f1)
  echo "== $c: $(sed -n "$n,$((n+14))p" $f | grep -m1 -E 'flags' | tr -d '\t')"
done

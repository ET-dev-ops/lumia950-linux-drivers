#!/bin/bash
# Read-only: the vendor command-mode kickoff, tear check and split-display setup (MDP 1.10).
cd /tmp/lumia-downstream/mdss || exit 1
echo "===== functions in intf_cmd"
grep -n -E '^(static )?(int|void|u32|bool) [a-z_]+\(' mdss_mdp_intf_cmd.c | head -60
echo "===== tearcheck cfg"
n=$(grep -n 'static int mdss_mdp_cmd_tearcheck_cfg' mdss_mdp_intf_cmd.c | cut -d: -f1)
sed -n "$n,$((n+80))p" mdss_mdp_intf_cmd.c

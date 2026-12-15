#!/bin/bash
# Read-only reference: vendor 20nm DSI PLL driver (MSM8994/8992), for decoding the bootloader's PLL setup.
cd /tmp/lumia-downstream || exit 1
REPO=LineageOS/android_kernel_lge_bullhead; BR=lineage-16.0
curl -fsSL --max-time 120 -o tree.json "https://api.github.com/repos/$REPO/git/trees/$BR?recursive=1"
paths=$(python3 -I -c '
import json, sys
t = json.load(open("tree.json"))
for e in t["tree"]:
    p = e["path"]
    if ("20nm" in p and p.endswith((".c", ".h"))) or p.endswith(("mdss-pll.h", "mdss-dsi-pll.h")):
        print(p)')
echo "$paths"
for p in $paths; do
    curl -fsSL --max-time 60 -o "bh_$(basename $p)" "https://raw.githubusercontent.com/$REPO/$BR/$p" && echo "got $p"
done

#!/bin/bash
# Fetch the vendor (downstream) MSM8994/8992 display + GPU device-tree sources, read-only reference.
set -u
O=/tmp/lumia-downstream; rm -rf $O; mkdir -p $O; cd $O
api() { curl -fsSL --max-time 60 -H 'Accept: application/vnd.github+json' "$1"; }
for repo in LineageOS/android_kernel_lge_bullhead LineageOS/android_kernel_huawei_angler; do
    br=$(api "https://api.github.com/repos/$repo" | python3 -c 'import json,sys; print(json.load(sys.stdin)["default_branch"])' 2>/dev/null)
    echo "$repo default branch: ${br:-?}"
    [ -n "$br" ] || continue
    for f in msm8994-mdss.dtsi msm8994-mdss-panels.dtsi msm8994-gpu.dtsi msm8992-gpu.dtsi msm8994-mdss-pll.dtsi msm8992.dtsi; do
        for dir in arch/arm/boot/dts/qcom arch/arm64/boot/dts arch/arm/boot/dts arch/arm64/boot/dts/qcom; do
            n=$(echo $repo | tr '/' '_')_$f
            if curl -fsSL --max-time 60 -o "$n" "https://raw.githubusercontent.com/$repo/$br/$dir/$f" 2>/dev/null; then
                echo "  got $dir/$f ($(wc -l < $n) lines)"; break
            fi
        done
    done
done
ls -l $O

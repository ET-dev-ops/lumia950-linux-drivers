#!/bin/sh
# Fetch the Nexus 5X (bullhead, MSM8992 + PMI8994) vendor sources for the PMI8994 charger and fuel gauge from
# LineageOS's kernel mirror (approved 2026-12-15): the PMIC's device tree (its peripherals and their addresses),
# qpnp-fg.c and qpnp-smbcharger.c (register semantics). Data only: read, never built or run as they are.
set -eu
D=${1:-/tmp/lumia-pmi8994-src}
U=https://raw.githubusercontent.com/LineageOS/android_kernel_lge_bullhead/lineage-16.0
rm -rf "$D" && mkdir -p "$D"
for f in arch/arm/boot/dts/qcom/msm-pmi8994.dtsi:16316 drivers/power/qpnp-fg.c:139369 \
         drivers/power/qpnp-smbcharger.c:175245; do
    p=${f%:*}; n=${f##*:}
    curl -fsSL --max-time 120 -o "$D/$(basename $p)" "$U/$p"
    s=$(wc -c < "$D/$(basename $p)")
    [ "$s" = "$n" ] || { echo "size of $(basename $p) is $s, expected $n"; exit 1; }
    echo "$(sha256sum "$D/$(basename $p)")"
done

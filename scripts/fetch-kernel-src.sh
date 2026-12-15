#!/bin/sh
# Stream linux-7.3.8 from kernel.org and keep only the directories needed for the display/GPU work.
set -eu
K=/tmp/lumia-ksrc
rm -rf $K && mkdir -p $K && cd $K
# Resumable: on 2026-12-15 the link ran at about 120 KiB/s and the 155 MiB file outlasted one 30-minute curl.
# A partial /tmp/linux-7.3.8.tar.xz from an interrupted run is continued, not fetched again.
for try in 1 2 3 4 5; do
    curl -fsSL --max-time 1800 -C - https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.8.tar.xz \
        -o /tmp/linux-7.3.8.tar.xz && break
    echo "download interrupted (try $try, $(stat -c %s /tmp/linux-7.3.8.tar.xz) bytes so far): resuming" >&2
    [ $try = 5 ] && exit 1
done
curl -fsSL --max-time 120 https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc -o /tmp/k-sha256sums.asc
want=$(grep ' linux-7.3.8.tar.xz$' /tmp/k-sha256sums.asc | cut -d' ' -f1)
have=$(sha256sum /tmp/linux-7.3.8.tar.xz | cut -d' ' -f1)
echo "sha256 kernel.org list: $want"
echo "sha256 downloaded     : $have"
[ -n "$want" ] && [ "$want" = "$have" ] || { echo "CHECKSUM MISMATCH" >&2; exit 1; }
tar -xJf /tmp/linux-7.3.8.tar.xz --wildcards \
    'linux-7.3.8/drivers/clk/qcom/*' \
    'linux-7.3.8/drivers/gpu/drm/msm/*' \
    'linux-7.3.8/drivers/gpu/drm/panel/*' \
    'linux-7.3.8/drivers/gpu/drm/drm_*' \
    'linux-7.3.8/include/dt-bindings/*' \
    'linux-7.3.8/arch/arm64/boot/dts/qcom/msm899*' \
    'linux-7.3.8/arch/arm64/boot/dts/qcom/pm899*' \
    'linux-7.3.8/arch/arm64/boot/dts/qcom/pmi899*' \
    'linux-7.3.8/scripts/dtc/include-prefixes/*' \
    'linux-7.3.8/Documentation/devicetree/bindings/display/msm/*' \
    'linux-7.3.8/Documentation/devicetree/bindings/clock/qcom,mmcc*'
rm -f /tmp/linux-7.3.8.tar.xz
du -sh $K/linux-7.3.8
ls $K/linux-7.3.8/drivers/clk/qcom/ | grep -E 'mmcc-msm899|gcc-msm8994'
ls $K/linux-7.3.8/arch/arm64/boot/dts/qcom/ | grep -E 'msm899|talkman|octagon'

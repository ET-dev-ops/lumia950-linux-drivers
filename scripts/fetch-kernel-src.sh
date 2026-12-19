#!/bin/sh
# Stream linux-7.3.8 from kernel.org and keep only the directories needed for the display/GPU work
# (and, since 2026-12-16, the interconnect/OPP/devfreq/soc sources for memory clock scaling).
set -eu
K=/tmp/lumia-ksrc
rm -rf $K && mkdir -p $K && cd $K
# Resumable and parallel: on 2026-12-15 the link ran at about 120 KiB/s; on 2026-12-16 one connection got
# 14-27 KiB/s while six together got about 115 KiB/s. A partial $F from an interrupted run is
# kept as the first part; the rest comes in NP byte ranges (each resumed on its own), then is appended in order.
# Since 2026-12-19 the archive stays in /root/lumia-cache (WSL restarts wipe /tmp, not /root): after a restart
# this script only checks and unpacks it again, with no download.
URL=https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.8.tar.xz
C=/root/lumia-cache
F=$C/linux-7.3.8.tar.xz
NP=12
PD=$C/kparts
mkdir -p $C
# $F.ok holds the sha256 of $F once it matched kernel.org's list: then no network access at all
if [ -s $F.ok ] && [ "$(sha256sum $F 2>/dev/null | cut -d' ' -f1)" = "$(cat $F.ok)" ]; then
    echo "cached $F matches the sha256 verified against kernel.org's list ($(cat $F.ok)): no download"
else
    LEN=$(curl -fsSIL --max-time 60 $URL | tr -d '\r' | awk 'tolower($1) == "content-length:" { n = $2 } END { print n }')
    [ -n "$LEN" ] && [ "$LEN" -gt 100000000 ] || { echo "no content length for $URL" >&2; exit 1; }
    touch $F
    HAVE=$(stat -c %s $F)
    if [ "$HAVE" -lt "$LEN" ]; then
        mkdir -p $PD
        CH=$(( (LEN - HAVE + NP - 1) / NP ))
        getpart() {    # index start end: append the missing bytes of one range to its part file, retrying
            local f=$PD/part.$1 got try
            touch $f
            for try in $(seq 1 30); do
                got=$(stat -c %s $f)
                [ $got -ge $(( $3 - $2 + 1 )) ] && return 0
                curl -fsS --max-time 900 -r $(( $2 + got ))-$3 $URL >> $f || sleep 5
            done
            [ $(stat -c %s $f) -ge $(( $3 - $2 + 1 )) ]
        }
        [ -f $PD/layout ] && [ "$(cat $PD/layout)" != "$HAVE $LEN $NP" ] && rm -f $PD/part.* $PD/layout
        echo "$HAVE $LEN $NP" > $PD/layout
        echo "downloading bytes $HAVE..$((LEN - 1)) of $LEN in $NP parallel ranges"
        pids=""
        for i in $(seq 0 $((NP - 1))); do
            st=$(( HAVE + i * CH )); en=$(( st + CH - 1 )); [ $en -ge $LEN ] && en=$(( LEN - 1 ))
            [ $st -lt $LEN ] || continue
            getpart $i $st $en & pids="$pids $!"
        done
        bad=0; for p in $pids; do wait $p || bad=1; done
        [ $bad = 0 ] || { echo "a range did not complete: run again to resume" >&2; exit 1; }
        for i in $(seq 0 $((NP - 1))); do [ -f $PD/part.$i ] && cat $PD/part.$i >> $F; done
        rm -rf $PD
    fi
    [ "$(stat -c %s $F)" = "$LEN" ] || { echo "size $(stat -c %s $F), expected $LEN: delete $F and run again" >&2; exit 1; }
    curl -fsSL --max-time 120 https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc -o /tmp/k-sha256sums.asc
    want=$(grep ' linux-7.3.8.tar.xz$' /tmp/k-sha256sums.asc | cut -d' ' -f1)
    have=$(sha256sum $F | cut -d' ' -f1)
    echo "sha256 kernel.org list: $want"
    echo "sha256 downloaded     : $have"
    [ -n "$want" ] && [ "$want" = "$have" ] || { echo "CHECKSUM MISMATCH" >&2; exit 1; }
    echo "$have" > $F.ok
fi
tar -xJf $F --wildcards \
    'linux-7.3.8/drivers/clk/qcom/*' \
    'linux-7.3.8/drivers/interconnect/*' \
    'linux-7.3.8/drivers/opp/*' \
    'linux-7.3.8/drivers/devfreq/*' \
    'linux-7.3.8/drivers/soc/qcom/*' \
    'linux-7.3.8/drivers/mmc/host/sdhci-msm.c' \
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
du -sh $K/linux-7.3.8
ls $K/linux-7.3.8/drivers/clk/qcom/ | grep -E 'mmcc-msm899|gcc-msm8994'
ls $K/linux-7.3.8/arch/arm64/boot/dts/qcom/ | grep -E 'msm899|talkman|octagon'

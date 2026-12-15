#!/bin/bash
# Read-only: which Adreno 4xx GPUs the image's Mesa knows, and which a4xx firmware the image ships.
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M
ls $M/var/lib/pacman/local | grep -E '^(mesa|linux-firmware)'
for f in $M/usr/lib/dri/msm_dri.so $M/usr/lib/libgallium*.so; do
    [ -f "$f" ] || continue
    echo "== $f ($(readlink -f $f))"
    strings "$f" | grep -E '^FD[0-9]{3}$|^Adreno|a4xx|A4XX_' | sort -u | head -20
done
echo "== firmware"; find $M/usr/lib/firmware/qcom -maxdepth 1 \( -name 'a4*' -o -name 'a3*' -o -name 'a420*' \) 2>/dev/null

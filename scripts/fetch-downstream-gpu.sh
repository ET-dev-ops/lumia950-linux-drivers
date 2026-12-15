#!/bin/bash
# Read-only reference (approved by the user 2026-12-14): vendor MSM8992 GPU sources from LineageOS bullhead.
O=/tmp/lumia-downstream; mkdir -p $O; cd $O
R=https://raw.githubusercontent.com/LineageOS/android_kernel_lge_bullhead/lineage-16.0
for f in arch/arm/boot/dts/qcom/msm8992-gpu.dtsi arch/arm/boot/dts/qcom/msm-iommu-v1.dtsi \
         drivers/gpu/msm/adreno-gpulist.h drivers/gpu/msm/adreno_a4xx.c; do
    n=bh_$(basename $f)
    if curl -fsSL --max-time 60 -o $n "$R/$f"; then echo "got $f: $(stat -c %s $n) bytes, $(wc -l < $n) lines"
    else echo "MISSING $f"; rm -f $n; fi
done
# Second batch (approved 2026-12-14): board-level IOMMU settings (clocks, power) for the GPU IOMMU.
for f in arch/arm/boot/dts/qcom/msm8994-iommu.dtsi arch/arm/boot/dts/qcom/msm8992-iommu.dtsi; do
    n=bh_$(basename $f)
    [ -f $n ] && continue
    if curl -fsSL --max-time 60 -o $n "$R/$f"; then echo "got $f: $(stat -c %s $n) bytes, $(wc -l < $n) lines"
    else echo "MISSING $f"; rm -f $n; fi
done

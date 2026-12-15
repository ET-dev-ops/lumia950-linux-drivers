#!/bin/bash
# Build msm.ko out of tree against linux-aarch64 7.3.8-2 from the upstream 7.3.8 source, plus the Lumia
# patches in scripts/patch-msm.py (if present and $1 != "stock"). Output: out/msm.ko.
set -eu
K=/tmp/lumia-ksrc/linux-7.3.8
T=/tmp/lumia-msmtree
S=$T/drivers/gpu/drm/msm
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
L=/mnt/c/Users/USER/Desktop/LumiaLinux
OUT=$L/out
SYMV=$B/Module.symvers
rm -rf $T && mkdir -p $S
cp -r $K/drivers/gpu/drm/msm/. $S/
# msm includes private DRM core headers by relative path (../../../drm_crtc_internal.h).
cp $K/drivers/gpu/drm/drm_*.h $T/drivers/gpu/drm/
# Tracepoints: the headers name their in-tree path; out of tree, find them through -I$(src).
sed -i 's|^#define TRACE_INCLUDE_PATH \.\./\.\./drivers/gpu/drm/msm$|#define TRACE_INCLUDE_PATH .|' \
    $S/msm_gpu_trace.h $S/msm_atomic_trace.h
grep -c '^#define TRACE_INCLUDE_PATH \.$' $S/msm_gpu_trace.h $S/msm_atomic_trace.h
echo 'ccflags-y += -I$(src)' >> $S/Makefile
if [ "${1:-}" != stock ] && [ -f $L/scripts/patch-msm.py ]; then
    cp $L/display/dpu_1_10_msm8992.h $S/disp/dpu1/catalog/
    python3 -I $L/scripts/patch-msm.py $S
fi
cd $S
# The in-tree Makefile uses $(srctree)-relative include paths; point them at this copy.
sed -i 's|-I\$(srctree)/\$(src)|-I$(src)|g; s|\$(srctree)/\$(src)|$(src)|g' Makefile
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 \
    -j$(nproc) modules 2>&1 | grep -v -E 'Entering|Leaving|compiler differs|built by|You are using|^  (CC|LD|GEN|HDRGEN|MODPOST)' | tail -30
ls -l msm.ko
modinfo msm.ko | grep -E '^(vermagic|depends)'
REF=$(ls $L/kernel/usr/lib/modules/7.3.8-2-aarch64-ARCH/kernel/drivers/gpu/drm/msm/msm.ko*)
case $REF in *.zst) zstd -dqf $REF -o /tmp/msm-ref.ko;; *.xz) xz -dkc $REF > /tmp/msm-ref.ko;; *) cp $REF /tmp/msm-ref.ko;; esac
echo "--- official: $(modinfo -F depends /tmp/msm-ref.ko)"
echo "--- this_module size (built vs official)"
aarch64-linux-gnu-readelf -S -W msm.ko | grep 'linkonce.this_module' | head -1
aarch64-linux-gnu-readelf -S -W /tmp/msm-ref.ko | grep 'linkonce.this_module' | head -1
missing=0
for s in $(aarch64-linux-gnu-nm -u msm.ko | awk '{print $2}'); do
    grep -q -P "\t$s\t" $SYMV || { echo "  UNRESOLVED: $s"; missing=1; }
done
[ $missing = 0 ] && echo "all $(aarch64-linux-gnu-nm -u msm.ko | wc -l) undefined symbols resolve"
echo "--- exported-symbol set (built vs official)"
diff <(aarch64-linux-gnu-nm msm.ko | awk '$3 ~ /^__ksymtab_/ {print $3}' | sort) \
     <(aarch64-linux-gnu-nm /tmp/msm-ref.ko | awk '$3 ~ /^__ksymtab_/ {print $3}' | sort) && echo same
cp msm.ko $OUT/msm.ko

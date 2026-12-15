#!/bin/sh
# Read-only inspection of the Manjaro image's ext4 and our kernel package.
M=/mnt/mnj
K=/mnt/c/Users/USER/Desktop/LumiaLinux/kernel
mkdir -p $M
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M || exit 1
echo "--- sddm.conf.d"; for f in $M/etc/sddm.conf.d/*; do echo "## $f"; cat "$f"; done
echo "--- oem autostart"; ls -la $M/home/oem/.config/autostart 2>/dev/null
grep -h -E "^(Exec|Name)=" $M/home/oem/.config/autostart/*.desktop 2>/dev/null
echo "--- cleanupoem unit"; cat $M/etc/systemd/system/cleanupoem.service 2>/dev/null || cat $M/usr/lib/systemd/system/cleanupoem.service 2>/dev/null
echo "--- setup tools"; ls $M/usr/bin | grep -i -E "oem|setup|resize|busybox"
echo "--- init binaries"; ls -la $M/usr/bin/sh $M/usr/bin/bash $M/usr/bin/switch_root $M/usr/bin/mount $M/usr/bin/blkid $M/usr/bin/depmod $M/usr/bin/sed $M/usr/bin/cp 2>&1
echo "--- image fs usage"; df -h $M | tail -1
echo "--- modules size"; du -sh $K/usr/lib/modules/7.3.8-2-aarch64-ARCH; find $K/usr/lib/modules -name "*.ko*" | head -2
echo "--- kernel config"; zcat /proc/config.gz >/dev/null 2>&1; strings $K/boot/Image | grep -m1 "Linux version"
grep -c . $K/usr/lib/modules/7.3.8-2-aarch64-ARCH/modules.builtin
for m in ext4 vfat sdhci-msm rmi_core dwc3 dwc3-qcom simplefb simpledrm efifb libcomposite; do
  if grep -q "/$m.ko" $K/usr/lib/modules/7.3.8-2-aarch64-ARCH/modules.builtin; then echo "$m: BUILTIN"; elif find $K/usr/lib/modules -name "$m.ko*" | grep -q .; then echo "$m: module"; else echo "$m: absent"; fi
done
echo "--- cross tools"; which aarch64-linux-gnu-gcc cpio depmod 2>&1
echo "--- disk space"; df -h /mnt/c /mnt/h | tail -2

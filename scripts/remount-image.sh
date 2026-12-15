#!/bin/bash
# Re-mount the original Manjaro image's root partition read-only at /mnt/mnj (read-only loop device,
# ext4 'noload' = no journal replay, so the image file is never written).
set -e
IMG=/mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img
OFF=511705088
umount -l /mnt/mnj 2>/dev/null || true
for d in $(losetup -j "$IMG" -O NAME -n 2>/dev/null); do losetup -d "$d" || true; done
losetup -a
LOOP=$(losetup -r -f --show -o $OFF "$IMG")
echo "loop: $LOOP (read-only: $(cat /sys/block/${LOOP#/dev/}/ro))"
mount -o ro,noload "$LOOP" /mnt/mnj
ls /mnt/mnj | head -5
ls -l /mnt/mnj/usr/bin/bash

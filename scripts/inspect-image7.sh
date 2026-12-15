#!/bin/sh
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M
for f in $M/etc/sddm.conf.d/* $M/etc/sddm.conf; do echo "== $f"; grep -v '^#' "$f" | grep .; done
echo "== xorg.conf.d"; ls $M/etc/X11/xorg.conf.d/ $M/usr/share/X11/xorg.conf.d/

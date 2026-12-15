#!/bin/sh
# Read-only: which userspace pieces for sensors/rotation/USB networking exist in the image.
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M
for p in iio-sensor-proxy i2c-tools python xorg-xrandr xorg-xinput libinput xf86-input-libinput linux-firmware qrtr rmtfs tqftpserv pd-mapper bluez; do
    v=$(ls $M/var/lib/pacman/local | grep -E "^$p-[0-9]" | head -1)
    printf '%-20s %s\n' "$p" "${v:-MISSING}"
done
ls $M/usr/lib/firmware/qcom 2>/dev/null | head; ls $M/usr/lib/firmware/qca 2>/dev/null | head
ls $M/usr/lib/firmware/ | head -40 | tr '\n' ' '

#!/bin/sh
# Mount the original Manjaro image's root partition read-only at /mnt/mnj, if it is not mounted already
# (WSL restarts unmount it, so run this at the start of every WSL call that reads /mnt/mnj or builds).
# Read-only loop device (losetup -r) and ext4 'noload' (no journal replay): the image file is never written.
# H: (the drive with the image) is mounted read-only at /mnt/h first if WSL has not mounted it.
# Use from Windows:  wsl.exe -d Ubuntu -e bash -c "sh /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/mount-image.sh; ..."
mountpoint -q /mnt/h || { mkdir -p /mnt/h; mount -t drvfs H: /mnt/h -o ro; }
mkdir -p /mnt/mnj
mountpoint -q /mnt/mnj || { L=$(losetup -r -f --show -o 511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img) && mount -o ro,noload $L /mnt/mnj; }

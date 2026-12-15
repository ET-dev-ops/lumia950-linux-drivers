#!/usr/bin/bash
# Dry-run the safety/overlay/modules section of firstboot/init against a fake root (no real devices).
set -u
T=/tmp/lumia-inittest
rm -rf $T && mkdir -p $T/root/etc/systemd/system/default.target.wants $T/root/etc/systemd/system/multi-user.target.wants \
    $T/root/etc/skel/.config/autostart $T/root/home/oem/.config/autostart $T/root/usr/bin $T/root/var/lib/lumia $T/boot/linux/payload
R=$T/root; B=$T/boot
touch $R/etc/systemd/system/default.target.wants/resize.service $R/etc/systemd/system/multi-user.target.wants/cleanupoem.service
touch $R/etc/skel/.config/autostart/calamares.desktop $R/home/oem/.config/autostart/calamares.desktop
printf '#!/bin/sh\n' > $R/usr/bin/calamares; chmod 755 $R/usr/bin/calamares
echo "applied earlier" > $R/var/lib/lumia/fixup-v1
printf 'PARTUUID=5ef4e3f9-f713 /boot vfat defaults 0 0\n' > $R/etc/fstab
O=/mnt/c/Users/USER/Desktop/LumiaLinux/out
cp $O/overlay.tar $O/overlay.version $B/linux/payload/

sec=$(tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/firstboot/init |
      sed -n '/^# No RTC is usable/,/^run sed -i/p' |
      sed -e "s|/newroot|$R|g" -e "s|/lboot|$B|g" -e 's|run date -s|echo WOULD-SET-CLOCK|')
LOG=$T/log; BOOT_OK=1; STAMP=var/lib/lumia/fixup-v1; KVER=x; BUILD_EPOCH=$(( $(date +%s) + 1000 ))
log() { echo "log: $*"; }
run() { echo "run: $*"; "$@" >> $LOG 2>&1; }
eval "$sec"
echo "=== second pass (overlay must be skipped)"
eval "$sec"
echo "=== results"
for u in resize.service cleanupoem.service sleep.target suspend.target; do printf '%-20s -> %s\n' $u "$(readlink $R/etc/systemd/system/$u)"; done
ls $R/etc/systemd/system/default.target.wants/ $R/etc/systemd/system/multi-user.target.wants/
ls $R/etc/skel/.config/autostart/ $R/home/oem/.config/autostart/
stat -c '%A %n' $R/usr/bin/calamares
cat $R/etc/fstab; cat $R/var/lib/lumia/overlay.version
ls $R/etc/systemd/logind.conf.d/ $R/usr/local/sbin/

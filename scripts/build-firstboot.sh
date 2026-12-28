#!/bin/sh
# Builds out/initramfs-lumia.img, out/overlay.tar, out/modules.tar (run in WSL as root).
set -eu
SRC=/mnt/c/Users/USER/Desktop/LumiaLinux
OUT=$SRC/out
KVER=7.3.8-2-aarch64-ARCH
KMOD=$SRC/kernel/usr/lib/modules/$KVER
M=/mnt/mnj
W=/tmp/lumia-build

mkdir -p $M $OUT
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M

rm -rf $W && mkdir -p $W/initramfs $W/overlay
cd $W/initramfs
mkdir -p usr/bin usr/lib proc sys dev run newroot lboot
ln -s usr/bin bin; ln -s usr/bin sbin; ln -s usr/lib lib; ln -s usr/lib lib64

BINS="bash mount umount findfs switch_root cp mkdir sed cat sleep chroot sync rm tar date ln chmod fsck.fat"
BUILD_EPOCH=$(date +%s)
OVERLAY_VERSION=$(date -u +%Y%m%d-%H%M%S)
for b in $BINS; do cp -L $M/usr/bin/$b usr/bin/; done

# Copy shared libraries, following DT_NEEDED recursively, from the image's /usr/lib.
todo=$(for b in $BINS; do echo usr/bin/$b; done)
while [ -n "$todo" ]; do
    next=""
    for f in $todo; do
        for lib in $(readelf -d "$f" | sed -n 's/.*Shared library: \[\(.*\)\]/\1/p'); do
            [ -e usr/lib/$lib ] && continue
            [ -e $M/usr/lib/$lib ] || { echo "missing library $lib for $f" >&2; exit 1; }
            cp -L $M/usr/lib/$lib usr/lib/
            next="$next usr/lib/$lib"
        done
    done
    todo=$next
done
interp=$(readelf -l usr/bin/bash | sed -n 's/.*interpreter: \(.*\)]/\1/p')
[ -e "usr/lib/$(basename $interp)" ] || cp -L $M$interp usr/lib/

grep -q 'nls_cp437.ko' $KMOD/modules.builtin || { echo "nls_cp437 not built in; vfat mount in initramfs would fail" >&2; exit 1; }
tr -d '\r' < $SRC/scripts/firstboot/init | sed "s/@BUILD_EPOCH@/$BUILD_EPOCH/" > init
grep -q '^BUILD_EPOCH=[0-9]\+$' init || { echo "BUILD_EPOCH not substituted" >&2; exit 1; }
chmod 755 init
bash -n init
python3 $SRC/scripts/mkcpio.py $W/initramfs | gzip -9 > $OUT/initramfs-lumia.img
echo "initramfs: $(du -sh $W/initramfs | cut -f1) unpacked, $(du -h $OUT/initramfs-lumia.img | cut -f1) gz"
ls usr/lib

# Overlay: config + units + scripts, with Linux permissions and enabled units.
cp -r $SRC/scripts/firstboot/overlay/. $W/overlay/
# On-screen keyboard (extras/README.md; 2026-12-23): lumia-osk in the desktop session (XDG autostart; tray icon) and
# lumia-osk-boot.service for D:\linux\noosk.flag and osk.flag. Our own code only; no Microsoft file is copied.
K=$SRC/extras/keyboard
install -D -m 644 $K/lumia-osk                   $W/overlay/usr/local/bin/lumia-osk
install -D -m 644 $K/lumia-osk-boot              $W/overlay/usr/local/sbin/lumia-osk-boot
install -D -m 644 $K/lumia-osk-log               $W/overlay/usr/local/sbin/lumia-osk-log
install -D -m 644 $K/lumia-osk-boot.service      $W/overlay/etc/systemd/system/lumia-osk-boot.service
install -D -m 644 $K/lumia-osk-autostart.desktop $W/overlay/etc/xdg/autostart/lumia-osk.desktop
install -D -m 644 $K/lumia-osk.desktop           $W/overlay/usr/local/share/applications/lumia-osk.desktop
install -D -m 644 $K/lumia-osk-env.sh            $W/overlay/etc/xdg/plasma-workspace/env/lumia-osk.sh   # Qt apps report focus (auto-show)
# Lumia apps (extras/README.md; 2026-12-24): lumia-browser, lumia-phone, lumia-messaging, lumia-people and
# lumia-glance, our own Qt Quick apps laid out like Windows 10 Mobile's Edge, Phone, Messaging, People and Glance
# screen (structure and labels read from the FFU), and lumia-apps-boot.service for D:\linux\apps.flag (one test run)
# and noglance.flag. The desktop starts lumia-glance in the background (autostart). Our own code only; no Microsoft
# file is copied.
# lumia-start (2026-12-25): the Windows Mobile shell (Start with live tiles, all apps, the navigation bar, the task
# switcher, a Desktop tile) on top of Plasma. SDDM logs into its session (zzz-lumia-start.conf, read after
# zz-lumia.conf), whose autostart runs it; D:\linux\nostart.flag keeps it off.
# lumia-photos and lumia-music (2026-12-25): Photos and Groove Music look-alikes (~/Pictures and ~/DCIM; ~/Music,
# played by mpv); lumia-office: Documents, Spreadsheets and Presentations (lumia-word, lumia-excel and
# lumia-powerpoint, links to one program) for .docx, .xlsx and .pptx files, laid out like the phone's Office Mobile.
# lumia-video, lumia-mail, lumia-calendar and lumia-youtube (2026-12-28): Movies & TV, Mail and Calendar look-alikes
# and a myTube-style YouTube app (from the packages in the user's winapps folder; facts only), and Music updated to
# Groove Music 10.18052's layout. Each app's own Python modules (*.py beside its launcher) go with it.
A=$SRC/extras/apps
AL=$W/overlay/usr/local/lib/lumia-apps
install -D -m 644 $A/lumia_apps.py $AL/lumia_apps.py
install -D -m 644 $A/modem.py      $AL/modem.py
for f in $A/qml/Metro/*; do install -D -m 644 $f $AL/qml/Metro/$(basename $f); done
for a in browser phone messaging people glance start photos music video mail calendar youtube; do
    install -D -m 644 $A/$a/lumia-$a $AL/$a/lumia-$a
    for f in $A/$a/*.py; do [ -e "$f" ] && install -D -m 644 $f $AL/$a/$(basename $f); done
    for f in $A/$a/qml/*.qml $A/$a/qml/*.js; do [ -e "$f" ] && install -D -m 644 $f $AL/$a/qml/$(basename $f); done
    install -D -m 644 $A/system/lumia-$a.desktop $W/overlay/usr/local/share/applications/lumia-$a.desktop
done
install -D -m 644 $A/office/lumia-office    $AL/office/lumia-office
install -D -m 644 $A/office/office_files.py $AL/office/office_files.py
for f in $A/office/qml/*.qml; do install -D -m 644 $f $AL/office/qml/$(basename $f); done
for k in word excel powerpoint; do
    install -D -m 644 $A/system/lumia-$k.desktop $W/overlay/usr/local/share/applications/lumia-$k.desktop
done
install -D -m 644 $A/system/lumia-apps-boot         $W/overlay/usr/local/sbin/lumia-apps-boot
install -D -m 644 $A/system/lumia-apps-log          $W/overlay/usr/local/sbin/lumia-apps-log
install -D -m 644 $A/system/lumia-apps-boot.service $W/overlay/etc/systemd/system/lumia-apps-boot.service
install -D -m 644 $A/system/lumia-apps-test         $W/overlay/usr/local/bin/lumia-apps-test
install -D -m 644 $A/system/lumia-apps-test.desktop $W/overlay/etc/xdg/autostart/lumia-apps-test.desktop
install -D -m 644 $A/system/lumia-glance-autostart.desktop $W/overlay/etc/xdg/autostart/lumia-glance.desktop
install -D -m 644 $A/system/lumia-calendar-remind.desktop  $W/overlay/etc/xdg/autostart/lumia-calendar-remind.desktop
install -D -m 644 $A/start/qml/icons.js                     $AL/start/qml/icons.js
install -D -m 644 $A/system/lumia-start-autostart.desktop   $W/overlay/etc/xdg/autostart/lumia-start.desktop
install -D -m 644 $A/system/lumia-start.xsession.desktop    $W/overlay/usr/share/xsessions/lumia-start.desktop
install -D -m 644 $A/system/zzz-lumia-start.conf            $W/overlay/etc/sddm.conf.d/zzz-lumia-start.conf
cd $W/overlay
find . -type f -exec sed -i 's/\r$//' {} +
find . -type d -exec chmod 755 {} +
find . -type f -exec chmod 644 {} +
chmod 755 usr/local/sbin/*
for s in usr/local/sbin/*; do
    case "$(head -1 "$s")" in
        *python*) python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$s" ;;
        *)        bash -n "$s" ;;
    esac
done
mkdir -p mnt/lumiaboot etc/systemd/system/multi-user.target.wants etc/systemd/system/timers.target.wants
ln -sf /etc/systemd/system/lumia-firstboot.service etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-growfs.service    etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-keyring.service   etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-usbnet.service    etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-usbwatch.service  etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-mdss-dump.service etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-dsi-dump.service  etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-kmstest.service   etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-display.service   etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-battery.service   etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/lumia-wifi.service      etc/systemd/system/multi-user.target.wants/
# Bluetooth (HARDWARE-STATUS.md "Bluetooth", 2026-12-25): lumia-bluetooth gives hci0 a public address so BlueZ can
# use it; for now only on a boot with D:\linux\bluetooth.flag (without it, it exits at once). Its logic is tested here.
ln -sf /etc/systemd/system/lumia-bluetooth.service etc/systemd/system/multi-user.target.wants/
python3 -B usr/local/sbin/lumia-bluetooth --selftest | tail -1 | grep -q '^selftest: [0-9]* checks, 0 checks failed$'
ln -sf /etc/systemd/system/lumia-osk-boot.service  etc/systemd/system/multi-user.target.wants/
chmod 755 usr/local/bin/lumia-osk
python3 usr/local/bin/lumia-osk --selftest      # the key logic (no Qt here); also a syntax check
python3 -I $SRC/extras/tools/qt-names-check.py usr/local/bin/lumia-osk $(echo $M/usr/lib/python3*/site-packages/PyQt5)   # its Qt names, against the image's PyQt5
ln -sf /etc/systemd/system/lumia-apps-boot.service etc/systemd/system/multi-user.target.wants/
chmod 755 usr/local/bin/lumia-apps-test
bash -n usr/local/bin/lumia-apps-test
for a in browser phone messaging people glance start photos music video mail calendar youtube; do  # the Lumia apps: launchers, logic self-tests, Qt names
    chmod 755 usr/local/lib/lumia-apps/$a/lumia-$a
    ln -sf ../lib/lumia-apps/$a/lumia-$a usr/local/bin/lumia-$a
    python3 -B usr/local/lib/lumia-apps/$a/lumia-$a --selftest | tee /dev/stderr | grep -q '^selftest: 0 checks failed'
    python3 -I $SRC/extras/tools/qt-names-check.py usr/local/lib/lumia-apps/$a/lumia-$a $(echo $M/usr/lib/python3*/site-packages/PyQt5)
done
python3 -I $SRC/extras/tools/qt-names-check.py usr/local/lib/lumia-apps/lumia_apps.py $(echo $M/usr/lib/python3*/site-packages/PyQt5)
[ -d $M/usr/lib/qt/qml/QtWebEngine ] || echo "WARNING: the image has no QtWebEngine QML module: lumia-browser will not start"
# Emoji for lumia-osk (2026-12-23; the user approved both downloads): Noto Color Emoji 2.051 from Ubuntu's
# fonts-noto-color-emoji (OFL; for every app, too), and the emoji list made from emoji-test.txt in Ubuntu's
chmod 755 usr/local/lib/lumia-apps/office/lumia-office      # one program, three names (it reads which from its name)
for k in word excel powerpoint; do ln -sf ../lib/lumia-apps/office/lumia-office usr/local/bin/lumia-$k; done
python3 -B usr/local/lib/lumia-apps/office/lumia-office --selftest | tee /dev/stderr | grep -q '^selftest: 0 checks failed'
python3 -I $SRC/extras/tools/qt-names-check.py usr/local/lib/lumia-apps/office/lumia-office $(echo $M/usr/lib/python3*/site-packages/PyQt5)
# unicode-data 16.0.0 (Emoji 15.1). Both packages are cached in WSL's /root/lumia-cache/emoji. These lines come
# after the CR strip above, because the font is binary.
E=/root/lumia-cache/emoji
EF=$E/fonts-noto-color-emoji/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf
ET=$E/unicode-data/usr/share/unicode/emoji/emoji-test.txt
if [ -f $EF ] && [ -f $ET ]; then
    install -D -m 644 $EF usr/local/share/fonts/noto-emoji/NotoColorEmoji.ttf
    install -D -m 644 $E/fonts-noto-color-emoji/usr/share/doc/fonts-noto-color-emoji/copyright \
        usr/local/share/doc/noto-emoji/copyright
    mkdir -p usr/local/share/lumia-osk
    python3 -I $SRC/extras/tools/emoji-table.py $ET usr/local/share/lumia-osk/emoji.txt
else
    echo "WARNING: no emoji font or list in $E (extras/README.md): the keyboard's emoji page stays empty"
fi
# Display bring-up modules, kept out of the module tree so nothing autoloads them; lumia-kmstest loads them.
mkdir -p usr/local/lib/lumia
for k in mmcc-msm8994.ko panel-lumia-talkman.ko ubwc_config.ko msm.ko; do
    [ -f $OUT/$k ] || { echo "missing $OUT/$k" >&2; exit 1; }
    install -m 644 $OUT/$k usr/local/lib/lumia/$k
done
# Patched OCMEM driver (scripts/build-ocmem.sh): optional; lumia-display falls back to the stock module without it.
[ -f $OUT/ocmem.ko ] && install -m 644 $OUT/ocmem.ko usr/local/lib/lumia/ocmem.ko
# MSM8992 interconnect providers (scripts/build-qnoc.sh; memory clock scaling): lumia-display loads it on the boots
# whose device tree has the providers (talkman-memscale.dtb, memory test).
[ -f $OUT/qnoc-msm8992.ko ] && install -m 644 $OUT/qnoc-msm8992.ko usr/local/lib/lumia/qnoc-msm8992.ko
# Battery status driver (scripts/build-battery.sh; lumia-battery loads it)
[ -f $OUT/lumia-pmi8994-battery.ko ] || { echo "missing $OUT/lumia-pmi8994-battery.ko" >&2; exit 1; }
install -m 644 $OUT/lumia-pmi8994-battery.ko usr/local/lib/lumia/lumia-pmi8994-battery.ko
# Read-only CPU probe (scripts/build-cpuprobe.sh; CPU frequency scaling step 0): lumia-cpu-probe loads it on a
# cpuprobe.flag boot. Optional: without it the probe only measures the clocks and reads the PMIC.
[ -f $OUT/lumia-cpuprobe.ko ] && install -m 644 $OUT/lumia-cpuprobe.ko usr/local/lib/lumia/lumia-cpuprobe.ko
# Read-only USB-C probe (scripts/build-usbcprobe.sh; USB plan step 3): lumia-usbc-probe loads it on a usbcprobe.flag
# boot (lumia-usbnet starts it). Optional: without it the probe logs part 0 and "RESULT: NOT RUN".
[ -f $OUT/lumia-usbcprobe.ko ] && install -m 644 $OUT/lumia-usbcprobe.ko usr/local/lib/lumia/lumia-usbcprobe.ko
# USB-C SPI bind (scripts/build-usbcspi.sh): lumia-usbc-probe loads it in mode spi on a usbcspi.flag boot. Optional:
# without it that mode logs part 0 and "RESULT: NOT RUN".
[ -f $OUT/lumia-usbc-spi.ko ] && install -m 644 $OUT/lumia-usbc-spi.ko usr/local/lib/lumia/lumia-usbc-spi.ko
# USB-C first read (scripts/build-usbcread.sh): lumia-usbc-probe loads it in mode read on a usbcread.flag boot, after
# the SPI bind. Optional: without it that mode logs part 0 and "RESULT: NOT RUN".
[ -f $OUT/lumia-usbc-read.ko ] && install -m 644 $OUT/lumia-usbc-read.ko usr/local/lib/lumia/lumia-usbc-read.ko
# USB-C answer test (scripts/build-usbcinit.sh): lumia-usbc-probe loads it in mode init on a usbcinit.flag boot.
[ -f $OUT/lumia-usbc-init.ko ] && install -m 644 $OUT/lumia-usbc-init.ko usr/local/lib/lumia/lumia-usbc-init.ko
# USB-C pins-and-clock test (scripts/build-usbcpinclk.sh): lumia-usbc-probe loads it in mode pinclk (usbcpinclk.flag).
[ -f $OUT/lumia-usbc-pinclk.ko ] && install -m 644 $OUT/lumia-usbc-pinclk.ko usr/local/lib/lumia/lumia-usbc-pinclk.ko
# USB-C cable watch (scripts/build-usbccable.sh): lumia-usbc-probe loads it in mode cable (usbccable.flag).
[ -f $OUT/lumia-usbc-cable.ko ] && install -m 644 $OUT/lumia-usbc-cable.ko usr/local/lib/lumia/lumia-usbc-cable.ko
# USB-C VBUS-mirror test (scripts/build-usbcvbus.sh): lumia-usbc-probe loads it in mode vbus (usbcvbus.flag).
[ -f $OUT/lumia-usbc-vbus.ko ] && install -m 644 $OUT/lumia-usbc-vbus.ko usr/local/lib/lumia/lumia-usbc-vbus.ko
# The UC120 driver core (lumia-usbc-probe mode uc120, usbcdrv.flag; scripts/build-uc120.sh).
[ -f $OUT/lumia-uc120.ko ] && install -m 644 $OUT/lumia-uc120.ko usr/local/lib/lumia/lumia-uc120.ko
# CPU cluster clocks (scripts/build-cpufreq.sh; CPU frequency scaling steps 1-2): lumia-display loads it on the GPU
# desktop (talkman-cpufreq.dtb, the default), lumia-cpufreq-test on the CPU frequency test boot. Optional: without
# it the CPU clocks stay at the UEFI's (and that test stops before any switch).
[ -f $OUT/clk-cpu-msm8992.ko ] && install -m 644 $OUT/clk-cpu-msm8992.ko usr/local/lib/lumia/clk-cpu-msm8992.ko
# USB controller HS PHY (scripts/build-usb-hsphy.sh; USB networking): lumia-usbnet loads it on every boot (role=host
# on a usbhost.flag boot).
# Optional: without it the gadget binds but the PC never sees the phone.
[ -f $OUT/lumia-usb-hsphy.ko ] && install -m 644 $OUT/lumia-usb-hsphy.ko usr/local/lib/lumia/lumia-usb-hsphy.ko
# Adreno 418 microcode: a420 PM4/PFP from linux-firmware (not in the image). Binary: installed here, after the
# CR-stripping pass over the overlay sources.
mkdir -p usr/lib/firmware/qcom
for f in a420_pm4.fw a420_pfp.fw; do
    [ -f $SRC/firmware/qcom/$f ] || { echo "missing firmware/qcom/$f" >&2; exit 1; }
    install -m 644 $SRC/firmware/qcom/$f usr/lib/firmware/qcom/$f
done
# Venus video decoder/encoder (scripts/build-venus.sh -> out/venus; approved 2026-12-20). lumia-display starts
# lumia-venus-boot at every boot, which runs "lumia-venus-test boot approved" (check, then load) after the desktop;
# D:\linux\novenus.flag turns that off. Firmware: the WOA package's qcvss8994.mbn, copied unchanged (the source
# stays read-only; sha256 checked here and by the test).
# Optional: without out/venus/SHA256SUMS both are left out.
VENUS_FW_SRC="/mnt/c/Users/USER/Desktop/Lumia/Lumia 950/WOA.Deployer/Downloaded/DEVICE.SOC_QC899X.TALKMAN/Drivers/Graphics/DX/qcvss8994.mbn"
VENUS_FW_SHA=958198390b55f0e1b0ee44bdbfd9b7da95ca2e0cac276b38a6809e09bd65a3cc
if [ -f $OUT/venus/SHA256SUMS ]; then
    (cd $OUT/venus && sha256sum --quiet -c SHA256SUMS) || { echo "out/venus differs from its SHA256SUMS" >&2; exit 1; }
    [ "$(sha256sum "$VENUS_FW_SRC" 2>/dev/null | cut -d' ' -f1)" = $VENUS_FW_SHA ] ||
        { echo "venus firmware missing or changed: $VENUS_FW_SRC" >&2; exit 1; }
    mkdir -p usr/local/lib/lumia/venus usr/lib/firmware/qcom/msm8992/talkman
    for f in lumia-venus-core.ko lumia-venus-dec.ko lumia-venus-enc.ko SHA256SUMS; do
        install -m 644 $OUT/venus/$f usr/local/lib/lumia/venus/$f
    done
    install -m 644 "$VENUS_FW_SRC" usr/lib/firmware/qcom/msm8992/talkman/qcvss8994.mbn
fi
# Wi-Fi (WIFI-DESIGN.md; scripts/build-wifi.sh -> out/wifi): the read-only PCIe probe (step 1, pcieprobe.flag) and the
# PCIe take-over module (step 2, wifitest.flag), started by lumia-wifi.service only on a boot with one of those flags.
# Since 2026-12-23 (step 4) lumia-wifi.service brings Wi-Fi up on every boot (lumia-wifi-test boot) unless
# D:\linux\nowifi.flag is there; the one-boot flags still work.
# Board data: the WOA package's bdwlan30.bin (Lumia 950 board file), copied unchanged (the source stays read-only;
# sha256 checked here and by the scripts); lumia-wifi-test puts it in /run for that boot only.
# Optional: without out/wifi/SHA256SUMS the modules and the board file are left out and both tests log "not run".
WIFI_BD_SRC="/mnt/c/Users/USER/Desktop/Lumia/Lumia 950/WOA.Deployer/Downloaded/DEVICE.SOC_QC899X.TALKMAN/Drivers/WLAN/bdwlan30.bin"
WIFI_BD_SHA=53016024e0311024fa661cf10c607370e2ce296f350d487429dc402562f7b395
if [ -f $OUT/wifi/SHA256SUMS ]; then
    (cd $OUT/wifi && sha256sum --quiet -c SHA256SUMS) || { echo "out/wifi differs from its SHA256SUMS" >&2; exit 1; }
    [ "$(sha256sum "$WIFI_BD_SRC" 2>/dev/null | cut -d' ' -f1)" = $WIFI_BD_SHA ] ||
        { echo "Wi-Fi board file missing or changed: $WIFI_BD_SRC" >&2; exit 1; }
    mkdir -p usr/local/lib/lumia/wifi
    install -m 644 $OUT/wifi/lumia-pcieprobe.ko $OUT/wifi/lumia-wifi-pcie.ko usr/local/lib/lumia/wifi/
    install -m 644 "$WIFI_BD_SRC" usr/local/lib/lumia/wifi/bdwlan30.bin
    (cd usr/local/lib/lumia/wifi && sha256sum lumia-pcieprobe.ko lumia-wifi-pcie.ko bdwlan30.bin > SHA256SUMS)
fi
# GPU render test (lumia-gpu-test runs it): offscreen OpenGL ES 2 through Mesa on the GPU render node,
# cross-built against the image's Mesa and glibc (sysroot = the read-only image rootfs).
# XCC: the cross gcc with the image's headers, start files and libraries only. Ubuntu's own arm64 glibc (2.43,
# libc6-dev-arm64-cross, installed with g++-aarch64-linux-gnu for scripts/mesa) would otherwise come first and could
# need symbol versions the phone's glibc 2.35 lacks (e.g. __isoc23_strtol@GLIBC_2.38).
XCC="aarch64-linux-gnu-gcc --sysroot=$M -nostdinc -isystem $(aarch64-linux-gnu-gcc -print-file-name=include) -isystem $M/usr/include -B$M/usr/lib/ -L$M/usr/lib"
mkdir -p usr/local/bin
$XCC -O2 -s -Wall -Wextra -Werror -o usr/local/bin/lumia-gl-test \
    $SRC/scripts/gltest/lumia-gl-test.c -lEGL -lGLESv2 -lgbm
$XCC -O2 -s -Wall -Wextra -Werror -o usr/local/bin/lumia-xshot \
    $SRC/scripts/gltest/lumia-xshot.c -lX11
# Screen turns for lumia-rotate with D:\linux\rotateanim.flag: no dark panel, and the turn animation (X RandR + RENDER +
# DAMAGE; no hardware writes). The default turn is xrandr.
$XCC -O2 -s -Wall -Wextra -Werror -o usr/local/bin/lumia-rotate-anim \
    $SRC/scripts/rotate/lumia-rotate-anim.c -lXrandr -lXrender -lXdamage -lXfixes -lX11 -lm
# (The JPEG copies of the North wallpaper, added for faster turns on 2026-12-21, are gone again: the user did not
# want them. lumia-display removes the copies earlier overlays left on the phone.)
# Qt's QML library with the CreateCallContext fix (2026-12-22; the plasmashell crash at login, user: "lets fix the
# javascript problem Qt"): a copy of the image's libQt5Qml.so.5.15.8 (qt5-declarative 5.15.8+kde+r24-2, LGPL-3.0;
# from the read-only image) patched by scripts/qt/patch-libqt5qml.py, which checks the copy's sha256 and bytes first.
# lumia-display puts its folder in plasmashell's LD_LIBRARY_PATH (the unit's drop-in) unless D:\linux\plasmadebug.flag
# has the word "stockqml". The image's own library is not touched.
QD=usr/local/lib/lumia/qt
mkdir -p $QD
cp $M/usr/lib/libQt5Qml.so.5.15.8 $QD/
python3 $SRC/scripts/qt/patch-libqt5qml.py $QD/libQt5Qml.so.5.15.8
chmod 755 $QD/libQt5Qml.so.5.15.8
ln -sfn libQt5Qml.so.5.15.8 $QD/libQt5Qml.so.5
# Zero-copy video for mpv (2026-12-22, user "Zero-copy video"): FFmpeg 5.1.2's libavcodec with
# scripts/ffmpeg/v4l2m2m-drm-prime.patch (the V4L2 decoders hand out their buffers as DRM PRIME frames), built by
# scripts/ffmpeg/build-libavcodec.sh against this image (same exports and libraries as its ffmpeg 2:5.1.2-1).
# /usr/local/bin/mpv (overlay) loads it for mpv only, with --hwdec=v4l2m2m; D:\linux\videocopy.flag turns that off.
# Optional: without out/ffmpeg/SHA256SUMS the library is left out and the wrapper runs mpv as shipped.
chmod 755 usr/local/bin/mpv
sh -n usr/local/bin/mpv
if [ -f $OUT/ffmpeg/SHA256SUMS ]; then
    (cd $OUT/ffmpeg && sha256sum --quiet -c SHA256SUMS) || { echo "out/ffmpeg differs from its SHA256SUMS" >&2; exit 1; }
    mkdir -p usr/local/lib/lumia/ffmpeg
    install -m 755 $OUT/ffmpeg/libavcodec.so.59 usr/local/lib/lumia/ffmpeg/libavcodec.so.59
    install -m 644 $OUT/ffmpeg/v4l2m2m-drm-prime.patch usr/local/lib/lumia/ffmpeg/v4l2m2m-drm-prime.patch
fi
# Mesa with the timer-query fix (2026-12-22, user "Patch Mesa's source"): Mesa 22.3.5's msm_dri.so with
# scripts/mesa/freedreno-end-query-no-period.patch, built by scripts/mesa/build-msm-dri.sh against this image.
# Installed beside the image's driver, not over it: lumia-display bind-mounts it over /usr/lib/dri/msm_dri.so at every
# boot (since 2026-12-22, user "Yes, make it default"; off with D:\linux\stockmesa.flag), and lumia-venus-test's stage
# mesa tests it against the image's (LIBGL_DRIVERS_PATH). The overlay's own usr/local/lib/lumia/mesa/drirc-stock goes
# over /etc/drirc whenever the image's driver stays. Optional: without out/mesa/SHA256SUMS the driver is left out,
# and lumia-display keeps the image's driver with drirc-stock.
if [ -f $OUT/mesa/SHA256SUMS ]; then
    (cd $OUT/mesa && sha256sum --quiet -c SHA256SUMS) || { echo "out/mesa differs from its SHA256SUMS" >&2; exit 1; }
    mkdir -p usr/local/lib/lumia/mesa
    install -m 755 $OUT/mesa/msm_dri.so usr/local/lib/lumia/mesa/msm_dri.so
    install -m 644 $OUT/mesa/freedreno-end-query-no-period.patch $OUT/mesa/SHA256SUMS usr/local/lib/lumia/mesa/
fi
# CPU and memory numbers for the CPU memory test (lumia-gpuclock-test mode cpubw)
$XCC -O2 -s -Wall -Wextra -Werror -pthread -o usr/local/bin/lumia-membench \
    $SRC/scripts/cputest/lumia-membench.c
chmod 644 usr/local/share/lumia/authorized_keys
# Remote deploy over ssh (HANDOFF.md "Remote deploy over ssh", 2026-12-23): lumia may run only lumia-deploy as root
# without a password. A sudoers file sudo cannot parse would stop sudo for everything, so the build stops on one
# (visudo.ws is classic sudo's visudo, as on the phone; Ubuntu's plain visudo may be sudo-rs').
chmod 440 etc/sudoers.d/50-lumia-deploy
$(command -v visudo.ws || command -v visudo) -cf etc/sudoers.d/50-lumia-deploy
# lumia-deploy's flag allow-list: every *.flag name in the GRUB menu, the initramfs and the overlay's text files.
grep -rhoIE '\b[a-z0-9][a-z0-9_-]{0,40}\.flag\b' $SRC/boot/grub.cfg $SRC/scripts/firstboot/init . \
    | sort -u > usr/local/share/lumia/deploy-flags
[ "$(wc -l < usr/local/share/lumia/deploy-flags)" -ge 40 ] || { echo "deploy-flags: too few flag names" >&2; exit 1; }
ln -sf /etc/systemd/system/lumia-bootlog.timer     etc/systemd/system/timers.target.wants/
# Masks: the image's sfdisk-running resize.service and oem cleanup; and all sleep states (suspend on this
# kernel stops the boot, and resume breaks the RPM regulators / journald watchdog).
for u in resize.service cleanupoem.service pacman-init.service sleep.target suspend.target hibernate.target hybrid-sleep.target \
         suspend-then-hibernate.target systemd-suspend.service systemd-hibernate.service \
         systemd-hybrid-sleep.service systemd-suspend-then-hibernate.service; do
    ln -sfn /dev/null etc/systemd/system/$u
done
tar --owner=0 --group=0 --numeric-owner -cf $OUT/overlay.tar .
echo "$OVERLAY_VERSION" > $OUT/overlay.version
echo "overlay version $OVERLAY_VERSION, initramfs build epoch $BUILD_EPOCH"
echo "overlay:"; tar -tvf $OUT/overlay.tar | grep -v '/$'

# Kernel modules for 7.3.8-2 (the rootfs only has 6.1.12's).
tar --owner=0 --group=0 --numeric-owner --mode='u=rwX,go=rX' --exclude=$KVER/build --exclude=$KVER/source \
    -C $SRC/kernel/usr/lib/modules -cf $OUT/modules.tar $KVER
# Out-of-tree RMI4 I2C transport (CONFIG_RMI4_I2C is off in this kernel), built against the same headers: a fresh
# build in /tmp/lumia-src if there is one, else the kept copy in out/ (WSL restarts wipe /tmp). Without it the
# touchscreen does not work, so the build stops.
RMI=/tmp/lumia-src; [ -f $RMI/rmi_i2c.ko ] || RMI=$OUT
[ -f $RMI/rmi_i2c.ko ] || { echo "rmi_i2c.ko missing (neither /tmp/lumia-src nor out/): touch would not work" >&2; exit 1; }
tar --owner=0 --group=0 --numeric-owner --mode='u=rw,go=r' -C $RMI \
    --transform "s|^rmi_i2c.ko|$KVER/updates/rmi_i2c.ko|" -rf $OUT/modules.tar rmi_i2c.ko
tar -tf $OUT/modules.tar | grep -E 'rmi_(core|i2c)\.ko'
echo "modules.tar: $(du -h $OUT/modules.tar | cut -f1), $(tar -tf $OUT/modules.tar | grep -c '\.ko') modules"

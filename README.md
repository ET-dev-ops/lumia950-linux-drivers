# Lumia 950 Linux drivers

Linux drivers for the Microsoft Lumia 950 (RM-1104 "Talkman": Qualcomm MSM8992, Adreno 418, 1440×2560 AMOLED),
with the status of each piece of hardware. They target Manjaro ARM with KDE Plasma on the stock Arch Linux ARM
kernel (`linux-aarch64` 7.3.8-2). They are out-of-tree modules, patches to upstream drivers, and device-tree
overlays, so the kernel itself is not rebuilt.

Everything here has been tested on one phone. [HARDWARE-STATUS.md](HARDWARE-STATUS.md) has the full history of
every test.

## Status

| Hardware | Driver | Status |
|---|---|---|
| CPU, 4× Cortex-A53 + 2× Cortex-A57 | PSCI (stock kernel) | Works: 6/6 cores online |
| CPU frequency scaling | `clk-cpu-msm8992` (out of tree) under `cpufreq-dt` | Works, on by default: the Cortex-A53s at 384 to 787.2 MHz and the Cortex-A57s at 384 to 960 MHz, with the A57 rail's voltage set per level and a heat limit |
| Display: dual-DSI command-mode AMOLED | `msm` DRM driver with the Lumia patches, `panel-lumia-talkman` | Works: continuous splash from the bootloader, brightness, screen off, panel sleep, DPMS, up to 60 frames/s. The power button switches the screen off and on (`lumia-powerkey`; `D:\linux\nopowerkey.flag` turns it off), and KDE switches it off when idle: after 5 min plugged in, 2 min on battery |
| Multimedia clocks | `mmcc-msm8994` (upstream, patched) | Works (display bus clocks and power domain kept on) |
| GPU: Adreno 418 | `msm` (A418 added to the a4xx support), Mesa freedreno | Works: the desktop renders on the GPU, in its tile memory (next row) with a depth buffer, and KWin composites windows with OpenGL (on by default from 2026-12-16; `D:\linux\nokwin.flag` turns it off). Frequency scaling works: 180 to 600 MHz with load, the RPM setting the voltage (700 to 945 mV), and the lowest level while the GPU is idle; `D:\linux\gpumax.flag` keeps the GPU at 600 MHz. The GPU runs through its own IOMMU (default since 2026-12-19): its buffers use ordinary memory, and only buffers shown on screen come from the contiguous reservation. It powers down whenever it is idle. Buffers shared between programs keep their GPU mapping until the last handle is closed, which fixed GPU hangs after theme changes |
| GPU tile memory (GMEM in OCMEM) | `ocmem` (upstream, patched), `msm` | Works, on by default since 2026-12-16: 512 KiB of OCMEM locked for the GPU, Mesa renders in GMEM with a working depth test, and the desktop runs on it (5 min with Firefox, Okular and Kate, no GPU hang). A boot whose GMEM checks fail falls back to system memory; `D:\linux\nogmem.flag` turns it off |
| Video decode and encode: Venus | `venus` (upstream, patched) | Works, loaded at every boot (`D:\linux\novenus.flag` turns it off): hardware decode of H.264, HEVC, VP8 and MPEG-2, which mpv uses with zero-copy (the GPU reads the decoded frames directly; 1080p H.264 plays full screen), H.263 too in zero-copy mpv, and H.264 encode. MPEG-4 Part 2 crashes the video firmware |
| Touchscreen: Synaptics S3708AR | `rmi_i2c` (built for the stock kernel) | Works. A long press right-clicks (`lumia-touch`); touches on a dark screen are dropped, so only the power button wakes it |
| Auto-rotation; accelerometer/gyro at I2C 2-0068 | `lumia-rotate` (from userspace over I2C) | Works: the accelerometer (an InvenSense ICM-20x48-family chip) turns the screen with `xrandr`, the panel dark for a moment (`D:\linux\rotateanim.flag` uses an animated turn with no dark panel instead); turns wait while the screen is off; `D:\linux\norotate.flag` turns it off. Gyro unused |
| Compass, pressure, light/proximity | | Detected |
| Hall sensor (flip cover) | | Detected; it reads "closed" without a cover, so lid actions are off |
| Bluetooth: QCA6174 over UART | stock `hci_uart`/`btqca`; `lumia-bluetooth` (sets the address) | The adapter works in BlueZ on a boot with `D:\linux\bluetooth.flag` (2026-12-25): the generic firmware leaves the chip without a real address, so the kernel held it back from BlueZ until `lumia-bluetooth` gave it a fixed per-phone address. A scan found a nearby device. Pairing and audio not yet tested |
| Wi-Fi: QCA6174 over PCIe | `lumia-wifi-pcie` (PCIe host for the link the UEFI trained), stock `ath10k_pci` | Works on every boot (since 2026-12-23): joins a saved WPA2/WPA3 network by itself about 104 s after power-on and reaches the internet; 2.4 and 5 GHz. `D:\linux\nowifi.flag` turns it off |
| USB | `lumia-usb-hsphy`, `lumia-uc120` (USB-C port) | Works: USB 2 networking to a PC on every boot (the phone is 169.254.42.1; ssh, about 40 MB/s) and a serial console beside it (a COM port with a login prompt; `scripts/usb-serial.ps1`); `D:\linux\nousbphy.flag` turns USB off, `D:\linux\nousbserial.flag` only the serial port. The USB-C port shows in `/sys/class/typec` on every boot (since 2026-12-28): cable in and out and the current the other end offers; `D:\linux\nouc120.flag` turns it off. With a Microsoft Display Dock HD-500 on test boots (the one-boot flags `usbhost.flag` and `pdsink.flag`, 2026-12-28): the phone is the USB host and the dock's hub, a wireless mouse and a USB drive work; USB Power Delivery reaches a 5 V 2 A contract and the swap to USB host, with both plug orientations detected; the charger takes the contract's 2 A and the battery charges at about 1 A from the dock (2026-12-29). Not yet: host mode and PD by default, DisplayPort through the dock, USB 3, the USB-C mux |
| NFC (PN544), FM radio (Si470x) | | Detected |
| Audio: WCD9330 codec, TAS2552 amplifier | | Not working |
| Battery level and charging | `lumia-pmi8994-battery.ko` | Charge level, charging status, voltage, current and temperature work; charges at about 1.1 A from a wall charger (1500 mA input); charges on a PC port too (900 mA input, about 0.35 A into the battery with the desktop on); about 1 A on a dock's USB PD 2 A contract (test boots, see USB). The charger's input mode and AICL are set up as Qualcomm's driver does (2026-12-29; before that, boots that started on battery stayed near the USB 500 mA level and barely charged; `D:\linux\noaicl.flag` turns it off). Below about 8 % the UEFI arms a charger watchdog that stopped charging a minute into the boot; the driver pets it as Windows does (2026-12-26). No Quick Charge yet |
| System bus and memory clocks | | Memory clock scales with GPU and display load (default; ~90 mA less at the idle desktop); the CPU does not vote yet |
| Suspend | | Disabled on purpose |
| Modem, GPS, cameras, vibration, LED | | Not working |

## Contents

| Path | What it is |
|---|---|
| `display/panel-lumia-talkman/` | Panel driver: backlight over DCS 0x51, display on/off, sleep in/out. It keeps the bootloader's panel state |
| `display/talkman-display.dtso` | Device-tree overlay for the display: MDSS/MDP5, dual DSI with 20 nm PHYs, the panel |
| `display/talkman-gpu.dtso` | Device-tree overlay for the Adreno 418 |
| `display/dpu_1_10_msm8992.h` | DPU hardware catalog for MSM8992 |
| `scripts/patch-msm.py` | Numbered patches to the upstream `msm` driver. Each comment names the test that led to it |
| `scripts/build-msm.sh` | Builds `msm.ko` from the upstream 7.3.8 source with those patches |
| `scripts/build-panel.sh` | Builds `panel-lumia-talkman.ko` |
| `scripts/build-mmcc.sh`, `patch-mmcc.py` | Builds `mmcc-msm8994.ko` |
| `scripts/build-ocmem.sh`, `patch-ocmem.py`, `fetch-ocmem-src.sh` | Builds a patched `ocmem.ko`: matches MSM8992, writes the region power registers as aligned 32-bit words, and makes the TrustZone lock call with the SiP owner (the 7.3.8 `qcom_scm_ocmem_lock` leaves it out); a test parameter, `lumia_rpm_khz`, sends the RPM its OCMEM clock vote (Linux leaves it at the startup maximum on MSM8992) (the RPM runs the GPU and OCMEM clocks as one clock at the higher vote) |
| `scripts/build-ubwc.sh` | Builds `ubwc_config.ko` with MSM8992/MSM8994 entries |
| `scripts/patch-venus.py`, `build-venus.sh`, `display/talkman-venus.dtso` | Builds the patched `venus` video driver and its device-tree overlay |
| `cpufreq/` (`scripts/build-cpufreq.sh`, `build-cpuprobe.sh`) | CPU cluster clock driver for `cpufreq-dt` (`clk-cpu-msm8992.c`), its device-tree overlay with the operating points, and the read-only probe of the CPU clock and voltage hardware (`lumia-cpuprobe.c`) |
| `interconnect/` (`scripts/build-qnoc.sh`) | MSM8992 interconnect providers: the GPU and the display ask for memory bandwidth, so the memory clock scales |
| `battery/` (`scripts/build-battery.sh`) | Battery and charger driver for the PMI8994's charger and fuel gauge |
| `usb/` (`scripts/build-usb-hsphy.sh`) | Driver for the USB port's high-speed PHY, and its device-tree overlays (the PHY, and host mode for one boot) |
| `wifi/` (`scripts/build-wifi.sh`) | PCIe0 and Wi-Fi: a read-only probe of the PCIe controller and the QCA6174 behind it, and `lumia-wifi-pcie`, which adds a PCIe host for the trained link at run time, turns on the chip's L16 supply and leaves the card to `ath10k_pci` |
| `scripts/build-rmi-i2c.sh`, `fetch-rmi-src.sh` | Builds `rmi_i2c.ko` for the touchscreen |
| `scripts/build-display-dtb.sh`, `build-gpu-dtb.sh`, `patch-dtb-i2c-pio.py` | Applies the overlays to the device tree |
| `scripts/fetch-*.sh`, `prep-headers.sh` | Fetch the matching kernel headers and source, and the Adreno microcode from linux-firmware |
| `scripts/build-firstboot.sh`, `firstboot/` | Builds the initramfs and the overlay that `firstboot/init` installs at every boot: module loading (`lumia-display`), Xorg configuration, systemd units, test tools and loggers (`lumia-bootlog`, `lumia-desktop-log`, `lumia-display-watchdog`, `lumia-panel-test`, `lumia-gpu-test`, `lumia-kwin-test`, `lumia-gpuclock-test`, `lumia-battery`, `lumia-battery-test`) |
| `scripts/usb-serial.ps1` | Serial console to the phone over USB: a terminal for logging in, or `-Probe` to check for the login prompt |
| `scripts/stage-payload.ps1` | Copies the built kernel, initramfs and overlay to the phone in mass-storage mode, after checking the disk and partition GUIDs |
| `scripts/deploy-linux-boot*.ps1`, `set-bootmenu.ps1`, `fix-bcd.ps1` | Boot chain setup on the phone's EFI system partition (BootShim, GRUB, BCD entries) |
| `boot/grub.cfg` | GRUB menu and kernel command lines (the EFI binaries are not included) |
| `scripts/write-rootfs*.p*`, `verify-rootfs.ps1`, `first-boot-setup.sh`, `mount-image.sh` | Writing the Manjaro root file system to a phone partition and checking it |
| `scripts/survey-*.sh`, `inspect-*.sh`, `diff-*.ps1`, `*-dump*` | Investigation tools: source surveys (upstream vs vendor), register dumps and their diffs, image inspection |
| `scripts/gltest/` | OpenGL ES and X test programs run on the phone |
| `scripts/qt/patch-libqt5qml.py` | Patches a copy of Qt's QML library for plasmashell: the fix for the QML JIT crash at login (Qt QTBUG-111935) |
| `scripts/ffmpeg/` | Zero-copy video for mpv: a patch to FFmpeg 5.1.2's V4L2 decoders (DRM PRIME frames), its cross-build against the image (`build-libavcodec.sh`) and a small `pkg-config` for that build |
| `scripts/mesa/` | A fix for Mesa 22.3.5's freedreno driver (GL timer queries ending after a flush crashed it, e.g. in mpv) and its cross-build of the GPU driver `msm_dri.so` against the image (`build-msm-dri.sh`) |

## Building and loading

The build scripts run in WSL Ubuntu and expect this repository at `C:\Users\USER\Desktop\LumiaLinux`
(`/mnt/c/Users/USER/Desktop/LumiaLinux`). They need the `linux-aarch64-headers` 7.3.8-2 package and the linux-7.3.8
source (`fetch-headers.sh`, `fetch-kernel-src.sh`) and an aarch64 cross compiler. Each build checks the module's
vermagic and that every undefined symbol resolves against the stock kernel.

At boot the modules load in this order:
1. `mmcc-msm8994`
2. `panel-lumia-talkman`
3. `ubwc_config`
4. the stock `gpu-sched`, `drm_gpuvm`, `drm_exec`, `mdt_loader` and `drm_client_lib`, and `ocmem` (the patched one when it is there, otherwise the stock module)
5. the patched `msm` with `lumia_min_core_clk=400000000`

The stock `msm` module is blacklisted.

The Adreno microcode (`a420_pm4.fw`, `a420_pfp.fw`) is not included; `fetch-a4xx-fw.sh` gets it from linux-firmware.

## Warning

The deployment and rootfs scripts write to a phone over USB mass storage. They check disk and partition GUIDs
that belong to the phone this was developed on, and paths on the development PC. Read them before adapting
anything: a write to the wrong disk or partition can brick a phone. To build the overlay, put your own SSH
public key at `scripts/firstboot/overlay/usr/local/share/lumia/authorized_keys`.

## License

The panel driver, device-tree overlays and DPU catalog are GPL-2.0-only, as their SPDX headers say. The `msm`
patches change GPL-2.0 kernel code.

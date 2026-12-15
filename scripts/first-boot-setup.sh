#!/bin/bash
# First-boot setup for Manjaro ARM on Lumia 950
# Run this after booting into Manjaro with a USB keyboard via OTG
# Login: manjaro/manjaro (or root with password root)

set -e

echo "============================================"
echo "Lumia 950 Manjaro ARM First Boot Setup"
echo "============================================"

KERNEL_VER="7.3.8-2-aarch64-ARCH"

# Step 1: Mount MainOS partition (NTFS) to access kernel modules
echo ""
echo "[1/5] Mounting MainOS partition..."
mkdir -p /mnt/mainos
if mount -t ntfs3 /dev/disk/by-partuuid/a76b8ce2-0187-4c13-8fca-8651c9b0620a /mnt/mainos 2>/dev/null || \
   mount -t ntfs-3g /dev/disk/by-partuuid/a76b8ce2-0187-4c13-8fca-8651c9b0620a /mnt/mainos 2>/dev/null; then
    echo "  MainOS mounted at /mnt/mainos"
else
    echo "  Trying by device path..."
    # Find the device — on eMMC it's usually mmcblk0p37
    for dev in /dev/mmcblk0p37 /dev/sda37; do
        if [ -b "$dev" ]; then
            mount -t ntfs3 "$dev" /mnt/mainos 2>/dev/null || mount -t ntfs-3g "$dev" /mnt/mainos
            echo "  MainOS mounted from $dev"
            break
        fi
    done
fi

if ! mountpoint -q /mnt/mainos; then
    echo "  ERROR: Could not mount MainOS. Manual mount needed."
    echo "  Try: mount /dev/mmcblk0pXX /mnt/mainos"
    exit 1
fi

# Step 2: Install kernel modules
echo ""
echo "[2/5] Installing kernel modules..."
if [ -d "/mnt/mainos/linux/modules/$KERNEL_VER" ]; then
    mkdir -p /usr/lib/modules/
    cp -a "/mnt/mainos/linux/modules/$KERNEL_VER" /usr/lib/modules/
    echo "  Installed $KERNEL_VER modules"
    depmod "$KERNEL_VER"
    echo "  Module dependencies generated"
else
    echo "  ERROR: Modules not found at /mnt/mainos/linux/modules/$KERNEL_VER"
    ls /mnt/mainos/linux/ 2>/dev/null
    exit 1
fi

# Step 3: Copy kernel + DTB to /boot (for future kernel updates)
echo ""
echo "[3/5] Setting up /boot..."
mkdir -p /boot/dtbs/qcom
cp /mnt/mainos/linux/Image /boot/Image
cp /mnt/mainos/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb /boot/dtbs/qcom/
echo "  Kernel and DTB installed to /boot"

# Step 4: Configure fstab
echo ""
echo "[4/5] Configuring fstab..."
# Root filesystem
ROOT_UUID=$(findmnt -n -o UUID /)
cat > /etc/fstab << EOF
# Lumia 950 Manjaro ARM fstab
# <file system>  <mount point>  <type>  <options>  <dump>  <pass>
UUID=$ROOT_UUID  /  ext4  defaults,noatime  0  1
EOF
echo "  fstab configured"

# Step 5: Set hostname and basic config
echo ""
echo "[5/5] Final configuration..."
echo "lumia950" > /etc/hostname
cat > /etc/hosts << EOF
127.0.0.1  localhost
127.0.1.1  lumia950
EOF

# Set timezone (user can change later)
ln -sf /usr/share/zoneinfo/UTC /etc/localtime

# Generate locales
if [ -f /etc/locale.gen ]; then
    sed -i 's/^#en_US.UTF-8/en_US.UTF-8/' /etc/locale.gen
    locale-gen 2>/dev/null || true
fi

echo ""
echo "============================================"
echo "Setup complete!"
echo ""
echo "Available hardware (built-in drivers):"
echo "  - Display: EFI framebuffer (1080x1920)"
echo "  - Storage: eMMC (sdhci-msm)"
echo "  - USB: dwc3-qcom (host/device)"
echo ""
echo "Load modules for additional hardware:"
echo "  modprobe msm          # GPU (Adreno 418)"
echo "  modprobe ath10k_pci   # Wi-Fi (QCA6174)"
echo "  modprobe btqca        # Bluetooth"
echo "  modprobe hci_uart"
echo "  modprobe rmi_core     # Touchscreen"
echo ""
echo "To expand rootfs to fill the partition:"
echo "  resize2fs /dev/mmcblk0p38  (or the appropriate device)"
echo ""
echo "Reboot to apply all changes."
echo "============================================"

umount /mnt/mainos 2>/dev/null || true

#Requires -RunAsAdministrator
# deploy-linux-boot-v2.ps1 — Lumia 950 Linux boot deployment (attempt 4)
#
# Boot chain:
#   Phone ARM32 UEFI → bootarm.efi (ORIGINAL, reads BCD)
#     → BCD entry → BootShim.efi (ARM32, loads ARM64 UEFI)
#       → UEFI.elf (ARM64 UEFI at root of EFIESP)
#         → standard UEFI fallback: \EFI\Boot\bootaa64.efi (GRUB!)
#           → grub.cfg → kernel + DTB → Manjaro Linux
#
# Key fix from attempt 3: GRUB must be at bootaa64.efi, not grubaa64.efi.
# The ARM64 UEFI does NOT read BCD — it uses standard UEFI boot fallback.

$ErrorActionPreference = 'Stop'

$WoaDir   = "C:\Users\USER\Desktop\Lumia\Lumia 950\WOA.Deployer"
$LinuxDir = "C:\Users\USER\Desktop\LumiaLinux"
$EFIESP   = "F:"
$MainOS   = "D:"
$BcdStore = "$EFIESP\EFI\Microsoft\BOOT\BCD"

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host " Lumia 950 Linux Boot Deployment v2" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# Verify drives are accessible
if (-not (Test-Path $EFIESP)) { Write-Host "ERROR: EFIESP ($EFIESP) not found!" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $MainOS))  { Write-Host "ERROR: MainOS ($MainOS) not found!" -ForegroundColor Red; exit 1 }

# ── Step 1: UEFI.elf at root of EFIESP ──────────────────────────────
Write-Host "[1/7] Copying UEFI.elf to EFIESP root..." -ForegroundColor Yellow
$uefiSrc = "$WoaDir\Downloaded\MSM8992.UEFI.Lumia.950\ELF\UEFI.elf"
Copy-Item -Path $uefiSrc -Destination "$EFIESP\UEFI.elf" -Force
Write-Host "  $EFIESP\UEFI.elf ($((Get-Item "$EFIESP\UEFI.elf").Length) bytes)" -ForegroundColor Green

# ── Step 2: BootShim.efi (keep original name, ARM32) ────────────────
Write-Host "[2/7] Copying BootShim.efi..." -ForegroundColor Yellow
$bootshimSrc = "$WoaDir\Downloaded\UEFI Loader for 8992 and 8994\ARM\Debug\BootShim.efi"
Copy-Item -Path $bootshimSrc -Destination "$EFIESP\EFI\boot\BootShim.efi" -Force
Write-Host "  $EFIESP\EFI\boot\BootShim.efi ($((Get-Item "$EFIESP\EFI\boot\BootShim.efi").Length) bytes)" -ForegroundColor Green

# ── Step 3: GRUB at bootaa64.efi (THE KEY FIX) ──────────────────────
Write-Host "[3/7] Copying GRUB as bootaa64.efi (UEFI fallback path)..." -ForegroundColor Yellow
$grubSrc = "$LinuxDir\boot\efi\grubaa64.efi"
# This is THE critical fix: ARM64 UEFI looks for \EFI\Boot\bootaa64.efi
Copy-Item -Path $grubSrc -Destination "$EFIESP\EFI\Boot\bootaa64.efi" -Force
# Also keep a copy at the original name
Copy-Item -Path $grubSrc -Destination "$EFIESP\EFI\Boot\grubaa64.efi" -Force
Write-Host "  $EFIESP\EFI\Boot\bootaa64.efi ($((Get-Item "$EFIESP\EFI\Boot\bootaa64.efi").Length) bytes)" -ForegroundColor Green

# ── Step 4: Developer Menu (mass storage recovery) ──────────────────
Write-Host "[4/7] Installing Developer Menu..." -ForegroundColor Yellow
$devMenuDir = "$WoaDir\Core\Developer Menu"
$bootDir = "$EFIESP\Windows\System32\BOOT"
if (-not (Test-Path $bootDir)) { New-Item -ItemType Directory -Path $bootDir -Force | Out-Null }
Copy-Item -Path "$devMenuDir\developermenu.efi" -Destination $bootDir -Force
Get-ChildItem "$devMenuDir\ui\*.bmpx" | ForEach-Object { Copy-Item $_.FullName $bootDir -Force }
Write-Host "  developermenu.efi + UI bitmaps installed" -ForegroundColor Green

# ── Step 5: GRUB config with Developer Menu recovery ────────────────
Write-Host "[5/7] Writing grub.cfg..." -ForegroundColor Yellow
$grubCfgDir = "$EFIESP\EFI\Boot\grub"
if (-not (Test-Path $grubCfgDir)) { New-Item -ItemType Directory -Path $grubCfgDir -Force | Out-Null }

# MainOS partition GUID (where kernel lives)
$mainOsGuid = "a76b8ce2-0187-4c13-8fca-8651c9b0620a"
# Data partition GUID (where rootfs lives)
$dataGuid   = "101402a4-d635-456a-89f1-43adaa94fef7"
# EFIESP partition GUID (where developer menu lives)
$efispGuid  = "8183040a-8b44-4592-92f7-c6d9ee0560f7"

$grubCfg = @"
insmod part_gpt
insmod ext2
insmod linux
insmod devicetree
insmod search
insmod chain
insmod fat

set default=0
set timeout=5

menuentry "Manjaro ARM KDE Plasma - Lumia 950" {
    search --no-floppy --part-uuid --set=boot $mainOsGuid
    echo "Loading kernel..."
    linux (`$boot)/linux/Image root=PARTUUID=$dataGuid rw rootwait console=tty0 loglevel=4 efi=noruntime clk_ignore_unused pd_ignore_unused
    echo "Loading device tree..."
    devicetree (`$boot)/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb
}

menuentry "Manjaro ARM (Verbose Boot)" {
    search --no-floppy --part-uuid --set=boot $mainOsGuid
    linux (`$boot)/linux/Image root=PARTUUID=$dataGuid rw rootwait console=tty0 loglevel=7 efi=noruntime clk_ignore_unused pd_ignore_unused ignore_loglevel
    devicetree (`$boot)/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb
}

menuentry "Developer Menu (Mass Storage Mode)" {
    search --no-floppy --part-uuid --set=root $efispGuid
    chainloader /Windows/System32/BOOT/developermenu.efi
}

menuentry "Reboot" {
    reboot
}

menuentry "Shutdown" {
    halt
}
"@

# Write to the path GRUB looks for when loaded as bootaa64.efi
$grubCfg | Set-Content -Path "$grubCfgDir\grub.cfg" -Encoding UTF8 -Force
# Also put copies at alternate search paths
$altDir1 = "$EFIESP\grub"
if (-not (Test-Path $altDir1)) { New-Item -ItemType Directory -Path $altDir1 -Force | Out-Null }
$grubCfg | Set-Content -Path "$altDir1\grub.cfg" -Encoding UTF8 -Force
$grubCfg | Set-Content -Path "$EFIESP\EFI\Boot\grub.cfg" -Encoding UTF8 -Force
Write-Host "  grub.cfg written to 3 locations" -ForegroundColor Green

# ── Step 6: BCD configuration ───────────────────────────────────────
Write-Host "[6/7] Configuring BCD..." -ForegroundColor Yellow

# Create BootShim entry with auto-generated GUID (specific GUIDs fail silently)
Write-Host "  Creating BootShim BCD entry..."
$createOut = & bcdedit /STORE $BcdStore /create /d "Windows 10" /application BOOTAPP 2>&1
Write-Host "  bcdedit create: $createOut"

$bsGuid = $null
if ($createOut -match '\{[0-9a-fA-F-]+\}') {
    $bsGuid = $Matches[0]
    Write-Host "  BootShim GUID: $bsGuid" -ForegroundColor Green
} else {
    Write-Host "  ERROR: Failed to create BootShim entry!" -ForegroundColor Red
    Write-Host "  Trying alternate approach: modifying existing {7619dcc9}..."
    $bsGuid = "{7619dcc9-fafe-11d9-b411-000476eba25f}"
}

& bcdedit /STORE $BcdStore /set $bsGuid device partition=$EFIESP\
& bcdedit /STORE $BcdStore /set $bsGuid path \EFI\boot\BootShim.efi
& bcdedit /STORE $BcdStore /set $bsGuid nointegritychecks on
Write-Host "  BootShim entry -> \EFI\boot\BootShim.efi"

# Set display order: BootShim only (ARM32 bootarm.efi executes this)
& bcdedit /STORE $BcdStore /displayorder $bsGuid
& bcdedit /STORE $BcdStore /default $bsGuid
& bcdedit /STORE $BcdStore /timeout 5
& bcdedit /STORE $BcdStore /set "{bootmgr}" displaybootmenu on

# Remove W10M boot sequence (mobilestartup.efi blocks Linux boot)
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" bootsequence 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" persistbootsequence 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" customactions 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" processcustomactionsfirst 2>$null
Write-Host "  Removed W10M boot sequence + custom actions"
Write-Host "  BCD configured" -ForegroundColor Green

# ── Step 7: Kernel + DTB on MainOS ──────────────────────────────────
Write-Host "[7/7] Deploying kernel and DTB to MainOS..." -ForegroundColor Yellow
$linuxBoot = "$MainOS\linux"
$dtbDir = "$linuxBoot\dtbs\qcom"
if (-not (Test-Path $dtbDir)) { New-Item -ItemType Directory -Path $dtbDir -Force | Out-Null }

$kernelSrc = "$LinuxDir\kernel\boot\Image"
Copy-Item -Path $kernelSrc -Destination "$linuxBoot\Image" -Force
Write-Host "  Kernel: $linuxBoot\Image ($((Get-Item "$linuxBoot\Image").Length) bytes)" -ForegroundColor Green

$dtbSrc = "$LinuxDir\kernel\boot\dtbs\qcom\msm8992-msft-lumia-octagon-talkman.dtb"
Copy-Item -Path $dtbSrc -Destination "$dtbDir\msm8992-msft-lumia-octagon-talkman.dtb" -Force
Write-Host "  DTB: $dtbDir\msm8992-msft-lumia-octagon-talkman.dtb" -ForegroundColor Green

# Copy modules for post-boot installation
$modSrc = "$LinuxDir\kernel\usr\lib\modules"
if (Test-Path $modSrc) {
    $modDst = "$linuxBoot\modules"
    if (-not (Test-Path $modDst)) { New-Item -ItemType Directory -Path $modDst -Force | Out-Null }
    Copy-Item -Path "$modSrc\*" -Destination $modDst -Recurse -Force
    Write-Host "  Modules copied to $modDst" -ForegroundColor Green
}

# ── Verification ────────────────────────────────────────────────────
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host " Verification" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

$checks = @(
    @{ Path = "$EFIESP\UEFI.elf";                              Desc = "UEFI.elf (root)" },
    @{ Path = "$EFIESP\EFI\boot\bootarm.efi";                  Desc = "bootarm.efi (original W10M)" },
    @{ Path = "$EFIESP\EFI\boot\BootShim.efi";                 Desc = "BootShim.efi (ARM32 loader)" },
    @{ Path = "$EFIESP\EFI\Boot\bootaa64.efi";                 Desc = "bootaa64.efi (GRUB - UEFI fallback)" },
    @{ Path = "$EFIESP\EFI\Boot\grub\grub.cfg";                Desc = "grub.cfg" },
    @{ Path = "$EFIESP\Windows\System32\BOOT\developermenu.efi"; Desc = "Developer Menu" },
    @{ Path = "$linuxBoot\Image";                               Desc = "Linux kernel" },
    @{ Path = "$dtbDir\msm8992-msft-lumia-octagon-talkman.dtb"; Desc = "Device tree" }
)

$allOk = $true
foreach ($c in $checks) {
    if (Test-Path $c.Path) {
        $sz = (Get-Item $c.Path).Length
        Write-Host "  OK  $($c.Desc) ($sz bytes)" -ForegroundColor Green
    } else {
        Write-Host "  MISSING  $($c.Desc) at $($c.Path)" -ForegroundColor Red
        $allOk = $false
    }
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host " Boot Chain Summary" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Phone UEFI -> bootarm.efi (original W10M)"
Write-Host "    -> BCD -> BootShim.efi (ARM32)"
Write-Host "      -> UEFI.elf (ARM64 UEFI)"
Write-Host "        -> bootaa64.efi (GRUB - standard UEFI fallback)"
Write-Host "          -> grub.cfg -> kernel + DTB -> Manjaro Linux"
Write-Host ""
Write-Host "  GRUB menu includes Developer Menu for mass storage recovery"
Write-Host ""

if ($allOk) {
    Write-Host "  ALL FILES VERIFIED" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Next: Run write-rootfs.ps1 to deploy Manjaro rootfs" -ForegroundColor Yellow
} else {
    Write-Host "  SOME FILES MISSING - check errors above" -ForegroundColor Red
}

Write-Host ""
Start-Sleep 10

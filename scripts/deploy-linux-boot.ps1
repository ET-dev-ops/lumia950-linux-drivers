#Requires -RunAsAdministrator
# deploy-linux-boot.ps1
# Deploys the Linux boot chain to the Lumia 950 EFIESP and MainOS partitions.
# Must run elevated. Phone must be in mass-storage mode with F:=EFIESP, D:=MainOS.

$ErrorActionPreference = 'Stop'

$WoaDir     = "C:\Users\USER\Desktop\Lumia\Lumia 950\WOA.Deployer"
$LinuxDir   = "C:\Users\USER\Desktop\LumiaLinux"
$UefiElf    = "$WoaDir\Downloaded\MSM8992.UEFI.Lumia.950\ELF\UEFI.elf"
$BootShim   = "$WoaDir\Downloaded\UEFI Loader for 8992 and 8994\ARM\Debug\BootShim.efi"
$DevMenu    = "$WoaDir\Core\Developer Menu\developermenu.efi"
$DevMenuUI  = "$WoaDir\Core\Developer Menu\ui"
$Grub       = "$LinuxDir\boot\efi\grubaa64.efi"
$KernelImg  = "$LinuxDir\kernel\boot\Image"
$Dtb        = "$LinuxDir\kernel\boot\dtbs\qcom\msm8992-msft-lumia-octagon-talkman.dtb"
$ModulesDir = "$LinuxDir\kernel\usr\lib\modules"
$BcdStore   = "F:\EFI\Microsoft\BOOT\BCD"

# Data partition GUID (for GRUB root= parameter)
$DataPartUuid = "101402a4-d635-456a-89f1-43adaa94fef7"
# MainOS partition GUID (for GRUB search)
$MainOsPartUuid = "a76b8ce2-0187-4c13-8fca-8651c9b0620a"

Write-Host "`n=== Lumia 950 Linux Boot Chain Deployment ===" -ForegroundColor Cyan
Write-Host "This script follows the WOA Deployer boot chain pattern.`n"

# --- Verify prerequisites ---
Write-Host "[1/6] Verifying prerequisites..." -ForegroundColor Yellow
foreach ($f in @($UefiElf, $BootShim, $DevMenu, $Grub, $KernelImg, $Dtb)) {
    if (-not (Test-Path $f)) { Write-Error "Missing: $f"; exit 1 }
    Write-Host "  OK: $(Split-Path $f -Leaf)"
}
if (-not (Test-Path F:\EFI\boot\bootarm.efi)) { Write-Error "F:\EFI\boot\bootarm.efi not found — is EFIESP mounted?"; exit 1 }
if (-not (Test-Path D:\)) { Write-Error "D:\ not found — is MainOS mounted?"; exit 1 }
Write-Host "  All prerequisites verified.`n"

# --- Backup original BCD ---
Write-Host "[2/6] Backing up original BCD..." -ForegroundColor Yellow
$backupDir = "$LinuxDir\backup\efiesp"
if (-not (Test-Path $backupDir)) { New-Item -ItemType Directory -Path $backupDir -Force | Out-Null }
$bcdBackup = "$backupDir\BCD.w10m-attempt3"
Copy-Item -Path $BcdStore -Destination $bcdBackup -Force
Write-Host "  BCD backed up to: $bcdBackup`n"

# --- Deploy boot files to EFIESP ---
Write-Host "[3/6] Deploying boot files to EFIESP (F:\)..." -ForegroundColor Yellow

# UEFI.elf at the ROOT of EFIESP (as WOA Deployer does)
Write-Host "  Copying UEFI.elf -> F:\UEFI.elf"
Copy-Item -Path $UefiElf -Destination "F:\UEFI.elf" -Force

# BootShim.efi to EFI\boot\ (keeping its original name, NOT renaming to bootarm.efi)
Write-Host "  Copying BootShim.efi -> F:\EFI\boot\BootShim.efi"
Copy-Item -Path $BootShim -Destination "F:\EFI\boot\BootShim.efi" -Force

# GRUB EFI binary
Write-Host "  Copying grubaa64.efi -> F:\EFI\boot\grubaa64.efi"
Copy-Item -Path $Grub -Destination "F:\EFI\boot\grubaa64.efi" -Force

# Developer Menu (for mass-storage recovery)
Write-Host "  Copying Developer Menu -> F:\Windows\System32\BOOT\"
Copy-Item -Path $DevMenu -Destination "F:\Windows\System32\BOOT\developermenu.efi" -Force
Copy-Item -Path "$DevMenuUI\*" -Destination "F:\Windows\System32\BOOT\ui\" -Force
Write-Host "  Boot files deployed.`n"

# --- Create GRUB config ---
Write-Host "[4/6] Creating GRUB configuration..." -ForegroundColor Yellow
$grubCfgContent = @"
insmod part_gpt
insmod ext2
insmod linux
insmod devicetree
insmod search

set default=0
set timeout=5

menuentry "Manjaro ARM KDE Plasma - Lumia 950" {
    search --no-floppy --part-uuid --set=boot $MainOsPartUuid
    echo "Loading kernel..."
    linux (`$boot)/linux/Image root=PARTUUID=$DataPartUuid rw rootwait console=tty0 loglevel=4 efi=noruntime clk_ignore_unused pd_ignore_unused
    echo "Loading device tree..."
    devicetree (`$boot)/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb
}

menuentry "Manjaro ARM (Verbose Boot)" {
    search --no-floppy --part-uuid --set=boot $MainOsPartUuid
    linux (`$boot)/linux/Image root=PARTUUID=$DataPartUuid rw rootwait console=tty0 loglevel=7 efi=noruntime clk_ignore_unused pd_ignore_unused ignore_loglevel
    devicetree (`$boot)/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb
}
"@

# Place grub.cfg at multiple locations for maximum compatibility
foreach ($dir in @("F:\EFI\boot\grub", "F:\boot\grub", "F:\grub")) {
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Set-Content -Path "$dir\grub.cfg" -Value $grubCfgContent -Encoding utf8
    Write-Host "  Created: $dir\grub.cfg"
}
Write-Host ""

# --- Configure BCD (the critical part) ---
Write-Host "[5/6] Configuring BCD..." -ForegroundColor Yellow
Write-Host "  Following WOA Deployer's exact BCD pattern..."

# --- Entry {7619dcca}: BootShim.efi (ARM32 chain: bootarm.efi -> BootShim -> UEFI.elf) ---
# First check if entry exists, create if not
$r = & bcdedit /STORE $BcdStore /enum "{7619dcca-fafe-11d9-b411-000476eba25f}" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Creating {7619dcca} entry for BootShim..."
    & bcdedit /STORE $BcdStore /create "{7619dcca-fafe-11d9-b411-000476eba25f}" /d "Windows 10" /application BOOTAPP
}
& bcdedit /STORE $BcdStore /set "{7619dcca-fafe-11d9-b411-000476eba25f}" path \EFI\boot\BootShim.efi
& bcdedit /STORE $BcdStore /set "{7619dcca-fafe-11d9-b411-000476eba25f}" device partition=F:\
& bcdedit /STORE $BcdStore /set "{7619dcca-fafe-11d9-b411-000476eba25f}" nointegritychecks on
Write-Host "  {7619dcca} = BootShim.efi (ARM32->ARM64 chain)"

# --- Entry {7619dcc9}: Dummy (keeps W10M's default from loading) ---
$r = & bcdedit /STORE $BcdStore /enum "{7619dcc9-fafe-11d9-b411-000476eba25f}" 2>&1
if ($LASTEXITCODE -ne 0) {
    & bcdedit /STORE $BcdStore /create "{7619dcc9-fafe-11d9-b411-000476eba25f}" /d "Dummy, please ignore" /application BOOTAPP
}
& bcdedit /STORE $BcdStore /set "{7619dcc9-fafe-11d9-b411-000476eba25f}" path dummy
& bcdedit /STORE $BcdStore /set "{7619dcc9-fafe-11d9-b411-000476eba25f}" description "Dummy, please ignore"
Write-Host "  {7619dcc9} = Dummy placeholder"

# --- Entry {7619dccc}: Developer Menu (for mass-storage mode recovery) ---
$r = & bcdedit /STORE $BcdStore /enum "{7619dccc-fafe-11d9-b411-000476eba25f}" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Creating {7619dccc} entry for Developer Menu..."
    & bcdedit /STORE $BcdStore /create "{7619dccc-fafe-11d9-b411-000476eba25f}" /d "Developer Menu" /application BOOTAPP
}
& bcdedit /STORE $BcdStore /set "{7619dccc-fafe-11d9-b411-000476eba25f}" path \Windows\System32\BOOT\developermenu.efi
& bcdedit /STORE $BcdStore /set "{7619dccc-fafe-11d9-b411-000476eba25f}" device partition=F:\
& bcdedit /STORE $BcdStore /set "{7619dccc-fafe-11d9-b411-000476eba25f}" nointegritychecks on
Write-Host "  {7619dccc} = Developer Menu (mass-storage mode)"

# --- Create a new entry for GRUB (Linux boot) ---
# Use a custom GUID for the Linux entry
$linuxGuid = "{7619dccd-fafe-11d9-b411-000476eba25f}"
$r = & bcdedit /STORE $BcdStore /enum $linuxGuid 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Creating Linux GRUB entry..."
    & bcdedit /STORE $BcdStore /create $linuxGuid /d "Manjaro Linux" /application BOOTAPP
}
& bcdedit /STORE $BcdStore /set $linuxGuid path \EFI\boot\grubaa64.efi
& bcdedit /STORE $BcdStore /set $linuxGuid device partition=F:\
& bcdedit /STORE $BcdStore /set $linuxGuid nointegritychecks on
Write-Host "  {7619dccd} = Manjaro Linux (GRUB)"

# --- Configure Boot Manager ---
Write-Host "  Configuring {bootmgr}..."
& bcdedit /STORE $BcdStore /set "{bootmgr}" displaybootmenu on
# Delete W10M custom actions (mobilestartup.efi etc.)
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" customactions 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" processcustomactionsfirst 2>$null
# Display order: BootShim first (for ARM32 chain), then Linux, then Developer Menu
& bcdedit /STORE $BcdStore /displayorder "{7619dcca-fafe-11d9-b411-000476eba25f}"
& bcdedit /STORE $BcdStore /displayorder "{7619dcc9-fafe-11d9-b411-000476eba25f}" /addlast
& bcdedit /STORE $BcdStore /displayorder $linuxGuid /addlast
& bcdedit /STORE $BcdStore /displayorder "{7619dccc-fafe-11d9-b411-000476eba25f}" /addlast
# Default is BootShim (ARM32 bootarm.efi will auto-select this)
& bcdedit /STORE $BcdStore /default "{7619dcca-fafe-11d9-b411-000476eba25f}"
& bcdedit /STORE $BcdStore /timeout 30

Write-Host "`n  Verifying BCD..."
& bcdedit /STORE $BcdStore /enum all
Write-Host ""

# --- Deploy kernel and modules to MainOS ---
Write-Host "[6/6] Deploying kernel, DTB and modules to MainOS (D:\)..." -ForegroundColor Yellow

# Create linux directory structure on MainOS
$linuxBoot = "D:\linux"
if (-not (Test-Path $linuxBoot)) { New-Item -ItemType Directory -Path $linuxBoot -Force | Out-Null }

# Copy kernel
Write-Host "  Copying kernel Image..."
Copy-Item -Path $KernelImg -Destination "$linuxBoot\Image" -Force

# Copy DTB
$dtbDest = "$linuxBoot\dtbs\qcom"
if (-not (Test-Path $dtbDest)) { New-Item -ItemType Directory -Path $dtbDest -Force | Out-Null }
Write-Host "  Copying device tree..."
Copy-Item -Path $Dtb -Destination "$dtbDest\msm8992-msft-lumia-octagon-talkman.dtb" -Force

# Copy kernel modules
$modDest = "$linuxBoot\modules"
if (-not (Test-Path $modDest)) { New-Item -ItemType Directory -Path $modDest -Force | Out-Null }
Write-Host "  Copying kernel modules (~3,684 files, this may take a moment)..."
$modSrc = Get-ChildItem -Path $ModulesDir -Directory | Select-Object -First 1
if ($modSrc) {
    Copy-Item -Path $modSrc.FullName -Destination "$modDest\$($modSrc.Name)" -Recurse -Force
    Write-Host "  Modules copied: $($modSrc.Name)"
} else {
    Write-Host "  WARNING: No module directory found in $ModulesDir" -ForegroundColor Red
}

# Verify deployment
Write-Host "`n=== Verification ===" -ForegroundColor Cyan
Write-Host "EFIESP (F:\):"
foreach ($f in @("F:\UEFI.elf", "F:\EFI\boot\bootarm.efi", "F:\EFI\boot\BootShim.efi", "F:\EFI\boot\grubaa64.efi", "F:\Windows\System32\BOOT\developermenu.efi")) {
    if (Test-Path $f) {
        $sz = (Get-Item $f).Length
        Write-Host "  OK  $f ($sz bytes)" -ForegroundColor Green
    } else {
        Write-Host "  MISSING  $f" -ForegroundColor Red
    }
}

Write-Host "`nMainOS (D:\):"
foreach ($f in @("D:\linux\Image", "D:\linux\dtbs\qcom\msm8992-msft-lumia-octagon-talkman.dtb")) {
    if (Test-Path $f) {
        $sz = (Get-Item $f).Length
        Write-Host "  OK  $f ($sz bytes)" -ForegroundColor Green
    } else {
        Write-Host "  MISSING  $f" -ForegroundColor Red
    }
}
$modCount = (Get-ChildItem -Path "$modDest" -Recurse -File -ErrorAction SilentlyContinue | Measure-Object).Count
Write-Host "  Modules: $modCount files"

Write-Host "`n=== Boot Chain ===" -ForegroundColor Cyan
Write-Host "Phone ARM32 UEFI -> bootarm.efi (W10M boot mgr)"
Write-Host "  -> BCD entry {7619dcca} -> BootShim.efi"
Write-Host "    -> Loads UEFI.elf (ARM64 UEFI)"
Write-Host "      -> BCD entries: Manjaro Linux (GRUB), Developer Menu"
Write-Host "        -> grubaa64.efi -> grub.cfg"
Write-Host "          -> Kernel + DTB from D:\linux\"
Write-Host "            -> Root filesystem on Data partition (ext4)"

Write-Host "`n=== EFIESP free space ===" -ForegroundColor Cyan
$vol = Get-Volume -DriveLetter F
Write-Host "  $([math]::Round($vol.SizeRemaining / 1MB, 1)) MB free of $([math]::Round($vol.Size / 1MB, 1)) MB"

Write-Host "`n=== NEXT STEP ===" -ForegroundColor Yellow
Write-Host "Run the rootfs write script to deploy Manjaro to the Data partition:"
Write-Host "  .\scripts\write-rootfs.ps1"
Write-Host ""
Write-Host "Then disconnect the USB cable and long-press power to boot.`n"

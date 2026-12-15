#Requires -RunAsAdministrator
# deploy-linux-boot-v3.ps1 — Lumia 950 Linux boot deployment (attempt 5)
#
# PROVEN boot chain (attempt 4 confirmed GRUB loads!):
#   Phone ARM32 UEFI → bootarm.efi (original, reads BCD)
#     → BootShim.efi → UEFI.elf → bootaa64.efi (GRUB) → grub.cfg → kernel
#
# Fixes from attempt 4:
#   1. grub.cfg: --part-uuid is invalid; use --file instead
#   2. MainOS formatted FAT32 so GRUB can read kernel (GRUB may lack NTFS)
#   3. Timeout 0 on ARM32 menu (skip straight to BootShim)

$ErrorActionPreference = 'Stop'

$WoaDir   = "C:\Users\USER\Desktop\Lumia\Lumia 950\WOA.Deployer"
$LinuxDir = "C:\Users\USER\Desktop\LumiaLinux"
$EFIESP   = "F:"
$MainOS   = "D:"
$BcdStore = "$EFIESP\EFI\Microsoft\BOOT\BCD"

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host " Lumia 950 Linux Boot Deployment v3" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

if (-not (Test-Path $EFIESP)) { Write-Host "ERROR: EFIESP ($EFIESP) not found!" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $MainOS))  { Write-Host "ERROR: MainOS ($MainOS) not found!" -ForegroundColor Red; exit 1 }

# ── Step 1: Format MainOS as FAT32 ──────────────────────────────────
# GRUB's NTFS support may not be built into the Ubuntu grub-efi-arm64 binary.
# FAT32 is guaranteed to work (GRUB loads insmod fat).
Write-Host "[1/8] Formatting MainOS ($MainOS) as FAT32..." -ForegroundColor Yellow
$vol = Get-Volume -DriveLetter D
Write-Host "  Current filesystem: $($vol.FileSystem), Size: $([math]::Round($vol.Size/1MB)) MB"
Format-Volume -DriveLetter D -FileSystem FAT32 -NewFileSystemLabel "MAINOS" -Confirm:$false -Force
Write-Host "  Formatted as FAT32" -ForegroundColor Green

# ── Step 2: UEFI.elf at root of EFIESP ──────────────────────────────
Write-Host "[2/8] Copying UEFI.elf to EFIESP root..." -ForegroundColor Yellow
Copy-Item "$WoaDir\Downloaded\MSM8992.UEFI.Lumia.950\ELF\UEFI.elf" "$EFIESP\UEFI.elf" -Force
Write-Host "  OK ($((Get-Item "$EFIESP\UEFI.elf").Length) bytes)" -ForegroundColor Green

# ── Step 3: BootShim.efi ─────────────────────────────────────────────
Write-Host "[3/8] Copying BootShim.efi..." -ForegroundColor Yellow
Copy-Item "$WoaDir\Downloaded\UEFI Loader for 8992 and 8994\ARM\Debug\BootShim.efi" "$EFIESP\EFI\boot\BootShim.efi" -Force
Write-Host "  OK ($((Get-Item "$EFIESP\EFI\boot\BootShim.efi").Length) bytes)" -ForegroundColor Green

# ── Step 4: GRUB as bootaa64.efi ─────────────────────────────────────
Write-Host "[4/8] Copying GRUB as bootaa64.efi..." -ForegroundColor Yellow
Copy-Item "$LinuxDir\boot\efi\grubaa64.efi" "$EFIESP\EFI\Boot\bootaa64.efi" -Force
Write-Host "  OK ($((Get-Item "$EFIESP\EFI\Boot\bootaa64.efi").Length) bytes)" -ForegroundColor Green

# ── Step 5: Developer Menu ───────────────────────────────────────────
Write-Host "[5/8] Installing Developer Menu..." -ForegroundColor Yellow
$bootDir = "$EFIESP\Windows\System32\BOOT"
if (-not (Test-Path $bootDir)) { New-Item -ItemType Directory -Path $bootDir -Force | Out-Null }
Copy-Item "$WoaDir\Core\Developer Menu\developermenu.efi" $bootDir -Force
Get-ChildItem "$WoaDir\Core\Developer Menu\ui\*.bmpx" | ForEach-Object { Copy-Item $_.FullName $bootDir -Force }
Write-Host "  OK" -ForegroundColor Green

# ── Step 6: FIXED grub.cfg ───────────────────────────────────────────
Write-Host "[6/8] Writing FIXED grub.cfg..." -ForegroundColor Yellow
$grubCfgDir = "$EFIESP\EFI\Boot\grub"
if (-not (Test-Path $grubCfgDir)) { New-Item -ItemType Directory -Path $grubCfgDir -Force | Out-Null }

# Data partition GUID for root= kernel parameter
$dataGuid = "101402a4-d635-456a-89f1-43adaa94fef7"

$grubCfg = @"
insmod part_gpt
insmod fat
insmod ext2
insmod linux
insmod devicetree
insmod search
insmod chain
insmod normal

set default=0
set timeout=5

menuentry "Manjaro ARM KDE Plasma - Lumia 950" {
    echo "Searching for kernel..."
    search --no-floppy --file --set=boot /linux/Image
    echo "Found kernel on device: (`$boot)"
    echo "Loading kernel..."
    linux (`$boot)/linux/Image root=PARTUUID=$dataGuid rw rootwait console=tty0 loglevel=4 efi=noruntime clk_ignore_unused pd_ignore_unused
    echo "Loading device tree..."
    devicetree (`$boot)/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb
    echo "Booting..."
}

menuentry "Manjaro ARM (Verbose Boot)" {
    search --no-floppy --file --set=boot /linux/Image
    linux (`$boot)/linux/Image root=PARTUUID=$dataGuid rw rootwait console=tty0 loglevel=7 efi=noruntime clk_ignore_unused pd_ignore_unused ignore_loglevel
    devicetree (`$boot)/linux/dtbs/qcom/msm8992-msft-lumia-octagon-talkman.dtb
}

menuentry "Developer Menu (Mass Storage Mode)" {
    search --no-floppy --file --set=root /Windows/System32/BOOT/developermenu.efi
    chainloader /Windows/System32/BOOT/developermenu.efi
}

menuentry "Reboot" {
    reboot
}

menuentry "Shutdown" {
    halt
}
"@

$grubCfg | Set-Content -Path "$grubCfgDir\grub.cfg" -Encoding UTF8 -Force
# Alternate search paths
$altDir = "$EFIESP\grub"
if (-not (Test-Path $altDir)) { New-Item -ItemType Directory -Path $altDir -Force | Out-Null }
$grubCfg | Set-Content -Path "$altDir\grub.cfg" -Encoding UTF8 -Force
$grubCfg | Set-Content -Path "$EFIESP\EFI\Boot\grub.cfg" -Encoding UTF8 -Force
Write-Host "  grub.cfg written (search --file, no --part-uuid)" -ForegroundColor Green

# ── Step 7: BCD ──────────────────────────────────────────────────────
Write-Host "[7/8] Configuring BCD..." -ForegroundColor Yellow

$createOut = & bcdedit /STORE $BcdStore /create /d "Windows 10" /application BOOTAPP 2>&1
Write-Host "  bcdedit create: $createOut"
$bsGuid = $null
if ($createOut -match '\{[0-9a-fA-F-]+\}') {
    $bsGuid = $Matches[0]
    Write-Host "  BootShim GUID: $bsGuid" -ForegroundColor Green
} else {
    Write-Host "  WARN: create failed, using existing {7619dcc9}" -ForegroundColor Yellow
    $bsGuid = "{7619dcc9-fafe-11d9-b411-000476eba25f}"
}

& bcdedit /STORE $BcdStore /set $bsGuid device "partition=$EFIESP\"
& bcdedit /STORE $BcdStore /set $bsGuid path \EFI\boot\BootShim.efi
& bcdedit /STORE $BcdStore /set $bsGuid nointegritychecks on

& bcdedit /STORE $BcdStore /displayorder $bsGuid
& bcdedit /STORE $BcdStore /default $bsGuid
& bcdedit /STORE $BcdStore /timeout 0

& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" bootsequence 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" persistbootsequence 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" customactions 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" processcustomactionsfirst 2>$null
Write-Host "  BCD configured (timeout=0, auto-select BootShim)" -ForegroundColor Green

# ── Step 8: Kernel + DTB on MainOS (now FAT32) ──────────────────────
Write-Host "[8/8] Deploying kernel and DTB to MainOS (FAT32)..." -ForegroundColor Yellow
$linuxBoot = "$MainOS\linux"
$dtbDir = "$linuxBoot\dtbs\qcom"
if (-not (Test-Path $dtbDir)) { New-Item -ItemType Directory -Path $dtbDir -Force | Out-Null }

Copy-Item "$LinuxDir\kernel\boot\Image" "$linuxBoot\Image" -Force
Write-Host "  Kernel: $((Get-Item "$linuxBoot\Image").Length) bytes" -ForegroundColor Green

Copy-Item "$LinuxDir\kernel\boot\dtbs\qcom\msm8992-msft-lumia-octagon-talkman.dtb" "$dtbDir\" -Force
Write-Host "  DTB: $((Get-Item "$dtbDir\msm8992-msft-lumia-octagon-talkman.dtb").Length) bytes" -ForegroundColor Green

# ── Verification ─────────────────────────────────────────────────────
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host " Verification" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

$checks = @(
    @{ Path = "$EFIESP\UEFI.elf"; Desc = "UEFI.elf (root)" },
    @{ Path = "$EFIESP\EFI\boot\bootarm.efi"; Desc = "bootarm.efi (original)" },
    @{ Path = "$EFIESP\EFI\boot\BootShim.efi"; Desc = "BootShim.efi" },
    @{ Path = "$EFIESP\EFI\Boot\bootaa64.efi"; Desc = "bootaa64.efi (GRUB)" },
    @{ Path = "$EFIESP\EFI\Boot\grub\grub.cfg"; Desc = "grub.cfg (FIXED)" },
    @{ Path = "$EFIESP\Windows\System32\BOOT\developermenu.efi"; Desc = "Developer Menu" },
    @{ Path = "$linuxBoot\Image"; Desc = "Kernel (on FAT32 MainOS)" },
    @{ Path = "$dtbDir\msm8992-msft-lumia-octagon-talkman.dtb"; Desc = "DTB (on FAT32 MainOS)" }
)

$allOk = $true
foreach ($c in $checks) {
    if (Test-Path $c.Path) {
        Write-Host "  OK  $($c.Desc) ($((Get-Item $c.Path).Length) bytes)" -ForegroundColor Green
    } else {
        Write-Host "  MISSING  $($c.Desc)" -ForegroundColor Red
        $allOk = $false
    }
}

# Verify MainOS is FAT32
$vol = Get-Volume -DriveLetter D
Write-Host "  MainOS filesystem: $($vol.FileSystem)" -ForegroundColor $(if ($vol.FileSystem -eq 'FAT32') {'Green'} else {'Red'})

Write-Host "`n  Next: Run write-rootfs.ps1 to deploy Manjaro rootfs" -ForegroundColor Yellow
Write-Host ""
Start-Sleep 10

#Requires -RunAsAdministrator
# fix-bcd.ps1 — Fix BCD entries that failed to create with specific GUIDs
$ErrorActionPreference = 'Stop'

$BcdStore = "F:\EFI\Microsoft\BOOT\BCD"
$WoaDir   = "C:\Users\USER\Desktop\Lumia\Lumia 950\WOA.Deployer"

Write-Host "`n=== Fixing Lumia 950 BCD ===" -ForegroundColor Cyan

# Step 1: Replace bootarm.efi with BootShim.efi
# This bypasses the BCD for the ARM32 chain entirely.
# Phone UEFI loads bootarm.efi -> BootShim runs -> loads UEFI.elf
Write-Host "`n[1/4] Replacing bootarm.efi with BootShim.efi..." -ForegroundColor Yellow
$origBootarm = "F:\EFI\boot\bootarm.efi"
$backup = "C:\Users\USER\Desktop\LumiaLinux\backup\efiesp\bootarm.efi.w10m-attempt3"
if (-not (Test-Path (Split-Path $backup))) { New-Item -ItemType Directory -Path (Split-Path $backup) -Force | Out-Null }
Copy-Item -Path $origBootarm -Destination $backup -Force
Write-Host "  Backed up original bootarm.efi"

$bootshim = "$WoaDir\Downloaded\UEFI Loader for 8992 and 8994\ARM\Debug\BootShim.efi"
Copy-Item -Path $bootshim -Destination $origBootarm -Force
Write-Host "  BootShim.efi -> bootarm.efi (ARM32 chain bypasses BCD now)"

# Step 2: Create GRUB entry with auto-generated GUID
Write-Host "`n[2/4] Creating GRUB boot entry..." -ForegroundColor Yellow
$createOutput = & bcdedit /STORE $BcdStore /create /d "Manjaro Linux" /application BOOTAPP 2>&1
Write-Host "  bcdedit /create output: $createOutput"

# Extract the GUID from the output (format: "The entry {guid} was successfully created.")
$grubGuid = $null
if ($createOutput -match '\{[0-9a-fA-F-]+\}') {
    $grubGuid = $Matches[0]
    Write-Host "  GRUB entry GUID: $grubGuid" -ForegroundColor Green
} else {
    Write-Host "  ERROR: Failed to create GRUB entry!" -ForegroundColor Red
    Write-Host "  Output was: $createOutput"
    exit 1
}

& bcdedit /STORE $BcdStore /set $grubGuid path \EFI\boot\grubaa64.efi
& bcdedit /STORE $BcdStore /set $grubGuid device partition=F:\
& bcdedit /STORE $BcdStore /set $grubGuid nointegritychecks on
Write-Host "  GRUB entry configured: \EFI\boot\grubaa64.efi"

# Step 3: Create Developer Menu entry with auto-generated GUID
Write-Host "`n[3/4] Creating Developer Menu entry..." -ForegroundColor Yellow
$createOutput = & bcdedit /STORE $BcdStore /create /d "Developer Menu" /application BOOTAPP 2>&1
$devMenuGuid = $null
if ($createOutput -match '\{[0-9a-fA-F-]+\}') {
    $devMenuGuid = $Matches[0]
    Write-Host "  Developer Menu GUID: $devMenuGuid" -ForegroundColor Green
} else {
    Write-Host "  ERROR: Failed to create Developer Menu entry!" -ForegroundColor Red
    Write-Host "  Output was: $createOutput"
    exit 1
}

& bcdedit /STORE $BcdStore /set $devMenuGuid path \Windows\System32\BOOT\developermenu.efi
& bcdedit /STORE $BcdStore /set $devMenuGuid device partition=F:\
& bcdedit /STORE $BcdStore /set $devMenuGuid nointegritychecks on
Write-Host "  Developer Menu entry configured"

# Step 4: Configure boot manager
Write-Host "`n[4/4] Configuring boot manager..." -ForegroundColor Yellow

# Remove stale display order references to non-existent GUIDs
# Set display order to: GRUB first, then Developer Menu
& bcdedit /STORE $BcdStore /displayorder $grubGuid
& bcdedit /STORE $BcdStore /displayorder $devMenuGuid /addlast

# Set default to GRUB
& bcdedit /STORE $BcdStore /default $grubGuid
& bcdedit /STORE $BcdStore /timeout 30
& bcdedit /STORE $BcdStore /set "{bootmgr}" displaybootmenu on

# Delete W10M custom actions
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" customactions 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" processcustomactionsfirst 2>$null
# Delete boot sequence (mobilestartup.efi — W10M startup that blocks boot)
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" bootsequence 2>$null
& bcdedit /STORE $BcdStore /deletevalue "{bootmgr}" persistbootsequence 2>$null

Write-Host "`n=== Verifying BCD ===" -ForegroundColor Cyan
& bcdedit /STORE $BcdStore /enum "{bootmgr}"
Write-Host ""
& bcdedit /STORE $BcdStore /enum $grubGuid
Write-Host ""
& bcdedit /STORE $BcdStore /enum $devMenuGuid

Write-Host "`n=== Boot Chain ===" -ForegroundColor Cyan
Write-Host "Phone UEFI -> bootarm.efi (IS BootShim now) -> UEFI.elf"
Write-Host "ARM64 UEFI -> BCD -> Manjaro Linux (GRUB) $grubGuid"
Write-Host "                  -> Developer Menu        $devMenuGuid"
Write-Host ""
Write-Host "Done. Disconnect USB and power on to boot." -ForegroundColor Green
Write-Host ""
Start-Sleep 5

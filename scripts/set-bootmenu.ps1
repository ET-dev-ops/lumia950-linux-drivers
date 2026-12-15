#Requires -RunAsAdministrator
# ARM32 boot menu (W10M bootmgr): "Manjaro Linux" -> BootShim -> UEFI.elf -> GRUB, and "Developer Menu"
# (ARM32, mass-storage mode) as a way back without reflashing. Edits only the BCD file on EFIESP.
$ErrorActionPreference = 'Stop'
$log = 'C:\Users\USER\Desktop\LumiaLinux\bcd-bootmenu.txt'
Start-Transcript -Path $log -Force | Out-Null
try {
    $disk = Get-Disk | Where-Object Guid -eq '{ae420040-13dd-41f2-ae7f-0dc35854c8d7}'
    if (-not $disk) { throw 'phone disk not found' }
    $esp = Get-Partition -DriveLetter F
    if ($esp.DiskNumber -ne $disk.Number -or $esp.Guid -ne '{8183040a-8b44-4592-92f7-c6d9ee0560f7}') { throw 'F: is not the phone EFIESP' }
    foreach ($f in 'F:\EFI\boot\BootShim.efi', 'F:\UEFI.elf', 'F:\EFI\Boot\bootaa64.efi', 'F:\Windows\System32\BOOT\developermenu.efi') {
        if (-not (Test-Path $f)) { throw "missing $f" }
    }
    $store = 'F:\EFI\Microsoft\BOOT\BCD'
    Copy-Item $store "C:\Users\USER\Desktop\LumiaLinux\backup\BCD.before-bootmenu" -Force

    function Invoke-Bcd { $o = & bcdedit /store $store @args 2>&1; if ($LASTEXITCODE -ne 0) { throw "bcdedit $($args -join ' '): $o" }; $o }
    function Get-EntryByPath($path) {
        $cur = $null
        foreach ($line in (Invoke-Bcd /enum all /v)) {
            if ($line -match '^identifier\s+(\{[0-9a-fA-F-]+\})') { $cur = $Matches[1] }
            elseif ($line -match '^path\s+(.+)$' -and $Matches[1].Trim() -ieq $path) { return $cur }
        }
    }

    $linux = Get-EntryByPath '\EFI\boot\BootShim.efi'
    if (-not $linux) {
        $linux = [regex]::Match((Invoke-Bcd /create /d 'Manjaro Linux' /application BOOTAPP), '\{[0-9a-fA-F-]+\}').Value
        Invoke-Bcd /set $linux path '\EFI\boot\BootShim.efi' | Out-Null
    }
    Invoke-Bcd /set $linux device 'partition=F:' | Out-Null
    Invoke-Bcd /set $linux description 'Manjaro Linux' | Out-Null
    Invoke-Bcd /set $linux nointegritychecks on | Out-Null

    $dev = Get-EntryByPath '\Windows\System32\BOOT\developermenu.efi'
    if (-not $dev) {
        $dev = [regex]::Match((Invoke-Bcd /create /d 'Developer Menu' /application BOOTAPP), '\{[0-9a-fA-F-]+\}').Value
        Invoke-Bcd /set $dev path '\Windows\System32\BOOT\developermenu.efi' | Out-Null
    }
    Invoke-Bcd /set $dev device 'partition=F:' | Out-Null
    Invoke-Bcd /set $dev description 'Developer Menu (mass storage)' | Out-Null
    Invoke-Bcd /set $dev nointegritychecks on | Out-Null

    Invoke-Bcd /displayorder $linux $dev | Out-Null
    Invoke-Bcd /default $linux | Out-Null
    Invoke-Bcd /timeout 5 | Out-Null
    Invoke-Bcd /set '{bootmgr}' displaybootmenu on | Out-Null
    foreach ($v in 'bootsequence', 'persistbootsequence', 'customactions', 'processcustomactionsfirst') {
        & bcdedit /store $store /deletevalue '{bootmgr}' $v 2>&1 | Out-Null
    }

    "Linux entry: $linux"
    "Developer Menu entry: $dev"
    Invoke-Bcd /enum '{bootmgr}'
    Invoke-Bcd /enum $linux
    Invoke-Bcd /enum $dev
    'RESULT: OK'
} catch {
    "RESULT: ERROR $($_.Exception.Message)"
} finally {
    Stop-Transcript | Out-Null
}

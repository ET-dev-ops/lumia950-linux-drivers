#Requires -RunAsAdministrator
# Read-only: compares the phone's Data partition against the ext4 inside the Manjaro image.
$ErrorActionPreference = 'Stop'
$log = "C:\Users\USER\Desktop\LumiaLinux\verify-rootfs.txt"
$DiskGuid  = '{ae420040-13dd-41f2-ae7f-0dc35854c8d7}'
$PartGuid  = '{101402a4-d635-456a-89f1-43adaa94fef7}'
$PartOff   = 3128950784
$ImgPath   = 'H:\Manjaro-ARM-kde-plasma-generic-23.02.img'
$ImgOff    = 511705088
$Ext4Size  = 5644484608

$out = New-Object System.Collections.Generic.List[string]
try {
    $disk = Get-Disk | Where-Object { $_.Guid -eq $DiskGuid }
    if (-not $disk) { throw "Phone disk $DiskGuid not found" }
    $part = Get-Partition -DiskNumber $disk.Number | Where-Object { $_.Guid -eq $PartGuid }
    if (-not $part -or $part.Offset -ne $PartOff) { throw "Data partition GUID/offset mismatch" }
    $out.Add("Disk $($disk.Number) GUID OK; Data partition $($part.PartitionNumber) offset $($part.Offset) OK")

    $dev = [IO.File]::Open("\\.\PhysicalDrive$($disk.Number)", 'Open', 'Read', 'ReadWrite')
    $img = [IO.File]::Open($ImgPath, 'Open', 'Read', 'Read')
    $buf1 = New-Object byte[] 1048576
    $buf2 = New-Object byte[] 1048576

    # Superblock
    $dev.Position = $PartOff; [void]$dev.Read($buf1, 0, 4096)
    $magic = [BitConverter]::ToUInt16($buf1, 1024 + 0x38)
    $blocksLo = [BitConverter]::ToUInt32($buf1, 1024 + 0x04)
    $logBs = [BitConverter]::ToUInt32($buf1, 1024 + 0x18)
    $uuid = [Guid]::new([byte[]]$buf1[(1024+0x68)..(1024+0x77)])
    $label = [Text.Encoding]::ASCII.GetString($buf1, 1024 + 0x78, 16).Trim([char]0)
    $out.Add(("ext4 magic: 0x{0:X4} ({1})" -f $magic, $(if ($magic -eq 0xEF53) {'OK'} else {'NOT EXT4'})))
    $out.Add("ext4 size: $($blocksLo * (1024 -shl $logBs)) bytes, label '$label'")

    # Compare 1 MiB samples spread over the whole ext4 image
    $samples = 64
    $bad = 0
    for ($i = 0; $i -lt $samples; $i++) {
        $o = [long]([math]::Floor(($Ext4Size - 1048576) * $i / ($samples - 1)))
        $o = $o - ($o % 4096)
        $dev.Position = $PartOff + $o; [void]$dev.Read($buf1, 0, 1048576)
        $img.Position = $ImgOff + $o;  [void]$img.Read($buf2, 0, 1048576)
        if (-not [Linq.Enumerable]::SequenceEqual($buf1, $buf2)) { $bad++; $out.Add("MISMATCH at ext4 offset $o") }
    }
    $out.Add("Sample compare: $($samples - $bad)/$samples chunks match")
    $dev.Close(); $img.Close()
} catch {
    $out.Add("ERROR: $($_.Exception.Message)")
}
$out | Set-Content -Path $log -Encoding ASCII

# Copy built boot files to the phone's MainOS (D:\linux) after checking D: really is the phone's MainOS.
# With -Grub, also writes boot\grub.cfg (UTF-8, no BOM, LF) to the three GRUB paths on EFIESP (F:) after
# checking F:'s partition GUID. Only writes files. Never touches partitions, the GPT or DPP.
param([string[]]$Files = @('initramfs-lumia.img', 'payload\overlay.tar', 'payload\overlay.version'),
      [switch]$Grub)
$ErrorActionPreference = 'Stop'
$Out = 'C:\Users\USER\Desktop\LumiaLinux\out'
$DiskGuid = '{ae420040-13dd-41f2-ae7f-0dc35854c8d7}'
$MainOsGuid = '{a76b8ce2-0187-4c13-8fca-8651c9b0620a}'

$part = Get-Partition -DriveLetter D
$disk = Get-Disk -Number $part.DiskNumber
if ($disk.Guid -ne $DiskGuid) { throw "D: is on disk $($disk.Guid), not the phone ($DiskGuid)" }
if ($part.Guid -ne $MainOsGuid) { throw "D: is partition $($part.Guid), not MainOS ($MainOsGuid)" }
"D: = phone MainOS on disk $DiskGuid (disk $($disk.Number), $($disk.FriendlyName))"

$src = @{ 'initramfs-lumia.img' = "$Out\initramfs-lumia.img"; 'payload\overlay.tar' = "$Out\overlay.tar";
          'payload\overlay.version' = "$Out\overlay.version"; 'payload\modules.tar' = "$Out\modules.tar"
          'dtbs\qcom\talkman-display.dtb' = "$Out\dtbs\talkman-display.dtb"
          'dtbs\qcom\talkman-gpu.dtb' = "$Out\dtbs\talkman-gpu.dtb"
          'dtbs\qcom\talkman-memscale.dtb' = "$Out\dtbs\talkman-memscale.dtb"
          'dtbs\qcom\talkman-cpubw.dtb' = "$Out\dtbs\talkman-cpubw.dtb"
          'dtbs\qcom\talkman-cpufreq.dtb' = "$Out\dtbs\talkman-cpufreq.dtb"
          'dtbs\qcom\talkman-i2c-pio.dtb' = "$Out\dtbs\talkman-i2c-pio.dtb"
          'dtbs\qcom\talkman-usbc.dtb' = "$Out\dtbs\talkman-usbc.dtb" }
foreach ($f in $Files) {
    $s = if ($src.ContainsKey($f)) { $src[$f] } else { Join-Path $Out (Split-Path $f -Leaf) }
    $d = "D:\linux\$f"
    Copy-Item $s $d -Force
    $a = (Get-FileHash $s).Hash; $b = (Get-FileHash $d).Hash
    "{0,-28} {1}  {2}" -f $f, $(if ($a -eq $b) { 'MATCH' } else { 'MISMATCH' }), $a.Substring(0, 16)
    if ($a -ne $b) { throw "hash mismatch on $d" }
}

if ($Grub) {
    $EspGuid = '{8183040a-8b44-4592-92f7-c6d9ee0560f7}'
    $esp = Get-Partition -DriveLetter F
    if ((Get-Disk -Number $esp.DiskNumber).Guid -ne $DiskGuid) { throw "F: is not on the phone's disk" }
    if ($esp.Guid -ne $EspGuid) { throw "F: is partition $($esp.Guid), not EFIESP ($EspGuid)" }
    $text = [IO.File]::ReadAllText('C:\Users\USER\Desktop\LumiaLinux\boot\grub.cfg') -replace "`r`n", "`n"
    $bytes = (New-Object Text.UTF8Encoding($false)).GetBytes($text)
    $want = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-', '')
    foreach ($g in 'F:\EFI\Boot\grub\grub.cfg', 'F:\EFI\Boot\grub.cfg', 'F:\grub\grub.cfg') {
        [IO.File]::WriteAllBytes($g, $bytes)
        $have = (Get-FileHash $g).Hash
        "{0,-28} {1}  {2}" -f $g, $(if ($have -eq $want) { 'MATCH' } else { 'MISMATCH' }), $want.Substring(0, 16)
        if ($have -ne $want) { throw "hash mismatch on $g" }
    }
}

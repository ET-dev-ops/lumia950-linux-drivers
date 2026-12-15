# Read-only: word-by-word diff of DSI controller registers, bootloader (dsi-dump-8992.txt) vs a msm dump.
param([string]$Msm)
function Read-Words([string]$path, [string]$section) {
    $h = @{}; $in = $false
    foreach ($x in Get-Content $path) {
        if ($x -like "--- $section*") { $in = $true; continue }
        if ($in -and ($x -like '---*' -or $x -like '===*')) { break }
        if ($in -and $x -match '^0x([0-9a-f]{8}):\s+(.*)$') {
            $base = [Convert]::ToUInt32($Matches[1], 16)
            $w = $Matches[2].Trim() -split '\s+'
            for ($i = 0; $i -lt $w.Count; $i++) { $h[$base + 4 * $i] = $w[$i] }
        }
    }
    $h
}
foreach ($s in 'DSI0 ctrl', 'DSI1 ctrl', 'DSI0 phy', 'DSI1 phy') {
    $a = Read-Words 'D:\linux\logs\dsi-dump-8992.txt' $s
    $b = Read-Words $Msm $s
    "== $s (offset: bootloader -> msm)"
    $keys = @($a.Keys) + @($b.Keys) | Sort-Object -Unique
    foreach ($k in $keys) {
        $va = if ($a.ContainsKey($k)) { $a[$k] } else { '--------' }
        $vb = if ($b.ContainsKey($k)) { $b[$k] } else { '--------' }
        if ($va -ne $vb) { '  +0x{0:x3}: {1} -> {2}' -f ($k -band 0xfff), $va, $vb }
    }
}

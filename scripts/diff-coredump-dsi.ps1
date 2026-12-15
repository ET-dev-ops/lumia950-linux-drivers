# Read-only: diff DSI ctrl blocks of a DPU devcoredump (msm maps 6G DSI at ctrl+4) against the bootloader dsi-dump-8992.txt.
param([string]$Core, [string]$Ref = 'D:\linux\logs\dsi-dump-8992.txt')
$c = Get-Content $Core
$r = Get-Content $Ref
function Get-Blk([string]$n) {
    $h = @{}
    $i = ($c | Select-String "=$n=").LineNumber | Select-Object -First 1
    if (-not $i) { return $h }
    for ($j = $i; $j -lt $c.Count -and $c[$j] -notmatch '^='; $j++) {
        if ($c[$j] -match '^0x([0-9a-f]+)\s*:\s*(.*)$') {
            $b = [Convert]::ToInt64($Matches[1], 16); $w = $Matches[2].Trim() -split '\s+'
            for ($k = 0; $k -lt $w.Count; $k++) { $h[[long]($b + 4 * $k)] = $w[$k] }
        }
    }
    $h
}
function Get-Ref([string]$sec, [long]$base) {
    $h = @{}; $in = $false
    foreach ($x in $r) {
        if ($x -like "--- $sec @*") { $in = $true; continue }
        if ($in -and $x -like '---*') { break }
        if ($in -and $x -match '^0x([0-9a-f]{8}):\s+(.*)$') {
            $b = [Convert]::ToInt64($Matches[1], 16) - $base; $w = $Matches[2].Trim() -split '\s+'
            for ($k = 0; $k -lt $w.Count; $k++) { $h[[long]($b + 4 * $k)] = $w[$k] }
        }
    }
    $h
}
foreach ($p in @(@('dsi0_ctrl', 'DSI0 ctrl', 0xfd994004L), @('dsi1_ctrl', 'DSI1 ctrl', 0xfd996004L))) {
    $s = Get-Blk $p[0]; $rf = Get-Ref $p[1] $p[2]
    "== $($p[0]) (snapshot, offsets from ctrl+4) vs bootloader $($p[1])"
    foreach ($o in ($s.Keys | Where-Object { $_ -lt 0x2fc } | Sort-Object)) {
        $rv = if ($rf.ContainsKey($o)) { $rf[$o] } else { '????????' }
        if ($rv -ne $s[$o]) { '  +0x{0:x3}: {1} -> {2}' -f $o, $rv, $s[$o] }
    }
}

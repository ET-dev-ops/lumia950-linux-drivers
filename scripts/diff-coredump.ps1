# Read-only: diff blocks of a DPU devcoredump against the bootloader mdss-dump.txt (offsets relative to block).
param([string]$Core, [string]$Ref = 'D:\linux\logs\mdss-dump.txt')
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
$pairs = @(
    @('top', 'MDP top', 0xfd901000L, 0x400),
    @('ctl_0', 'CTL0', 0xfd902000L, 0x40),
    @('ctl_1', 'CTL1', 0xfd902200L, 0x40),
    @('pingpong_0', 'PP0', 0xfd971000L, 0x40),
    @('pingpong_1', 'PP1', 0xfd971800L, 0x40),
    @('sspp_4', 'RGB0', 0xfd915000L, 0x80),
    @('sspp_5', 'RGB1', 0xfd917000L, 0x80),
    @('intf_1', 'INTF1', 0xfd96b800L, 0x100),
    @('intf_2', 'INTF2', 0xfd96c000L, 0x100),
    @('lm_0', 'LM0', 0xfd945000L, 0x40),
    @('lm_1', 'LM1', 0xfd946000L, 0x40))
foreach ($p in $pairs) {
    $s = Get-Blk $p[0]; $rf = Get-Ref $p[1] $p[2]
    "== $($p[0]) (snapshot) vs bootloader $($p[1])   [snapshot words: $($s.Count)]"
    foreach ($o in ($s.Keys | Where-Object { $_ -lt $p[3] } | Sort-Object)) {
        $rv = if ($rf.ContainsKey($o)) { $rf[$o] } else { '00000000' }
        if ($rv -ne $s[$o]) { '  +0x{0:x3}: {1} -> {2}' -f $o, $rv, $s[$o] }
    }
}



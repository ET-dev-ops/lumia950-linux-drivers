# Read-only: word-by-word diff of every section of two lumia-mdss-dump files (A = reference, B = test).
param([string]$A = 'D:\linux\logs\mdss-dump.txt', [string]$B, [string[]]$Skip = @())
function Read-Sections([string]$path) {
    $all = [ordered]@{}; $cur = $null
    foreach ($x in Get-Content $path) {
        if ($x -match '^--- (.+?) @') { $cur = $Matches[1]; $all[$cur] = @{}; continue }
        if ($x -like '===*') { $cur = $null; continue }
        if ($cur -and $x -match '^0x([0-9a-f]{8}):\s+(.*)$') {
            $base = [Convert]::ToUInt64($Matches[1], 16)
            $w = $Matches[2].Trim() -split '\s+'
            for ($i = 0; $i -lt $w.Count; $i++) { $all[$cur][$base + 4 * $i] = $w[$i] }
        }
    }
    $all
}
$sa = Read-Sections $A; $sb = Read-Sections $B
foreach ($s in (@($sa.Keys) + @($sb.Keys) | Select-Object -Unique)) {
    if ($Skip | Where-Object { $s -like $_ }) { continue }
    $ha = if ($sa.Contains($s)) { $sa[$s] } else { @{} }
    $hb = if ($sb.Contains($s)) { $sb[$s] } else { @{} }
    $out = foreach ($k in (@($ha.Keys) + @($hb.Keys) | Sort-Object -Unique)) {
        $va = if ($ha.ContainsKey($k)) { $ha[$k] } else { '00000000' }
        $vb = if ($hb.ContainsKey($k)) { $hb[$k] } else { '00000000' }
        if ($va -ne $vb) { '  0x{0:x8}: {1} -> {2}' -f $k, $va, $vb }
    }
    if ($out) { "== $s"; $out }
}


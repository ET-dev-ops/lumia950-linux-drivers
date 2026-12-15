# Read-only: word-by-word diff of two lumia-*-dump files ("0xADDR: w w w w" lines) inside an address range.
# A line present in only one file is reported as "(absent)" on the other side (the dumpers omit all-zero lines).
param([Parameter(Mandatory)][string]$A, [Parameter(Mandatory)][string]$B,
      [long]$From = 0xfd994000L, [long]$To = 0xfd998000L, [string]$LabelA = 'A', [string]$LabelB = 'B')
function Read-Dump([string]$path) {
    $h = @{}
    foreach ($line in Get-Content $path) {
        if ($line -match '^0x([0-9a-fA-F]{8}):\s+(.*)$') {
            $base = [Convert]::ToInt64($Matches[1], 16)
            $words = $Matches[2].Trim() -split '\s+'
            for ($i = 0; $i -lt $words.Count; $i++) {
                if ($words[$i] -match '^[0-9a-fA-F]{8}$') { $h[$base + 4 * $i] = $words[$i] }
            }
        }
    }
    $h
}
$da = Read-Dump $A; $db = Read-Dump $B
"{0,-12} {1,-10} {2,-10}" -f 'address', $LabelA, $LabelB
$keys = @($da.Keys) + @($db.Keys) | Where-Object { $_ -ge $From -and $_ -lt $To } | Sort-Object -Unique
foreach ($k in $keys) {
    $va = if ($da.ContainsKey($k)) { $da[$k] } else { '(absent)' }
    $vb = if ($db.ContainsKey($k)) { $db[$k] } else { '(absent)' }
    if ($va -ne $vb) {
        if (($va -eq '(absent)' -and $vb -eq '00000000') -or ($vb -eq '(absent)' -and $va -eq '00000000')) { continue }
        "0x{0:x8}   {1,-10} {2,-10}" -f $k, $va, $vb
    }
}

<#
Remote deploy over ssh to the Lumia 950 (HANDOFF.md "Remote deploy over ssh"): stage a test build, set one-boot
flags, reboot, wait for the phone and collect its logs, without mass storage. The phone side is
/usr/local/sbin/lumia-deploy, which user lumia may run as root through sudo without a password (nothing else).

  scripts\deploy-ssh.ps1 -Status                                  # read-only, no lock
  scripts\deploy-ssh.ps1 -Session wifi -Lock take                 # only after the user said this session may drive the phone
  scripts\deploy-ssh.ps1 -Session wifi -Stage -Approval 'Approved, stage it' -Reboot -Collect
  scripts\deploy-ssh.ps1 -Session wifi -Flag 'wifitest.flag=apq' -Approval 'yes, arm it' -Reboot -Collect
  scripts\deploy-ssh.ps1 -Session wifi -ClearFlag usbwatch.flag
  scripts\deploy-ssh.ps1 -Session wifi -Collect                   # new D:\linux\logs files, journals, kernel log
  scripts\deploy-ssh.ps1 -Session wifi -Lock release

-Stage puts what stage-payload.ps1 puts by default (initramfs-lumia.img, payload\overlay.tar, payload\overlay.version
from -From, default out\), in the same places, with the same checks (done by lumia-deploy on the phone). DTBs, GRUB
and modules.tar stay on stage-payload.ps1 in mass storage. Each payload and each flag still needs the user's go-ahead:
-Approval carries their words into the log.

-Via auto (default) tries USB (169.254.42.1), then Wi-Fi (deploy\wifi-address.txt, refreshed by every -Status);
usb, wifi or an address pick one. A flag that takes down the link in use is refused unless the other link answers.
Writes (stage, flags, reboot) need the phone lock (deploy\phone.lock) held by -Session; -Force on -Lock is for the
user's word only. Output: logs\deploy\<PC time>-<session>\ and logs\deploy\deploy-log.txt.
The USB serial console (scripts\usb-serial.ps1) stays the last resort, by hand: its login needs the user's password.
#>
param(
    [string]$Session,
    [ValidateSet('take', 'release', 'show')][string]$Lock,
    [switch]$Force,
    [string]$Via = 'auto',
    [switch]$Status,
    [switch]$Stage,
    [string[]]$Files = @('initramfs-lumia.img', 'payload\overlay.tar', 'payload\overlay.version'),
    [string]$From,
    [string]$Approval,
    [string[]]$Flag,
    [string[]]$ClearFlag,
    [switch]$Reboot,
    [switch]$Collect,
    [int]$BootTimeout = 420
)
$ErrorActionPreference = 'Stop'
# Under powershell -File a list arrives as one 'a,b' string: split it (flag words may hold commas, so -Flag is not).
$Files = @($Files | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$ClearFlag = @($ClearFlag | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Repo = Split-Path -Parent $PSScriptRoot
if (-not $From) { $From = Join-Path $Repo 'out' }
$DeployDir = Join-Path $Repo 'deploy'
$LockFile = Join-Path $DeployDir 'phone.lock'
$WifiFile = Join-Path $DeployDir 'wifi-address.txt'
$SnapFile = Join-Path $DeployDir 'logs-snapshot.txt'
$KnownHosts = (Join-Path $DeployDir 'known_hosts') -replace '\\', '/'
$LogRoot = Join-Path $Repo 'logs\deploy'
$LogFile = Join-Path $LogRoot 'deploy-log.txt'
$Key = Join-Path $Repo 'keys\lumia_ed25519'
$SshExe = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$ScpExe = Join-Path $env:SystemRoot 'System32\OpenSSH\scp.exe'
$TarExe = Join-Path $env:SystemRoot 'System32\tar.exe'
$UsbAddr = '169.254.42.1'
$Helper = 'sudo -n /usr/local/sbin/lumia-deploy'
$Utf8 = New-Object Text.UTF8Encoding($false)
$script:RunDir = $null
$script:StagedVersion = $null
New-Item -ItemType Directory -Force -Path $DeployDir, $LogRoot | Out-Null

function Write-Log([string]$Text) {
    Write-Host $Text
    $line = "{0} [{1}] {2}`n" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $(if ($Session) { $Session } else { '-' }), $Text
    [IO.File]::AppendAllText($LogFile, $line, $Utf8)
    if ($script:RunDir) { [IO.File]::AppendAllText((Join-Path $script:RunDir 'run.txt'), $line, $Utf8) }
}
function New-RunDir {
    if (-not $script:RunDir) {
        $name = '{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), $(if ($Session) { $Session } else { 'nosession' })
        $script:RunDir = Join-Path $LogRoot $name
        New-Item -ItemType Directory -Force -Path $script:RunDir | Out-Null
    }
    $script:RunDir
}
function Save-Text([string]$Path, [string[]]$Lines) {
    [IO.File]::WriteAllText($Path, (($Lines -join "`n") + "`n"), $Utf8)
}

# ---- ssh
function Get-SshOptions([int]$ConnectTimeout) {
    @('-i', $Key, '-o', 'BatchMode=yes', '-o', "ConnectTimeout=$ConnectTimeout", '-o', 'ServerAliveInterval=5',
      '-o', 'ServerAliveCountMax=4', '-o', "UserKnownHostsFile=$KnownHosts", '-o', 'StrictHostKeyChecking=accept-new',
      '-o', 'HostKeyAlias=lumia950', '-o', 'LogLevel=ERROR')
}
# Runs one command on the phone as lumia. Keep double quotes out of $Command (Windows PowerShell mangles them).
function Invoke-Phone([string]$Addr, [string]$Command, [int]$ConnectTimeout = 6) {
    $ErrorActionPreference = 'Continue'
    $out = & $SshExe @(Get-SshOptions $ConnectTimeout) "lumia@$Addr" $Command 2>&1 | ForEach-Object { "$_" }
    [pscustomobject]@{ Code = $LASTEXITCODE; Lines = @($out) }
}
function Copy-ToPhone([string]$Addr, [string[]]$Paths, [string]$Dest) {
    $ErrorActionPreference = 'Continue'
    $out = & $ScpExe @(Get-SshOptions 10) @Paths "lumia@$($Addr):$Dest" 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { throw "scp to the phone failed ($LASTEXITCODE): $($out -join ' ')" }
}
function Copy-FromPhone([string]$Addr, [string]$Remote, [string]$Local) {
    $ErrorActionPreference = 'Continue'
    $out = & $ScpExe @(Get-SshOptions 10) "lumia@$($Addr):$Remote" $Local 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { throw "scp from the phone failed ($LASTEXITCODE): $($out -join ' ')" }
}
function Get-BootId([string]$Addr, [int]$ConnectTimeout = 4) {
    $r = Invoke-Phone $Addr 'cat /proc/sys/kernel/random/boot_id' $ConnectTimeout
    if ($r.Code -eq 0 -and $r.Lines.Count -ge 1 -and $r.Lines[-1] -match '^[0-9a-f-]{36}$') { return $r.Lines[-1] }
    $null
}

# ---- addresses and links
function Get-WifiAddress {
    if (Test-Path $WifiFile) {
        $a = (Get-Content $WifiFile -TotalCount 1).Trim()
        if ($a -match '^\d{1,3}(\.\d{1,3}){3}$') { return $a }
    }
    $null
}
function Get-Candidates {
    switch ($Via) {
        'usb'  { return @([pscustomobject]@{ Link = 'usb'; Addr = $UsbAddr }) }
        'wifi' {
            $w = Get-WifiAddress
            if (-not $w) { throw "no Wi-Fi address known yet (deploy\wifi-address.txt): run -Status over USB once, or -Via <address>" }
            return @([pscustomobject]@{ Link = 'wifi'; Addr = $w })
        }
        'auto' {
            $c = @([pscustomobject]@{ Link = 'usb'; Addr = $UsbAddr })
            $w = Get-WifiAddress
            if ($w) { $c += [pscustomobject]@{ Link = 'wifi'; Addr = $w } }
            return $c
        }
        default {
            if ($Via -notmatch '^[A-Za-z0-9.:-]+$') { throw "-Via: usb, wifi, auto or an address" }
            return @([pscustomobject]@{ Link = $(if ($Via -eq $UsbAddr) { 'usb' } else { 'wifi' }); Addr = $Via })
        }
    }
}
function Resolve-Phone {
    foreach ($c in Get-Candidates) {
        if (Get-BootId $c.Addr 5) { return $c }
        Write-Host "  no answer over $($c.Link) ($($c.Addr))"
    }
    throw "the phone does not answer over ssh ($Via). Is it booted into Linux, with USB or Wi-Fi up?"
}
function Test-OtherLink([string]$Link) {
    if ($Link -eq 'usb') { $w = Get-WifiAddress; return [bool]($w -and (Get-BootId $w 5)) }
    [bool](Get-BootId $UsbAddr 5)
}

# ---- the lock
function Get-PhoneLock {
    if (-not (Test-Path $LockFile)) { return $null }
    $h = @{}
    foreach ($l in Get-Content $LockFile) { if ($l -match '^(\w+)=(.*)$') { $h[$Matches[1]] = $Matches[2] } }
    $h
}
function Assert-Session {
    if (-not $Session) { throw "-Session <name> is needed for this" }
    if ($Session -notmatch '^[A-Za-z0-9._-]{1,40}$') { throw "-Session: letters, digits, . _ - only" }
}
function Assert-Lock {
    Assert-Session
    $l = Get-PhoneLock
    if (-not $l) { throw "nobody holds the phone lock: ask the user, then -Session $Session -Lock take" }
    if ($l.session -ne $Session) { throw "the phone lock is held by '$($l.session)' since $($l.taken), not by '$Session'" }
}

# ---- status
function Show-Status($P) {
    $r = Invoke-Phone $P.Addr "$Helper status"
    if ($r.Code -ne 0 -or -not ($r.Lines -match '^RESULT: OK$')) {
        Write-Host ($r.Lines -join "`n")
        Write-Log "lumia-deploy status failed over $($P.Link) (exit $($r.Code)); is lumia-deploy installed yet? Read-only status:"
        $r = Invoke-Phone $P.Addr 'echo boot_id=$(cat /proc/sys/kernel/random/boot_id); echo uptime_s=$(cut -d. -f1 /proc/uptime); echo overlay_applied=$(cat /var/lib/lumia/overlay.version); ls -l /usr/local/sbin/lumia-deploy /etc/sudoers.d 2>&1; ip -4 -o addr show | grep -E -o ''(wl|usb)[^ ]* +inet [0-9./]+'''
    }
    Write-Host ($r.Lines -join "`n")
    foreach ($l in $r.Lines) {
        if ($l -match '^ipv4 wl\S*=(\d{1,3}(\.\d{1,3}){3})/') {
            if ((Get-WifiAddress) -ne $Matches[1]) { Write-Log "Wi-Fi address now $($Matches[1]) (deploy\wifi-address.txt)" }
            Save-Text $WifiFile @($Matches[1])
        }
    }
    $r.Lines
}

# ---- stage
$StageMap = @{ 'initramfs-lumia.img' = 'initramfs-lumia.img'; 'payload\overlay.tar' = 'overlay.tar'; 'payload\overlay.version' = 'overlay.version' }
function Get-StageNames {
    if (-not $Approval) { throw "each payload needs the user's go-ahead: pass their words with -Approval" }
    $names = @($Files | ForEach-Object { $_ -replace '/', '\' })
    foreach ($f in $names) {
        if (-not $StageMap.ContainsKey($f)) { throw "$f is not staged over ssh: only $($StageMap.Keys -join ', '). DTBs, GRUB and modules.tar: stage-payload.ps1 in mass storage" }
        if (-not (Test-Path (Join-Path $From $StageMap[$f]))) { throw "missing $(Join-Path $From $StageMap[$f])" }
    }
    if (($names -contains 'payload\overlay.tar') -and -not ($names -contains 'payload\overlay.version')) {
        throw "overlay.tar needs overlay.version with it (the initramfs applies an overlay only when the version changes)"
    }
    $names
}
function Invoke-Stage($P) {
    Assert-Lock
    $map = $StageMap
    $names = Get-StageNames
    $dir = New-RunDir
    $local = @(); $manifest = @(); $want = @{}
    foreach ($f in $names) {
        $path = Join-Path $From $map[$f]   # not $p: PowerShell names ignore case, and $P is the phone
        if (-not (Test-Path $path)) { throw "missing $path" }
        $h = (Get-FileHash -Algorithm SHA256 $path).Hash
        $want[$f -replace '\\', '/'] = $h
        $manifest += "$($h.ToLower())  $($f -replace '\\', '/')"
        $local += $path
        Write-Log ("  {0,-24} {1,12:N0} bytes  {2}" -f $f, (Get-Item $path).Length, $h.Substring(0, 16))
    }
    if ($names -contains 'payload\overlay.version') {
        $script:StagedVersion = ([IO.File]::ReadAllText((Join-Path $From 'overlay.version'))).Trim()
    }
    Save-Text (Join-Path $dir 'MANIFEST') $manifest
    Write-Log "stage over $($P.Link) ($($P.Addr)) from $From, overlay.version $($script:StagedVersion); approval: '$Approval'"
    $r = Invoke-Phone $P.Addr 'rm -rf ~/deploy-in && mkdir -m 700 ~/deploy-in'
    if ($r.Code -ne 0) { throw "cannot make ~/deploy-in: $($r.Lines -join ' ')" }
    $t = Get-Date
    Copy-ToPhone $P.Addr ($local + (Join-Path $dir 'MANIFEST')) 'deploy-in/'
    Write-Log ("  uploaded in {0:N1} s" -f ((Get-Date) - $t).TotalSeconds)
    $r = Invoke-Phone $P.Addr "$Helper stage"
    Save-Text (Join-Path $dir 'stage.txt') $r.Lines
    Write-Host ($r.Lines -join "`n")
    Invoke-Phone $P.Addr 'rm -rf ~/deploy-in' | Out-Null
    if ($r.Code -ne 0 -or -not ($r.Lines -match '^RESULT: OK$')) { throw "lumia-deploy stage failed (exit $($r.Code)): do not reboot until this is understood" }
    foreach ($f in $want.Keys) {
        $re = '^' + [regex]::Escape($f) + '\s+MATCH\s+' + $want[$f] + '$'
        if (-not ($r.Lines -match $re)) { throw "lumia-deploy did not report $f MATCH $($want[$f].Substring(0, 16)): do not reboot" }
    }
    Write-Log "staged: every file MATCH ($($want.Count))"
}

# ---- flags
$CutsUsb = @('usbhost.flag', 'nousbphy.flag')
$CutsWifi = @('nowifi.flag', 'wifitest.flag', 'pcieprobe.flag')
function Set-Flags($P) {
    Assert-Lock
    foreach ($f in $ClearFlag) {
        if ($f -notmatch '^[a-z0-9][a-z0-9_-]{0,40}\.flag$') { throw "-ClearFlag $f is not a flag name" }
        $r = Invoke-Phone $P.Addr "$Helper flag clear $f"
        Write-Host ($r.Lines -join "`n")
        if ($r.Code -ne 0) { throw "flag clear $f failed" }
        Write-Log "flag $f cleared over $($P.Link)"
    }
    if ($Flag -and -not $Approval) { throw "a test flag needs the user's go-ahead: pass their words with -Approval" }
    foreach ($spec in $Flag) {
        $name, $words = $spec -split '=', 2
        if (-not $words) { $words = '1' }
        if ($name -notmatch '^[a-z0-9][a-z0-9_-]{0,40}\.flag$') { throw "-Flag $spec`: the name is not a flag name" }
        if ($words -notmatch '^[A-Za-z0-9 ._,=:+-]{1,200}$') { throw "-Flag $spec`: words are A-Z a-z 0-9 space . _ , = : + - only" }
        $cuts = ($P.Link -eq 'usb' -and $CutsUsb -contains $name) -or ($P.Link -ne 'usb' -and $CutsWifi -contains $name)
        if ($cuts -and -not (Test-OtherLink $P.Link)) {
            throw "$name may take down the $($P.Link) link this session uses, and the other link does not answer: not set"
        }
        $r = Invoke-Phone $P.Addr "$Helper flag set $name $words"
        Write-Host ($r.Lines -join "`n")
        if ($r.Code -ne 0) { throw "flag set $name failed" }
        Write-Log "flag $name set to '$words' over $($P.Link); approval: '$Approval'"
    }
}

# ---- reboot and wait
function Get-LogList([string]$Addr) {
    $r = Invoke-Phone $Addr 'find /mnt/lumiaboot/linux/logs -maxdepth 1 -type f -printf ''%f %s\n'''
    if ($r.Code -ne 0) { throw "cannot list D:\linux\logs on the phone: $($r.Lines -join ' ')" }
    @($r.Lines | Where-Object { $_ -match '^\S+ \d+$' })
}
function Invoke-Reboot($P) {
    Assert-Lock
    $dir = New-RunDir
    $before = Get-BootId $P.Addr 5
    if (-not $before) { throw "no boot id from the phone before the reboot" }
    $snap = Get-LogList $P.Addr
    Save-Text $SnapFile $snap
    Save-Text (Join-Path $dir 'logs-before.txt') $snap
    $r = Invoke-Phone $P.Addr "$Helper reboot"
    Write-Host ($r.Lines -join "`n")
    if ($r.Code -ne 0 -or -not ($r.Lines -match '^RESULT: OK$')) { throw "lumia-deploy reboot failed" }
    $t0 = Get-Date
    Write-Log "reboot over $($P.Link); boot $before; waiting up to $BootTimeout s"
    $down = $null
    while (((Get-Date) - $t0).TotalSeconds -lt 120) {
        Start-Sleep -Seconds 2
        $id = Get-BootId $P.Addr 3
        if ($id -ne $before) { $down = ((Get-Date) - $t0).TotalSeconds; break }
    }
    if ($null -eq $down) { throw "the phone still answers with the old boot id 120 s after the reboot command: it did not reboot" }
    Write-Log ("  link down after {0:N0} s" -f $down)
    # Watch every link. With -Via auto the first to answer wins; with an explicit -Via (a Wi-Fi cycle with the cable
    # in) wait for that link, and fall back to another only if it never answers.
    $prefer = if ($Via -eq 'auto') { $null } else { (Get-Candidates)[0] }
    $saveVia = $Via; $script:Via = 'auto'
    $watch = @(Get-Candidates)
    $script:Via = $saveVia
    if ($prefer -and -not ($watch | Where-Object { $_.Addr -eq $prefer.Addr })) { $watch += $prefer }
    $seen = @{}; $other = $null
    while (((Get-Date) - $t0).TotalSeconds -lt $BootTimeout) {
        foreach ($c in $watch) {
            if ($seen[$c.Addr]) { continue }
            $id = Get-BootId $c.Addr 4
            if ($id -and $id -ne $before) {
                $seen[$c.Addr] = $true
                $s = ((Get-Date) - $t0).TotalSeconds
                Write-Log ("  back after {0:N0} s over {1} ({2}), boot {3}" -f $s, $c.Link, $c.Addr, $id)
                if (-not $prefer -or $c.Addr -eq $prefer.Addr) { Start-Sleep -Seconds 5; return $c }
                if (-not $other) { $other = $c }
            }
        }
        Start-Sleep -Seconds 5
    }
    if ($other) {
        Write-Log "WARNING: $($prefer.Link) ($($prefer.Addr)) did not answer within $BootTimeout s; going on over $($other.Link)"
        return $other
    }
    Write-Log "the phone did not come back within $BootTimeout s. The user has to look at it: screen, a long power press, or mass storage."
    throw "no phone after the reboot"
}

# ---- collect
function Invoke-Collect($P) {
    Assert-Session
    $dir = New-RunDir
    $now = Get-LogList $P.Addr
    if (Test-Path $SnapFile) {
        $old = @{}
        foreach ($l in Get-Content $SnapFile) { if ($l -match '^(\S+) (\d+)$') { $old[$Matches[1]] = $Matches[2] } }
        $names = @($now | Where-Object { ($_ -match '^(\S+) (\d+)$') -and ($old[$Matches[1]] -ne $Matches[2]) } | ForEach-Object { ($_ -split ' ')[0] })
        $how = 'new or grown since deploy\logs-snapshot.txt'
    } else {
        $r = Invoke-Phone $P.Addr 'ls -1t /mnt/lumiaboot/linux/logs | head -n 40'
        $names = @($r.Lines)
        $how = 'the 40 newest (no snapshot yet)'
    }
    $ok = @($names | Where-Object { $_ -match '^[A-Za-z0-9._-]+$' })
    if ($ok.Count -ne $names.Count) { Write-Log "  skipped $($names.Count - $ok.Count) log names with odd characters" }
    Write-Log "collect over $($P.Link): $($ok.Count) D:\linux\logs files ($how), journals, kernel log"
    $cp = if ($ok.Count) { 'cp -p -- ' + ($ok -join ' ') + ' $d/logs/ 2>/dev/null;' } else { '' }
    $cmd = 'd=$(mktemp -d /tmp/lumia-collect.XXXXXX) && mkdir $d/logs && cd /mnt/lumiaboot/linux/logs && ' + $cp +
        ' journalctl -b 0 -o short-monotonic --no-pager > $d/journal-b0.txt 2>&1;' +
        ' journalctl -b -1 -o short-monotonic --no-pager > $d/journal-b-1.txt 2>&1;' +
        ' journalctl -k -b 0 -o short-monotonic --no-pager > $d/kernel-b0.txt 2>&1;' +
        " $Helper kmsg > `$d/dmesg.txt 2>&1;" +
        ' systemctl --failed --no-pager > $d/failed-units.txt 2>&1;' +
        " $Helper status > `$d/status.txt 2>&1;" +
        ' tar -cf $d.tar -C $d . && rm -rf $d && echo $d.tar'
    $r = Invoke-Phone $P.Addr $cmd
    $remote = @($r.Lines | Where-Object { $_ -match '^/tmp/lumia-collect\.[A-Za-z0-9]+\.tar$' })
    if ($r.Code -ne 0 -or $remote.Count -ne 1) { throw "collect failed on the phone: $($r.Lines -join ' ')" }
    $tar = Join-Path $dir 'collect.tar'
    Copy-FromPhone $P.Addr $remote[0] $tar
    Invoke-Phone $P.Addr "rm -f $($remote[0])" | Out-Null
    & $TarExe -xf $tar -C $dir
    if ($LASTEXITCODE -ne 0) { throw "tar could not unpack $tar" }
    Remove-Item $tar
    Save-Text $SnapFile $now
    Write-Log "  collected into $dir"
    Get-ChildItem $dir -Recurse -File | ForEach-Object { "  {0,10:N0}  {1}" -f $_.Length, $_.FullName.Substring($dir.Length + 1) }
}

# ---- main
try {
    if ($Lock) {
        switch ($Lock) {
            'show' { $l = Get-PhoneLock; if ($l) { "held by '$($l.session)' since $($l.taken) ($($l.command))" } else { 'free' } }
            'take' {
                Assert-Session
                $l = Get-PhoneLock
                if ($l -and $l.session -ne $Session -and -not $Force) { throw "the phone lock is held by '$($l.session)' since $($l.taken); -Force only on the user's word" }
                $cmdline = ($PSBoundParameters.GetEnumerator() | ForEach-Object { "-$($_.Key) $($_.Value)" }) -join ' '
                Save-Text $LockFile @("session=$Session", "taken=$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')", "command=deploy-ssh.ps1 $cmdline")
                Write-Log "phone lock taken by $Session$(if ($l -and $l.session -ne $Session) { " (was $($l.session); -Force)" })"
            }
            'release' {
                Assert-Session
                $l = Get-PhoneLock
                if (-not $l) { 'the phone lock was free' }
                elseif ($l.session -ne $Session -and -not $Force) { throw "the phone lock is held by '$($l.session)', not '$Session'" }
                else { Remove-Item $LockFile; Write-Log "phone lock released by $Session" }
            }
        }
    }
    $work = $Status -or $Stage -or $Flag -or $ClearFlag -or $Reboot -or $Collect
    if ($work) {
        # Everything that can be checked on the PC first: the lock, the files, the go-ahead.
        if ($Stage -or $Flag -or $ClearFlag -or $Reboot) { Assert-Lock }
        if ($Collect) { Assert-Session }
        if ($Stage) { Get-StageNames | Out-Null }
        if ($Flag -and -not $Approval) { throw "a test flag needs the user's go-ahead: pass their words with -Approval" }
        $P = Resolve-Phone
        Write-Host "phone: $($P.Link) $($P.Addr)"
        if ($Stage) { Invoke-Stage $P }
        if ($Flag -or $ClearFlag) { Set-Flags $P }
        if ($Status -or $Stage -or $Flag -or $ClearFlag) { Show-Status $P | Out-Null }
        if ($Reboot) {
            $P = Invoke-Reboot $P
            $st = Show-Status $P
            if ($script:RunDir) { Save-Text (Join-Path $script:RunDir 'status-after.txt') $st }
            $applied = ($st | Where-Object { $_ -match '^overlay_applied=' }) -replace '^overlay_applied=', ''
            if ($script:StagedVersion) {
                if ($applied -eq $script:StagedVersion) { Write-Log "overlay $applied applied by this boot" }
                else { Write-Log "WARNING: overlay_applied is '$applied', not the staged $($script:StagedVersion)" }
            } else { Write-Log "overlay applied: $applied" }
        }
        if ($Collect) { Invoke-Collect $P }
    }
    if (-not $Lock -and -not $work) { Get-Help $MyInvocation.MyCommand.Path; exit 2 }
} catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    exit 1
}

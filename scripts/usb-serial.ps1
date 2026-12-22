<#
USB serial console to the Lumia 950: the phone's CDC ACM gadget function (lumia-usbnet; on every boot unless
D:\linux\nousbserial.flag exists).
Windows binds its built-in usbser driver, so the port shows up as "USB Serial Device (COMn)" under the phone's
composite device USB\VID_1D6B&PID_0104. The phone runs a login prompt on it (serial-getty@ttyGS0).

  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\usb-serial.ps1           # interactive terminal
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\usb-serial.ps1 -Probe    # one check, no login

-Probe: lists the phone's USB functions as Windows sees them, opens the port, sends one Enter, prints what comes back
for a few seconds and says whether a login prompt appeared. It never sends a user name or a password.
Exit code 0 = login prompt seen, 1 = port found but no prompt, 2 = no port.

Interactive: keys go to the phone, the phone's output comes to this window. Ctrl+] quits. Log in yourself; then the
printed stty line makes full-screen programs fit this window. Only one program can have the port open at a time.
#>
param([switch]$Probe, [string]$Port, [int]$Seconds = 6)
$ErrorActionPreference = 'Stop'

function Get-PhoneFunctions {
    Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
        Where-Object { $_.InstanceId -match '^USB\\VID_1D6B&PID_0104' }
}

function Find-PhonePort {
    foreach ($d in (Get-PhoneFunctions | Where-Object { $_.InstanceId -match '&MI_' })) {
        if ($d.FriendlyName -match '\((COM\d+)\)') { return $Matches[1] }
        $k = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $d.InstanceId + '\Device Parameters'
        $p = (Get-ItemProperty -Path $k -Name PortName -ErrorAction SilentlyContinue).PortName
        if ($p) { return $p }
    }
    return $null
}

function Open-PhonePort([string]$name) {
    $sp = New-Object System.IO.Ports.SerialPort $name, 115200, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
    $sp.Encoding = [System.Text.Encoding]::UTF8
    $sp.DtrEnable = $true
    $sp.RtsEnable = $true
    $sp.ReadTimeout = 200
    $sp.WriteTimeout = 2000
    $sp.Open()
    return $sp
}

function Show-Text([string]$s) {
    # control characters (escape sequences, bells) as '.', line ends kept
    (($s -replace "`r", '') -replace '[\x00-\x08\x0b-\x1f\x7f]', '.')
}

if ($Probe) {
    Write-Output ("{0}  phone USB functions present:" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
    $f = @(Get-PhoneFunctions)
    if ($f.Count -eq 0) { Write-Output '  none (the phone is not enumerated)' }
    foreach ($d in $f) { Write-Output ("  {0,-8} {1,-8} {2}  {3}" -f $d.Status, $d.Class, $d.FriendlyName, $d.InstanceId) }
}

if (-not $Port) { $Port = Find-PhonePort }
if (-not $Port) {
    Write-Output 'No serial port from the phone (no COM port under USB\VID_1D6B&PID_0104).'
    exit 2
}

if ($Probe) {
    try { $sp = Open-PhonePort $Port } catch { Write-Output ("{0}: open failed: {1}" -f $Port, $_.Exception.Message); exit 1 }
    $buf = ''
    $ms = 0
    try {
        Start-Sleep -Milliseconds 300
        $buf = $sp.ReadExisting()
        $t0 = Get-Date
        $sp.Write("`r")
        $deadline = $t0.AddSeconds($Seconds)
        while ((Get-Date) -lt $deadline) {
            Start-Sleep -Milliseconds 100
            $buf += $sp.ReadExisting()
            if ($buf -match 'login:\s*$') { break }
        }
        $ms = [int]((Get-Date) - $t0).TotalMilliseconds
    } catch {
        Write-Output ("{0}: I/O failed: {1}" -f $Port, $_.Exception.Message)
    } finally {
        $sp.Close()
    }
    Write-Output ("{0}: {1} characters back:" -f $Port, $buf.Length)
    Write-Output (Show-Text $buf)
    if ($buf -match 'login:\s*$') {
        Write-Output ("RESULT: login prompt seen after {0} ms" -f $ms)
        exit 0
    }
    Write-Output 'RESULT: no login prompt'
    exit 1
}

# Interactive. Let the console interpret the phone's escape sequences (colours, cursor moves).
try {
    Add-Type -Namespace LumiaSerial -Name Con -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern System.IntPtr GetStdHandle(int n);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(System.IntPtr h, out uint m);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(System.IntPtr h, uint m);
'@
    $h = [LumiaSerial.Con]::GetStdHandle(-11)
    $m = [uint32]0
    if ([LumiaSerial.Con]::GetConsoleMode($h, [ref]$m)) { [void][LumiaSerial.Con]::SetConsoleMode($h, $m -bor 4) }
} catch { }

$E = [string][char]27
$keys = @{
    'UpArrow' = "$E[A"; 'DownArrow' = "$E[B"; 'RightArrow' = "$E[C"; 'LeftArrow' = "$E[D"
    'Home' = "$E[H"; 'End' = "$E[F"; 'Insert' = "$E[2~"; 'Delete' = "$E[3~"; 'PageUp' = "$E[5~"; 'PageDown' = "$E[6~"
}
$sp = Open-PhonePort $Port
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::TreatControlCAsInput = $true
Write-Host ("Connected to the phone on {0}. Ctrl+] quits." -f $Port)
Write-Host ("After you log in: stty rows {0} cols {1}; export TERM=xterm-256color" -f [Console]::WindowHeight, [Console]::WindowWidth)
try {
    $sp.Write("`r")
    while ($true) {
        if ($sp.BytesToRead -gt 0) { [Console]::Write($sp.ReadExisting()) }
        while ([Console]::KeyAvailable) {
            $k = [Console]::ReadKey($true)
            if ($k.KeyChar -eq [char]0x1d -or ($k.Key -eq [ConsoleKey]::Oem6 -and ($k.Modifiers -band [ConsoleModifiers]::Control))) {
                return
            }
            $name = $k.Key.ToString()
            if ($keys.ContainsKey($name)) { $sp.Write($keys[$name]) }
            elseif ($k.Key -eq [ConsoleKey]::Enter) { $sp.Write("`r") }
            elseif ($k.Key -eq [ConsoleKey]::Backspace) { $sp.Write([string][char]0x7f) }
            elseif ($k.KeyChar -ne [char]0) { $sp.Write([string]$k.KeyChar) }
        }
        Start-Sleep -Milliseconds 10
    }
} catch {
    Write-Host ("`nThe port closed: {0}" -f $_.Exception.Message)
} finally {
    [Console]::TreatControlCAsInput = $false
    if ($sp.IsOpen) { $sp.Close() }
    Write-Host "`nDisconnected from $Port."
}

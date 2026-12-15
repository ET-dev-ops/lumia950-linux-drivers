# Write Manjaro ARM ext4 rootfs to Lumia 950 Data partition
# Runs diskpart offline, writes with Win32 API, brings disk online
# MUST RUN ELEVATED

$ErrorActionPreference = "Stop"

$img = "H:\Manjaro-ARM-kde-plasma-generic-23.02.img"
$disk = "\\.\PhysicalDrive2"
$diskNum = 2
$ext4Offset = [long](999424 * 512)      # 511705088
$partOffset = [long]3128950784           # Partition 38 start
$partSize   = [long]28139568640          # Partition 38 size
$chunkSize  = [long]1048576               # 1 MB

# Check admin
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { Write-Host "ERROR: Not running as Administrator!"; exit 1 }

# Check image
if (-not (Test-Path $img)) { Write-Host "ERROR: Image not found: $img"; exit 1 }
$imgSize = (Get-Item $img).Length
$ext4Size = $imgSize - $ext4Offset

Write-Host "============================================================"
Write-Host "Manjaro ARM Rootfs Writer for Lumia 950"
Write-Host "============================================================"
Write-Host ""
Write-Host "Source: $img"
Write-Host "  Ext4 size: $([math]::Round($ext4Size / 1GB, 2)) GB"
Write-Host "Target: Disk $diskNum, Partition 38"
Write-Host "  Offset: $partOffset"
Write-Host "  Size: $([math]::Round($partSize / 1GB, 2)) GB"
Write-Host ""

if ($ext4Size -gt $partSize) { Write-Host "ERROR: Image too large!"; exit 1 }
if ($partOffset -lt 3000000000) { Write-Host "ERROR: Offset safety check failed!"; exit 1 }

# P/Invoke for raw disk I/O
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public class DiskIO {
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern SafeFileHandle CreateFileW(
        string lpFileName, uint dwDesiredAccess, uint dwShareMode,
        IntPtr lpSecurityAttributes, uint dwCreationDisposition,
        uint dwFlagsAndAttributes, IntPtr hTemplateFile);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool WriteFile(
        SafeFileHandle hFile, byte[] lpBuffer, uint nNumberOfBytesToWrite,
        out uint lpNumberOfBytesWritten, IntPtr lpOverlapped);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool SetFilePointerEx(
        SafeFileHandle hFile, long liDistanceToMove,
        IntPtr lpNewFilePointer, uint dwMoveMethod);

    public const uint GENERIC_READ = 0x80000000;
    public const uint GENERIC_WRITE = 0x40000000;
    public const uint FILE_SHARE_RW = 3;
    public const uint OPEN_EXISTING = 3;
}
"@

# Step 1: Take disk offline
Write-Host "[1/4] Taking disk offline..."
$dpScript = [System.IO.Path]::GetTempFileName()
"select disk $diskNum`noffline disk" | Set-Content $dpScript -Encoding ascii
$r = & diskpart /s $dpScript 2>&1
Remove-Item $dpScript -Force
Write-Host "  Done"

# Step 2: Open disk
Write-Host "[2/4] Opening disk..."
$handle = [DiskIO]::CreateFileW($disk,
    [DiskIO]::GENERIC_READ -bor [DiskIO]::GENERIC_WRITE,
    [DiskIO]::FILE_SHARE_RW, [IntPtr]::Zero,
    [DiskIO]::OPEN_EXISTING, 0, [IntPtr]::Zero)

if ($handle.IsInvalid) {
    $err = [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()
    Write-Host "  ERROR: Cannot open disk (error $err)"
    $dpScript = [System.IO.Path]::GetTempFileName()
    "select disk $diskNum`nonline disk" | Set-Content $dpScript -Encoding ascii
    & diskpart /s $dpScript 2>&1 | Out-Null
    Remove-Item $dpScript -Force
    exit 1
}

if (-not [DiskIO]::SetFilePointerEx($handle, $partOffset, [IntPtr]::Zero, 0)) {
    $err = [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()
    Write-Host "  ERROR: Seek failed (error $err)"
    $handle.Close()
    exit 1
}
Write-Host "  Disk open, seeked to partition 38"

# Step 3: Write
Write-Host "[3/4] Writing $([math]::Round($ext4Size / 1GB, 2)) GB..."
Write-Host ""

$srcStream = [System.IO.File]::OpenRead($img)
$srcStream.Seek($ext4Offset, [System.IO.SeekOrigin]::Begin) | Out-Null

$totalChunks = [math]::Ceiling($ext4Size / $chunkSize)
$totalWritten = [long]0
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$buffer = New-Object byte[] $chunkSize

try {
    for ($i = 0; $i -lt $totalChunks; $i++) {
        [long]$remaining = $ext4Size - $totalWritten
        [long]$toRead = if ($chunkSize -lt $remaining) { $chunkSize } else { $remaining }

        $bytesRead = $srcStream.Read($buffer, 0, $toRead)
        if ($bytesRead -eq 0) {
            Write-Host "  WARNING: End of source at chunk $i"
            break
        }

        # Sector-align
        $writeSize = $bytesRead
        if ($writeSize % 512 -ne 0) {
            $writeSize = $writeSize + (512 - ($writeSize % 512))
            for ($p = $bytesRead; $p -lt $writeSize; $p++) { $buffer[$p] = 0 }
        }

        $written = [uint32]0
        $writeData = $buffer
        if ($writeSize -lt $chunkSize) {
            $writeData = New-Object byte[] $writeSize
            [Array]::Copy($buffer, $writeData, $writeSize)
        }

        $ok = [DiskIO]::WriteFile($handle, $writeData, [uint32]$writeSize, [ref]$written, [IntPtr]::Zero)
        if (-not $ok) {
            $err = [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()
            Write-Host "`n  ERROR at chunk $i : Win32 error $err"
            Write-Host "  Wrote $totalWritten bytes before failure"
            break
        }

        $totalWritten += $written

        if ((($i + 1) % 100 -eq 0) -or ($i -eq $totalChunks - 1)) {
            $elapsed = $sw.Elapsed.TotalSeconds
            $speed = if ($elapsed -gt 0) { $totalWritten / $elapsed / 1MB } else { 0 }
            $pct = if (($totalWritten / $ext4Size * 100) -lt 100) { $totalWritten / $ext4Size * 100 } else { 100 }
            $eta = if ($speed -gt 0) { ($ext4Size - $totalWritten) / ($speed * 1MB) } else { 0 }
            Write-Host ("  [{0,5:F1}%] {1:F2} / {2:F2} GB  ({3:F1} MB/s, ETA {4:F0}s)" -f $pct, ($totalWritten/1GB), ($ext4Size/1GB), $speed, [math]::Max(0,$eta))
        }
    }
} finally {
    $handle.Close()
    $srcStream.Close()
}

# Step 4: Bring disk online
Write-Host ""
Write-Host "[4/4] Bringing disk back online..."
$dpScript = [System.IO.Path]::GetTempFileName()
"select disk $diskNum`nonline disk" | Set-Content $dpScript -Encoding ascii
& diskpart /s $dpScript 2>&1 | Out-Null
Remove-Item $dpScript -Force
Write-Host "  Done"

$elapsed = $sw.Elapsed.TotalSeconds
$speed = if ($elapsed -gt 0) { $totalWritten / $elapsed / 1MB } else { 0 }

if ($totalWritten -ge $ext4Size) {
    Write-Host ""
    Write-Host "SUCCESS! Wrote $totalWritten bytes in $([math]::Round($elapsed,1))s ($([math]::Round($speed,1)) MB/s)"
    Write-Host ""
    Write-Host "After booting Manjaro: sudo resize2fs /dev/mmcblk0p38"
} else {
    Write-Host ""
    Write-Host "INCOMPLETE: $totalWritten / $ext4Size bytes"
    exit 1
}

Write-Host ""
Write-Host "Done. Window will close in 10 seconds..."
Start-Sleep -Seconds 10

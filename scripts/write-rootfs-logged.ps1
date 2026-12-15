# Wrapper: runs write-rootfs.ps1 and logs output
$logFile = "C:\Users\USER\Desktop\LumiaLinux\scripts\write-log.txt"
try {
    & "C:\Users\USER\Desktop\LumiaLinux\scripts\write-rootfs.ps1" *>&1 | Tee-Object -FilePath $logFile
} catch {
    $_ | Out-File -FilePath $logFile -Append
    Write-Host "ERROR: $_"
}
Write-Host "`nLog saved to $logFile"
Write-Host "Closing in 10 seconds..."
Start-Sleep -Seconds 10

$WshShell = New-Object -ComObject WScript.Shell
$DesktopPath = [Environment]::GetFolderPath('Desktop')
$ShortcutPath = Join-Path -Path $DesktopPath -ChildPath 'Video Recording Joiner.lnk'
$TargetPath = 'c:\Users\a4991\vedio处理\VideoRecordingJoiner\start.bat'
$WorkingDir = 'c:\Users\a4991\vedio处理\VideoRecordingJoiner'

$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $TargetPath
$Shortcut.WorkingDirectory = $WorkingDir
$Shortcut.Description = 'Video Recording Joiner'
$Shortcut.Save()

Write-Host 'Shortcut created successfully on desktop!' -ForegroundColor Green
Write-Host "Shortcut path: $ShortcutPath" -ForegroundColor Cyan
Write-Host "Target path: $TargetPath" -ForegroundColor Cyan

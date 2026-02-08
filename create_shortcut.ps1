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

Write-Host '快捷方式已成功创建到桌面！' -ForegroundColor Green
Write-Host "快捷方式路径: $ShortcutPath" -ForegroundColor Cyan
Write-Host "目标路径: $TargetPath" -ForegroundColor Cyan

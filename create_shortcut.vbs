Set WshShell = CreateObject("WScript.Shell")
DesktopPath = WshShell.SpecialFolders("Desktop")
Set Shortcut = WshShell.CreateShortcut(DesktopPath & "\Video Recording Joiner.lnk")
Shortcut.TargetPath = "c:\Users\a4991\vedio处理\VideoRecordingJoiner\start.bat"
Shortcut.WorkingDirectory = "c:\Users\a4991\vedio处理\VideoRecordingJoiner"
Shortcut.Description = "Video Recording Joiner"
Shortcut.Save()
MsgBox "快捷方式已创建到桌面", vbInformation, "成功"

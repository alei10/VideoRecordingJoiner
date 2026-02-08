Set WshShell = CreateObject("WScript.Shell")
DesktopPath = WshShell.SpecialFolders("Desktop")
Set Shortcut = WshShell.CreateShortcut(DesktopPath & "\Video Recording Joiner.lnk")
Shortcut.TargetPath = "pythonw.exe"
Shortcut.Arguments = "c:\Users\a4991\vedio处理\VideoRecordingJoiner\start.py"
Shortcut.WorkingDirectory = "c:\Users\a4991\vedio处理\VideoRecordingJoiner"
Shortcut.Description = "Video Recording Joiner"
Shortcut.IconLocation = "pythonw.exe"
Shortcut.Save()
MsgBox "快捷方式已创建到桌面，双击即可启动应用程序", vbInformation, "成功"

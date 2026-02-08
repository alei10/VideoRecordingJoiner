Set WshShell = CreateObject("WScript.Shell")
DesktopPath = WshShell.SpecialFolders("Desktop")
Set Shortcut = WshShell.CreateShortcut(DesktopPath & "\Video Recording Joiner.lnk")
Shortcut.TargetPath = "pythonw.exe"
Shortcut.Arguments = "c:\Users\a4991\vedio处理\VideoRecordingJoiner\start.py"
Shortcut.WorkingDirectory = "c:\Users\a4991\vedio处理\VideoRecordingJoiner"
Shortcut.Description = "Video Recording Joiner"
Shortcut.Save
MsgBox "Shortcut created on desktop. Double-click to start the application.", vbInformation, "Success"

Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
currentDir = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = currentDir
WScript.Sleep 1000
WshShell.Run """C:\Users\Monish\AppData\Local\Microsoft\WindowsApps\pythonw.exe"" island.py", 0, False

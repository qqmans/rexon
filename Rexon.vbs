Dim shell, fso, root
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = root
pythonw = root & "\.venv\Scripts\pythonw.exe"
mainpy = root & "\main.py"
If Not fso.FileExists(pythonw) Then
    MsgBox "Не найден " & pythonw, vbCritical, "Rexon"
    WScript.Quit 1
End If
shell.Run """" & pythonw & """ """ & mainpy & """", 0, False
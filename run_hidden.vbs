Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
' Użyj katalogu, w którym znajduje się ten skrypt (przenośność)
WshShell.CurrentDirectory = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.Run "cmd /c run.bat hidden", 0, False

' Poczekaj 5 sekund na uruchomienie Streamlit, a następnie otwórz przeglądarkę
WScript.Sleep 5000
WshShell.Run "http://localhost:8501", 1, False

Set WshShell = Nothing

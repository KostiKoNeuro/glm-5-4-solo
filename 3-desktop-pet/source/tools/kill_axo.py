"""Stop every running Axo instance (python Axo.pyw / Axo.exe), never this script's own process."""
import os, subprocess, sys

ps = ("Get-CimInstance Win32_Process | Where-Object { (($_.Name -like 'python*' -and "
      "$_.CommandLine -like '*A' + 'xo.pyw*') -or $_.Name -eq 'A' + 'xo.exe') -and "
      "$_.ProcessId -ne " + str(os.getpid()) + " } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)

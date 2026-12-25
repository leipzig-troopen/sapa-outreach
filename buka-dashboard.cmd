@echo off
rem Klik dua kali untuk membuka dasbor. Tutup jendela ini untuk mematikannya.
title Sapa Outreach
cd /d "%~dp0engine"
if not exist ".venv\Scripts\sellbird.exe" (
  echo Belum terpasang. Ikuti bagian "Menjalankan" di README.md.
  pause
  exit /b 1
)
rem Browser dibuka beberapa detik kemudian, setelah server siap.
start "" /b powershell -NoProfile -Command "Start-Sleep 5; $t = (& .venv\Scripts\sellbird.exe dashboard --url | Select-String -Pattern 'http://\S+').Matches[0].Value; Start-Process $t"
.venv\Scripts\sellbird.exe dashboard
pause

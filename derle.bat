@echo off
rem Oyunlik.exe derleme: yalnizca Windows'ta, Python yuklu bir makinede calistirilir
pip install pyinstaller pillow
if exist logo.ico (
  pyinstaller --onefile --noconsole --name Oyunlik --icon=logo.ico launcher.pyw
) else (
  pyinstaller --onefile --noconsole --name Oyunlik launcher.pyw
)
echo Sonuc: dist\Oyunlik.exe
pause

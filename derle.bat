@echo off
rem Oyunlik.exe derleme: yalnizca Windows'ta, Python yuklu bir makinede calistirilir
pip install pyinstaller pillow
if exist logo.ico (
  pyinstaller --onefile --noconsole --name Oyunlik --icon=logo.ico Gamelib.pyw
) else (
  pyinstaller --onefile --noconsole --name Oyunlik Gamelib.pyw
)
echo Sonuc: dist\Oyunlik.exe
pause

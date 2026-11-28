@echo off
where dotnet >nul 2>nul
if errorlevel 1 (
    echo .NET 8 SDK bulunamadi.
    echo once kurun: https://dotnet.microsoft.com/download/dotnet/8.0
    pause
    exit /b 1
)
cd /d "%~dp0Oyunlik"
echo Tek dosya exe olusturuluyor (ilk seferde birkac dakika surebilir)...
dotnet publish -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true
if errorlevel 1 (
    echo.
    echo Yayinlama basarisiz oldu, yukaridaki hatayi kontrol et.
    pause
    exit /b 1
)
echo.
echo Bitti! Exe: bin\Release\net8.0\win-x64\publish\Oyunlik.exe
start "" explorer "bin\Release\net8.0\win-x64\publish"

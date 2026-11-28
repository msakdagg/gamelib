@echo off
where dotnet >nul 2>nul
if errorlevel 1 (
    echo .NET 8 SDK bulunamadi.
    echo once kurun: https://dotnet.microsoft.com/download/dotnet/8.0
    pause
    exit /b 1
)
cd /d "%~dp0Oyunlik"
dotnet run
if errorlevel 1 pause

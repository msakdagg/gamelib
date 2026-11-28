using System;
using System.IO;
using System.Runtime.InteropServices;

namespace Oyunlik.Services;

public static class StartupLog
{
    private static readonly object Lock = new();

    public static string LogPath { get; } = Path.Combine(
        OperatingSystem.IsWindows()
            ? Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData)
            : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "OyunlikNet", "hata.log");

    public static void Info(string message)
    {
        try
        {
            lock (Lock)
                File.AppendAllText(LogPath, $"{DateTime.Now:HH:mm:ss.fff}  {message}\n");
        }
        catch (Exception)
        {
        }
    }

    public static void Error(string stage, Exception ex)
    {
        Info($"HATA [{stage}]: {ex.GetType().Name}: {ex.Message}\n{ex.StackTrace}");
        ShowBox($"{stage}\n\n{ex.GetType().Name}: {ex.Message}\n\nLog: {LogPath}");
    }

    public static void ShowBox(string text)
    {
        if (!OperatingSystem.IsWindows()) return;
        try
        {
            MessageBoxW(IntPtr.Zero, text, "Oyunlik", 0x10);
        }
        catch (Exception)
        {
        }
    }

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int MessageBoxW(IntPtr hWnd, string text, string caption, uint type);
}

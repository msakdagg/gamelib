using Avalonia;
using Oyunlik.Services;
using System;

namespace Oyunlik;

internal static class Program
{
    [STAThread]
    public static void Main(string[] args)
    {
        StartupLog.Info("=== Oyunlik basladi ===");
        try
        {
            BuildAvaloniaApp().StartWithClassicDesktopLifetime(args);
            StartupLog.Info("Mesaj dongusu kapandi, normal cikis");
        }
        catch (Exception ex)
        {
            StartupLog.Error("Baslangic", ex);
            throw;
        }
    }

    public static AppBuilder BuildAvaloniaApp() => AppBuilder.Configure<App>()
        .UsePlatformDetect()
        .LogToTrace();
}

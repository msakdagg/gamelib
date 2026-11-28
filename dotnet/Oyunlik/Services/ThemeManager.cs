using Avalonia;
using Avalonia.Media;

namespace Oyunlik.Services;

public static class ThemeManager
{
    public static void ApplyAccent(string hex)
    {
        var app = Application.Current;
        if (app is null) return;
        try
        {
            var color = Color.Parse(hex);
            app.Resources["AccentBrush"] = new SolidColorBrush(color);
            app.Resources["AccentSoftBrush"] = new SolidColorBrush(Color.FromArgb(51, color.R, color.G, color.B));
        }
        catch (System.FormatException)
        {
        }
    }
}

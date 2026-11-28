using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Markup.Xaml;
using Oyunlik.Services;
using Oyunlik.ViewModels;
using Oyunlik.Views;

namespace Oyunlik;

public class App : Application
{
    public override void Initialize()
    {
        AvaloniaXamlLoader.Load(this);
    }

    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            var dataStore = new DataStore();
            var settings = dataStore.LoadSettings();
            var library = new GameLibraryService(dataStore);
            var covers = new CoverArtService(dataStore);
            var tracker = new PlaytimeTracker(dataStore);
            var updates = new UpdateService(settings, dataStore);

            var main = new MainViewModel(library, covers, tracker, updates, settings, dataStore);
            desktop.MainWindow = new MainWindow { DataContext = main };
        }

        base.OnFrameworkInitializationCompleted();
    }
}

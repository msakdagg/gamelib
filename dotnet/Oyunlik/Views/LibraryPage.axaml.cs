using System.Linq;
using Avalonia.Controls;
using Avalonia.Platform.Storage;
using Oyunlik.ViewModels;

namespace Oyunlik.Views;

public partial class LibraryPage : UserControl
{
    public LibraryPage()
    {
        InitializeComponent();
        AddGameButton.Click += async (_, _) => await AddGameAsync();
    }

    private async System.Threading.Tasks.Task AddGameAsync()
    {
        var top = TopLevel.GetTopLevel(this);
        var vm = DataContext as LibraryViewModel;
        if (top is null || vm is null) return;
        var files = await top.StorageProvider.OpenFilePickerAsync(new FilePickerOpenOptions
        {
            Title = "Oyun veya başlatıcı seç",
            AllowMultiple = true,
            FileTypeFilter =
            [
                new FilePickerFileType("Programlar")
                {
                    Patterns = ["*.exe", "*.lnk", "*.url"],
                },
            ],
        });
        if (files.Count == 0) return;
        vm.AddManual(files.Select(f => f.Path.LocalPath).ToArray());
    }
}

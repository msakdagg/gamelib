using CommunityToolkit.Mvvm.ComponentModel;

namespace Oyunlik.ViewModels;

public partial class PlaceholderViewModel : ViewModelBase
{
    public PlaceholderViewModel(string title, string message)
    {
        Title = title;
        Message = message;
    }

    public string Title { get; }
    public string Message { get; }
}

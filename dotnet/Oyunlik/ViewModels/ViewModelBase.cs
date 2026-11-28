using CommunityToolkit.Mvvm.ComponentModel;

namespace Oyunlik.ViewModels;

public abstract class ViewModelBase : ObservableObject
{
    public virtual void OnNavigatedTo() { }
    public virtual void OnNavigatedFrom() { }
}

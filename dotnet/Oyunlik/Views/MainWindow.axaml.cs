using System;
using Avalonia.Animation;
using Avalonia.Controls;

namespace Oyunlik.Views;

public partial class MainWindow : Window
{
    public MainWindow()
    {
        InitializeComponent();
        Pages.PageTransition = new CrossFade(TimeSpan.FromMilliseconds(220));
        DataContextChanged += (_, _) =>
        {
            if (DataContext is ViewModels.MainViewModel vm)
            {
                vm.SelectKey(vm.NavItems[0].Key);
            }
        };
    }
}

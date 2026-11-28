using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public enum PageKey
{
    Home,
    Library,
    Profile,
    Downloads,
    Store,
    Settings,
    GameDetail,
}

public partial class NavItem : ObservableObject
{
    public NavItem(PageKey key, string icon, string label)
    {
        Key = key;
        Icon = icon;
        Label = label;
    }

    public PageKey Key { get; }
    public string Icon { get; }
    public string Label { get; }

    [ObservableProperty]
    private bool _isSelected;
}

public partial class MainViewModel : ViewModelBase
{
    private readonly GameLibraryService _library;
    private readonly LaunchService _launch;
    private readonly PlaytimeTracker _tracker;
    private bool _navigating;

    public MainViewModel(GameLibraryService library, CoverArtService covers, PlaytimeTracker tracker,
        UpdateService updates, AppSettings settings, DataStore store)
    {
        _library = library;
        _tracker = tracker;
        _launch = new LaunchService();

        Home = new HomeViewModel(library, covers, _launch, tracker, () => settings.FetchCovers);
        Library = new LibraryViewModel(library, covers, _launch, tracker, () => settings.FetchCovers);
        Profile = new ProfileViewModel(library, covers, store, store.LoadProfile(), () => settings.FetchCovers);
        Settings = new SettingsViewModel(settings, store, library, updates);

        NavItems =
        [
            new NavItem(PageKey.Home, "\u2302", "Ana Sayfa"),
            new NavItem(PageKey.Library, "\u25A6", "Kütüphane"),
            new NavItem(PageKey.Profile, "\u263A", "Profil"),
            new NavItem(PageKey.Downloads, "\u21E3", "İndirmeler"),
            new NavItem(PageKey.Store, "\u25C8", "Mağaza"),
            new NavItem(PageKey.Settings, "\u2699", "Ayarlar"),
        ];

        Settings.AccentChanged += hex => ThemeManager.ApplyAccent(hex);
        ThemeManager.ApplyAccent(settings.Accent);

        Home.SetPlayerName(Profile.Name);
        Profile.NameChanged += name => Home.SetPlayerName(name);

        Home.PlayRequested += game => Library.Launch(game);
        Home.OpenGameRequested += OpenGame;
        Home.GoLibraryRequested += () => SelectKey(PageKey.Library);
        Library.OpenGameRequested += OpenGame;

        _library.GamesChanged += () =>
        {
            Home.Refresh();
            Library.ApplyFilter();
        };

        _ = InitialLoadAsync();
        tracker.Start(() => _library.Games);
        tracker.Ticked += () => _library.Save();
    }

    public HomeViewModel Home { get; }
    public LibraryViewModel Library { get; }
    public ProfileViewModel Profile { get; }
    public SettingsViewModel Settings { get; }
    public GameDetailViewModel? Detail { get; private set; }

    public IReadOnlyList<NavItem> NavItems { get; }

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(SidebarWidth), nameof(Chevron))]
    private bool _sidebarExpanded = true;

    public double SidebarWidth => SidebarExpanded ? 236 : 72;

    public string Chevron => SidebarExpanded ? "\u2039" : "\u203A";

    [ObservableProperty]
    private NavItem? _selectedNav;

    partial void OnSelectedNavChanged(NavItem? value)
    {
        if (value is not null && !_navigating)
            SelectKey(value.Key);
    }

    [ObservableProperty]
    private ViewModelBase? _currentPage;

    [ObservableProperty]
    private string _searchText = "";

    partial void OnSearchTextChanged(string value)
    {
        Library.SearchText = value;
    }

    [RelayCommand]
    private void ToggleSidebar() => SidebarExpanded = !SidebarExpanded;

    [RelayCommand]
    private void SelectLibrary() => SelectKey(PageKey.Library);

    [RelayCommand]
    private void Rescan() => _ = _library.RescanAsync();

    private void Highlight(PageKey key)
    {
        foreach (var nav in NavItems)
            nav.IsSelected = nav.Key == key;
    }

    public void SelectKey(PageKey key)
    {
        _navigating = true;
        try
        {
            Highlight(key);
            SelectedNav = NavItems.FirstOrDefault(n => n.Key == key);
            CurrentPage = key switch
            {
                PageKey.Home => Home,
                PageKey.Library => Library,
                PageKey.Profile => Profile,
                PageKey.Downloads => new PlaceholderViewModel("İndirmeler",
                    "Bu bölüm rework yol haritasında. Şimdilik tüm oyunların yüklü sayılır."),
                PageKey.Store => new PlaceholderViewModel("Mağaza",
                    "Mağaza entegrasyonu yol haritasında. Şimdilik kütüphanendeki oyunları kullan."),
                PageKey.GameDetail => (ViewModelBase?)Detail ?? Library,
                _ => Settings,
            };
            CurrentPage?.OnNavigatedTo();
        }
        finally
        {
            _navigating = false;
        }
    }

    public void OpenGame(GameViewModel game)
    {
        Detail = new GameDetailViewModel(game, _library, _launch, _tracker);
        Detail.GoBackRequested += () => SelectKey(PageKey.Library);
        SelectKey(PageKey.GameDetail);
    }

    private async Task InitialLoadAsync()
    {
        _library.Load();
        Home.Refresh();
        Library.ApplyFilter();
        await _library.RescanAsync();
    }
}

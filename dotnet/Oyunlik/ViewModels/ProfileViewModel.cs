using System;
using System.Collections.Generic;
using System.Linq;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public partial class ProfileViewModel : ViewModelBase
{
    private readonly GameLibraryService _library;
    private readonly CoverArtService _covers;
    private readonly DataStore _store;
    private readonly Profile _profile;
    private readonly Func<bool> _fetchEnabled;

    public ProfileViewModel(GameLibraryService library, CoverArtService covers, DataStore store,
        Profile profile, Func<bool> fetchEnabled)
    {
        _library = library;
        _covers = covers;
        _store = store;
        _profile = profile;
        _fetchEnabled = fetchEnabled;
        _name = profile.Name;
        _bio = profile.Bio;
        library.GamesChanged += () => Refresh();
    }

    public string Initial => string.IsNullOrWhiteSpace(Name) ? "O" : Name.Trim().Substring(0, 1).ToUpperInvariant();

    [ObservableProperty]
    private string _name;

    [ObservableProperty]
    private string _bio;

    [ObservableProperty]
    private string _statsText = "0 oyun · 0 sa";

    [ObservableProperty]
    private string _mostPlayedText = "Henüz yok";

    [ObservableProperty]
    private string _lastPlayedText = "Henüz yok";

    [ObservableProperty]
    private string _favoriteCountText = "0 favori";

    [ObservableProperty]
    private List<GameViewModel> _topGames = [];

    [ObservableProperty]
    private List<Game> _showcaseChoices = [];

    [ObservableProperty]
    private Game? _selectedShowcase;

    [ObservableProperty]
    private GameViewModel? _showcase;

    public event Action<string>? NameChanged;

    partial void OnNameChanged(string value)
    {
        OnPropertyChanged(nameof(Initial));
    }

    partial void OnBioChanged(string value)
    {
        OnPropertyChanged(nameof(Initial));
    }

    [RelayCommand]
    private void Save()
    {
        _profile.Name = string.IsNullOrWhiteSpace(Name) ? "Oyuncu" : Name.Trim();
        _profile.Bio = Bio?.Trim() ?? "";
        if (SelectedShowcase is not null)
            _profile.ShowcaseGameId = SelectedShowcase.Id;
        _store.SaveProfile(_profile);
        NameChanged?.Invoke(_profile.Name);
        Refresh();
    }

    [RelayCommand]
    private void ClearShowcase()
    {
        _profile.ShowcaseGameId = null;
        SelectedShowcase = null;
        _store.SaveProfile(_profile);
        Refresh();
    }

    public override void OnNavigatedTo() => Refresh();

    public void Refresh()
    {
        var games = _library.Games;
        var totalHours = games.Sum(g => g.TotalSeconds) / 3600;
        StatsText = $"{games.Count} oyun · {totalHours} sa oynanış";

        var most = games.OrderByDescending(g => g.TotalSeconds).FirstOrDefault();
        MostPlayedText = most is null ? "Henüz yok"
            : $"{most.Name} · {most.TotalSeconds / 3600} sa";

        var last = games.Where(g => g.LastPlayedUnix is not null)
            .OrderByDescending(g => g.LastPlayedUnix).FirstOrDefault();
        LastPlayedText = last?.Name ?? "Henüz hiç oynanmadı";

        FavoriteCountText = $"{games.Count(g => g.Favorite)} favori";

        TopGames = games.OrderByDescending(g => g.TotalSeconds).Take(6)
            .Select(g => new GameViewModel(g, _covers, _fetchEnabled(),
                play: null, open: null)).ToList();

        ShowcaseChoices = games.OrderBy(g => g.Name, StringComparer.CurrentCultureIgnoreCase).ToList();
        var showcaseGame = games.FirstOrDefault(g => g.Id == _profile.ShowcaseGameId);
        if (SelectedShowcase?.Id != showcaseGame?.Id)
            SelectedShowcase = showcaseGame;
        Showcase = showcaseGame is null
            ? null
            : new GameViewModel(showcaseGame, _covers, _fetchEnabled(), play: null, open: null);
        _ = Showcase?.LoadHeroAsync();
    }
}

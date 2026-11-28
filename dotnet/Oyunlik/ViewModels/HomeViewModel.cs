using System;
using System.Collections.Generic;
using System.Linq;
using CommunityToolkit.Mvvm.ComponentModel;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public partial class HomeViewModel : ViewModelBase
{
    private readonly GameLibraryService _library;
    private readonly CoverArtService _covers;
    private readonly Func<bool> _fetchEnabled;

    public HomeViewModel(GameLibraryService library, CoverArtService covers, LaunchService launch,
        PlaytimeTracker tracker, Func<bool> fetchEnabled)
    {
        _library = library;
        _covers = covers;
        _fetchEnabled = fetchEnabled;
        library.GamesChanged += () => Refresh();
    }

    public string WelcomeText
    {
        get
        {
            var hour = DateTime.Now.Hour;
            var part = hour switch
            {
                < 6 => "İyi geceler",
                < 12 => "Günaydın",
                < 18 => "İyi günler",
                _ => "İyi akşamlar",
            };
            return part + ", oyuncu";
        }
    }

    [ObservableProperty]
    private GameViewModel? _featured;

    [ObservableProperty]
    private List<GameViewModel> _recent = [];

    [ObservableProperty]
    private string _statsText = "0 oyun · 0 sa";

    [ObservableProperty]
    private bool _hasGames;

    public event Action<GameViewModel>? PlayRequested;
    public event Action<GameViewModel>? OpenGameRequested;
    public event Action? GoLibraryRequested;

    public void Refresh()
    {
        var games = _library.Games;
        OnPropertyChanged(nameof(WelcomeText));

        var featuredGame = games
            .Where(g => g.LastPlayedUnix is not null)
            .OrderByDescending(g => g.LastPlayedUnix)
            .FirstOrDefault() ?? games.FirstOrDefault();
        Featured = featuredGame is null
            ? null
            : new GameViewModel(featuredGame, _covers, _fetchEnabled(),
                g => PlayRequested?.Invoke(g), g => OpenGameRequested?.Invoke(g));
        _ = Featured?.LoadHeroAsync();

        Recent = games.Where(g => g.LastPlayedUnix is not null)
            .OrderByDescending(g => g.LastPlayedUnix).Take(6)
            .Select(g => new GameViewModel(g, _covers, _fetchEnabled(),
                g => PlayRequested?.Invoke(g), g => OpenGameRequested?.Invoke(g))).ToList();

        var totalHours = games.Sum(g => g.TotalSeconds) / 3600;
        StatsText = $"{games.Count} oyun · {totalHours} sa oynanış";
        HasGames = games.Count > 0;
        OnPropertyChanged(nameof(HasGames));
    }

    public void PlayFeatured()
    {
        if (Featured is not null)
            PlayRequested?.Invoke(Featured);
    }

    public void OpenFeatured()
    {
        if (Featured is not null)
            OpenGameRequested?.Invoke(Featured);
    }

    public void GoLibrary() => GoLibraryRequested?.Invoke();
}

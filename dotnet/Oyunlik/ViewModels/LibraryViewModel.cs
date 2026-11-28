using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using CommunityToolkit.Mvvm.ComponentModel;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public partial class LibraryViewModel : ViewModelBase
{
    private readonly GameLibraryService _library;
    private readonly CoverArtService _covers;
    private readonly LaunchService _launch;
    private readonly PlaytimeTracker _tracker;
    private readonly Func<bool> _fetchEnabled;

    public LibraryViewModel(GameLibraryService library, CoverArtService covers, LaunchService launch,
        PlaytimeTracker tracker, Func<bool> fetchEnabled)
    {
        _library = library;
        _covers = covers;
        _launch = launch;
        _tracker = tracker;
        _fetchEnabled = fetchEnabled;
        Categories = ["Tümü", "Favoriler", "Son oynanan"];
        Sorts = ["A-Z", "Z-A", "Son oynanan", "En çok oynanan", "En az oynanan", "Platform"];
        _selectedSort = Sorts[0];
        _selectedCategory = Categories[0];
        library.GamesChanged += () => ApplyFilter();
    }

    public IReadOnlyList<string> Categories { get; }
    public IReadOnlyList<string> Sorts { get; }

    [ObservableProperty]
    private string _searchText = "";

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(IsList))]
    private bool _isGrid = true;

    public bool IsList => !IsGrid;

    [ObservableProperty]
    private string _selectedCategory;

    [ObservableProperty]
    private string _selectedSort;

    [ObservableProperty]
    private string _statusText = "Taranıyor…";

    public event Action<GameViewModel>? OpenGameRequested;

    public List<GameViewModel> Filtered { get; private set; } = [];

    public int TotalCount => _library.Games.Count;
    public bool IsEmptyVisible => TotalCount == 0;
    public bool HasGames => TotalCount > 0;

    partial void OnSearchTextChanged(string value) => ApplyFilter();
    partial void OnSelectedCategoryChanged(string value) => ApplyFilter();
    partial void OnSelectedSortChanged(string value) => ApplyFilter();
    partial void OnIsGridChanged(bool value) { }

    public void ApplyFilter()
    {
        var query = SearchText.Trim();
        IEnumerable<Game> source = _library.Games;
        if (query.Length > 0)
            source = source.Where(g => g.Name.Contains(query, StringComparison.CurrentCultureIgnoreCase));
        source = SelectedCategory switch
        {
            "Favoriler" => source.Where(g => g.Favorite),
            "Son oynanan" => source.Where(g => g.LastPlayedUnix is not null),
            _ => source,
        };
        source = SelectedSort switch
        {
            "Z-A" => source.OrderByDescending(g => g.Name),
            "Son oynanan" => source.OrderByDescending(g => g.LastPlayedUnix ?? 0),
            "En çok oynanan" => source.OrderByDescending(g => g.TotalSeconds),
            "En az oynanan" => source.OrderBy(g => g.TotalSeconds),
            "Platform" => source.OrderBy(g => g.Source).ThenBy(g => g.Name),
            _ => source.OrderBy(g => g.Name, StringComparer.CurrentCultureIgnoreCase),
        };
        Filtered = source.Select(g => new GameViewModel(g, _covers, _fetchEnabled(),
            g => Launch(g), g => OpenDetails(g), g => ToggleFavorite(g))).ToList();
        OnPropertyChanged(nameof(Filtered));
        OnPropertyChanged(nameof(TotalCount));
        OnPropertyChanged(nameof(IsEmptyVisible));
        OnPropertyChanged(nameof(HasGames));
        StatusText = TotalCount == 0 ? "Oyun bulunamadı" : $"{TotalCount} oyun";
    }

    public void AddManual(string[] paths)
    {
        foreach (var path in paths)
            _library.AddManual(path);
        ApplyFilter();
    }

    public void ToggleFavorite(GameViewModel game)
    {
        game.IsFavorite = !game.IsFavorite;
        _library.Save();
    }

    public void Launch(GameViewModel game)
    {
        _tracker.Track(game.Game, _launch);
        _launch.Launch(game.Game);
        _library.Save();
    }

    public void OpenDetails(GameViewModel game) => OpenGameRequested?.Invoke(game);

    public void ShowFolder(GameViewModel game)
    {
        var dir = game.Game.InstallDir;
        if (dir is null || !Directory.Exists(dir)) return;
        try
        {
            Process.Start(new ProcessStartInfo { FileName = dir, UseShellExecute = true });
        }
        catch (Exception)
        {
        }
    }
}

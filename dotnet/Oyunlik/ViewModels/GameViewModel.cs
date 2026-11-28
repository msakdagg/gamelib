using System;
using System.IO;
using System.Threading.Tasks;
using Avalonia.Media;
using Avalonia.Media.Imaging;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public partial class GameViewModel : ObservableObject
{
    private readonly CoverArtService _covers;
    private readonly bool _fetchEnabled;
    private readonly Action<GameViewModel>? _play;
    private readonly Action<GameViewModel>? _open;
    private readonly Action<GameViewModel>? _favorite;

    public Game Game { get; }

    public GameViewModel(Game game, CoverArtService covers, bool fetchEnabled,
        Action<GameViewModel>? play = null, Action<GameViewModel>? open = null,
        Action<GameViewModel>? favorite = null)
    {
        Game = game;
        _covers = covers;
        _fetchEnabled = fetchEnabled;
        _play = play;
        _open = open;
        _favorite = favorite;
        _ = LoadCoverAsync();
    }

    [RelayCommand]
    private void Play() => _play?.Invoke(this);

    [RelayCommand]
    private void OpenDetails() => _open?.Invoke(this);

    [RelayCommand]
    private void ToggleFavorite() => _favorite?.Invoke(this);

    public void RefreshName() => OnPropertyChanged(nameof(Name));

    public string Id => Game.Id;
    public string Name => Game.Name;
    public string Source => Game.Source switch
    {
        GameSource.Steam => "Steam",
        GameSource.Epic => "Epic",
        GameSource.Gog => "GOG",
        GameSource.Ubisoft => "Ubisoft",
        _ => "Elle eklendi",
    };
    public bool IsSteam => Game.Source == GameSource.Steam;

    public string PlaytimeText
    {
        get
        {
            var hours = Game.TotalSeconds / 3600;
            var minutes = Game.TotalSeconds % 3600 / 60;
            return hours > 0 ? $"{hours} sa {minutes} dk" : $"{minutes} dk";
        }
    }

    public string LastPlayedText => Game.LastPlayedUnix is long t
        ? DateTimeOffset.FromUnixTimeSeconds(t).LocalDateTime.ToString("d MMM yyyy, HH:mm")
        : "Hiç oynanmadı";

    public bool IsFavorite
    {
        get => Game.Favorite;
        set
        {
            if (Game.Favorite != value)
            {
                Game.Favorite = value;
                OnPropertyChanged();
            }
        }
    }

    [ObservableProperty]
    private IImage? _coverImage;

    [ObservableProperty]
    private IImage? _heroImage;

    private async Task LoadCoverAsync()
    {
        if (_fetchEnabled && IsSteam)
            await _covers.ResolveArtAsync(Game, _fetchEnabled);
        var bytes = await _covers.GetArtAsync(Game, "cover");
        if (bytes is not null)
            CoverImage = ToImage(bytes);
    }

    public async Task LoadHeroAsync()
    {
        var bytes = await _covers.GetArtAsync(Game, "hero");
        if (bytes is not null)
            HeroImage = ToImage(bytes);
    }

    private static IImage? ToImage(byte[] bytes)
    {
        try
        {
            using var stream = new MemoryStream(bytes);
            return new Bitmap(stream);
        }
        catch (Exception)
        {
            return null;
        }
    }
}

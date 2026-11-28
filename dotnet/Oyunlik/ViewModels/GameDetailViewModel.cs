using System;
using CommunityToolkit.Mvvm.ComponentModel;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public partial class GameDetailViewModel : ViewModelBase
{
    private readonly GameLibraryService _library;
    private readonly LaunchService _launch;
    private readonly PlaytimeTracker _tracker;

    public GameDetailViewModel(GameViewModel game, GameLibraryService library,
        LaunchService launch, PlaytimeTracker tracker)
    {
        Game = game;
        _library = library;
        _launch = launch;
        _tracker = tracker;
        _ = Game.LoadHeroAsync();
    }

    public GameViewModel Game { get; }

    public string InstallDir => Game.Game.InstallDir ?? "—";
    public string Version => Game.Game.Version ?? "Bilinmiyor";
    public bool CanLaunch => Game.IsSteam || !string.IsNullOrEmpty(Game.Game.LaunchPath);

    [ObservableProperty]
    private string _runningText = "";

    public event Action? GoBackRequested;

    public void Back() => GoBackRequested?.Invoke();

    public void Play()
    {
        _tracker.Track(Game.Game, _launch);
        if (_launch.Launch(Game.Game))
        {
            _library.Save();
            RunningText = "Çalışıyor…";
        }
        else
        {
            RunningText = "Başlatılamadı";
        }
    }

    public void ToggleFavorite()
    {
        Game.IsFavorite = !Game.IsFavorite;
        _library.Save();
    }

    public void OpenFolder()
    {
        var dir = Game.Game.InstallDir;
        if (dir is null) return;
        try
        {
            System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo
            {
                FileName = dir,
                UseShellExecute = true,
            });
        }
        catch (Exception)
        {
        }
    }
}

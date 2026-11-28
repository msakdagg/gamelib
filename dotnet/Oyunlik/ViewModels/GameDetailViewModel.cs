using System;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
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
    public string LaunchPath => Game.Game.LaunchPath ?? Game.Game.InstallDir ?? "—";
    public string Version => Game.Game.Version ?? "Bilinmiyor";
    public bool CanLaunch => Game.IsSteam || !string.IsNullOrEmpty(Game.Game.LaunchPath);
    public bool IsManual => Game.Game.Source == GameSource.Manual;

    [ObservableProperty]
    private string _runningText = "";

    [ObservableProperty]
    private bool _isEditing;

    [ObservableProperty]
    private string _editName = "";

    [ObservableProperty]
    private string _editDir = "";

    public event Action? GoBackRequested;

    [RelayCommand]
    private void Back() => GoBackRequested?.Invoke();

    [RelayCommand]
    private void Play()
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

    [RelayCommand]
    private void ToggleFavorite()
    {
        Game.IsFavorite = !Game.IsFavorite;
        _library.Save();
    }

    [RelayCommand]
    private void OpenFolder()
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

    [RelayCommand]
    private void StartEdit()
    {
        EditName = Game.Game.Name;
        EditDir = Game.Game.InstallDir ?? "";
        IsEditing = true;
    }

    [RelayCommand]
    private void CancelEdit() => IsEditing = false;

    [RelayCommand]
    private void SaveEdit()
    {
        var name = EditName.Trim();
        if (name.Length == 0) return;
        Game.Game.Name = name;
        Game.Game.InstallDir = string.IsNullOrWhiteSpace(EditDir) ? null : EditDir.Trim();
        if (IsManual && string.Equals(Game.Game.LaunchPath, Game.Game.InstallDir, StringComparison.OrdinalIgnoreCase))
            Game.Game.LaunchPath = Game.Game.InstallDir;
        _library.SaveAndNotify();
        Game.RefreshName();
        OnPropertyChanged(nameof(InstallDir));
        OnPropertyChanged(nameof(LaunchPath));
        IsEditing = false;
        RunningText = "Kaydedildi";
    }
}

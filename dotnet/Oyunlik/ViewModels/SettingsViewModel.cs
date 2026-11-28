using System;
using System.Collections.ObjectModel;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Oyunlik.Models;
using Oyunlik.Services;

namespace Oyunlik.ViewModels;

public partial class SettingsViewModel : ViewModelBase
{
    private readonly AppSettings _settings;
    private readonly DataStore _store;
    private readonly GameLibraryService _library;
    private readonly UpdateService _updates;
    private string? _pendingPath;

    public SettingsViewModel(AppSettings settings, DataStore store, GameLibraryService library, UpdateService updates)
    {
        _settings = settings;
        _store = store;
        _library = library;
        _updates = updates;
        _githubRepo = settings.GithubRepo;
        _trackPlaytime = settings.TrackPlaytime;
        _fetchCovers = settings.FetchCovers;
        Accents =
        [
            new AccentOption("Mor", "#7C5CFF"),
            new AccentOption("Camgöbeği", "#22D3EE"),
            new AccentOption("Nehir", "#38BDF8"),
            new AccentOption("Yeşil", "#34D399"),
            new AccentOption("Kavuniçi", "#FB7185"),
            new AccentOption("Kehribar", "#F59E0B"),
        ];
        _selectedAccent = Accents[0];
        _hasOldBackup = updates.HasOldBackup;
    }

    public sealed record AccentOption(string Name, string Hex);

    public ObservableCollection<AccentOption> Accents { get; }

    [ObservableProperty]
    private AccentOption _selectedAccent;

    [ObservableProperty]
    private string _githubRepo;

    [ObservableProperty]
    private bool _trackPlaytime;

    [ObservableProperty]
    private bool _fetchCovers;

    [ObservableProperty]
    private string _updateStatus = $"Yüklü sürüm {UpdateService.AppVersion}";

    [ObservableProperty]
    private bool _updateBusy;

    [ObservableProperty]
    private bool _hasPendingUpdate;

    [ObservableProperty]
    private bool _hasOldBackup;

    public event Action<string>? AccentChanged;

    partial void OnSelectedAccentChanged(AccentOption value)
    {
        if (value is null) return;
        _settings.Accent = value.Hex;
        _store.SaveSettings(_settings);
        AccentChanged?.Invoke(value.Hex);
    }

    partial void OnGithubRepoChanged(string value)
    {
        _settings.GithubRepo = value.Trim();
        _store.SaveSettings(_settings);
    }

    partial void OnTrackPlaytimeChanged(bool value)
    {
        _settings.TrackPlaytime = value;
        _store.SaveSettings(_settings);
    }

    partial void OnFetchCoversChanged(bool value)
    {
        _settings.FetchCovers = value;
        _store.SaveSettings(_settings);
    }

    [RelayCommand]
    private void SelectAccent(AccentOption option) => SelectedAccent = option;

    [RelayCommand]
    private async Task CheckUpdatesAsync()
    {
        UpdateBusy = true;
        HasPendingUpdate = false;
        UpdateStatus = "Sürüm kontrol ediliyor…";
        try
        {
            var info = await _updates.CheckAsync();
            if (info is null)
            {
                UpdateStatus = "Güncel sürümü kullanıyorsun.";
            }
            else
            {
                UpdateStatus = $"Sürüm {info.Tag} indiriliyor…";
                _pendingPath = await _updates.DownloadAsync(info);
                HasPendingUpdate = true;
                UpdateStatus = $"Sürüm {info.Tag} indirildi. Kur ve yeniden başlat.";
            }
        }
        catch (Exception e)
        {
            UpdateStatus = "Kontrol başarısız: " + e.Message;
        }
        finally
        {
            UpdateBusy = false;
        }
    }

    [RelayCommand]
    private void Install()
    {
        if (_pendingPath is null) return;
        try
        {
            _updates.Install(_pendingPath);
            Environment.Exit(0);
        }
        catch (Exception e)
        {
            UpdateStatus = "Kurulum başlatılamadı: " + e.Message;
        }
    }

    [RelayCommand]
    private void Restore()
    {
        try
        {
            _updates.RestoreOld();
            Environment.Exit(0);
        }
        catch (Exception e)
        {
            UpdateStatus = "Geri dönüş başlatılamadı: " + e.Message;
        }
    }

    [RelayCommand]
    private void RescanGames() => _ = _library.RescanAsync();

    [RelayCommand]
    private void OpenDataFolder()
    {
        try
        {
            System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo
            {
                FileName = _store.DataDir,
                UseShellExecute = true,
            });
        }
        catch (Exception)
        {
        }
    }
}

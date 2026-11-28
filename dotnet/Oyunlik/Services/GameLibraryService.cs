using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class GameLibraryService
{
    private readonly DataStore _store;
    private readonly GameScanner _scanner = new();

    public GameLibraryService(DataStore store)
    {
        _store = store;
    }

    public List<Game> Games { get; private set; } = [];

    public event Action? GamesChanged;

    public void Load()
    {
        Games = _store.LoadGames();
        GamesChanged?.Invoke();
    }

    public async Task RescanAsync()
    {
        var found = await Task.Run(() => _scanner.ScanAll());
        var byId = found.ToDictionary(g => g.Id);
        var merged = new List<Game>();
        foreach (var old in Games)
        {
            if (byId.TryGetValue(old.Id, out var fresh))
            {
                fresh.Favorite = old.Favorite;
                fresh.TotalSeconds = Math.Max(fresh.TotalSeconds, old.TotalSeconds);
                fresh.LastPlayedUnix = fresh.LastPlayedUnix ?? old.LastPlayedUnix;
                fresh.CoverUrl = old.CoverUrl ?? fresh.CoverUrl;
                fresh.HeroUrl = old.HeroUrl ?? fresh.HeroUrl;
                merged.Add(fresh);
                byId.Remove(old.Id);
            }
            else
            {
                merged.Add(old); // elle eklenen ya da artık bulunmayan oyunlar korunur
            }
        }
        merged.AddRange(byId.Values);
        Games = merged.OrderBy(g => g.Name, StringComparer.CurrentCultureIgnoreCase).ToList();
        _store.SaveGames(Games);
        GamesChanged?.Invoke();
    }

    public void AddManual(string exePath)
    {
        var name = Path.GetFileNameWithoutExtension(exePath);
        if (Games.Any(g => string.Equals(g.LaunchPath, exePath, StringComparison.OrdinalIgnoreCase)))
            return;
        Games.Add(new Game
        {
            Id = $"manual:{name.ToLowerInvariant()}",
            Name = name,
            Source = GameSource.Manual,
            LaunchPath = exePath,
            InstallDir = Path.GetDirectoryName(exePath),
        });
        SaveAndNotify();
    }

    public void Save()
    {
        _store.SaveGames(Games);
    }

    public void SaveAndNotify()
    {
        _store.SaveGames(Games);
        GamesChanged?.Invoke();
    }
}

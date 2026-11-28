using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Threading;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class PlaytimeTracker
{
    private readonly DataStore _store;
    private readonly ConcurrentDictionary<string, string> _watching = new();
    private readonly object _lock = new();
    private Func<List<Game>> _gamesProvider = static () => [];
    private Timer? _timer;

    public event Action? Ticked;

    public PlaytimeTracker(DataStore store)
    {
        _store = store;
    }

    public void Start(Func<List<Game>> gamesProvider)
    {
        _gamesProvider = gamesProvider;
        _timer = new Timer(_ => Tick(), null, 5000, 5000);
    }

    public void Track(Game game, LaunchService launch)
    {
        var name = launch.ResolveProcessName(game);
        if (string.IsNullOrEmpty(name)) return;
        _watching[game.Id] = name;
        game.LastPlayedUnix = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
    }

    public bool IsRunning(Game game) =>
        _watching.TryGetValue(game.Id, out var name) && LaunchService.IsProcessRunning(name);

    private void Tick()
    {
        if (!Monitor.TryEnter(_lock)) return;
        try
        {
            var games = _gamesProvider();
            var changed = false;
            foreach (var game in games)
            {
                if (!_watching.TryGetValue(game.Id, out var name)) continue;
                if (LaunchService.IsProcessRunning(name))
                {
                    game.TotalSeconds += 5;
                    changed = true;
                }
                else
                {
                    _watching.TryRemove(game.Id, out _);
                    changed = true;
                }
            }
            if (changed)
            {
                _store.SaveGames(games);
                Ticked?.Invoke();
            }
        }
        catch (Exception)
        {
            // arka plan hatası uygulamayı etkilemesin
        }
        finally
        {
            Monitor.Exit(_lock);
        }
    }
}

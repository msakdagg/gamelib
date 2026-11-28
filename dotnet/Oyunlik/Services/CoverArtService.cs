using System;
using System.Collections.Concurrent;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading.Tasks;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class CoverArtService
{
    private static readonly HttpClient Http = CreateClient();
    private const string ArtHost = "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{0}/";

    private readonly DataStore _store;
    private readonly ConcurrentDictionary<string, byte[]> _memory = new();

    public CoverArtService(DataStore store)
    {
        _store = store;
    }

    private static HttpClient CreateClient()
    {
        var client = new HttpClient();
        client.DefaultRequestHeaders.UserAgent.ParseAdd("Oyunlik");
        client.Timeout = TimeSpan.FromSeconds(15);
        return client;
    }

    public async Task ResolveArtAsync(Game game, bool enabled)
    {
        if (!enabled || game.Source != GameSource.Steam || string.IsNullOrEmpty(game.AppId))
            return;
        if (game.CoverUrl is not null && File.Exists(CoverPath(game, "cover")))
            return;
        try
        {
            var url = $"https://store.steampowered.com/api/storesearch/?term={Uri.EscapeDataString(game.Name)}&l=english&cc=US";
            using var response = await Http.GetAsync(url);
            var json = await response.Content.ReadAsStringAsync();
            using var doc = JsonDocument.Parse(json);
            var items = doc.RootElement.GetProperty("items");
            foreach (var item in items.EnumerateArray())
            {
                var id = item.GetProperty("id").GetInt64().ToString();
                var name = item.GetProperty("name").GetString() ?? "";
                if (id == game.AppId || Simple(name) == Simple(game.Name))
                {
                    var host = ArtHost.Replace("{0}", id);
                    game.CoverUrl = host + "library_600x900.jpg";
                    game.HeroUrl = host + "library_hero.jpg";
                    return;
                }
            }
        }
        catch (Exception)
        {
            // internet yoksa sessizce geçer
        }
    }

    public async Task<byte[]?> GetArtAsync(Game game, string kind)
    {
        var url = kind == "hero" ? game.HeroUrl : game.CoverUrl;
        if (string.IsNullOrEmpty(url)) return null;
        var key = $"{game.Id}:{kind}";
        if (_memory.TryGetValue(key, out var cached)) return cached;

        var path = CoverPath(game, kind);
        if (File.Exists(path))
        {
            var bytes = await File.ReadAllBytesAsync(path);
            _memory[key] = bytes;
            return bytes;
        }
        try
        {
            using var response = await Http.GetAsync(url);
            if (!response.IsSuccessStatusCode) return null;
            var content = await response.Content.ReadAsByteArrayAsync();
            if (content.Length is 0 or > 8_000_000) return null;
            await File.WriteAllBytesAsync(path, content);
            _memory[key] = content;
            return content;
        }
        catch (Exception)
        {
            return null;
        }
    }

    public string CoverPath(Game game, string kind) =>
        Path.Combine(_store.CoversDir, $"{game.Id.Replace(':', '_')}_{kind}.img");

    private static string Simple(string name) =>
        new(name.ToLowerInvariant().Where(char.IsLetterOrDigit).ToArray());
}

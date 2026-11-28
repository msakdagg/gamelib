using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class DataStore
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        PropertyNameCaseInsensitive = true,
    };

    public string DataDir { get; }
    public string CoversDir { get; }

    public DataStore()
    {
        var root = OperatingSystem.IsWindows()
            ? Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData)
            : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        DataDir = Path.Combine(root, "OyunlikNet");
        CoversDir = Path.Combine(DataDir, "kapaklar");
        Directory.CreateDirectory(DataDir);
        Directory.CreateDirectory(CoversDir);
    }

    public string GamesPath => Path.Combine(DataDir, "games.json");
    public string SettingsPath => Path.Combine(DataDir, "settings.json");
    public string ProfilePath => Path.Combine(DataDir, "profil.json");
    public string UpdateDir => Path.Combine(DataDir, "guncelleme");
    public string BackupDir => Path.Combine(DataDir, "yedek");

    public List<Game> LoadGames()
    {
        try
        {
            if (!File.Exists(GamesPath)) return [];
            return JsonSerializer.Deserialize<List<Game>>(File.ReadAllText(GamesPath), JsonOptions) ?? [];
        }
        catch (Exception)
        {
            return [];
        }
    }

    public void SaveGames(List<Game> games)
    {
        File.WriteAllText(GamesPath, JsonSerializer.Serialize(games, JsonOptions));
    }

    public AppSettings LoadSettings()
    {
        try
        {
            if (!File.Exists(SettingsPath)) return new AppSettings();
            return JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(SettingsPath), JsonOptions) ?? new AppSettings();
        }
        catch (Exception)
        {
            return new AppSettings();
        }
    }

    public void SaveSettings(AppSettings settings)
    {
        File.WriteAllText(SettingsPath, JsonSerializer.Serialize(settings, JsonOptions));
    }

    public Profile LoadProfile()
    {
        try
        {
            if (!File.Exists(ProfilePath)) return new Profile();
            return JsonSerializer.Deserialize<Profile>(File.ReadAllText(ProfilePath), JsonOptions) ?? new Profile();
        }
        catch (Exception)
        {
            return new Profile();
        }
    }

    public void SaveProfile(Profile profile)
    {
        File.WriteAllText(ProfilePath, JsonSerializer.Serialize(profile, JsonOptions));
    }
}

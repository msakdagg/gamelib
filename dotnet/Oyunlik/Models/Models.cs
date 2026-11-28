namespace Oyunlik.Models;

public enum GameSource
{
    Steam,
    Epic,
    Gog,
    Ubisoft,
    Manual
}

public class Game
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public GameSource Source { get; set; } = GameSource.Manual;
    public string? LaunchPath { get; set; }
    public string? Args { get; set; }
    public string? InstallDir { get; set; }
    public string? AppId { get; set; }
    public long TotalSeconds { get; set; }
    public long? LastPlayedUnix { get; set; }
    public bool Favorite { get; set; }
    public string? CoverUrl { get; set; }
    public string? HeroUrl { get; set; }
    public string? Version { get; set; }
}

public class AppSettings
{
    public string Accent { get; set; } = "#7C5CFF";
    public string GithubRepo { get; set; } = "msakdagg/gamelib";
    public bool LaunchOnStartup { get; set; }
    public bool TrackPlaytime { get; set; } = true;
    public bool FetchCovers { get; set; } = true;
}

public class Profile
{
    public string Name { get; set; } = "Oyuncu";
    public string Bio { get; set; } = "";
    public string? ShowcaseGameId { get; set; }
}

public class UpdateInfo
{
    public string Tag { get; set; } = "";
    public string? Notes { get; set; }
    public string? AssetUrl { get; set; }
    public string? AssetName { get; set; }
}

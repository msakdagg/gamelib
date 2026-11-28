using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using Microsoft.Win32;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class GameScanner
{
    public List<Game> ScanAll()
    {
        var games = new List<Game>();
        if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
        {
            games.AddRange(ScanSteam());
            games.AddRange(ScanEpic());
            games.AddRange(ScanGog());
            games.AddRange(ScanUbisoft());
        }
        return games;
    }

    // ---------- Steam ----------
    [SupportedOSPlatform("windows")]
    public List<Game> ScanSteam()
    {
        var result = new List<Game>();
        try
        {
            var steamRoot = Registry.GetValue(@"HKEY_CURRENT_USER\Software\Valve\Steam", "SteamPath", null) as string;
            if (string.IsNullOrEmpty(steamRoot) || !Directory.Exists(steamRoot)) return result;

            foreach (var library in GetSteamLibraries(steamRoot))
            {
                var steamapps = Path.Combine(library, "steamapps");
                if (!Directory.Exists(steamapps)) continue;
                foreach (var acf in Directory.GetFiles(steamapps, "appmanifest_*.acf"))
                {
                    try
                    {
                        var manifest = ParseAcf(acf);
                        if (!manifest.TryGetValue("appid", out var appid) || !manifest.TryGetValue("name", out var name))
                            continue;
                        var installdir = manifest.GetValueOrDefault("installdir");
                        var game = new Game
                        {
                            Id = $"steam:{appid}",
                            Name = name,
                            Source = GameSource.Steam,
                            AppId = appid,
                            InstallDir = installdir is null ? null : Path.Combine(steamapps, "common", installdir),
                            TotalSeconds = long.TryParse(manifest.GetValueOrDefault("PlaytimeForever"), out var mins) ? mins * 60 : 0,
                            LastPlayedUnix = long.TryParse(manifest.GetValueOrDefault("LastPlayed"), out var last) ? last : null,
                        };
                        result.Add(game);
                    }
                    catch (Exception)
                    {
                        // bozuk manifest atlanır
                    }
                }
            }
        }
        catch (Exception)
        {
            // registry yoksa sessizce boş döner
        }
        return result;
    }

    private static IEnumerable<string> GetSteamLibraries(string steamRoot)
    {
        var libraries = new List<string> { steamRoot };
        var vdf = Path.Combine(steamRoot, "steamapps", "libraryfolders.vdf");
        if (File.Exists(vdf))
        {
            foreach (var line in File.ReadLines(vdf))
            {
                var trimmed = line.Trim();
                if (!trimmed.StartsWith("\"path\"")) continue;
                var value = trimmed.Split('"') is { Length: > 3 } parts ? parts[2] : null;
                if (!string.IsNullOrEmpty(value) && Directory.Exists(value.Replace("\\\\", "\\")))
                    libraries.Add(value.Replace("\\\\", "\\"));
            }
        }
        return libraries.Distinct(StringComparer.OrdinalIgnoreCase);
    }

    private static Dictionary<string, string> ParseAcf(string path)
    {
        var map = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var raw in File.ReadLines(path))
        {
            var line = raw.Trim();
            var quote = line.IndexOf('"');
            if (quote < 0) continue;
            var close = line.IndexOf('"', quote + 1);
            if (close < 0) continue;
            var key = line[(quote + 1)..close];
            var rest = line[(close + 1)..].Trim();
            if (rest.StartsWith('"') && rest.EndsWith('"') && rest.Length >= 2)
                map[key] = rest[1..^1];
        }
        return map;
    }

    // ---------- Epic ----------
    [SupportedOSPlatform("windows")]
    public List<Game> ScanEpic()
    {
        var result = new List<Game>();
        try
        {
            var manifests = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
                "Epic", "EpicGamesLauncher", "Data", "Manifests");
            if (!Directory.Exists(manifests)) return result;
            foreach (var file in Directory.GetFiles(manifests, "*.item"))
            {
                try
                {
                    using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(file));
                    var root = doc.RootElement;
                    var name = root.TryGetProperty("DisplayName", out var dn) ? dn.GetString() : null;
                    if (string.IsNullOrWhiteSpace(name)) continue;
                    var install = root.TryGetProperty("InstallLocation", out var il) ? il.GetString() : null;
                    var exe = root.TryGetProperty("LaunchExecutable", out var le) ? le.GetString() : null;
                    var launch = root.TryGetProperty("LaunchCommand", out var lc) ? lc.GetString() : null;
                    result.Add(new Game
                    {
                        Id = $"epic:{(root.TryGetProperty("AppName", out var an) ? an.GetString() : Path.GetFileNameWithoutExtension(file))}",
                        Name = name,
                        Source = GameSource.Epic,
                        InstallDir = install,
                        LaunchPath = !string.IsNullOrEmpty(exe) && !string.IsNullOrEmpty(install)
                            ? Path.Combine(install, exe.Replace('/', Path.DirectorySeparatorChar))
                            : null,
                        Args = string.IsNullOrEmpty(exe) ? launch : null,
                    });
                }
                catch (Exception)
                {
                    // bozuk manifest atlanır
                }
            }
        }
        catch (Exception)
        {
        }
        return result;
    }

    // ---------- GOG ----------
    [SupportedOSPlatform("windows")]
    public List<Game> ScanGog()
    {
        var result = new List<Game>();
        try
        {
            using var key = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64)
                .OpenSubKey(@"SOFTWARE\WOW6432Node\GOG.com\Games");
            if (key is null) return result;
            foreach (var id in key.GetSubKeyNames())
            {
                using var sub = key.OpenSubKey(id);
                var name = sub?.GetValue("gameName") as string;
                if (string.IsNullOrWhiteSpace(name)) continue;
                var path = sub?.GetValue("path") as string;
                var exe = sub?.GetValue("launchParam") is string lp && sub.GetValue("exe") is string e
                    ? Path.Combine(path ?? "", e)
                    : null;
                result.Add(new Game
                {
                    Id = $"gog:{id}",
                    Name = name,
                    Source = GameSource.Gog,
                    InstallDir = path,
                    LaunchPath = exe is not null && File.Exists(exe) ? exe : null,
                });
            }
        }
        catch (Exception)
        {
        }
        return result;
    }

    // ---------- Ubisoft ----------
    [SupportedOSPlatform("windows")]
    public List<Game> ScanUbisoft()
    {
        var result = new List<Game>();
        try
        {
            using var key = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64)
                .OpenSubKey(@"SOFTWARE\WOW6432Node\Ubisoft Launcher\Installs");
            if (key is null) return result;
            foreach (var id in key.GetSubKeyNames())
            {
                using var sub = key.OpenSubKey(id);
                var dir = sub?.GetValue("InstallDir") as string;
                if (string.IsNullOrWhiteSpace(dir) || !Directory.Exists(dir)) continue;
                var exe = Directory.EnumerateFiles(dir, "*.exe", SearchOption.TopDirectoryOnly)
                    .OrderByDescending(f => File.GetLastWriteTime(f))
                    .FirstOrDefault();
                result.Add(new Game
                {
                    Id = $"ubisoft:{id}",
                    Name = Path.GetFileName(dir.TrimEnd(Path.DirectorySeparatorChar)),
                    Source = GameSource.Ubisoft,
                    InstallDir = dir,
                    LaunchPath = exe,
                });
            }
        }
        catch (Exception)
        {
        }
        return result;
    }
}

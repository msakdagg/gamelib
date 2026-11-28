using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class LaunchService
{
    public bool Launch(Game game)
    {
        try
        {
            if (game.Source == GameSource.Steam)
            {
                StartShell($"steam://rungameid/{game.AppId}");
                return true;
            }
            if (string.IsNullOrEmpty(game.LaunchPath) || !File.Exists(game.LaunchPath))
                return false;
            var info = new ProcessStartInfo
            {
                FileName = game.LaunchPath,
                Arguments = game.Args ?? "",
                WorkingDirectory = Path.GetDirectoryName(game.LaunchPath) ?? "",
                UseShellExecute = true,
            };
            Process.Start(info);
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    public string? ResolveProcessName(Game game)
    {
        try
        {
            if (game.Source == GameSource.Steam) return "steamwebhelper";
            if (!string.IsNullOrEmpty(game.LaunchPath))
                return Path.GetFileNameWithoutExtension(game.LaunchPath);
        }
        catch (Exception)
        {
        }
        return null;
    }

    private static void StartShell(string target)
    {
        Process.Start(new ProcessStartInfo
        {
            FileName = target,
            UseShellExecute = true,
        });
    }

    public static bool IsProcessRunning(string name)
    {
        if (string.IsNullOrEmpty(name)) return false;
        try
        {
            return Process.GetProcessesByName(name).Length > 0
                || Process.GetProcessesByName(name + ".exe").Length > 0
                || Process.GetProcesses().Any(p =>
                {
                    try { return string.Equals(p.ProcessName, name, StringComparison.OrdinalIgnoreCase); }
                    catch { return false; }
                });
        }
        catch (Exception)
        {
            return false;
        }
    }
}

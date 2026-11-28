using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading.Tasks;
using Oyunlik.Models;

namespace Oyunlik.Services;

public class UpdateService
{
    private static readonly HttpClient Http = CreateClient();
    private readonly AppSettings _settings;
    private readonly DataStore _store;

    public UpdateService(AppSettings settings, DataStore store)
    {
        _settings = settings;
        _store = store;
    }

    public const string AppVersion = "2.5";

    private static HttpClient CreateClient()
    {
        var client = new HttpClient();
        client.DefaultRequestHeaders.UserAgent.ParseAdd("Oyunlik");
        client.Timeout = TimeSpan.FromMinutes(5);
        return client;
    }

    public string ExePath => Environment.ProcessPath
        ?? Path.Combine(AppContext.BaseDirectory, "Oyunlik.exe");

    public string BackupExePath => Path.Combine(_store.BackupDir, "Oyunlik-eski.exe");

    public bool HasOldBackup => OperatingSystem.IsWindows() && File.Exists(BackupExePath);

    public bool IsInstalled => OperatingSystem.IsWindows()
        && ExePath.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)
        && File.Exists(ExePath);

    public async Task<UpdateInfo?> CheckAsync()
    {
        if (string.IsNullOrWhiteSpace(_settings.GithubRepo))
            throw new InvalidOperationException("Güncelleme kaynağı ayarlanmamış.");
        using var response = await Http.GetAsync(
            $"https://api.github.com/repos/{_settings.GithubRepo}/releases/latest");
        if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            throw new InvalidOperationException(
                $"Depoda yayınlanmış sürüm yok: github.com/{_settings.GithubRepo}/releases");
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync();
        using var doc = JsonDocument.Parse(json);
        var tag = (doc.RootElement.GetProperty("tag_name").GetString() ?? "").TrimStart('v', 'V');
        if (tag.Length == 0)
            throw new InvalidOperationException("Sunucudan sürüm bilgisi okunamadı.");
        if (!NewerThan(tag, AppVersion)) return null;
        var asset = doc.RootElement.GetProperty("assets").EnumerateArray()
            .FirstOrDefault(a => (a.GetProperty("name").GetString() ?? "")
                .EndsWith(".exe", StringComparison.OrdinalIgnoreCase));
        if (asset.ValueKind == JsonValueKind.Undefined)
            throw new InvalidOperationException($"Sürüm {tag} içinde kurulum dosyası bulunamadı.");
        return new UpdateInfo
        {
            Tag = tag,
            Notes = doc.RootElement.TryGetProperty("body", out var body) ? body.GetString() : null,
            AssetUrl = asset.GetProperty("browser_download_url").GetString(),
            AssetName = asset.GetProperty("name").GetString(),
        };
    }

    public async Task<string> DownloadAsync(UpdateInfo info)
    {
        Directory.CreateDirectory(_store.UpdateDir);
        var target = Path.Combine(_store.UpdateDir, "Oyunlik.exe");
        using var response = await Http.GetAsync(info.AssetUrl!);
        response.EnsureSuccessStatusCode();
        await using var file = File.Create(target);
        await response.Content.CopyToAsync(file);
        return target;
    }

    public void Install(string downloadedExe) => InstallCore(downloadedExe, backup: true);

    public void RestoreOld()
    {
        if (!HasOldBackup)
            throw new InvalidOperationException("Geri alınacak yedek sürüm yok.");
        InstallCore(BackupExePath, backup: false);
    }

    private void InstallCore(string sourceExe, bool backup)
    {
        var target = ExePath;
        Directory.CreateDirectory(_store.BackupDir);
        if (backup && File.Exists(target))
            File.Copy(target, BackupExePath, overwrite: true);
        var script = ("@echo off\r\n"
            + ":bekle\r\n"
            + $"tasklist /FI \"PID eq {Environment.ProcessId}\" | find \"{Environment.ProcessId}\" >nul\r\n"
            + "if not errorlevel 1 (\r\n"
            + "timeout /t 1 /nobreak >nul\r\n"
            + "goto bekle\r\n"
            + ")\r\n"
            + $"copy /y \"{sourceExe}\" \"{target}\"\r\n"
            + (backup ? $"del \"{sourceExe}\"\r\n" : "")
            + $"start \"\" \"{target}\"\r\n"
            + "del \"%~f0\"\r\n");
        var batPath = Path.Combine(_store.UpdateDir, "kur.bat");
        File.WriteAllText(batPath, script);
        Process.Start(new ProcessStartInfo
        {
            FileName = "cmd.exe",
            Arguments = $"/c \"{batPath}\"",
            CreateNoWindow = true,
            UseShellExecute = false,
        });
    }

    public static bool NewerThan(string candidate, string current)
    {
        try
        {
            var a = candidate.Split('.').Select(int.Parse).ToArray();
            var b = current.Split('.').Select(int.Parse).ToArray();
            for (var i = 0; i < Math.Max(a.Length, b.Length); i++)
            {
                var x = i < a.Length ? a[i] : 0;
                var y = i < b.Length ? b[i] : 0;
                if (x != y) return x > y;
            }
            return false;
        }
        catch (Exception)
        {
            return false;
        }
    }
}

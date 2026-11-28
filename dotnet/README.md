# Oyunlik — C# / Avalonia Rework

Python (Tkinter) sürümünün .NET 8 + Avalonia 11 ile yeniden yazılmış, premium koyu temalı sürümü.

## Windows'ta çalıştırma

1. [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0) kur
2. `dotnet/Oyunlik` klasöründe:
   - Geliştirme: `dotnet run`
   - Tek exe: `dotnet publish -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true`
   - Sonuç: `bin/Release/net8.0/win-x64/publish/Oyunlik.exe`

## Protokol karşılaması

| Bölüm | Durum |
|---|---|
| Koyu tema + vurgu renkleri (mor/camgöbeği/cyan) | ✅ 6 hazır vurgu, Ayarlar'dan canlı değişir |
| Ana panel (hero, son oynanan, istatistik, karşılama) | ✅ |
| Kütüphane (kart grid'i, hover animasyonu, oynat overlay'i) | ✅ |
| Arama / sıralama / filtre / ızgara-liste | ✅ |
| Oyun detayı (sinematik hero, meta bilgiler) | ✅ |
| Geçiş animasyonları (CrossFade + kart hover mikro-etkileşimler) | ✅ |
| Yan menü (daraltılabilir, seçim göstergeli) | ✅ |
| İndirme yöneticisi + Mağaza | 🚧 Yol haritasında (yer tutucu sayfalar) |
| Steam / Epic / GOG / Ubisoft tarama | ✅ (registry + manifest ayrıştırma) |
| Oyun başlatma + süre takibi (5 sn polling) | ✅ |
| Steam kapak/hero getirme (mağaza araması + önbellek) | ✅ |
| GitHub Releases güncelleme (kontrol → indir → kur) | ✅ |
| Favoriler, boş durumlar | ✅ |
| Discord RPC | 🚧 Yol haritasında |

## Mimari

- `Models/` — Game, AppSettings, UpdateInfo
- `Services/` — DataStore (JSON), GameScanner, GameLibraryService, LaunchService,
  PlaytimeTracker, CoverArtService, UpdateService, ThemeManager
- `ViewModels/` — MVVM (CommunityToolkit.Mvvm kaynak üreteçleri)
- `Views/` + `Theme/` — Avalonia XAML, tasarım belirteçleri tek yerde

Veriler `%APPDATA%\OyunlikNet\` altında tutulur (Python sürümünün verisine dokunmaz).

## Yol haritası

1. İndirme yöneticisi (kuyruk, hız, duraklat/devam)
2. Discord Rich Presence
3. Emülatör/ROM desteği (Python sürümdeki tablonun taşınması)
4. Gerçek cam efekti (acrylic) ve animasyon iyileştirmeleri
5. Windows otostart + kısayol oluşturma

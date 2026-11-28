# Oyunlik - Exe derleme ve GitHub uzerinden guncelleme

## 1. Exe derleme (Windows)

1. Python 3.9+ kurulu olmali, ayrica `pip install pyinstaller pillow`
2. `derle.bat` dosyasini calistirin (veya: `pyinstaller --onefile --noconsole --name Oyunlik launcher.pyw`)
3. Sonuc: `dist\Oyunlik.exe` - tek dosya, Python gerektirmez
4. `logo.ico` dosyasini `Oyunlik.exe` ile ayni klasore koyun (masaustu kisayolu ve pencere ikonu icin)

## 2. Guncelleme kaynagini ayarlama

`launcher.pyw` icinde:

```python
GITHUB_REPO = ""  # or. "kullanici/oyunlik"
```

Degeri kendi deponuz olarak doldurun. Bos birakilirsa guncelleme sayfasi uyari gosterir.

## 3. Yeni surum yayinlama

1. Kodda `VERSION = "2.6"` gibi bir degeri yukseltin
2. `derle.bat` ile yeni `Oyunlik.exe` uretin
3. GitHub deposunda **Releases > Draft a new release**: tag olarak surum numarasi (`2.6` ya da `v2.6`), dosya eki olarak **`Oyunlik.exe`** adiyla exe'yi yukleyin ve yayinlayin

Uygulama "Guncelle" sayfasinda en guncel release'i sorgular; tag'deki surum
yuklu surumden buyukse `Oyunlik.exe` eki indirilir, kullanicinin onayiyla
kurulur. Kurulum sirasinda eski surum `%APPDATA%\Oyunlik\yedek` altina
alınır; "Onceki surume don" butonu ile geri donus mumkundur.

## Notlar

- GitHub API'si oturum acmadan saatte 60 sorguya izin verir; guncelleme
  kontrolu elle yapildigi icin bu yeterlidir.
- Antivirus programlari PyInstaller ciktilarini zaman zaman yanlis pozitif
  isaretler; kod imzalama sertifikasi kullanilirsa azalir.
- Oyun kutuphanesi, taranan platformlar, emulator baslatma, profil, Discord
  entegrasyonu ve tum ayarlar degismedi; yalnizca dosya-secmeli guncelleme
  mekanizmasi GitHub tabanli guncellemeyle degistirildi.

# YTP-PP2 — YouTube Audio & Video Downloader za Windows 11

Moderni desktop program za Windows 11 koji omogućuje jednostavno preuzimanje **video** i **audio** datoteka s YouTubea (koristeći [yt-dlp](https://github.com/yt-dlp/yt-dlp) i [FFmpeg](https://ffmpeg.org/)).

## Značajke

- **Moderno Windows 11 sučelje** (`CustomTkinter`) s podrškom za **Sustav / Tamna / Svijetla** temu.
- **Video preuzimanje**: `MP4`, `MKV`, `WEBM` u kvaliteti od `360p` do `4K (2160p)` ili `Najbolja`.
- **Audio preuzimanje**: `MP3`, `M4A`, `FLAC`, `WAV`, `OPUS` (od `128 kbps` do `320 kbps` ili `VBR`).
- **Pregled prije preuzimanja**: prikaz naslova, kanala, trajanja, maksimalne rezolucije i naslovnice (thumbnail).
- **Dodatne opcije**: ugrađivanje metapodataka i naslovnice, preuzimanje titlova (`hr`, `en`), podrška za cijele playliste.
- **Sigurnost i kontrola**: traka napretka, brzina preuzimanja, ETA, gumb **Prekini**, dnevnik aktivnosti i pamćenje postavki (`%APPDATA%\YTP-PP2\settings.json`).
- **Automatska detekcija FFmpeg-a**: traži `ffmpeg.exe` u mapi programa, WinGet mapi i `PATH`-u.

## Kako koristiti na Windows 11

### Opcija 1: Klasični Windows instaler putem GitHub Actions (preporučeno)

Repozitorij sadrži workflow [`.github/workflows/build-windows.yml`](.github/workflows/build-windows.yml) koji automatski na Windows 11 runneru sastavlja klasični instaler **`YTP-PP2-Setup-1.0.0.exe`** (i prijenosni ZIP paket) s ugrađenim `ffmpeg.exe` i `ffprobe.exe`:

1. Otvorite karticu **Actions** u repozitoriju -> odaberite zadnji run **Build Windows 11 EXE**.
2. U sekciji **Artifacts** preuzmite:
   - **`YTP-PP2-Installer`** → klasični Windows instaler (`YTP-PP2-Setup-1.0.0.exe`): čarobnjak na hrvatskom/engleskom, prečac u Start izborniku, opcionalna ikona na radnoj površini, uredna deinstalacija u *Postavke → Aplikacije* (ne treba administratorske ovlasti po zadanom).
   - **`YTP-PP2-Windows11`** → prijenosna ZIP verzija bez instalacije.
3. Pokrenite **`YTP-PP2-Setup-1.0.0.exe`** i slijedite upute.

> Budući da su `ffmpeg.exe` i `ffprobe.exe` ugrađeni u instalaciju, ništa ne treba dodatno instalirati.

### Opcija 2: Lokalna izrada `.exe` i instalera na Windows 11

1. Instalirajte **Python 3.11+** (tijekom instalacije označite *Add python.exe to PATH*).
2. Pokrenite dvoklikom **`build_exe.bat`** za izradu `dist\YTP-PP2.exe`.
3. Za izradu klasičnog instalera instalirajte [Inno Setup 6](https://jrsoftware.org/isdl.php) (`winget install JRSoftware.InnoSetup`), postavite `ffmpeg.exe` i `ffprobe.exe` u korijen projekta (ili `dist\`) te pokrenite **`build_installer.bat`**.
4. Gotov instaler bit će u `dist\installer\YTP-PP2-Setup-1.0.0.exe`.

### Opcija 3: Brzo pokretanje iz izvornog koda

Pokrenite dvoklikom **`run.bat`** (automatski kreira `.venv`, instalira ovisnosti i pokreće program).

## Pokretanje testova

```bash
python -m unittest discover -s tests -v
```

## Struktura projekta

```text
YTP-PP2/
├── .github/workflows/build-windows.yml  # Automatski Windows EXE + FFmpeg build
├── assets/icon.ico                      # Ikona aplikacije (Windows 11)
├── src/
│   ├── __init__.py                      # Osnovne konstante aplikacije
│   ├── config.py                        # Spremanje postavki i detekcija FFmpeg-a
│   ├── downloader.py                    # yt-dlp logika, validacija, napredak i greške
│   └── app.py                           # GUI sučelje (CustomTkinter)
├── tests/test_downloader.py             # Jedinični testovi
├── main.py                              # Ulazna točka
├── requirements.txt                     # Python ovisnosti
├── run.bat                              # Brzo pokretanje na Windowsu
└── build_exe.bat                        # Izrada YTP-PP2.exe pomoću PyInstallera
```

## Napomena

Koristite aplikaciju isključivo za preuzimanje sadržaja za koji imate pravo preuzimanja te u skladu s uvjetima korištenja platforme YouTube.
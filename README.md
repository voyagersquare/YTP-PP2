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

### Opcija 1: Gotovi `YTP-PP2.exe` putem GitHub Actions (najlakše)

Repozitorij sadrži workflow [`.github/workflows/build-windows.yml`](.github/workflows/build-windows.yml) koji automatski na Windows 11 runneru sastavlja `YTP-PP2.exe` i pakira ga zajedno s `ffmpeg.exe` i `ffprobe.exe` u ZIP paket:

1. Pushajte kod na granu `main` na GitHubu.
2. Otvorite karticu **Actions** u repozitoriju -> odaberite zadnji run **Build Windows 11 EXE**.
3. Preuzmite artifact **YTP-PP2-Windows11.zip**, raspakirajte ga i pokrenite **`YTP-PP2.exe`**.

> Budući da su `ffmpeg.exe` i `ffprobe.exe` uključeni u istu mapu, dodatna instalacija nije potrebna.

### Opcija 2: Lokalna izrada `.exe` na Windows 11

1. Instalirajte **Python 3.11+** (tijekom instalacije označite *Add python.exe to PATH*).
2. Pokrenite dvoklikom **`build_exe.bat`**.
3. Gotova aplikacija bit će u `dist\YTP-PP2.exe`.
4. (Preporučeno) Instalirajte FFmpeg za spajanje HD videa i konverziju u MP3/FLAC/WAV:
   ```powershell
   winget install Gyan.FFmpeg
   ```
   *(ili kopirajte `ffmpeg.exe` i `ffprobe.exe` u istu mapu kao `YTP-PP2.exe`.)*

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
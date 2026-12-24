"""Konfiguracija aplikacije, postavke korisnika i detekcija FFmpeg-a."""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from src import APP_NAME


def get_default_download_dir() -> Path:
    """Vraća zadanu mapu za preuzimanje (Downloads/YouTube)."""
    return Path.home() / "Downloads" / "YouTube"


def get_config_dir() -> Path:
    """Vraća mapu za spremanje korisničkih postavki ovisno o OS-u."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / APP_NAME
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_NAME.lower()
    return Path.home() / ".config" / APP_NAME.lower()


def get_settings_path() -> Path:
    """Vraća putanju do JSON datoteke s postavkama."""
    return get_config_dir() / "settings.json"


@dataclass
class AppSettings:
    """Trajne postavke korisnika."""

    download_dir: str = ""
    mode: str = "video"  # "video" | "audio"
    video_format: str = "mp4"
    video_quality: str = "1080"
    audio_format: str = "mp3"
    audio_quality: str = "320"
    embed_metadata: bool = True
    embed_thumbnail: bool = True
    download_subtitles: bool = False
    download_playlist: bool = False
    appearance_mode: str = "System"  # "System" | "Dark" | "Light"

    def __post_init__(self) -> None:
        if not self.download_dir:
            self.download_dir = str(get_default_download_dir())


def load_settings(path: Path | None = None) -> AppSettings:
    """Učitava postavke iz JSON datoteke ili vraća zadane vrijednosti."""
    settings_path = path or get_settings_path()
    if not settings_path.exists():
        return AppSettings()

    try:
        raw = json.loads(settings_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppSettings()
        defaults = asdict(AppSettings())
        filtered = {k: v for k, v in raw.items() if k in defaults}
        return AppSettings(**filtered)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return AppSettings()


def save_settings(settings: AppSettings, path: Path | None = None) -> None:
    """Sprema postavke u JSON datoteku."""
    settings_path = path or get_settings_path()
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def get_app_base_dir() -> Path:
    """Vraća osnovnu mapu aplikacije (radi i za PyInstaller .exe)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_path(*parts: str) -> Path:
    """Vraća putanju do resursa (npr. ikone), kompatibilno s PyInstallerom."""
    meipass = getattr(sys, "_MEIPASS", None)
    base = Path(meipass) if meipass else get_app_base_dir()
    return base.joinpath(*parts)


def find_ffmpeg() -> str | None:
    """Traži izvršnu datoteku ffmpeg u mapi aplikacije, PyInstaller paketu ili PATH-u.

    Vraća punu putanju do ffmpeg datoteke ili None ako nije pronađena.
    """
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    candidates: list[Path] = []

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = Path(meipass)
        candidates.extend([mp / exe_name, mp / "ffmpeg" / exe_name, mp / "bin" / exe_name])

    base_dir = get_app_base_dir()
    candidates.extend(
        [
            base_dir / exe_name,
            base_dir / "ffmpeg" / exe_name,
            base_dir / "bin" / exe_name,
        ]
    )

    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            lad = Path(local_app_data)
            candidates.append(lad / "Microsoft" / "WinGet" / "Links" / exe_name)
        candidates.extend(
            [
                Path(r"C:\ffmpeg\bin") / exe_name,
                Path(r"C:\Program Files\ffmpeg\bin") / exe_name,
            ]
        )

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    found = shutil.which("ffmpeg")
    if found:
        return found

    return None


def get_ffmpeg_location() -> str | None:
    """Vraća mapu u kojoj se nalazi ffmpeg (za yt-dlp parametar ffmpeg_location)."""
    ffmpeg_exe = find_ffmpeg()
    if not ffmpeg_exe:
        return None
    return str(Path(ffmpeg_exe).parent)

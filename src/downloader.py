"""Logika za dohvat informacija i preuzimanje s YouTubea putem yt-dlp."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

ALLOWED_VIDEO_FORMATS = ("mp4", "mkv", "webm")
ALLOWED_VIDEO_QUALITIES = ("best", "2160", "1440", "1080", "720", "480", "360")
ALLOWED_AUDIO_FORMATS = ("mp3", "m4a", "flac", "wav", "opus")
ALLOWED_AUDIO_QUALITIES = ("320", "256", "192", "128", "0")

EMBED_THUMBNAIL_AUDIO_FORMATS = {"mp3", "m4a", "flac", "opus"}
EMBED_THUMBNAIL_VIDEO_FORMATS = {"mp4", "mkv"}
EMBED_SUBTITLES_VIDEO_FORMATS = {"mp4", "mkv"}


class CancelledError(Exception):
    """Iznimka kada korisnik prekine preuzimanje."""


@dataclass
class MediaInfo:
    """Osnovni podaci o dohvaćenom videu ili playlisti."""

    url: str
    title: str
    uploader: str = ""
    duration: int | None = None
    thumbnail_url: str | None = None
    is_playlist: bool = False
    playlist_count: int = 0
    available_heights: list[int] = field(default_factory=list)


@dataclass
class DownloadOptions:
    """Postavke jednog zadatka preuzimanja."""

    url: str
    output_dir: str
    mode: str = "video"  # "video" | "audio"
    video_format: str = "mp4"
    video_quality: str = "1080"
    audio_format: str = "mp3"
    audio_quality: str = "320"
    embed_metadata: bool = True
    embed_thumbnail: bool = True
    download_subtitles: bool = False
    download_playlist: bool = False
    subtitle_langs: tuple[str, ...] = ("hr", "en")


@dataclass
class ProgressUpdate:
    """Strukturirano ažuriranje napretka za GUI."""

    status: str  # "downloading" | "processing" | "finished"
    percent: float  # 0.0 - 1.0
    message: str
    speed_text: str = ""
    eta_text: str = ""
    filename: str = ""


@dataclass
class DownloadResult:
    """Rezultat završenog preuzimanja."""

    title: str
    output_dir: str
    saved_path: str | None = None
    count: int = 1


ProgressCallback = Callable[[ProgressUpdate], None]
LogCallback = Callable[[str], None]


def sanitize_ansi(text: str) -> str:
    """Uklanja ANSI kodove boja iz teksta."""
    return ANSI_RE.sub("", text).strip()


def is_valid_url(url: str) -> bool:
    """Provjerava je li tekst valjani HTTP(S) URL za YouTube."""
    cleaned = url.strip()
    if not cleaned:
        return False
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    youtube_hosts = (
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "www.youtu.be",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    )
    return host in youtube_hosts or host.endswith(".youtube.com")


def format_duration(seconds: int | float | None) -> str:
    """Pretvara sekunde u oblik MM:SS ili HH:MM:SS."""
    if seconds is None:
        return "—"
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_bytes(num_bytes: int | float | None) -> str:
    """Pretvara bajtove u čitljiv zapis (KB, MB, GB)."""
    if num_bytes is None or num_bytes < 0:
        return "—"
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_speed(bytes_per_sec: int | float | None) -> str:
    """Formatira brzinu preuzimanja."""
    if not bytes_per_sec or bytes_per_sec <= 0:
        return ""
    return f"{format_bytes(bytes_per_sec)}/s"


def format_eta(seconds: int | float | None) -> str:
    """Formatira procijenjeno preostalo vrijeme."""
    if seconds is None or seconds < 0:
        return ""
    return f"ETA {format_duration(seconds)}"


def _build_video_format_selector(video_format: str, video_quality: str, has_ffmpeg: bool) -> str:
    """Vraća yt-dlp format selector za preuzimanje videa."""
    height_filter = "" if video_quality == "best" else f"[height<={video_quality}]"

    if not has_ffmpeg:
        if video_format == "mp4":
            return f"best[ext=mp4]{height_filter}/best{height_filter}/best"
        return f"best[ext={video_format}]{height_filter}/best{height_filter}/best"

    if video_format == "mp4":
        return (
            f"bestvideo[ext=mp4]{height_filter}+bestaudio[ext=m4a]/"
            f"bestvideo{height_filter}+bestaudio/"
            f"best[ext=mp4]{height_filter}/best{height_filter}/best"
        )
    if video_format == "webm":
        return (
            f"bestvideo[ext=webm]{height_filter}+bestaudio[ext=webm]/"
            f"bestvideo{height_filter}+bestaudio/"
            f"best[ext=webm]{height_filter}/best{height_filter}/best"
        )
    # mkv može bez problema prihvatiti bilo koji kodek
    return f"bestvideo{height_filter}+bestaudio/best{height_filter}/best"


def is_playlist_url(url: str) -> bool:
    """Provjerava pokazuje li URL na YouTube playlistu."""
    parsed = urlparse(url.strip())
    path = (parsed.path or "").lower()
    query = (parsed.query or "").lower()
    return "/playlist" in path or "list=" in query


def build_ydl_options(
    options: DownloadOptions,
    ffmpeg_location: str | None = None,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    postprocessor_hook: Callable[[dict[str, Any]], None] | None = None,
    logger: Any | None = None,
) -> dict[str, Any]:
    """Izgrađuje rječnik opcija za yt_dlp.YoutubeDL."""
    has_ffmpeg = bool(ffmpeg_location)
    output_dir = Path(options.output_dir)

    if options.download_playlist and is_playlist_url(options.url):
        outtmpl = str(output_dir / "%(playlist_title)s" / "%(playlist_index)02d - %(title)s.%(ext)s")
    else:
        outtmpl = str(output_dir / "%(title)s.%(ext)s")

    ydl_opts: dict[str, Any] = {
        "outtmpl": outtmpl,
        "noplaylist": not options.download_playlist,
        "ignoreerrors": options.download_playlist,
        "windowsfilenames": True,
        "restrictfilenames": False,
        "quiet": True,
        "no_warnings": True,
        "nocolor": True,
        "retries": 3,
        "fragment_retries": 3,
        "continuedl": True,
        "concurrent_fragment_downloads": 4,
    }

    if ffmpeg_location:
        ydl_opts["ffmpeg_location"] = ffmpeg_location
    if progress_hook is not None:
        ydl_opts["progress_hooks"] = [progress_hook]
    if postprocessor_hook is not None:
        ydl_opts["postprocessor_hooks"] = [postprocessor_hook]
    if logger is not None:
        ydl_opts["logger"] = logger

    postprocessors: list[dict[str, Any]] = []

    if options.mode == "audio":
        audio_fmt = options.audio_format if options.audio_format in ALLOWED_AUDIO_FORMATS else "mp3"
        audio_q = options.audio_quality if options.audio_quality in ALLOWED_AUDIO_QUALITIES else "320"

        if not has_ffmpeg:
            # Bez FFmpeg-a nije moguća konverzija u MP3/FLAC/WAV; skidamo najbolji izvorni audio
            ydl_opts["format"] = "bestaudio/best"
        else:
            ydl_opts["format"] = "bestaudio/best"
            pp_extract: dict[str, Any] = {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_fmt,
            }
            if audio_fmt not in ("flac", "wav"):
                pp_extract["preferredquality"] = audio_q
            postprocessors.append(pp_extract)

            if options.embed_metadata:
                postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})
            if options.embed_thumbnail and audio_fmt in EMBED_THUMBNAIL_AUDIO_FORMATS:
                ydl_opts["writethumbnail"] = True
                postprocessors.append({"key": "EmbedThumbnail"})
    else:
        video_fmt = options.video_format if options.video_format in ALLOWED_VIDEO_FORMATS else "mp4"
        video_q = options.video_quality if options.video_quality in ALLOWED_VIDEO_QUALITIES else "1080"

        ydl_opts["format"] = _build_video_format_selector(video_fmt, video_q, has_ffmpeg)
        if has_ffmpeg:
            ydl_opts["merge_output_format"] = video_fmt
            if video_fmt == "mp4":
                sort_args = ["ext:mp4:m4a", "vcodec:h264"]
                if video_q != "best":
                    sort_args.insert(0, f"res:{video_q}")
                ydl_opts["format_sort"] = sort_args
            elif video_q != "best":
                ydl_opts["format_sort"] = [f"res:{video_q}"]

            if options.embed_metadata:
                postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})
            if options.embed_thumbnail and video_fmt in EMBED_THUMBNAIL_VIDEO_FORMATS:
                ydl_opts["writethumbnail"] = True
                postprocessors.append({"key": "EmbedThumbnail"})

        if options.download_subtitles:
            ydl_opts["writesubtitles"] = True
            ydl_opts["writeautomaticsub"] = True
            ydl_opts["subtitleslangs"] = list(options.subtitle_langs)
            ydl_opts["subtitlesformat"] = "srt/best"
            if has_ffmpeg and video_fmt in EMBED_SUBTITLES_VIDEO_FORMATS:
                postprocessors.append({"key": "FFmpegEmbedSubtitle"})

    if postprocessors:
        ydl_opts["postprocessors"] = postprocessors

    return ydl_opts


def parse_progress_hook(data: dict[str, Any]) -> ProgressUpdate | None:
    """Pretvara yt-dlp progress hook rječnik u ProgressUpdate objekt."""
    status = data.get("status")
    filename = Path(data.get("filename") or "").name

    if status == "downloading":
        downloaded = data.get("downloaded_bytes") or 0
        total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
        if total > 0:
            percent = max(0.0, min(1.0, float(downloaded) / float(total)))
        else:
            percent = 0.0

        speed_text = format_speed(data.get("speed"))
        eta_text = format_eta(data.get("eta"))

        info_dict = data.get("info_dict") or {}
        p_idx = info_dict.get("playlist_index")
        p_count = info_dict.get("n_entries") or info_dict.get("playlist_count")
        prefix = f"[{p_idx}/{p_count}] " if p_idx and p_count else ""

        size_part = ""
        if total > 0:
            size_part = f" ({format_bytes(downloaded)} / {format_bytes(total)})"

        return ProgressUpdate(
            status="downloading",
            percent=percent,
            message=f"{prefix}Preuzimanje: {int(percent * 100)}%{size_part}",
            speed_text=speed_text,
            eta_text=eta_text,
            filename=filename,
        )

    if status == "finished":
        return ProgressUpdate(
            status="processing",
            percent=0.98,
            message="Obrada i spremanje datoteke (FFmpeg)...",
            speed_text="",
            eta_text="",
            filename=filename,
        )

    return None


def _friendly_error_message(exc: Exception) -> str:
    """Prevodi česte yt-dlp greške u jasnu poruku na hrvatskom."""
    raw = sanitize_ansi(str(exc))
    low = raw.lower()
    if "ffmpeg" in low and ("not found" in low or "not installed" in low or "ffprobe" in low):
        return (
            "FFmpeg nije pronađen. Instalirajte FFmpeg (npr. naredbom 'winget install Gyan.FFmpeg') "
            "ili postavite ffmpeg.exe u mapu programa."
        )
    if "private video" in low:
        return "Ovaj video je privatan i ne može se preuzeti."
    if "video unavailable" in low:
        return "Video nije dostupan ili je uklonjen s YouTubea."
    if "sign in to confirm your age" in low or "age-restricted" in low:
        return "Video ima dobno ograničenje i zahtijeva prijavu na YouTube."
    if "geo" in low and "restricted" in low:
        return "Video nije dostupan u vašoj regiji."
    if "urlopen error" in low or "failed to resolve" in low or "connection" in low:
        return "Problem s internetskom vezom. Provjerite mrežu i pokušajte ponovno."
    return raw or "Došlo je do neočekivane pogreške tijekom preuzimanja."


class _YtdlpLogger:
    """Preusmjerava yt-dlp poruke u GUI dnevnik."""

    def __init__(self, on_log: LogCallback) -> None:
        self._on_log = on_log

    def debug(self, msg: str) -> None:
        # Preskoči spam poruke napretka
        if msg.startswith("[download] ") and "%" in msg:
            return
        cleaned = sanitize_ansi(msg)
        if cleaned and not cleaned.startswith("[debug]"):
            self._on_log(cleaned)

    def warning(self, msg: str) -> None:
        cleaned = sanitize_ansi(msg)
        if cleaned:
            self._on_log(f"Upozorenje: {cleaned}")

    def error(self, msg: str) -> None:
        cleaned = sanitize_ansi(msg)
        if cleaned:
            self._on_log(f"Greška: {cleaned}")


def _import_ytdlp() -> Any:
    try:
        import yt_dlp  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Paket 'yt-dlp' nije instaliran. Pokrenite: pip install -r requirements.txt"
        ) from exc
    return yt_dlp


def fetch_info(url: str, ffmpeg_location: str | None = None) -> MediaInfo:
    """Dohvaća metapodatke o videu ili playlisti bez preuzimanja."""
    cleaned_url = url.strip()
    if not is_valid_url(cleaned_url):
        raise ValueError("Unesite valjani YouTube link (npr. https://www.youtube.com/watch?v=...).")

    yt_dlp = _import_ytdlp()
    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "nocolor": True,
        "skip_download": True,
        "extract_flat": "in_playlist",
    }
    if ffmpeg_location:
        ydl_opts["ffmpeg_location"] = ffmpeg_location

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(cleaned_url, download=False)
    except Exception as exc:
        raise RuntimeError(_friendly_error_message(exc)) from exc

    if not info:
        raise RuntimeError("Nije moguće dohvatiti podatke za navedeni link.")

    is_playlist = info.get("_type") == "playlist" or "entries" in info
    entries = [e for e in (info.get("entries") or []) if e] if is_playlist else []

    available_heights: list[int] = []
    if not is_playlist:
        heights_set = {
            int(fmt["height"])
            for fmt in (info.get("formats") or [])
            if fmt.get("height") and fmt.get("vcodec") != "none"
        }
        available_heights = sorted(heights_set, reverse=True)

    return MediaInfo(
        url=cleaned_url,
        title=info.get("title") or "Bez naslova",
        uploader=info.get("uploader") or info.get("channel") or "",
        duration=info.get("duration"),
        thumbnail_url=info.get("thumbnail"),
        is_playlist=is_playlist,
        playlist_count=len(entries) if is_playlist else 1,
        available_heights=available_heights,
    )


def download_media(
    options: DownloadOptions,
    on_progress: ProgressCallback | None = None,
    on_log: LogCallback | None = None,
    cancel_event: threading.Event | None = None,
    ffmpeg_location: str | None = None,
) -> DownloadResult:
    """Pokreće preuzimanje audio ili video datoteke s YouTubea."""
    cleaned_url = options.url.strip()
    if not is_valid_url(cleaned_url):
        raise ValueError("Unesite valjani YouTube link.")

    if options.mode == "audio" and not ffmpeg_location and options.audio_format in ("mp3", "flac", "wav"):
        if on_log:
            on_log(
                f"Upozorenje: FFmpeg nije pronađen — datoteka će biti spremljena u izvornom formatu umjesto .{options.audio_format}."
            )

    output_path = Path(options.output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    yt_dlp = _import_ytdlp()
    saved_files: list[str] = []

    def _progress_hook(data: dict[str, Any]) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise CancelledError("Preuzimanje je prekinuto.")
        update = parse_progress_hook(data)
        if update and on_progress:
            on_progress(update)

    def _postprocessor_hook(data: dict[str, Any]) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise CancelledError("Preuzimanje je prekinuto.")
        if data.get("status") == "finished":
            info_dict = data.get("info_dict") or {}
            fp = info_dict.get("filepath") or info_dict.get("_filename")
            if fp and fp not in saved_files:
                saved_files.append(fp)

    logger = _YtdlpLogger(on_log) if on_log else None
    ydl_opts = build_ydl_options(
        options=DownloadOptions(**{**options.__dict__, "url": cleaned_url}),
        ffmpeg_location=ffmpeg_location,
        progress_hook=_progress_hook,
        postprocessor_hook=_postprocessor_hook,
        logger=logger,
    )

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(cleaned_url, download=True)
            if info:
                if info.get("_type") == "playlist":
                    title = info.get("title") or "Playlista"
                    entries = [e for e in (info.get("entries") or []) if e]
                    count = len(entries) or len(saved_files)
                else:
                    title = info.get("title") or "Preuzeto"
                    count = 1
                    requested = info.get("requested_downloads") or []
                    for item in requested:
                        fp = item.get("filepath")
                        if fp and fp not in saved_files:
                            saved_files.append(fp)
            else:
                title = "Preuzeto"
                count = len(saved_files)
    except CancelledError:
        raise
    except Exception as exc:
        raise RuntimeError(_friendly_error_message(exc)) from exc

    if on_progress:
        on_progress(
            ProgressUpdate(
                status="finished",
                percent=1.0,
                message="Preuzimanje dovršeno!",
                filename=Path(saved_files[-1]).name if saved_files else "",
            )
        )

    return DownloadResult(
        title=title,
        output_dir=str(output_path),
        saved_path=saved_files[-1] if saved_files else None,
        count=max(1, count),
    )

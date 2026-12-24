"""Moderno Windows 11 GUI sučelje aplikacije (CustomTkinter)."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable

import customtkinter as ctk

from src import APP_NAME, APP_TITLE, APP_VERSION
from src.config import (
    AppSettings,
    find_ffmpeg,
    get_ffmpeg_location,
    get_resource_path,
    load_settings,
    save_settings,
)
from src.downloader import (
    CancelledError,
    DownloadOptions,
    DownloadResult,
    MediaInfo,
    ProgressUpdate,
    download_media,
    fetch_info,
    format_duration,
    is_valid_url,
)

try:
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]


VIDEO_QUALITY_LABELS: dict[str, str] = {
    "Najbolja": "best",
    "2160p (4K)": "2160",
    "1440p (2K)": "1440",
    "1080p (Full HD)": "1080",
    "720p (HD)": "720",
    "480p": "480",
    "360p": "360",
}
VIDEO_QUALITY_VALUES: dict[str, str] = {v: k for k, v in VIDEO_QUALITY_LABELS.items()}

AUDIO_QUALITY_LABELS: dict[str, str] = {
    "320 kbps (najbolje)": "320",
    "256 kbps": "256",
    "192 kbps": "192",
    "128 kbps": "128",
    "VBR (promjenjivo)": "0",
}
AUDIO_QUALITY_VALUES: dict[str, str] = {v: k for k, v in AUDIO_QUALITY_LABELS.items()}

THEME_LABELS: dict[str, str] = {
    "Sustav": "System",
    "Tamna": "Dark",
    "Svijetla": "Light",
}
THEME_VALUES: dict[str, str] = {v: k for k, v in THEME_LABELS.items()}


def _get_font_family() -> str:
    if sys.platform == "win32":
        return "Segoe UI"
    if sys.platform == "darwin":
        return "SF Pro Text"
    return "DejaVu Sans"


def _open_folder(path: str) -> None:
    target = Path(path)
    target.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])


class YouTubeDownloaderApp(ctk.CTk):
    """Glavni prozor aplikacije YTP-PP2."""

    def __init__(self) -> None:
        super().__init__()

        self.settings: AppSettings = load_settings()
        self.ffmpeg_exe: str | None = find_ffmpeg()
        self.ffmpeg_location: str | None = get_ffmpeg_location()
        self.font_family = _get_font_family()

        self._cancel_event = threading.Event()
        self._is_busy = False
        self._current_info: MediaInfo | None = None
        self._thumb_ctk_image: ctk.CTkImage | None = None

        ctk.set_appearance_mode(self.settings.appearance_mode)
        ctk.set_default_color_theme("blue")

        self.title(APP_TITLE)
        self.geometry("780x760")
        self.minsize(680, 680)
        self._set_window_icon()

        self._build_ui()
        self._apply_settings_to_ui()
        self._refresh_ffmpeg_badge()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _set_window_icon(self) -> None:
        icon_path = get_resource_path("assets", "icon.ico")
        if sys.platform == "win32" and icon_path.is_file():
            try:
                self.iconbitmap(str(icon_path))
            except Exception:
                pass

    def _font(self, size: int = 13, weight: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont(family=self.font_family, size=size, weight=weight)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        # ---- 1. Zaglavlje ----
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            title_box,
            text=APP_NAME,
            font=self._font(24, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            title_box,
            text="Preuzimanje audio i video datoteka s YouTubea",
            font=self._font(12),
            text_color=("gray35", "gray65"),
        ).grid(row=1, column=0, sticky="w")

        controls_box = ctk.CTkFrame(header, fg_color="transparent")
        controls_box.grid(row=0, column=1, sticky="e")

        self.ffmpeg_badge = ctk.CTkButton(
            controls_box,
            text="FFmpeg...",
            width=140,
            height=28,
            corner_radius=14,
            font=self._font(11, "bold"),
            command=self._on_ffmpeg_badge_click,
        )
        self.ffmpeg_badge.grid(row=0, column=0, padx=(0, 10))

        self.theme_menu = ctk.CTkOptionMenu(
            controls_box,
            values=list(THEME_LABELS.keys()),
            width=105,
            height=28,
            corner_radius=8,
            font=self._font(12),
            command=self._on_theme_change,
        )
        self.theme_menu.grid(row=0, column=1)

        # ---- 2. Kartica: YouTube link i pregled ----
        url_card = ctk.CTkFrame(self, corner_radius=12, border_width=1, border_color=("gray80", "gray25"))
        url_card.grid(row=1, column=0, sticky="ew", padx=20, pady=6)
        url_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            url_card,
            text="YouTube link",
            font=self._font(13, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(12, 6))

        self.url_entry = ctk.CTkEntry(
            url_card,
            placeholder_text="Zalijepite YouTube link (video, Shorts, Music ili playlista)...",
            height=38,
            corner_radius=8,
            font=self._font(13),
        )
        self.url_entry.grid(row=1, column=0, sticky="ew", padx=(16, 8), pady=(0, 12))
        self.url_entry.bind("<Return>", lambda _e: self._on_fetch_info())

        self.paste_btn = ctk.CTkButton(
            url_card,
            text="Zalijepi",
            width=84,
            height=38,
            corner_radius=8,
            fg_color=("gray85", "gray28"),
            hover_color=("gray75", "gray36"),
            text_color=("gray10", "gray95"),
            font=self._font(12, "bold"),
            command=self._on_paste_url,
        )
        self.paste_btn.grid(row=1, column=1, padx=(0, 8), pady=(0, 12))

        self.fetch_btn = ctk.CTkButton(
            url_card,
            text="Dohvati info",
            width=116,
            height=38,
            corner_radius=8,
            font=self._font(12, "bold"),
            command=self._on_fetch_info,
        )
        self.fetch_btn.grid(row=1, column=2, padx=(0, 16), pady=(0, 12))

        # Pregled dohvaćenog videa
        self.preview_frame = ctk.CTkFrame(url_card, corner_radius=10, fg_color=("gray92", "gray18"))
        self.preview_frame.grid(row=2, column=0, columnspan=3, sticky="ew", padx=16, pady=(0, 12))
        self.preview_frame.grid_columnconfigure(1, weight=1)

        self.thumb_label = ctk.CTkLabel(
            self.preview_frame,
            text="Nema\npregleda",
            width=144,
            height=81,
            corner_radius=8,
            fg_color=("gray82", "gray25"),
            text_color=("gray40", "gray65"),
            font=self._font(11),
        )
        self.thumb_label.grid(row=0, column=0, rowspan=2, padx=10, pady=10)

        self.preview_title = ctk.CTkLabel(
            self.preview_frame,
            text="Unesite link i kliknite 'Dohvati info' za pregled sadržaja (ili odmah 'Preuzmi').",
            font=self._font(13, "bold"),
            anchor="w",
            justify="left",
            wraplength=490,
        )
        self.preview_title.grid(row=0, column=1, sticky="sw", padx=(2, 12), pady=(12, 2))

        self.preview_meta = ctk.CTkLabel(
            self.preview_frame,
            text="Podržani su pojedinačni videi, YouTube Music i playliste.",
            font=self._font(11),
            text_color=("gray35", "gray68"),
            anchor="w",
            justify="left",
        )
        self.preview_meta.grid(row=1, column=1, sticky="nw", padx=(2, 12), pady=(0, 12))

        # ---- 3. Kartica: Format, kvaliteta i opcije ----
        options_card = ctk.CTkFrame(self, corner_radius=12, border_width=1, border_color=("gray80", "gray25"))
        options_card.grid(row=2, column=0, sticky="ew", padx=20, pady=6)
        options_card.grid_columnconfigure((0, 1), weight=1)

        top_opt_row = ctk.CTkFrame(options_card, fg_color="transparent")
        top_opt_row.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(12, 8))
        top_opt_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            top_opt_row,
            text="Način preuzimanja",
            font=self._font(13, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 14))

        self.mode_switch = ctk.CTkSegmentedButton(
            top_opt_row,
            values=["Video", "Audio"],
            height=34,
            font=self._font(13, "bold"),
            command=self._on_mode_change,
        )
        self.mode_switch.grid(row=0, column=1, sticky="w")

        # Format i kvaliteta
        fmt_box = ctk.CTkFrame(options_card, fg_color="transparent")
        fmt_box.grid(row=1, column=0, sticky="ew", padx=(16, 10), pady=4)
        fmt_box.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(fmt_box, text="Format datoteke", font=self._font(12)).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.format_menu = ctk.CTkOptionMenu(
            fmt_box,
            values=["MP4", "MKV", "WEBM"],
            height=34,
            corner_radius=8,
            font=self._font(13),
            command=self._on_format_change,
        )
        self.format_menu.grid(row=1, column=0, sticky="ew")

        q_box = ctk.CTkFrame(options_card, fg_color="transparent")
        q_box.grid(row=1, column=1, sticky="ew", padx=(10, 16), pady=4)
        q_box.grid_columnconfigure(0, weight=1)
        self.quality_label = ctk.CTkLabel(q_box, text="Kvaliteta videa", font=self._font(12))
        self.quality_label.grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.quality_menu = ctk.CTkOptionMenu(
            q_box,
            values=list(VIDEO_QUALITY_LABELS.keys()),
            height=34,
            corner_radius=8,
            font=self._font(13),
        )
        self.quality_menu.grid(row=1, column=0, sticky="ew")

        # Dodatne opcije
        checks_frame = ctk.CTkFrame(options_card, fg_color="transparent")
        checks_frame.grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(10, 14))
        checks_frame.grid_columnconfigure((0, 1), weight=1)

        self.meta_var = ctk.BooleanVar(value=True)
        self.thumb_var = ctk.BooleanVar(value=True)
        self.subs_var = ctk.BooleanVar(value=False)
        self.playlist_var = ctk.BooleanVar(value=False)

        self.meta_check = ctk.CTkCheckBox(
            checks_frame,
            text="Ugradi metapodatke (naslov, autor)",
            variable=self.meta_var,
            font=self._font(12),
        )
        self.meta_check.grid(row=0, column=0, sticky="w", pady=4)

        self.thumb_check = ctk.CTkCheckBox(
            checks_frame,
            text="Ugradi naslovnicu (cover / thumbnail)",
            variable=self.thumb_var,
            font=self._font(12),
        )
        self.thumb_check.grid(row=0, column=1, sticky="w", pady=4)

        self.subs_check = ctk.CTkCheckBox(
            checks_frame,
            text="Preuzmi titlove (hr, en)",
            variable=self.subs_var,
            font=self._font(12),
        )
        self.subs_check.grid(row=1, column=0, sticky="w", pady=4)

        self.playlist_check = ctk.CTkCheckBox(
            checks_frame,
            text="Preuzmi cijelu playlistu",
            variable=self.playlist_var,
            font=self._font(12),
        )
        self.playlist_check.grid(row=1, column=1, sticky="w", pady=4)

        # ---- 4. Kartica: Mapa za spremanje i gumbi ----
        dest_card = ctk.CTkFrame(self, corner_radius=12, border_width=1, border_color=("gray80", "gray25"))
        dest_card.grid(row=3, column=0, sticky="ew", padx=20, pady=6)
        dest_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            dest_card,
            text="Mapa za spremanje",
            font=self._font(13, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(12, 6))

        self.dir_entry = ctk.CTkEntry(
            dest_card,
            height=36,
            corner_radius=8,
            font=self._font(12),
        )
        self.dir_entry.grid(row=1, column=0, sticky="ew", padx=(16, 8), pady=(0, 12))

        self.browse_btn = ctk.CTkButton(
            dest_card,
            text="Odaberi...",
            width=96,
            height=36,
            corner_radius=8,
            fg_color=("gray85", "gray28"),
            hover_color=("gray75", "gray36"),
            text_color=("gray10", "gray95"),
            font=self._font(12, "bold"),
            command=self._on_browse_dir,
        )
        self.browse_btn.grid(row=1, column=1, padx=(0, 8), pady=(0, 12))

        self.open_dir_btn = ctk.CTkButton(
            dest_card,
            text="Otvori mapu",
            width=102,
            height=36,
            corner_radius=8,
            fg_color=("gray85", "gray28"),
            hover_color=("gray75", "gray36"),
            text_color=("gray10", "gray95"),
            font=self._font(12, "bold"),
            command=self._on_open_dir,
        )
        self.open_dir_btn.grid(row=1, column=2, padx=(0, 16), pady=(0, 12))

        actions_row = ctk.CTkFrame(dest_card, fg_color="transparent")
        actions_row.grid(row=2, column=0, columnspan=3, sticky="ew", padx=16, pady=(0, 14))
        actions_row.grid_columnconfigure(0, weight=1)

        self.download_btn = ctk.CTkButton(
            actions_row,
            text="Preuzmi",
            height=42,
            corner_radius=10,
            font=self._font(14, "bold"),
            command=self._on_start_download,
        )
        self.download_btn.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.cancel_btn = ctk.CTkButton(
            actions_row,
            text="Prekini",
            width=120,
            height=42,
            corner_radius=10,
            fg_color=("#c42b1c", "#a4262c"),
            hover_color=("#a82316", "#8c1e23"),
            font=self._font(13, "bold"),
            state="disabled",
            command=self._on_cancel,
        )
        self.cancel_btn.grid(row=0, column=1)

        # ---- 5. Kartica: Napredak i dnevnik ----
        progress_card = ctk.CTkFrame(self, corner_radius=12, border_width=1, border_color=("gray80", "gray25"))
        progress_card.grid(row=4, column=0, sticky="nsew", padx=20, pady=(6, 8))
        progress_card.grid_columnconfigure(0, weight=1)
        progress_card.grid_rowconfigure(2, weight=1)

        status_row = ctk.CTkFrame(progress_card, fg_color="transparent")
        status_row.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        status_row.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            status_row,
            text="Spremno za preuzimanje.",
            font=self._font(12, "bold"),
            anchor="w",
        )
        self.status_label.grid(row=0, column=0, sticky="w")

        self.stats_label = ctk.CTkLabel(
            status_row,
            text="",
            font=self._font(11),
            text_color=("gray35", "gray68"),
            anchor="e",
        )
        self.stats_label.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(progress_card, height=12, corner_radius=6)
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=16, pady=(4, 10))
        self.progress_bar.set(0.0)

        self.log_box = ctk.CTkTextbox(
            progress_card,
            corner_radius=8,
            font=ctk.CTkFont(family="Consolas" if sys.platform == "win32" else "DejaVu Sans Mono", size=11),
            state="disabled",
            wrap="word",
        )
        self.log_box.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 8))

        log_footer = ctk.CTkFrame(progress_card, fg_color="transparent")
        log_footer.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 10))
        log_footer.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            log_footer,
            text=f"v{APP_VERSION} • Preuzimajte samo sadržaj na koji imate prava.",
            font=self._font(11),
            text_color=("gray45", "gray60"),
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            log_footer,
            text="Očisti log",
            width=84,
            height=26,
            corner_radius=6,
            fg_color=("gray85", "gray28"),
            hover_color=("gray75", "gray36"),
            text_color=("gray10", "gray95"),
            font=self._font(11),
            command=self._clear_log,
        ).grid(row=0, column=1, sticky="e")

    def _apply_settings_to_ui(self) -> None:
        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, self.settings.download_dir)

        mode_label = "Audio" if self.settings.mode == "audio" else "Video"
        self.mode_switch.set(mode_label)
        self.meta_var.set(self.settings.embed_metadata)
        self.thumb_var.set(self.settings.embed_thumbnail)
        self.subs_var.set(self.settings.download_subtitles)
        self.playlist_var.set(self.settings.download_playlist)

        theme_label = THEME_VALUES.get(self.settings.appearance_mode, "Sustav")
        self.theme_menu.set(theme_label)

        self._sync_mode_controls(mode_label)

    def _sync_mode_controls(self, mode_label: str) -> None:
        if mode_label == "Audio":
            self.format_menu.configure(values=["MP3", "M4A", "FLAC", "WAV", "OPUS"])
            self.format_menu.set(self.settings.audio_format.upper())
            self.quality_label.configure(text="Kvaliteta zvuka")
            self.quality_menu.configure(values=list(AUDIO_QUALITY_LABELS.keys()))
            self.quality_menu.set(AUDIO_QUALITY_VALUES.get(self.settings.audio_quality, "320 kbps (najbolje)"))
            self.subs_check.configure(state="disabled")
            self._sync_format_controls(self.settings.audio_format.upper())
        else:
            self.format_menu.configure(values=["MP4", "MKV", "WEBM"])
            self.format_menu.set(self.settings.video_format.upper())
            self.quality_label.configure(text="Kvaliteta videa")
            self.quality_menu.configure(values=list(VIDEO_QUALITY_LABELS.keys()), state="normal")
            self.quality_menu.set(VIDEO_QUALITY_VALUES.get(self.settings.video_quality, "1080p (Full HD)"))
            self.subs_check.configure(state="normal")
            self._sync_format_controls(self.settings.video_format.upper())

    def _sync_format_controls(self, format_label: str) -> None:
        fmt = format_label.lower()
        is_audio = self.mode_switch.get() == "Audio"

        if is_audio:
            if fmt in ("flac", "wav"):
                self.quality_menu.configure(state="disabled")
            else:
                self.quality_menu.configure(state="normal")

        # WAV ne podržava ugrađivanje naslovnice; WEBM ne podržava ugrađivanje naslovnice
        if fmt in ("wav", "webm"):
            self.thumb_check.configure(state="disabled")
        else:
            self.thumb_check.configure(state="normal")

    def _collect_settings(self) -> AppSettings:
        is_audio = self.mode_switch.get() == "Audio"
        fmt_lower = self.format_menu.get().lower()

        video_format = self.settings.video_format
        video_quality = self.settings.video_quality
        audio_format = self.settings.audio_format
        audio_quality = self.settings.audio_quality

        if is_audio:
            audio_format = fmt_lower
            audio_quality = AUDIO_QUALITY_LABELS.get(self.quality_menu.get(), "320")
        else:
            video_format = fmt_lower
            video_quality = VIDEO_QUALITY_LABELS.get(self.quality_menu.get(), "1080")

        return AppSettings(
            download_dir=self.dir_entry.get().strip() or self.settings.download_dir,
            mode="audio" if is_audio else "video",
            video_format=video_format,
            video_quality=video_quality,
            audio_format=audio_format,
            audio_quality=audio_quality,
            embed_metadata=bool(self.meta_var.get()),
            embed_thumbnail=bool(self.thumb_var.get()),
            download_subtitles=bool(self.subs_var.get()),
            download_playlist=bool(self.playlist_var.get()),
            appearance_mode=THEME_LABELS.get(self.theme_menu.get(), "System"),
        )

    def _persist_settings(self) -> None:
        self.settings = self._collect_settings()
        try:
            save_settings(self.settings)
        except OSError:
            pass

    def _refresh_ffmpeg_badge(self) -> None:
        self.ffmpeg_exe = find_ffmpeg()
        self.ffmpeg_location = get_ffmpeg_location()
        if self.ffmpeg_exe:
            self.ffmpeg_badge.configure(
                text="● FFmpeg spreman",
                fg_color=("#dff6dd", "#1c3b24"),
                hover_color=("#cceccc", "#244d2e"),
                text_color=("#107c10", "#6ccb5f"),
            )
        else:
            self.ffmpeg_badge.configure(
                text="▲ FFmpeg nedostaje",
                fg_color=("#fff4ce", "#4a3b10"),
                hover_color=("#f9e5a0", "#5e4a14"),
                text_color=("#8a5700", "#fce100"),
            )

    def _on_ffmpeg_badge_click(self) -> None:
        self._refresh_ffmpeg_badge()
        if self.ffmpeg_exe:
            messagebox.showinfo(
                "FFmpeg status",
                f"FFmpeg je pronađen i spreman za spajanje HD videa te konverziju zvuka (MP3, FLAC, WAV).\n\nPutanja:\n{self.ffmpeg_exe}",
            )
        else:
            messagebox.showwarning(
                "FFmpeg nije pronađen",
                "FFmpeg je potreban za spajanje Full HD/4K videa sa zvukom te za konverziju u MP3/FLAC/WAV.\n\n"
                "Instalacija na Windows 11 (u PowerShell ili Terminal):\n"
                "winget install Gyan.FFmpeg\n\n"
                "Alternativno, kopirajte ffmpeg.exe u istu mapu gdje je program, "
                "zatim ponovno kliknite ovu oznaku.",
            )

    def _on_theme_change(self, theme_label: str) -> None:
        mode = THEME_LABELS.get(theme_label, "System")
        ctk.set_appearance_mode(mode)
        self.settings.appearance_mode = mode
        self._persist_settings()

    def _on_mode_change(self, mode_label: str) -> None:
        self._sync_mode_controls(mode_label)
        self._persist_settings()

    def _on_format_change(self, format_label: str) -> None:
        self._sync_format_controls(format_label)
        self._persist_settings()

    def _on_paste_url(self) -> None:
        try:
            text = self.clipboard_get().strip()
        except Exception:
            text = ""
        if text:
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, text)
            if is_valid_url(text) and not self._is_busy:
                self._on_fetch_info()

    def _on_browse_dir(self) -> None:
        initial = self.dir_entry.get().strip() or str(Path.home())
        chosen = filedialog.askdirectory(initialdir=initial, title="Odaberite mapu za spremanje")
        if chosen:
            self.dir_entry.delete(0, "end")
            self.dir_entry.insert(0, chosen)
            self._persist_settings()

    def _on_open_dir(self) -> None:
        folder = self.dir_entry.get().strip() or self.settings.download_dir
        try:
            _open_folder(folder)
        except Exception as exc:
            messagebox.showerror("Greška", f"Nije moguće otvoriti mapu:\n{exc}")

    def _append_log(self, text: str) -> None:
        def _write() -> None:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"{text}\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.after(0, _write)

    def _clear_log(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        self._is_busy = busy
        state_idle = "disabled" if busy else "normal"
        self.download_btn.configure(state=state_idle)
        self.fetch_btn.configure(state=state_idle)
        self.paste_btn.configure(state=state_idle)
        self.cancel_btn.configure(state="normal" if busy else "disabled")

    def _run_async(self, target: Callable[[], None]) -> None:
        threading.Thread(target=target, daemon=True).start()

    def _on_fetch_info(self) -> None:
        if self._is_busy:
            return
        url = self.url_entry.get().strip()
        if not is_valid_url(url):
            messagebox.showwarning(
                "Neispravan link",
                "Unesite valjani YouTube link (npr. https://www.youtube.com/watch?v=...).",
            )
            return

        self._set_busy(True)
        self.status_label.configure(text="Dohvaćanje podataka o videu...")
        self.stats_label.configure(text="")
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()
        self._append_log(f"Provjeravam link: {url}")

        def _worker() -> None:
            try:
                info = fetch_info(url, ffmpeg_location=self.ffmpeg_location)
                self.after(0, lambda i=info: self._on_info_loaded(i))
            except Exception as exc:
                msg = str(exc)
                self.after(0, lambda m=msg: self._on_fetch_error(m))

        self._run_async(_worker)

    def _on_info_loaded(self, info: MediaInfo) -> None:
        self._current_info = info
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self._set_busy(False)
        self.status_label.configure(text="Podaci dohvaćeni. Spremno za preuzimanje.")

        self.preview_title.configure(text=info.title)
        meta_parts: list[str] = []
        if info.uploader:
            meta_parts.append(info.uploader)
        if info.is_playlist:
            meta_parts.append(f"Playlista ({info.playlist_count} stavki)")
            self.playlist_var.set(True)
        else:
            if info.duration is not None:
                meta_parts.append(f"Trajanje: {format_duration(info.duration)}")
            if info.available_heights:
                meta_parts.append(f"Max rezolucija: {info.available_heights[0]}p")

        self.preview_meta.configure(text="  •  ".join(meta_parts) if meta_parts else "YouTube sadržaj")
        self._append_log(f"Pronađeno: {info.title}")

        if info.thumbnail_url and Image is not None:
            self._run_async(lambda u=info.thumbnail_url: self._load_thumbnail(u))

    def _load_thumbnail(self, url: str) -> None:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read()
            pil_img = Image.open(io.BytesIO(raw)).convert("RGBA")
            pil_img = pil_img.resize((144, 81), Image.Resampling.LANCZOS)

            if ImageDraw is not None:
                mask = Image.new("L", pil_img.size, 0)
                draw = ImageDraw.Draw(mask)
                draw.rounded_rectangle([(0, 0), pil_img.size], radius=10, fill=255)
                pil_img.putalpha(mask)

            def _apply() -> None:
                self._thumb_ctk_image = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(144, 81))
                self.thumb_label.configure(image=self._thumb_ctk_image, text="")

            self.after(0, _apply)
        except Exception:
            pass

    def _on_fetch_error(self, message: str) -> None:
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self._set_busy(False)
        self.status_label.configure(text="Greška pri dohvaćanju podataka.")
        self._append_log(f"Greška: {message}")
        messagebox.showerror("Greška pri dohvaćanju", message)

    def _on_start_download(self) -> None:
        if self._is_busy:
            return
        url = self.url_entry.get().strip()
        if not is_valid_url(url):
            messagebox.showwarning(
                "Neispravan link",
                "Unesite valjani YouTube link (npr. https://www.youtube.com/watch?v=...).",
            )
            return

        self._persist_settings()
        self._refresh_ffmpeg_badge()

        options = DownloadOptions(
            url=url,
            output_dir=self.settings.download_dir,
            mode=self.settings.mode,
            video_format=self.settings.video_format,
            video_quality=self.settings.video_quality,
            audio_format=self.settings.audio_format,
            audio_quality=self.settings.audio_quality,
            embed_metadata=self.settings.embed_metadata,
            embed_thumbnail=self.settings.embed_thumbnail,
            download_subtitles=self.settings.download_subtitles,
            download_playlist=self.settings.download_playlist,
        )

        self._cancel_event.clear()
        self._set_busy(True)
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self.status_label.configure(text="Priprema preuzimanja...")
        self.stats_label.configure(text="")

        target_fmt = options.audio_format.upper() if options.mode == "audio" else f"{options.video_format.upper()} ({options.video_quality})"
        self._append_log(f"Započinjem preuzimanje [{target_fmt}]: {url}")

        def _on_progress(update: ProgressUpdate) -> None:
            def _apply() -> None:
                self.progress_bar.set(update.percent)
                self.status_label.configure(text=update.message)
                stats_parts = [p for p in (update.speed_text, update.eta_text) if p]
                self.stats_label.configure(text="  •  ".join(stats_parts))

            self.after(0, _apply)

        def _worker() -> None:
            try:
                result = download_media(
                    options=options,
                    on_progress=_on_progress,
                    on_log=self._append_log,
                    cancel_event=self._cancel_event,
                    ffmpeg_location=self.ffmpeg_location,
                )
                self.after(0, lambda r=result: self._on_download_success(r))
            except CancelledError:
                self.after(0, self._on_download_cancelled)
            except Exception as exc:
                msg = str(exc)
                self.after(0, lambda m=msg: self._on_download_error(m))

        self._run_async(_worker)

    def _on_cancel(self) -> None:
        if not self._is_busy:
            return
        self._cancel_event.set()
        self.status_label.configure(text="Prekidanje preuzimanja...")
        self._append_log("Zatražen prekid preuzimanja...")

    def _on_download_success(self, result: DownloadResult) -> None:
        self._set_busy(False)
        self.progress_bar.set(1.0)
        self.status_label.configure(text="Preuzimanje uspješno dovršeno!")
        self.stats_label.configure(text="")
        if result.saved_path:
            self._append_log(f"Spremljeno: {result.saved_path}")
        else:
            self._append_log(f"Dovršeno u mapi: {result.output_dir}")

        if messagebox.askyesno(
            "Preuzimanje dovršeno",
            f"Uspješno preuzeto: {result.title}\n\nŽelite li otvoriti mapu s preuzetim datotekama?",
        ):
            self._on_open_dir()

    def _on_download_cancelled(self) -> None:
        self._set_busy(False)
        self.progress_bar.set(0.0)
        self.status_label.configure(text="Preuzimanje je prekinuto.")
        self.stats_label.configure(text="")
        self._append_log("Preuzimanje je prekinuto.")

    def _on_download_error(self, message: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(0.0)
        self.status_label.configure(text="Preuzimanje nije uspjelo.")
        self.stats_label.configure(text="")
        self._append_log(f"Greška: {message}")
        messagebox.showerror("Greška pri preuzimanju", message)

    def _on_close(self) -> None:
        if self._is_busy:
            if not messagebox.askyesno(
                "Preuzimanje u tijeku",
                "Preuzimanje je još uvijek u tijeku. Želite li prekinuti i zatvoriti program?",
            ):
                return
            self._cancel_event.set()
        self._persist_settings()
        self.destroy()


def run_app() -> None:
    """Pokreće GUI aplikaciju."""
    app = YouTubeDownloaderApp()
    app.mainloop()

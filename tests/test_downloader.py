"""Jedinični testovi za YTP-PP2 konfiguraciju i downloader modul."""

from __future__ import annotations

import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from src.config import AppSettings, load_settings, save_settings
from src.downloader import (
    CancelledError,
    DownloadOptions,
    build_ydl_options,
    download_media,
    fetch_info,
    format_bytes,
    format_duration,
    format_eta,
    format_speed,
    is_playlist_url,
    is_valid_url,
    parse_progress_hook,
    sanitize_ansi,
)


class TestUrlAndFormatting(unittest.TestCase):
    def test_valid_youtube_urls(self) -> None:
        valid = [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://m.youtube.com/watch?v=abc123",
            "https://music.youtube.com/watch?v=abc123",
            "https://www.youtube.com/playlist?list=PL123456",
            "https://youtube.com/shorts/abc123",
        ]
        for url in valid:
            with self.subTest(url=url):
                self.assertTrue(is_valid_url(url))

    def test_invalid_urls(self) -> None:
        invalid = [
            "",
            "   ",
            "not-a-url",
            "ftp://youtube.com/watch?v=123",
            "https://example.com/watch?v=123",
            "https://evil-youtube.com/watch?v=123",
        ]
        for url in invalid:
            with self.subTest(url=url):
                self.assertFalse(is_valid_url(url))

    def test_playlist_detection(self) -> None:
        self.assertTrue(is_playlist_url("https://www.youtube.com/playlist?list=PL123"))
        self.assertTrue(is_playlist_url("https://www.youtube.com/watch?v=abc&list=PL123"))
        self.assertFalse(is_playlist_url("https://www.youtube.com/watch?v=abc"))

    def test_formatters(self) -> None:
        self.assertEqual(format_duration(None), "—")
        self.assertEqual(format_duration(65), "01:05")
        self.assertEqual(format_duration(3723), "1:02:03")

        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(2048), "2.0 KB")
        self.assertEqual(format_bytes(5 * 1024 * 1024), "5.0 MB")

        self.assertEqual(format_speed(None), "")
        self.assertEqual(format_speed(2 * 1024 * 1024), "2.0 MB/s")
        self.assertEqual(format_eta(90), "ETA 01:30")
        self.assertEqual(format_eta(None), "")
        self.assertEqual(sanitize_ansi("\x1b[31mERROR:\x1b[0m test"), "ERROR: test")


class TestBuildYdlOptions(unittest.TestCase):
    def test_video_mp4_with_ffmpeg(self) -> None:
        opts = build_ydl_options(
            DownloadOptions(
                url="https://www.youtube.com/watch?v=abc",
                output_dir="/tmp/out",
                mode="video",
                video_format="mp4",
                video_quality="1080",
                embed_metadata=True,
                embed_thumbnail=True,
            ),
            ffmpeg_location="/usr/bin",
        )
        self.assertEqual(opts["merge_output_format"], "mp4")
        self.assertEqual(opts["ffmpeg_location"], "/usr/bin")
        self.assertTrue(opts["windowsfilenames"])
        self.assertTrue(opts["noplaylist"])
        self.assertTrue(opts["writethumbnail"])
        self.assertIn("res:1080", opts["format_sort"])
        pp_keys = [p["key"] for p in opts["postprocessors"]]
        self.assertEqual(pp_keys, ["FFmpegMetadata", "EmbedThumbnail"])

    def test_video_without_ffmpeg_uses_single_stream(self) -> None:
        opts = build_ydl_options(
            DownloadOptions(
                url="https://www.youtube.com/watch?v=abc",
                output_dir="/tmp/out",
                mode="video",
                video_format="mp4",
                video_quality="720",
            ),
            ffmpeg_location=None,
        )
        self.assertNotIn("merge_output_format", opts)
        self.assertNotIn("postprocessors", opts)
        self.assertNotIn("bestvideo", opts["format"])

    def test_audio_mp3_options(self) -> None:
        opts = build_ydl_options(
            DownloadOptions(
                url="https://www.youtube.com/watch?v=abc",
                output_dir="/tmp/out",
                mode="audio",
                audio_format="mp3",
                audio_quality="320",
                embed_metadata=True,
                embed_thumbnail=True,
            ),
            ffmpeg_location="/usr/bin",
        )
        extract = opts["postprocessors"][0]
        self.assertEqual(extract["key"], "FFmpegExtractAudio")
        self.assertEqual(extract["preferredcodec"], "mp3")
        self.assertEqual(extract["preferredquality"], "320")
        pp_keys = [p["key"] for p in opts["postprocessors"]]
        self.assertIn("FFmpegMetadata", pp_keys)
        self.assertIn("EmbedThumbnail", pp_keys)

    def test_audio_wav_skips_quality_and_thumbnail(self) -> None:
        opts = build_ydl_options(
            DownloadOptions(
                url="https://www.youtube.com/watch?v=abc",
                output_dir="/tmp/out",
                mode="audio",
                audio_format="wav",
                audio_quality="320",
                embed_thumbnail=True,
            ),
            ffmpeg_location="/usr/bin",
        )
        extract = opts["postprocessors"][0]
        self.assertEqual(extract["preferredcodec"], "wav")
        self.assertNotIn("preferredquality", extract)
        self.assertNotIn("writethumbnail", opts)
        pp_keys = [p["key"] for p in opts["postprocessors"]]
        self.assertNotIn("EmbedThumbnail", pp_keys)

    def test_playlist_and_subtitles_options(self) -> None:
        opts = build_ydl_options(
            DownloadOptions(
                url="https://www.youtube.com/playlist?list=PL123",
                output_dir="/tmp/out",
                mode="video",
                video_format="mkv",
                video_quality="best",
                download_subtitles=True,
                download_playlist=True,
            ),
            ffmpeg_location="/usr/bin",
        )
        self.assertFalse(opts["noplaylist"])
        self.assertTrue(opts["ignoreerrors"])
        self.assertIn("%(playlist_title)s", opts["outtmpl"])
        self.assertIn("%(playlist_index)02d", opts["outtmpl"])
        self.assertTrue(opts["writesubtitles"])
        pp_keys = [p["key"] for p in opts["postprocessors"]]
        self.assertIn("FFmpegEmbedSubtitle", pp_keys)


class TestProgressParsing(unittest.TestCase):
    def test_downloading_progress_with_playlist(self) -> None:
        update = parse_progress_hook(
            {
                "status": "downloading",
                "downloaded_bytes": 5 * 1024 * 1024,
                "total_bytes": 10 * 1024 * 1024,
                "speed": 2 * 1024 * 1024,
                "eta": 5,
                "filename": "/tmp/video.mp4",
                "info_dict": {"playlist_index": 2, "n_entries": 5},
            }
        )
        self.assertIsNotNone(update)
        assert update is not None
        self.assertEqual(update.status, "downloading")
        self.assertAlmostEqual(update.percent, 0.5)
        self.assertIn("[2/5]", update.message)
        self.assertEqual(update.speed_text, "2.0 MB/s")
        self.assertEqual(update.eta_text, "ETA 00:05")
        self.assertEqual(update.filename, "video.mp4")

    def test_finished_progress(self) -> None:
        update = parse_progress_hook({"status": "finished", "filename": "/tmp/song.mp3"})
        self.assertIsNotNone(update)
        assert update is not None
        self.assertEqual(update.status, "processing")
        self.assertAlmostEqual(update.percent, 0.98)


class TestSettingsPersistence(unittest.TestCase):
    def test_save_and_load_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            settings_file = Path(tmp) / "settings.json"
            original = AppSettings(
                download_dir=str(Path(tmp) / "dl"),
                mode="audio",
                audio_format="flac",
                embed_thumbnail=False,
                appearance_mode="Dark",
            )
            save_settings(original, settings_file)
            loaded = load_settings(settings_file)
            self.assertEqual(loaded, original)

    def test_corrupted_settings_falls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            settings_file = Path(tmp) / "settings.json"
            settings_file.write_text("{not valid json", encoding="utf-8")
            loaded = load_settings(settings_file)
            self.assertEqual(loaded.mode, "video")
            self.assertEqual(loaded.video_format, "mp4")


class TestMockedYtDlp(unittest.TestCase):
    def _make_fake_ytdlp(self, extract_fn):
        mod = types.ModuleType("yt_dlp")

        class FakeYoutubeDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def extract_info(self, url, download=True):
                return extract_fn(self.opts, url, download)

        mod.YoutubeDL = FakeYoutubeDL
        return mod

    def test_fetch_info_single_video(self) -> None:
        fake = self._make_fake_ytdlp(
            lambda _opts, _url, _dl: {
                "title": "Test Video",
                "uploader": "Test Channel",
                "duration": 185,
                "thumbnail": "https://img.example/thumb.jpg",
                "formats": [
                    {"height": 720, "vcodec": "avc1"},
                    {"height": 1080, "vcodec": "vp9"},
                    {"height": None, "vcodec": "none"},
                ],
            }
        )
        with patch.dict(sys.modules, {"yt_dlp": fake}):
            info = fetch_info("https://www.youtube.com/watch?v=test123")
        self.assertEqual(info.title, "Test Video")
        self.assertEqual(info.uploader, "Test Channel")
        self.assertEqual(info.duration, 185)
        self.assertFalse(info.is_playlist)
        self.assertEqual(info.available_heights, [1080, 720])

    def test_download_cancellation(self) -> None:
        cancel_event = threading.Event()
        cancel_event.set()

        def _extract(opts, _url, _dl):
            opts["progress_hooks"][0]({"status": "downloading", "downloaded_bytes": 10, "total_bytes": 100})

        fake = self._make_fake_ytdlp(_extract)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"yt_dlp": fake}):
                with self.assertRaises(CancelledError):
                    download_media(
                        DownloadOptions(url="https://youtu.be/abc", output_dir=tmp),
                        cancel_event=cancel_event,
                    )


if __name__ == "__main__":
    unittest.main()

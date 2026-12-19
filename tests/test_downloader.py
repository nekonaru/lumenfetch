"""test_downloader.py - Test download MP4/MP3 (selector, opts, retry, resolve)."""

import pytest

from core import downloader
from core.downloader import DownloadChoice


def test_format_selector_prefers_compatible_codecs_for_mp4():
    selector = downloader._quality_to_format_selector("Best", "mp4")
    assert "ext=mp4" in selector
    assert "ext=m4a" in selector


def test_format_selector_applies_height_filter():
    selector = downloader._quality_to_format_selector("720p", "mp4")
    assert "height<=720" in selector


def test_format_selector_worst_quality():
    selector = downloader._quality_to_format_selector("Worst", "mp4")
    assert "worstvideo" in selector and "worstaudio" in selector


def test_audio_quality_to_kbps():
    assert downloader._audio_quality_to_kbps("320kbps") == "320"
    assert downloader._audio_quality_to_kbps("Best") == "0"


def test_backoff_delay_grows_and_caps():
    d1 = downloader.backoff_delay(1)
    d2 = downloader.backoff_delay(2)
    d3 = downloader.backoff_delay(3)
    assert 2.0 <= d1 <= 3.0
    assert d2 > d1
    assert d3 > d2
    assert downloader.backoff_delay(99) <= 31.0


def test_video_opts_mp4_embeds_thumbnail(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "video.mp4")
    assert "ext=mp4" in opts["format"]
    assert opts["merge_output_format"] == "mp4"
    assert {"key": "EmbedThumbnail"} in opts["postprocessors"]
    assert opts["writethumbnail"] is True


def test_audio_opts_mp3_extract(tmp_path):
    choice = DownloadChoice(output_kind="audio", quality="320kbps", fmt="mp3")
    opts = downloader._build_ydl_opts(choice, tmp_path / "lagu.mp3")
    assert opts["format"] == "bestaudio/best"
    pp = [p for p in opts["postprocessors"] if p["key"] == "FFmpegExtractAudio"]
    assert len(pp) == 1
    assert pp[0]["preferredcodec"] == "mp3"
    assert pp[0]["preferredquality"] == "320"


def test_build_opts_resume_enabled(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["continuedl"] is True
    assert opts["fragment_retries"] == 3


def test_build_opts_subs_and_metadata(tmp_path):
    choice = DownloadChoice(
        output_kind="video", quality="Best", fmt="mp4", write_subs=True, sub_langs=["en"], embed_metadata=True
    )
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["writesubtitles"] is True
    assert opts["subtitleslangs"] == ["en"]
    assert {"key": "FFmpegMetadata", "add_metadata": True} in opts["postprocessors"]


def test_build_opts_no_subs_by_default(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert "writesubtitles" not in opts


def test_build_opts_uses_cookiefile(tmp_path):
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4", None, str(cookie_file))
    assert opts["cookiefile"] == str(cookie_file)
    assert "cookiesfrombrowser" not in opts


def test_noplaylist_true_by_default(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "video.mp4")
    assert opts["noplaylist"] is True


def test_force_single_item_sets_playlist_items_to_one(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "video.mp4", force_single_item=True)
    assert opts["playlist_items"] == "1"


def test_force_single_item_not_set_by_default(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "video.mp4")
    assert "playlist_items" not in opts


def test_playlist_all_opens_noplaylist_with_index(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_mode="all")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4", force_single_item=False, playlist_all=True)
    assert opts["noplaylist"] is False
    assert "playlist_index" in opts["outtmpl"]
    assert "playlist_items" not in opts


def test_download_single_video_success(tmp_path, monkeypatch):
    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            from pathlib import Path as _P

            _P(f"{base}.mp4").write_bytes(b"fake-video")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul Video"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    result = downloader.download(FakeContent(), choice, tmp_path, "%(platform)s_%(title)s_%(year)s")

    assert result.filepath.suffix == ".mp4"
    assert result.size_bytes == len(b"fake-video")
    assert result.file_count == 1


def test_download_forces_single_item_for_pure_playlist_video(tmp_path, monkeypatch):
    captured_opts = {}

    class FakeYDL:
        def __init__(self, opts):
            captured_opts.update(opts)
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            from pathlib import Path as _P

            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            _P(f"{base}.mp4").write_bytes(b"video pertama doang")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakePlaylistContent:
        url = "https://www.youtube.com/playlist?list=PLxxxxxx"
        platform = "YouTube"
        title = "Judul Playlist"
        entries = [{"url": "video1"}, {"url": "video2"}, {"url": "video3"}]

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    downloader.download(FakePlaylistContent(), choice, tmp_path, "%(platform)s_%(title)s_%(year)s")

    assert captured_opts.get("playlist_items") == "1"


def test_download_playlist_all_finds_indexed_files(tmp_path, monkeypatch):
    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            base = self.opts["outtmpl"].rsplit(".", 1)[0].replace("%(playlist_index,autonumber)d", "1")
            from pathlib import Path as _P

            _P(f"{base}.mp4").write_bytes(b"satu")
            _P(base[:-1] + "2.mp4").write_bytes(b"dua-dua")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakePlaylistContent:
        url = "https://www.youtube.com/playlist?list=PLxxxxxx"
        platform = "YouTube"
        title = "Judul Playlist"
        entries = [{"url": "v1"}, {"url": "v2"}]

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_mode="all")
    result = downloader.download(FakePlaylistContent(), choice, tmp_path, "%(title)s")

    assert result.file_count == 2
    assert result.size_bytes == len(b"satu") + len(b"dua-dua")


def test_download_retries_connection_with_backoff(tmp_path, monkeypatch):
    attempts = []
    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            attempts.append(1)
            if len(attempts) < 3:
                raise downloader.yt_dlp.utils.DownloadError("Connection timed out")
            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            from pathlib import Path as _P

            _P(f"{base}.mp4").write_bytes(b"ok")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    result = downloader.download(FakeContent(), choice, tmp_path, "%(title)s", max_retry=3)

    assert len(attempts) == 3
    assert result.file_count == 1


def test_download_retries_without_cookies_when_cookie_copy_fails(tmp_path, monkeypatch):
    calls = []

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            calls.append("cookiesfrombrowser" in self.opts)
            if "cookiesfrombrowser" in self.opts:
                raise downloader.yt_dlp.utils.DownloadError("Could not copy Chrome cookie database")
            from pathlib import Path as _P

            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            _P(f"{base}.mp4").write_bytes(b"x")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    downloader.download(FakeContent(), choice, tmp_path, "%(title)s", cookies_browser="edge")

    assert calls == [True, False]


@pytest.mark.parametrize(
    "error_msg,expected_kind",
    [
        ("HTTP Error 429: Too Many Requests", "rate_limit"),
        ("rate-limit reached, try again later", "rate_limit"),
        ("This video has been removed by the uploader", "removed"),
        ("Content deleted by owner", "removed"),
        ("no longer available in your country", "removed"),
        ("HTTP Error 404: Not Found", "removed"),
        ("Connection timed out", "connection"),
        ("Private video, sign in required", "private"),
        ("No space left on device", "disk"),
        ("Unexpected response from webpage request", "blocked"),
        ("Could not copy Chrome cookie database", "cookies"),
        ("Failed to decrypt with DPAPI", "cookies"),
        ("some completely unrecognized error message", "unknown"),
    ],
)
def test_classify_error_kinds(error_msg, expected_kind):
    assert downloader._classify_error(Exception(error_msg)) == expected_kind


def test_resolve_final_path_single_item_exact_match(tmp_path):
    dest = tmp_path / "video.mp4"
    dest.write_bytes(b"fake-video-content")

    path, size, count = downloader._resolve_final_path(dest)

    assert path == dest
    assert size == len(b"fake-video-content")
    assert count == 1


def test_resolve_final_path_single_item_changed_extension(tmp_path):
    dest = tmp_path / "video.mp4"
    actual = tmp_path / "video.mkv"
    actual.write_bytes(b"fake-video-content")

    path, size, count = downloader._resolve_final_path(dest)

    assert path == actual
    assert count == 1


def test_resolve_final_path_ignores_leftover_thumbnail(tmp_path):
    dest = tmp_path / "video.mp4"
    (tmp_path / "video.jpg").write_bytes(b"thumbnail-sisa")
    (tmp_path / "video.mkv").write_bytes(b"video-asli-lebih-besar")

    path, size, count = downloader._resolve_final_path(dest)

    assert path.suffix == ".mkv"
    assert count == 1


def test_resolve_final_path_no_file_found(tmp_path):
    path, size, count = downloader._resolve_final_path(tmp_path / "tidak-ada.mp4")
    assert size == 0
    assert count == 0


def test_resolve_final_path_multi_item_finds_all_files(tmp_path):
    dest = tmp_path / "Judul.mp4"
    (tmp_path / "Judul-1.mp4").write_bytes(b"satu")
    (tmp_path / "Judul-2.mp4").write_bytes(b"dua-lebih-panjang")

    path, size, count = downloader._resolve_final_path(dest, multi_item=True)

    assert count == 2
    assert path.exists()
    assert size == len(b"satu") + len(b"dua-lebih-panjang")


def test_parallel_same_title_gets_unique_names(tmp_path, monkeypatch):
    """Regression: two parallel workers for the same title must not share one filename."""
    import threading

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            from pathlib import Path as _P

            _P(f"{base}.mp3").write_bytes(b"audio-bytes")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul Sama"
        entries = []

    results = []
    errors = []

    def worker():
        try:
            choice = DownloadChoice(output_kind="audio", quality="Best", fmt="mp3")
            results.append(downloader.download(FakeContent(), choice, tmp_path, "%(title)s"))
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()

    assert not errors
    assert len(results) == 2
    assert results[0].filepath != results[1].filepath
    assert results[0].filepath.exists() and results[1].filepath.exists()


def test_failed_download_cleans_own_placeholder(tmp_path, monkeypatch):
    class FakeYDL:
        def __init__(self, opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            raise downloader.yt_dlp.utils.DownloadError("Private video")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul Gagal"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    with pytest.raises(downloader.DownloadFailed):
        downloader.download(FakeContent(), choice, tmp_path, "%(title)s", max_retry=0)

    leftovers = [p for p in tmp_path.iterdir() if p.is_file()]
    assert leftovers == []


def test_empty_result_is_failure_not_success(tmp_path, monkeypatch):
    """yt-dlp success with a 0-byte file (expired stream URLs) must fail loudly."""

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            from pathlib import Path as _P

            _P(f"{base}.mp4").write_bytes(b"")  # 0 bytes, like expired-URL runs

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul Kosong"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    with pytest.raises(downloader.DownloadFailed):
        downloader.download(FakeContent(), choice, tmp_path, "%(title)s")

    assert [p for p in tmp_path.iterdir() if p.is_file()] == []


def test_postprocessor_crash_salvages_good_video(tmp_path, monkeypatch, capsys):
    """EmbedThumbnail-style crash on top of an intact video still counts as success."""

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            from pathlib import Path as _P

            _P(f"{base}.mp4").write_bytes(b"good-video-bytes")
            _P(f"{base}.png").write_bytes(b"thumbnail-litter")
            raise downloader.yt_dlp.utils.DownloadError("EmbedThumbnailPP: KeyError streams")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul Bagus"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    result = downloader.download(FakeContent(), choice, tmp_path, "%(title)s")

    assert result.file_count == 1
    assert result.size_bytes == len(b"good-video-bytes")
    assert result.filepath.exists()
    # thumbnail litter cleaned, video kept
    assert not list(tmp_path.glob("*.png"))


def test_no_forced_player_client(tmp_path):
    from core import detector
    from core.options import DownloadChoice as _DC

    assert "extractor_args" not in detector._base_ydl_opts()
    choice = _DC(output_kind="video", quality="Best", fmt="mp4")
    assert "extractor_args" not in downloader._build_ydl_opts(choice, tmp_path / "v.mp4")


def test_download_retries_transient_format_errors(tmp_path, monkeypatch):
    """SABR-only sessions are transient: a fresh extraction may get full formats."""
    attempts = []

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            attempts.append(1)
            if len(attempts) == 1:
                raise downloader.yt_dlp.utils.DownloadError("Requested format is not available")
            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            from pathlib import Path as _P

            _P(f"{base}.mp4").write_bytes(b"recovered")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Judul"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    result = downloader.download(FakeContent(), choice, tmp_path, "%(title)s", max_retry=2)

    assert len(attempts) == 2
    assert result.file_count == 1
    assert result.size_bytes == len(b"recovered")


def test_limit_rate_sets_ratelimit(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", limit_rate=512 * 1024)
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["ratelimit"] == 512 * 1024


def test_no_ratelimit_by_default(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert "ratelimit" not in opts


def test_concurrent_fragments_sets_option(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", concurrent_fragments=4)
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["concurrent_fragment_downloads"] == 4


def test_concurrent_fragments_default_not_set(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert "concurrent_fragment_downloads" not in opts


def test_no_overwrites_sets_option(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", no_overwrites=True)
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["no_overwrites"] is True


def test_no_overwrites_default_not_set(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert "no_overwrites" not in opts


def test_playlist_items_override_beats_single_item(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_items="2-3")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4", force_single_item=True)
    assert opts["playlist_items"] == "2-3"


def test_playlist_items_forces_selection(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_items="4,6")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4", force_single_item=False, playlist_all=True)
    assert opts["playlist_items"] == "4,6"


def test_download_playlist_items_multi_uses_indexed_outtmpl(tmp_path, monkeypatch):
    captured_opts = {}

    class FakeYDL:
        def __init__(self, opts):
            captured_opts.update(opts)
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            from pathlib import Path as _P

            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            for index in ("1", "2"):
                _P(base.replace("%(playlist_index,autonumber)d", index) + ".mp4").write_bytes(b"multi-" + index.encode())

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakePlaylistContent:
        url = "https://www.youtube.com/playlist?list=PLxxxxxx"
        platform = "YouTube"
        title = "Judul Playlist"
        entries = [{"url": "v1"}, {"url": "v2"}, {"url": "v3"}]

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_items="1-2")
    result = downloader.download(FakePlaylistContent(), choice, tmp_path, "%(title)s")

    assert captured_opts.get("playlist_items") == "1-2"
    assert captured_opts.get("noplaylist") is False
    assert "%(playlist_index,autonumber)d" in captured_opts.get("outtmpl", "")
    assert result.file_count == 2


def test_audio_format_non_mp3_preferredcodec(tmp_path):
    choice = DownloadChoice(output_kind="audio", quality="Best", fmt="m4a", audio_format="m4a")
    opts = downloader._build_ydl_opts(choice, tmp_path / "lagu.m4a")
    assert opts["postprocessors"][0]["key"] == "FFmpegExtractAudio"
    assert opts["postprocessors"][0]["preferredcodec"] == "m4a"


def test_audio_format_default_mp3_preferredcodec(tmp_path):
    choice = DownloadChoice(output_kind="audio", quality="Best", fmt="mp3")
    opts = downloader._build_ydl_opts(choice, tmp_path / "lagu.mp3")
    assert opts["postprocessors"][0]["preferredcodec"] == "mp3"


def test_sponsorblock_chapters_option(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", sponsorblock_chapters=["sponsor", "intro"])
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["sponsorblock_mark"] == ["sponsor", "intro"]
    assert "sponsorblock_remove" not in opts


def test_sponsorblock_and_chapters_coexist(tmp_path):
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", sponsorblock=["intro"], sponsorblock_chapters=["sponsor"])
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["sponsorblock_remove"] == ["intro"]
    assert opts["sponsorblock_mark"] == ["sponsor"]


def test_download_warns_when_playlist_items_on_single_video(tmp_path, monkeypatch):
    import io as _io

    from rich.console import Console as _RichConsole

    captured = _io.StringIO()
    monkeypatch.setattr(downloader, "_console_instance", _RichConsole(file=captured, force_terminal=False, width=120))

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            from pathlib import Path as _P

            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            _P(f"{base}.mp4").write_bytes(b"fake-video")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeSingleContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Single Video"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_items="2")
    downloader.download(FakeSingleContent(), choice, tmp_path, "%(title)s")

    out = captured.getvalue()
    assert "--playlist-items" in out
    assert "needs a playlist with more than one video" in out


def test_download_no_warning_for_playlist_items_on_playlist(tmp_path, monkeypatch):
    import io as _io

    from rich.console import Console as _RichConsole

    captured = _io.StringIO()
    monkeypatch.setattr(downloader, "_console_instance", _RichConsole(file=captured, force_terminal=False, width=120))

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            from pathlib import Path as _P

            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            for index in ("1", "2"):
                _P(base.replace("%(playlist_index,autonumber)d", index) + ".mp4").write_bytes(b"multi-" + index.encode())

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakePlaylistContent:
        url = "https://www.youtube.com/playlist?list=PLxxxxxx"
        platform = "YouTube"
        title = "Judul Playlist"
        entries = [{"url": "v1"}, {"url": "v2"}, {"url": "v3"}]

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_items="1-2")
    downloader.download(FakePlaylistContent(), choice, tmp_path, "%(title)s")

    assert "needs a playlist with more than one video" not in captured.getvalue()


def test_download_no_warning_without_playlist_items_flag(tmp_path, monkeypatch):
    import io as _io

    from rich.console import Console as _RichConsole

    captured = _io.StringIO()
    monkeypatch.setattr(downloader, "_console_instance", _RichConsole(file=captured, force_terminal=False, width=120))

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def download(self, urls):
            from pathlib import Path as _P

            base = self.opts["outtmpl"].rsplit(".", 1)[0]
            _P(f"{base}.mp4").write_bytes(b"fake-video")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakeSingleContent:
        url = "https://www.youtube.com/watch?v=abc"
        platform = "YouTube"
        title = "Single Video"
        entries = []

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    downloader.download(FakeSingleContent(), choice, tmp_path, "%(title)s")

    assert "needs a playlist with more than one video" not in captured.getvalue()


def test_salvage_media_ignores_thumbnail_only(tmp_path):
    (tmp_path / "video.jpg").write_bytes(b"thumb")
    assert downloader._salvage_media(tmp_path / "video.mp4") is None


def test_salvage_media_ignores_zero_byte_results(tmp_path):
    (tmp_path / "video.mp4").write_bytes(b"")
    assert downloader._salvage_media(tmp_path / "video.mp4") is None


def test_salvage_media_keeps_nonempty_video_beside_thumbnail(tmp_path):
    (tmp_path / "video.jpg").write_bytes(b"thumb")
    (tmp_path / "video.mp4").write_bytes(b"data")
    result = downloader._salvage_media(tmp_path / "video.mp4")
    assert result is not None
    path, size, count = result
    assert path == tmp_path / "video.mp4"
    assert size == 4
    assert count == 1


def test_cleanup_failed_dest_removes_empty_and_thumbnails_only(tmp_path):
    (tmp_path / "video.mp4").write_bytes(b"")
    (tmp_path / "video.jpg").write_bytes(b"thumb")
    (tmp_path / "video.srt").write_bytes(b"subtitle-bytes")
    downloader._cleanup_failed_dest(tmp_path / "video.mp4")
    assert not (tmp_path / "video.mp4").exists()
    assert not (tmp_path / "video.jpg").exists()
    assert (tmp_path / "video.srt").exists()


def test_cleanup_failed_dest_respects_keep_set(tmp_path):
    keep = tmp_path / "video.mp4"
    keep.write_bytes(b"")
    (tmp_path / "video.jpg").write_bytes(b"thumb")
    downloader._cleanup_failed_dest(tmp_path / "video.mp4", keep={keep})
    assert keep.exists()
    assert not (tmp_path / "video.jpg").exists()


def test_write_m3u_playlist_needs_at_least_two_tracks(tmp_path):
    (tmp_path / "song-1.mp3").write_bytes(b"one")
    assert downloader._write_m3u_playlist(tmp_path / "song.mp3") is None
    assert not list(tmp_path.glob("*.m3u"))


def test_backoff_delay_bounds():
    from core.constants import RETRY_BASE_DELAY_SECONDS, RETRY_JITTER_SECONDS, RETRY_MAX_DELAY_SECONDS

    assert RETRY_BASE_DELAY_SECONDS <= downloader.backoff_delay(1) <= RETRY_BASE_DELAY_SECONDS + RETRY_JITTER_SECONDS
    attempt100 = downloader.backoff_delay(100)
    assert attempt100 <= RETRY_MAX_DELAY_SECONDS + RETRY_JITTER_SECONDS


def test_bump_suffix_increments_existing_counter(tmp_path):
    assert downloader._bump_suffix(tmp_path / "clip.mp4") == tmp_path / "clip(1).mp4"
    assert downloader._bump_suffix(tmp_path / "clip(2).mp4") == tmp_path / "clip(3).mp4"


def test_progress_hook_escapes_markup_in_filename():
    class FakeProgress:
        def __init__(self):
            self.updates = []

        def update(self, task_id, **kwargs):
            self.updates.append(kwargs)

    progress = FakeProgress()
    hook = downloader._make_progress_hook(progress, 0)
    hook({"status": "downloading", "downloaded_bytes": 1, "total_bytes": 2, "filename": "[red]evil[/red].mp4"})

    descriptions = [u.get("description") for u in progress.updates if u.get("description")]
    assert descriptions and all(d.startswith("\\[red]") for d in descriptions)

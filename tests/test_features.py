"""test_features.py - Test fitur CLI, batch, ffmpeg, cookies, logging."""

from pathlib import Path
from unittest import mock

import pytest

import main
from core import utils
from core.detector import DetectedContent
from core.options import DownloadChoice


def _content(**kwargs):
    base = dict(url="https://youtube.com/watch?v=abc", title="T", content_type="VIDEO", duration=60, entries=[], raw_info={})
    base.update(kwargs)
    return DetectedContent(**base)


def test_parse_args_defaults():
    args = main.parse_args([])
    assert args.url is None
    assert args.jobs == 1
    assert args.playlist is None
    assert args.subs is False


def test_parse_args_url_and_flags():
    args = main.parse_args(
        [
            "https://youtube.com/watch?v=abc",
            "-f",
            "mp4",
            "-q",
            "720p",
            "-t",
            "video",
            "--playlist",
            "all",
            "--subs",
            "--sub-langs",
            "en,id",
            "--embed-metadata",
            "-y",
        ]
    )
    assert args.url == "https://youtube.com/watch?v=abc"
    assert args.fmt == "mp4"
    assert args.quality == "720p"
    assert args.playlist == "all"
    assert args.subs is True


def test_build_choice_from_args_defaults():
    content = _content()
    args = main.parse_args(["https://x"])
    choice = main.build_choice_from_args(content, args)
    assert choice.output_kind == "video"
    assert choice.fmt == "mp4"
    assert choice.playlist_mode == "single"


def test_build_choice_from_args_audio_mp3():
    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://x", "-t", "audio"])
    choice = main.build_choice_from_args(content, args)
    assert choice.output_kind == "audio"
    assert choice.fmt == "mp3"


def test_apply_cli_overrides_playlist_subs():
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    args = main.parse_args(["https://x", "--playlist", "all", "--subs", "--embed-subs", "--embed-metadata"])
    main.apply_cli_overrides(choice, args)
    assert choice.playlist_mode == "all"
    assert choice.write_subs is True
    assert choice.embed_subs is True
    assert choice.embed_metadata is True


def test_read_batch_file_skips_comments(tmp_path):
    f = tmp_path / "batch.txt"
    f.write_text("https://youtube.com/watch?v=1\n\n# komen\nhttps://youtu.be/2\n", encoding="utf-8")
    assert main.read_batch_file(f) == ["https://youtube.com/watch?v=1", "https://youtu.be/2"]


def test_read_batch_file_strips_bom(tmp_path):
    f = tmp_path / "batch.txt"
    f.write_bytes(b"\xef\xbb\xbfhttps://youtube.com/watch?v=1\n")
    assert main.read_batch_file(f) == ["https://youtube.com/watch?v=1"]


def test_process_batch_sequential_counts(monkeypatch):
    calls = []

    def fake_process(url, config, **kwargs):
        calls.append(url)
        return url.endswith("/good")

    def fake_detect(url, cookies_browser=None, cookies_file=None):
        return _content(url=url)

    monkeypatch.setattr(main, "process_url", fake_process)
    monkeypatch.setattr(main, "detect", fake_detect)
    args = main.parse_args(["--jobs", "1"])
    summary = main.process_batch(["https://x.test/good", "https://x.test/bad"], utils.get_default_config(), args)
    assert summary["total"] == 2
    assert summary["success"] == 1
    assert summary["failed"] == 1
    assert summary["failed_urls"] == ["https://x.test/bad"]


def test_user_data_dir_and_migration(tmp_path, monkeypatch):
    import sys

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    monkeypatch.setitem(__import__("os").environ, "XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    if sys.platform.startswith("win"):
        monkeypatch.setitem(__import__("os").environ, "APPDATA", str(tmp_path / "appdata"))

    d = utils._user_data_dir()
    assert "lumenfetch" in str(d)

    target = tmp_path / "custom.json"
    monkeypatch.setattr(utils, "CONFIG_PATH", target)
    utils._migrate_legacy_config()
    assert not target.exists()


def test_log_setup_creates_logger(tmp_path, monkeypatch):
    from core import log

    monkeypatch.setattr(utils, "_user_data_dir", lambda: tmp_path)
    import core.log as logmod

    monkeypatch.setattr(logmod, "_configured", False)
    logger = log.setup(verbose=True)
    assert logger is not None
    log.get_logger().info("hello-test")
    assert (tmp_path / "lumenfetch.log").exists()


def test_ask_playlist_mode_default_single():
    with mock.patch.object(main.options.Prompt, "ask", return_value="1"):
        assert main.options.ask_playlist_mode(5) == "single"
    with mock.patch.object(main.options.Prompt, "ask", return_value="2"):
        assert main.options.ask_playlist_mode(5) == "all"


def test_process_url_noninteractive_uses_override(tmp_path, monkeypatch):
    content = _content(url="https://x", title="T", duration=10)
    monkeypatch.setattr(main, "detect", lambda url, cookies_browser=None, cookies_file=None: content)
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)
    captured = {}

    class FakeResult:
        filepath = tmp_path / "f.mp4"
        size_bytes = 10
        elapsed_seconds = 1.0
        file_count = 1

    def fake_download(*a, **k):
        captured["called"] = True
        return FakeResult()

    monkeypatch.setattr(main, "download", fake_download)
    monkeypatch.setattr(main.utils, "add_history_entry", lambda c, e: None)
    monkeypatch.setattr(main, "_ensure_ffmpeg", lambda: True)

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    ok = main.process_url("https://x", utils.get_default_config(), choice_override=choice, auto_confirm=True)
    assert ok is True
    assert captured.get("called") is True


def test_classify_tiktok_challenge_as_blocked():
    from core.errors import ERROR_KIND_BLOCKED, classify_error, friendly_message

    err = Exception(
        "[TikTok] 123: Unexpected response from webpage request; please report this issue. "
        "Confirm you are on the latest version using yt-dlp -U"
    )
    assert classify_error(err) == ERROR_KIND_BLOCKED
    assert "Cookies" in friendly_message(ERROR_KIND_BLOCKED)


def test_classify_cookie_copy_failure():
    from core.errors import ERROR_KIND_COOKIES, classify_error, friendly_message

    err = Exception("Could not copy Chrome cookie database. See https://github.com/yt-dlp/yt-dlp/issues/7271 for more info")
    assert classify_error(err) == ERROR_KIND_COOKIES
    assert "close the browser" in friendly_message(ERROR_KIND_COOKIES).lower()


def test_classify_dpapi_failure_as_cookies():
    from core.errors import ERROR_KIND_COOKIES, classify_error

    assert classify_error(Exception("Failed to decrypt with DPAPI. See issues/10927")) == ERROR_KIND_COOKIES
    assert classify_error(Exception("failed to load cookies")) == ERROR_KIND_COOKIES


def test_classify_missing_js_runtime():
    from core.errors import ERROR_KIND_JSRUNTIME, classify_error, friendly_message

    err = Exception("No supported JavaScript runtime could be found. Only deno is enabled by default")
    assert classify_error(err) == ERROR_KIND_JSRUNTIME
    assert "deno" in friendly_message(ERROR_KIND_JSRUNTIME).lower()


def test_doctor_js_runtime_check(monkeypatch):
    import shutil

    from core import doctor

    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/node" if name == "node" else None)
    check = doctor._check_js_runtime()
    assert check.ok is True
    assert check.detail == "node"
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert doctor._check_js_runtime().ok is False


def test_build_opts_enable_js_runtimes(tmp_path):
    from core import downloader
    from core.options import DownloadChoice

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert "node" in opts["js_runtimes"]


def test_resolve_cookie_file(tmp_path):
    assert utils.resolve_cookie_file(None) is None
    assert utils.resolve_cookie_file("") is None
    assert utils.resolve_cookie_file(str(tmp_path / "tidak-ada.txt")) is None
    f = tmp_path / "cookies.txt"
    f.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    assert utils.resolve_cookie_file(str(f)) == str(f)


def test_apply_cookie_opts_prefers_file(tmp_path):
    f = tmp_path / "cookies.txt"
    f.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    opts: dict = {}
    assert utils.apply_cookie_opts(opts, "edge", str(f)) is True
    assert opts == {"cookiefile": str(f)}
    opts2: dict = {}
    assert utils.apply_cookie_opts(opts2, "edge", None) is True
    assert opts2["cookiesfrombrowser"][0] == "edge"
    assert utils.apply_cookie_opts({}, None, None) is False


def test_detect_uses_cookiefile(tmp_path, monkeypatch):
    from core import detector

    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    seen = {}

    class FakeYDL:
        def __init__(self, opts):
            seen.update(opts)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {"extractor_key": "Youtube", "title": "T", "vcodec": "h264"}

    monkeypatch.setattr(detector.yt_dlp, "YoutubeDL", FakeYDL)
    detector.detect("https://youtube.com/watch?v=abc", cookies_file=str(cookie_file))
    assert seen.get("cookiefile") == str(cookie_file)
    assert "cookiesfrombrowser" not in seen


def test_detect_retries_without_cookies_when_cookie_copy_fails(monkeypatch):
    from core import detector

    seen_opts = []

    class FakeYDL:
        def __init__(self, opts):
            seen_opts.append(dict(opts))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            if "cookiesfrombrowser" in seen_opts[-1]:
                raise detector.yt_dlp.utils.DownloadError("Could not copy Chrome cookie database")
            return {"extractor_key": "Youtube", "title": "Judul", "_type": "video", "vcodec": "h264"}

    monkeypatch.setattr(detector.yt_dlp, "YoutubeDL", FakeYDL)

    content = detector.detect("https://youtube.com/watch?v=abc", cookies_browser="edge")

    assert content.title == "Judul"
    assert "cookiesfrombrowser" in seen_opts[0]
    assert "cookiesfrombrowser" not in seen_opts[-1]


def test_detect_cookie_fallback_prepends_cookies_note(monkeypatch):
    from core import detector
    from core.detector import DetectionError

    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            if "cookiesfrombrowser" in self.opts:
                raise detector.yt_dlp.utils.DownloadError("Could not copy Chrome cookie database")
            raise detector.yt_dlp.utils.DownloadError("This video is private")

    monkeypatch.setattr(detector.yt_dlp, "YoutubeDL", FakeYDL)

    with pytest.raises(DetectionError) as exc_info:
        detector.detect("https://youtube.com/watch?v=abc", cookies_browser="edge")

    assert "close the browser" in str(exc_info.value).lower()
    assert "private" in str(exc_info.value).lower()


def test_ffmpeg_prefers_system(monkeypatch):
    from core import ffmpeg

    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: "C:/ffmpeg/ffmpeg.exe" if name == "ffmpeg" else None)
    monkeypatch.setattr(ffmpeg, "_verify", lambda *a, **k: True)
    assert ffmpeg.is_available() is True
    assert ffmpeg.ensure() is True


def test_self_update_check(monkeypatch):
    from core import update_checker

    monkeypatch.setattr(update_checker, "get_lumenfetch_latest", lambda: "9.9.9")
    has_update, installed, latest = update_checker.check_self_update()
    assert has_update is True
    assert latest == "9.9.9"
    monkeypatch.setattr(update_checker, "get_lumenfetch_latest", lambda: None)
    assert update_checker.check_self_update()[0] is False


def test_doctor_all_checks_structure():
    from core import doctor

    checks = doctor.run_all({})
    names = [c.name for c in checks]
    assert len(checks) == 9
    assert all(isinstance(c.ok, bool) for c in checks)
    assert any("ffmpeg" in n.lower() for n in names)


def test_doctor_show_returns_bool(capsys):
    from core import doctor
    from core.doctor import DoctorCheck

    assert doctor.show([DoctorCheck(name="X", ok=True)]) is True
    assert doctor.show([DoctorCheck(name="X", ok=False, hint="fix it")]) is False
    assert "fix it" in capsys.readouterr().out


def test_sponsorblock_and_infojson_opts(tmp_path):
    from core import downloader
    from core.options import DownloadChoice

    choice = DownloadChoice(
        output_kind="video", quality="Best", fmt="mp4", sponsorblock=["sponsor", "intro"], write_info_json=True
    )
    opts = downloader._build_ydl_opts(choice, tmp_path / "v.mp4")
    assert opts["sponsorblock_remove"] == ["sponsor", "intro"]
    assert opts["writeinfojson"] is True


def test_m3u_written_for_audio_playlist(tmp_path, monkeypatch):
    from core import downloader
    from core.options import DownloadChoice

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

            _P(f"{base}.mp3").write_bytes(b"satu")
            _P(base[:-1] + "2.mp3").write_bytes(b"dua")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)

    class FakePlaylistContent:
        url = "https://www.youtube.com/playlist?list=PLxxxxxx"
        platform = "YouTube"
        title = "Playlist Lagu"
        entries = [{"url": "v1"}, {"url": "v2"}]

    choice = DownloadChoice(output_kind="audio", quality="Best", fmt="mp3", playlist_mode="all")
    result = downloader.download(FakePlaylistContent(), choice, tmp_path, "%(title)s")

    assert result.file_count == 2
    m3u_files = list(tmp_path.glob("*.m3u"))
    assert len(m3u_files) == 1
    lines = m3u_files[0].read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert all(line.endswith(".mp3") for line in lines)


def test_cli_module_reexport():
    import core.cli as cli_mod

    assert main.parse_args is cli_mod.parse_args
    assert main.build_choice_from_args is cli_mod.build_choice_from_args
    assert main.read_batch_file is cli_mod.read_batch_file
    assert main.apply_cli_overrides is cli_mod.apply_cli_overrides


def test_cli_output_override_does_not_persist(tmp_path, monkeypatch):
    """Regression: --output must not leak into the saved config via history saves."""
    monkeypatch.setattr(utils, "CONFIG_PATH", tmp_path / "config.json")

    fresh = utils.get_default_config()
    original_folder = fresh["download_folder"]
    utils.save_config(fresh)

    config = utils.load_config()
    args = main.parse_args(["--output", str(tmp_path / "Custom"), "https://youtube.com/watch?v=abc"])
    session = main._session_from_config(config, args)

    assert session["download_folder"] == str(tmp_path / "Custom")
    assert config["download_folder"] == original_folder

    # Simulate what process_url does at the end: history save must not persist the override.
    utils.add_history_entry(config, {"title": "x"})
    reloaded = utils.load_config()
    assert reloaded["download_folder"] == original_folder


def test_i18n_default_english_and_switch(monkeypatch):
    from core import i18n

    assert i18n.get_lang() == "en"
    assert i18n.t("confirm.go") == "Continue?"
    i18n.set_lang("id")
    assert i18n.get_lang() == "id"
    assert i18n.t("confirm.go") == "Lanjutkan?"
    assert i18n.set_lang("xx") == "en"  # invalid -> fallback
    assert i18n.t("missing.key.xyz") == "missing.key.xyz"


def test_i18n_resolve_priority(monkeypatch):
    from core import i18n

    monkeypatch.delenv("LUMENFETCH_LANG", raising=False)
    assert i18n.resolve_lang(None, {}) == "en"
    assert i18n.resolve_lang("id", {}) == "id"
    assert i18n.resolve_lang(None, {"ui_lang": "id"}) == "id"
    monkeypatch.setenv("LUMENFETCH_LANG", "id")
    assert i18n.resolve_lang(None, {"ui_lang": "en"}) == "id"
    assert i18n.resolve_lang("en", {"ui_lang": "id"}) == "en"


def test_ui_indonesian_history_and_panel(capsys):
    from core import i18n, options
    from core.detector import DetectedContent

    i18n.set_lang("id")
    options.show_history_table([])
    assert "riwayat" in capsys.readouterr().out.lower()

    content = DetectedContent(url="https://youtube.com/watch?v=x", title="Judul", duration=65)
    printed = []
    with mock.patch.object(options.console, "print", lambda *a, **k: printed.append(a[0])):
        options.show_content_panel(content)
    text = str(printed[0].renderable)
    assert printed[0].title == "✅ Video Terdeteksi"
    assert "1:05" in text

    from core.errors import friendly_message

    assert "koneksi" in friendly_message("connection").lower()


def test_ydl_logger_swallows_stderr(capsys, tmp_path, monkeypatch):
    import logging

    from core import log

    monkeypatch.setattr(utils, "_user_data_dir", lambda: tmp_path)
    logging.getLogger("lumenfetch.ydl")._lumenfetch_configured = False
    # Remove the old handler so it reconfigures to tmp_path.
    logging.getLogger("lumenfetch.ydl").handlers.clear()

    ydl_log = log.get_ydl_logger()
    ydl_log.error("ERROR: Could not copy Chrome cookie database")

    captured = capsys.readouterr()
    assert "Could not copy" not in captured.out
    assert "Could not copy" not in captured.err
    assert "Could not copy" in (tmp_path / "lumenfetch.log").read_text(encoding="utf-8")
    logging.getLogger("lumenfetch.ydl").handlers.clear()
    if hasattr(logging.getLogger("lumenfetch.ydl"), "_lumenfetch_configured"):
        delattr(logging.getLogger("lumenfetch.ydl"), "_lumenfetch_configured")


def test_base_opts_include_quiet_logger(tmp_path):
    from core import detector, downloader
    from core.options import DownloadChoice

    choice_opts = detector._base_ydl_opts()
    assert choice_opts["quiet"] is True
    assert hasattr(choice_opts["logger"], "error")

    dl_opts = downloader._build_ydl_opts(DownloadChoice(output_kind="video", quality="Best", fmt="mp4"), tmp_path / "v.mp4")
    assert dl_opts["quiet"] is True
    assert hasattr(dl_opts["logger"], "error")


def test_cli_version_exits_zero(monkeypatch, capsys):
    import sys

    from core.constants import VERSION

    monkeypatch.setattr(sys, "argv", ["lumenfetch", "--version"])
    with pytest.raises(SystemExit) as exc_info:
        main.cli()
    assert exc_info.value.code == 0
    assert VERSION in capsys.readouterr().out


def test_safe_io_never_raises():
    main._safe_io()


def test_batch_detect_failure_printed_once(monkeypatch, tmp_path, capsys):
    """A bad batch URL reports exactly one error line (no duplicate detect)."""
    monkeypatch.setattr(utils, "CONFIG_PATH", tmp_path / "config.json")

    def fake_detect(url, cookies_browser=None, cookies_file=None):
        raise main.DetectionError("nope")

    monkeypatch.setattr(main, "detect", fake_detect)
    args = main.parse_args(["--jobs", "1"])
    summary = main.process_batch(["https://x.test/bad"], utils.get_default_config(), args)

    assert summary["failed"] == 1
    assert summary["failed_urls"] == ["https://x.test/bad"]
    out = capsys.readouterr().out
    assert out.count("https://x.test/bad") == 1


def test_process_url_skips_redetect_with_content_override(monkeypatch, tmp_path):
    from core.detector import DetectedContent

    calls = []

    def fake_detect(url, cookies_browser=None, cookies_file=None):
        calls.append(url)
        return DetectedContent(url=url, title="T")

    monkeypatch.setattr(main, "detect", fake_detect)
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)
    monkeypatch.setattr(main.options, "confirm_filename", lambda filename: False)
    monkeypatch.setattr(
        main.options,
        "resolve_choice",
        lambda content, avg_speed_bps=None: DownloadChoice(output_kind="video", fmt="mp4"),
    )

    content = DetectedContent(url="https://youtube.com/watch?v=x", title="T")
    main.process_url("https://youtube.com/watch?v=x", utils.get_default_config(), content_override=content)

    assert calls == []


def test_interactive_history_clear(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(utils, "CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.setattr(main, "try_clipboard_url", lambda config, last: (None, last))
    answers = iter(["history clear", "q"])
    monkeypatch.setattr(main.Prompt, "ask", lambda *a, **k: next(answers))
    monkeypatch.setattr(main.Confirm, "ask", lambda *a, **k: True)
    monkeypatch.setattr(main.options, "show_header", lambda version: None)
    monkeypatch.setattr(main.update_checker, "check_for_update", lambda: (False, "", None))
    monkeypatch.setattr(main.update_checker, "check_self_update", lambda: (False, "", None))

    config = utils.get_default_config()
    config["history"] = [{"title": "a"}]
    utils.save_config(config)

    assert main.main([]) == 0
    assert utils.load_config()["history"] == []
    assert "history cleared" in capsys.readouterr().out.lower()


def test_maybe_show_updates_runs_checks_in_parallel(monkeypatch):
    import threading

    entered = []
    release = threading.Event()

    def slow_ytdlp():
        entered.append("ytdlp")
        release.wait(5)
        return (False, "x", None)

    def slow_self():
        entered.append("self")
        release.wait(5)
        return (False, "x", None)

    def release_soon():
        import time as _t

        _t.sleep(0.3)
        release.set()

    threading.Thread(target=release_soon).start()
    monkeypatch.setattr(main.update_checker, "check_for_update", slow_ytdlp)
    monkeypatch.setattr(main.update_checker, "check_self_update", slow_self)

    import time as _t2

    start = _t2.time()
    main._maybe_show_updates()
    elapsed = _t2.time() - start

    assert sorted(entered) == ["self", "ytdlp"]
    assert elapsed < 5  # sequential would block on the first check


def test_settings_change_language(monkeypatch):
    from core.i18n import get_lang

    menu_choices = iter(["6", "8"])
    monkeypatch.setattr(main.options, "show_settings_menu", lambda config: next(menu_choices))
    monkeypatch.setattr(main.Prompt, "ask", lambda *a, **k: "2")
    monkeypatch.setattr(main.utils, "save_config", lambda config: None)

    config = utils.get_default_config()
    main.handle_settings(config)

    assert config["ui_lang"] == "id"
    assert get_lang() == "id"


def test_settings_cookies_preserves_file_when_browser_picked(monkeypatch):
    menu_choices = iter(["5", "8"])
    monkeypatch.setattr(main.options, "show_settings_menu", lambda config: next(menu_choices))
    monkeypatch.setattr(main.options, "ask_cookies_browser", lambda: "chrome")
    monkeypatch.setattr(main.utils, "save_config", lambda config: None)

    config = utils.get_default_config()
    config["cookies_file"] = "C:/cookies.txt"
    main.handle_settings(config)

    assert config["cookies_browser"] == "chrome"
    assert config["cookies_file"] == "C:/cookies.txt"


def test_version_sync_pyproject():
    import re
    from pathlib import Path as _P

    from core.constants import VERSION

    text = (_P("pyproject.toml")).read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match is not None
    assert match.group(1) == VERSION


def test_parse_rate_units():
    from core.cli import parse_rate

    assert parse_rate("512K") == 512 * 1024
    assert parse_rate("2M") == 2 * 1024 * 1024
    assert parse_rate("1048576") == 1048576
    assert parse_rate("1.5G") == int(1.5 * 1024 * 1024 * 1024)
    assert parse_rate("2MB") == 2 * 1024 * 1024


def test_parse_rate_rejects_nonsense():
    import argparse

    from core.cli import parse_rate

    with pytest.raises(argparse.ArgumentTypeError):
        parse_rate("fast")
    with pytest.raises(argparse.ArgumentTypeError):
        parse_rate("-1M")
    with pytest.raises(argparse.ArgumentTypeError):
        parse_rate("0")


def test_parse_args_new_flags():
    args = main.parse_args(
        [
            "https://youtube.com/watch?v=abc",
            "--limit-rate",
            "2M",
            "--concurrent-fragments",
            "4",
            "--no-overwrites",
            "--playlist-items",
            "1-3,7",
        ]
    )
    assert args.limit_rate == 2 * 1024 * 1024
    assert args.concurrent_fragments == 4
    assert args.no_overwrites is True
    assert args.playlist_items == "1-3,7"


def test_parse_args_invalid_limit_rate_exits():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--limit-rate", "fast"])


def test_parse_args_invalid_fragments_exits():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--concurrent-fragments", "11"])


def test_parse_args_invalid_playlist_items_exits():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--playlist-items", "3-1"])


def test_build_choice_from_args_carries_new_flags():
    content = _content()
    args = main.parse_args(
        [
            "https://youtube.com/watch?v=abc",
            "--limit-rate",
            "1M",
            "--concurrent-fragments",
            "3",
            "--no-overwrites",
            "--playlist-items",
            "2",
        ]
    )
    choice = main.build_choice_from_args(content, args)
    assert choice.limit_rate == 1024 * 1024
    assert choice.concurrent_fragments == 3
    assert choice.no_overwrites is True
    assert choice.playlist_items == "2"


def test_parse_rate_unitless_fraction_rejected():
    import argparse

    from core.cli import parse_rate

    with pytest.raises(argparse.ArgumentTypeError):
        parse_rate("1.5")


def test_parse_args_concurrent_fragments_boundary():
    args = main.parse_args(["https://youtube.com/watch?v=abc", "--concurrent-fragments", "10"])
    assert args.concurrent_fragments == 10


def test_parse_args_fractional_limit_rate_exits():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--limit-rate", "1.5"])


def test_parse_args_playlist_items_duplicate_rejected():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--playlist-items", "1,1"])


def test_parse_args_playlist_items_zero_rejected():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--playlist-items", "0"])


def test_limit_rate_alone_forces_non_interactive_mode(monkeypatch):
    captured = {}

    def fake_detect(url, cookies_browser=None, cookies_file=None):
        return _content(url=url, title="T")

    def fake_process_url(url, config, **kwargs):
        captured.update(kwargs)
        return True

    monkeypatch.setattr(main, "detect", fake_detect)
    monkeypatch.setattr(main, "process_url", fake_process_url)
    monkeypatch.setattr(main.utils, "load_config", lambda: utils.get_default_config())
    monkeypatch.setattr(main.utils, "save_config", lambda config: None)
    monkeypatch.setattr(main.update_checker, "check_for_update", lambda: (False, "2026.1.1", None))
    monkeypatch.setattr(main.update_checker, "check_self_update", lambda: (False, "2.3.0", None))
    monkeypatch.setattr(main.options, "show_header", lambda version: None)

    code = main.main(["https://youtube.com/watch?v=abc", "--limit-rate", "1M"])

    assert code == 0
    choice = captured.get("choice_override")
    assert choice is not None
    assert choice.limit_rate == 1024 * 1024


def test_build_choice_audio_format_opus():
    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-t", "audio", "--audio-format", "opus"])
    choice = main.build_choice_from_args(content, args)
    assert choice.fmt == "opus"
    assert choice.audio_format == "opus"


def test_apply_cli_overrides_sponsorblock_chapters():
    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    args = main.parse_args(["https://x", "--sponsorblock-chapters"])
    main.apply_cli_overrides(choice, args)
    assert choice.sponsorblock_chapters == ["sponsor"]
    args2 = main.parse_args(["https://x", "--sponsorblock-chapters", "intro", "outro"])
    main.apply_cli_overrides(choice, args2)
    assert choice.sponsorblock_chapters == ["intro", "outro"]


def test_dry_run_reports_without_downloading(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(main, "detect", lambda *a, **k: _content(url="https://x", title="Dry Run Title"))
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)
    monkeypatch.setattr(main.options, "resolve_choice", lambda c, avg_speed_bps=None: DownloadChoice(output_kind="video", quality="Best", fmt="mp4"))

    def _boom(*a, **k):
        raise AssertionError("download must not run in dry-run mode")

    monkeypatch.setattr(main, "download", _boom)
    monkeypatch.setattr(main, "_ensure_ffmpeg", _boom)

    ok = main.process_url("https://x", utils.get_default_config(), dry_run=True)

    assert ok is True
    out = capsys.readouterr().out
    assert "dry-run" in out.lower()


def test_dry_run_forces_non_interactive_mode(monkeypatch):
    captured = {}

    monkeypatch.setattr(main, "detect", lambda *a, **k: _content(url="https://x", title="T"))
    monkeypatch.setattr(main, "process_url", lambda url, config, **kwargs: captured.update(kwargs) or True)
    monkeypatch.setattr(main.utils, "load_config", lambda: utils.get_default_config())
    monkeypatch.setattr(main.utils, "save_config", lambda config: None)
    monkeypatch.setattr(main.update_checker, "check_for_update", lambda: (False, "2026.1.1", None))
    monkeypatch.setattr(main.update_checker, "check_self_update", lambda: (False, "2.4.0", None))
    monkeypatch.setattr(main.options, "show_header", lambda version: None)

    code = main.main(["https://youtube.com/watch?v=abc", "--dry-run"])

    assert code == 0
    assert captured.get("dry_run") is True


def test_audio_format_wins_over_shorthand_fmt():
    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-t", "audio", "-f", "mp3", "--audio-format", "m4a"])
    choice = main.build_choice_from_args(content, args)
    assert choice.fmt == "m4a"
    assert choice.audio_format == "m4a"


def test_audio_format_shorthand_fmt_only():
    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-t", "audio", "-f", "m4a"])
    choice = main.build_choice_from_args(content, args)
    assert choice.fmt == "m4a"
    assert choice.audio_format == "m4a"


def test_audio_format_aac_maps_to_m4a_extension():
    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-t", "audio", "--audio-format", "aac"])
    choice = main.build_choice_from_args(content, args)
    assert choice.audio_format == "aac"
    assert choice.fmt == "m4a"


def test_sponsorblock_chapters_invalid_category_rejected():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--sponsorblock-chapters", "bogus"])


def test_sponsorblock_invalid_category_rejected():
    with pytest.raises(SystemExit):
        main.parse_args(["https://x", "--sponsorblock", "bogus"])


def test_audio_format_ignored_warns_for_video(capsys):
    content = _content(content_type="VIDEO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-t", "video", "--audio-format", "opus"])
    main.build_choice_from_args(content, args)
    assert "--audio-format" in capsys.readouterr().out


def test_dry_run_does_not_record_history(tmp_path, monkeypatch):
    recorded = []
    monkeypatch.setattr(main.utils, "add_history_entry", lambda c, e: recorded.append(e))
    monkeypatch.setattr(main, "detect", lambda *a, **k: _content(url="https://x", title="T"))
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)
    monkeypatch.setattr(main.options, "resolve_choice", lambda c, avg_speed_bps=None: DownloadChoice(output_kind="video", quality="Best", fmt="mp4"))
    monkeypatch.setattr(main, "download", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no download in dry-run")))

    ok = main.process_url("https://x", utils.get_default_config(), dry_run=True)

    assert ok is True
    assert recorded == []


def test_dry_run_warns_when_playlist_items_inapplicable(monkeypatch, capsys):
    monkeypatch.setattr(main, "detect", lambda *a, **k: _content(url="https://x", title="T", entries=[]))
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)

    def _boom(*a, **k):
        raise AssertionError("download must not run in dry-run mode")

    monkeypatch.setattr(main, "download", _boom)
    monkeypatch.setattr(main, "_ensure_ffmpeg", _boom)

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4", playlist_items="2")
    ok = main.process_url("https://x", utils.get_default_config(), choice_override=choice, dry_run=True)

    assert ok is True
    out = capsys.readouterr().out
    assert "--playlist-items" in out
    assert "needs a playlist with more than one video" in out


def test_ffmpeg_ensure_false_when_static_ffmpeg_missing(monkeypatch):
    import sys

    from core import ffmpeg

    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    monkeypatch.setitem(sys.modules, "static_ffmpeg", None)
    assert ffmpeg.ensure() is False


def test_ffmpeg_ensure_false_when_bundled_setup_fails(monkeypatch):
    import sys
    import types

    from core import ffmpeg

    fake = types.ModuleType("static_ffmpeg")

    def _fail():
        raise RuntimeError("bundled ffmpeg download failed")

    fake.add_paths = _fail
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    monkeypatch.setitem(sys.modules, "static_ffmpeg", fake)
    assert ffmpeg.ensure() is False


def test_doctor_python_check_old_version_hint(monkeypatch):
    import sys

    from core import doctor

    monkeypatch.setattr(sys, "version_info", (3, 8, 5))
    check = doctor._check_python()
    assert check.ok is False
    assert check.detail == "3.8.5"
    assert check.hint


def test_doctor_ffmpeg_missing_everywhere(monkeypatch):
    import sys

    from core import doctor, ffmpeg

    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    monkeypatch.setitem(sys.modules, "static_ffmpeg", None)
    check = doctor._check_ffmpeg()
    assert check.ok is False
    assert check.hint


def test_doctor_ytdlp_installed_version_failure(monkeypatch):
    from core import doctor, update_checker

    def _boom():
        raise RuntimeError("yt_dlp broken")

    monkeypatch.setattr(update_checker, "get_installed_version", _boom)
    check = doctor._check_yt_dlp()
    assert check.ok is False
    assert check.hint


def test_doctor_ytdlp_update_hint(monkeypatch):
    from core import doctor, update_checker

    monkeypatch.setattr(update_checker, "get_installed_version", lambda: "2026.1.1")
    monkeypatch.setattr(update_checker, "check_for_update", lambda: (True, "2026.1.1", "2026.2.2"))
    check = doctor._check_yt_dlp()
    assert check.ok is True
    assert "2026.2.2" in check.hint


def test_doctor_ytdlp_update_check_failure_still_ok(monkeypatch):
    from core import doctor, update_checker

    def _boom():
        raise RuntimeError("network down")

    monkeypatch.setattr(update_checker, "get_installed_version", lambda: "2026.1.1")
    monkeypatch.setattr(update_checker, "check_for_update", _boom)
    check = doctor._check_yt_dlp()
    assert check.ok is True
    assert check.detail == "2026.1.1"


def test_doctor_self_check_failure_and_update_hint(monkeypatch):
    from core import doctor, update_checker

    def _boom():
        raise RuntimeError("pypi down")

    monkeypatch.setattr(update_checker, "check_self_update", _boom)
    check = doctor._check_self()
    assert check.ok is True

    monkeypatch.setattr(update_checker, "check_self_update", lambda: (True, "2.4.2", "2.5.0"))
    check = doctor._check_self()
    assert check.ok is True
    assert "2.5.0" in check.hint


def test_doctor_network_unreachable(monkeypatch):
    from core import doctor

    def _fail(*a, **k):
        raise RuntimeError("no route to host")

    monkeypatch.setattr(doctor.urllib.request, "urlopen", _fail)
    check = doctor._check_network()
    assert check.ok is False
    assert check.hint


def test_doctor_network_bad_status(monkeypatch):
    from core import doctor

    class FakeResp:
        status = 500

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(doctor.urllib.request, "urlopen", lambda *a, **k: FakeResp())
    check = doctor._check_network()
    assert check.ok is False
    assert check.detail == "-"


def test_doctor_cookies_browser_success(monkeypatch):
    from core import doctor

    class Jar:
        _cookies = {"youtube.com": {}}

    monkeypatch.setattr("yt_dlp.cookies.extract_cookies_from_browser", lambda browser, logger=None: Jar())
    check = doctor._check_cookies_browser("chrome")
    assert check.ok is True
    assert "chrome" in check.detail
    assert "1 domains" in check.detail


def test_doctor_cookies_browser_failure_hint(monkeypatch):
    from core import doctor

    def _fail(browser, logger=None):
        raise RuntimeError("Failed to decrypt with DPAPI")

    monkeypatch.setattr("yt_dlp.cookies.extract_cookies_from_browser", _fail)
    check = doctor._check_cookies_browser("chrome")
    assert check.ok is False
    assert "DPAPI" in check.detail
    assert check.hint


def test_doctor_config_writable_failure(tmp_path, monkeypatch):
    from core import doctor

    blocker = tmp_path / "afile"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(utils, "_resolve_config_path", lambda: blocker / "config.json")
    check = doctor._check_config_writable()
    assert check.ok is False
    assert check.hint


def test_doctor_silent_logger_swallows_all_levels(capsys):
    from core import doctor

    logger = doctor._SilentLogger()
    logger.debug("x")
    logger.info("x")
    logger.warning("x")
    logger.error("x")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_i18n_format_error_returns_raw_template():
    from core.i18n import STRINGS, t

    assert t("eta.second", bogus=1) == STRINGS["en"]["eta.second"]
    assert t("no.such.key") == "no.such.key"


def test_resolve_lang_env_and_cli_precedence(monkeypatch):
    from core.i18n import ENV_VAR, resolve_lang

    monkeypatch.setenv(ENV_VAR, "id")
    assert resolve_lang(None, {"ui_lang": "en"}) == "id"
    assert resolve_lang("en", {"ui_lang": "id"}) == "en"

    monkeypatch.delenv(ENV_VAR, raising=False)
    assert resolve_lang(None, {"ui_lang": "id"}) == "id"
    assert resolve_lang(None, {}) == "en"
    assert resolve_lang("xx", None) == "en"


def test_log_file_path_tolerates_uncreatable_dir(tmp_path, monkeypatch):
    from core import log

    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(utils, "_user_data_dir", lambda: blocker)
    assert log.log_file_path() == blocker / "lumenfetch.log"


def test_ydl_logger_falls_back_to_null_handler(tmp_path, monkeypatch):
    import logging

    from core import log

    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(utils, "_user_data_dir", lambda: blocker)
    logging.getLogger("lumenfetch.ydl")._lumenfetch_configured = False
    logging.getLogger("lumenfetch.ydl").handlers.clear()

    ydl_log = log.get_ydl_logger()
    ydl_log.error("ERROR: boom")

    assert any(isinstance(h, logging.NullHandler) for h in ydl_log.handlers)
    logging.getLogger("lumenfetch.ydl").handlers.clear()
    if hasattr(logging.getLogger("lumenfetch.ydl"), "_lumenfetch_configured"):
        delattr(logging.getLogger("lumenfetch.ydl"), "_lumenfetch_configured")


def test_log_setup_tolerates_unwritable_log_file(tmp_path, monkeypatch):
    import logging

    import core.log as logmod
    from core import log

    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(utils, "_user_data_dir", lambda: blocker)
    monkeypatch.setattr(logmod, "_configured", False)
    shared = logging.getLogger("lumenfetch")
    saved_handlers = shared.handlers[:]
    try:
        logger = log.setup()
        assert logger is not None
    finally:
        shared.handlers[:] = saved_handlers


def _repo_root():
    from pathlib import Path

    return Path(main.__file__).resolve().parent


def test_every_cli_flag_is_documented_in_both_readmes():
    import re

    cli_src = (_repo_root() / "core" / "cli.py").read_text(encoding="utf-8")
    flags = sorted(
        {
            flag
            for line in cli_src.splitlines()
            if "add_argument(" in line
            for flag in re.findall(r'"(--[a-z][a-z-]*)"', line)
        }
    )
    assert len(flags) > 20  # sanity: the regex must find the flags
    for readme in ("README.md", "README.id.md"):
        text = (_repo_root() / readme).read_text(encoding="utf-8")
        # Boundary-aware: "--playlist" must not be satisfied by "--playlist-items".
        missing = [f for f in flags if not re.search(re.escape(f) + r"(?![a-z-])", text)]
        assert not missing, f"{readme} does not document: {missing}"


def test_readme_translations_stay_in_sync():
    en = (_repo_root() / "README.md").read_text(encoding="utf-8").splitlines()
    idn = (_repo_root() / "README.id.md").read_text(encoding="utf-8").splitlines()
    for prefix, label in (("## ", "sections"), ("|", "table rows"), ("<details>", "details blocks")):
        en_count = sum(1 for line in en if line.startswith(prefix))
        id_count = sum(1 for line in idn if line.startswith(prefix))
        assert en_count == id_count, f"{label} differ: README.md={en_count}, README.id.md={id_count}"


def test_parse_args_quality_case_insensitive():
    assert main.parse_args(["u", "-q", "best"]).quality == "Best"
    assert main.parse_args(["u", "-q", "1080P"]).quality == "1080p"
    assert main.parse_args(["u", "-q", "320kbps"]).quality == "320kbps"


def test_parse_args_quality_typo_rejected(capsys):
    with pytest.raises(SystemExit):
        main.parse_args(["u", "-q", "1080"])
    err = capsys.readouterr().err
    assert "expected one of" in err
    assert "1080p" in err and "Best" in err


def test_quality_not_available_for_kind_warns_and_uses_best(capsys):
    content = _content(content_type="VIDEO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-q", "320kbps", "-t", "video"])
    choice = main.build_choice_from_args(content, args)
    assert choice.quality == "Best"
    assert "320kbps" in capsys.readouterr().out

    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-q", "Worst", "-t", "audio"])
    choice = main.build_choice_from_args(content, args)
    assert choice.quality == "Best"


def test_quality_available_for_kind_is_kept():
    content = _content(content_type="VIDEO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-q", "720p"])
    assert main.build_choice_from_args(content, args).quality == "720p"
    content = _content(content_type="AUDIO")
    args = main.parse_args(["https://youtube.com/watch?v=abc", "-q", "192kbps"])
    assert main.build_choice_from_args(content, args).quality == "192kbps"


def test_process_url_done_message_escapes_filepath(tmp_path, monkeypatch):
    from core.detector import DetectedContent

    content = DetectedContent(url="https://youtube.com/watch?v=x", title="T", duration=5)

    class FakeResult:
        filepath = tmp_path / "[red]evil[/red].mp4"
        size_bytes = 10
        elapsed_seconds = 1.0
        file_count = 1

    monkeypatch.setattr(main, "detect", lambda *a, **k: content)
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)
    monkeypatch.setattr(main, "download", lambda *a, **k: FakeResult())
    monkeypatch.setattr(main.utils, "add_history_entry", lambda c, e: None)
    monkeypatch.setattr(main, "_ensure_ffmpeg", lambda: True)
    printed = []
    monkeypatch.setattr(main.console, "print", lambda *a, **k: printed.append(str(a[0]) if a else ""))

    choice = DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    main.process_url("https://youtube.com/watch?v=x", utils.get_default_config(), choice_override=choice, auto_confirm=True)

    assert any("\\[red]evil" in line for line in printed)


def test_show_history_table_escapes_markup_in_title(capsys):
    main.options.show_history_table(
        [{"date": "2026-01-01", "title": "[red]evil[/red]", "format": "mp4", "size": "1 MB", "success": True}]
    )
    out = capsys.readouterr().out
    # The tag stays visible as text; unescaped, Rich would consume it as markup.
    assert "[red]evil" in out


def test_dry_run_escapes_markup_in_preview(monkeypatch, capsys):
    monkeypatch.setattr(main, "detect", lambda *a, **k: _content(url="https://x", title="[red]evil[/red]"))
    monkeypatch.setattr(main.options, "show_content_panel", lambda c: None)
    monkeypatch.setattr(
        main.options, "resolve_choice", lambda c, avg_speed_bps=None: DownloadChoice(output_kind="video", quality="Best", fmt="mp4")
    )

    ok = main.process_url("https://x", utils.get_default_config(), dry_run=True)

    assert ok is True
    # The tag stays visible as text; unescaped, Rich would consume it as markup.
    assert "[red]evil" in capsys.readouterr().out

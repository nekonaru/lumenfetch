# Changelog

## v2.4.8

Security hardening of output, CI and releases.

### Improvements

- **Pinned CI actions.** Every GitHub Action is pinned to a full commit SHA instead of a moving tag.
- **Verified release assets.** Each release now attaches a SHA256 checksum next to `lumenfetch.exe`.
- **Dependency audit in CI.** `pip-audit` checks the runtime dependencies on every push.
- **Secret guard in tests.** A test fails if a common token format or a private key block is committed.

### Bug fixes

- **Terminal output from remote text is printed literally.** Video titles, filenames, paths and URLs are escaped, so a title containing Rich markup can no longer spoof the app's own messages in the terminal.

## v2.4.7

Quality values are validated instead of silently falling back.

### Improvements

- **Cross-kind quality values warn.** A quality that exists only for the other output kind (for example `-q 320kbps` with video output) now says so and uses Best, instead of silently behaving like Best.

### Bug fixes

- **A mistyped `--quality` is now rejected.** Before, `-q 1080` (missing the `p`) silently behaved like `Best`; now the error lists the valid values. Matching stays case-insensitive (`-q best`, `-q 720P` still work and map to the canonical label).

## v2.4.6

Interactive playlist downloads and documentation drift guards.

### New features

- **Playlist choice in interactive mode.** A pure playlist URL now asks first video only (default) or all, the same choice the CLI already had, instead of a warning the user could not act on.

### Improvements

- **Unused menus removed.** The subtitle and metadata prompt functions that nothing called (the CLI flags cover them) are gone, with their orphaned strings.
- **Documentation guards.** New tests fail when a CLI flag is missing from either README, or when README.md and README.id.md drift in sections, table rows, or details blocks.

## v2.4.5

Packaging metadata refresh, no code or behavior change.

### Improvements

- **PEP 639 license metadata.** `pyproject.toml` now declares `license = "MIT"` with `license-files = ["LICENSE"]` instead of the deprecated license table and classifier.
- **More PyPI project links.** The package page now links PyPI, Issues, and Changelog next to Homepage.
- **Complete dev extra.** `pip install -e .[dev]` now installs `pytest-cov`, matching the documented coverage command.

## v2.4.4

CI tokens tightened to least privilege, and the remaining file-salvage and config paths covered by tests.

### Improvements

- **Least-privilege CI tokens.** The test workflow now declares `contents: read` only; the publish workflow grants `contents: write` to the exe job and `id-token: write` only to the PyPI job (previously both tokens were granted at workflow level).
- **More tests (333).** File salvage/cleanup after failed downloads, log fallbacks when the log file cannot be created, and corrupt-config coercion are now covered.

## v2.4.3

Test-hardening patch: coverage up to 92% with no behavior change.

### Improvements

- **Test coverage 92%.** New tests cover per-OS config paths, doctor failure branches, prompt menus, detector error paths, and i18n fallbacks.

## v2.4.2

Cleanup and test-hardening patch: simpler internals and flake-proof tests.

### Improvements

- **Simpler config lock.** `save_config` now uses one module-level lock instead of one created on first use.
- **Deduplicated PyPI fetch.** The yt-dlp and lumenfetch version checks now share one helper.
- **Dead constants removed.** `DOWNLOAD_TIMEOUT_SECONDS` and `APP_NAME` had no usages and were deleted.

### Bug fixes

- **Flaky playlist tests fixed.** Two tests replaced `-1` in the whole temp path (matching folder names like `pytest-11`), sending the second file to the wrong folder; they now replace only the trailing index.

## v2.4.1

Perfection patch: a clearer warning for an inapplicable flag and dead-code removal.

### Improvements

- **Dead code removed.** Unused helpers (`ask_again`, `ffmpeg.version`) and their now-orphaned string were deleted; no behavior change.

### Bug fixes

- **Inapplicable `--playlist-items` now warns.** Passing `--playlist-items` for a single-video URL used to be dropped silently; the download now says the flag needs a playlist with more than one video.

## v2.4.0

New audio codecs, chapter-based SponsorBlock marking, and a dry-run mode.

### New features

- **Audio codecs.** `--audio-format` picks the codec for audio extraction (`mp3` default, plus `m4a`, `opus`, `aac`, `flac`, `wav`). `-f` accepts the same audio codecs.
- **SponsorBlock chapters.** `--sponsorblock-chapters` marks segments as chapters in the output file instead of skipping them. Pass an empty list to mark only the `sponsor` category.
- **Dry run.** `--dry-run` detects and prints the plan (title, filename, type, duration) without downloading or requiring ffmpeg.

## v2.3.0

New download control flags and Python 3.13/3.14 support.

### New features

- **Throttle downloads.** `--limit-rate` caps the download speed (for example `512K`, `2M`).
- **Parallel media fragments.** `--concurrent-fragments N` (1-10) downloads DASH/HLS media segments of a single stream concurrently.
- **Never overwrite.** `--no-overwrites` skips a download when the output file already exists.
- **Pick playlist items.** `--playlist-items "1-3,7"` downloads only the chosen items instead of the whole list or just the first one.

### Improvements

- **Python 3.13 and 3.14** are tested in CI and listed in the package classifiers.
- **Zero new dependencies.** The new flags are implemented on yt-dlp's own options.

## v2.2.0

Startup is faster and the release pipeline is leaner.

### Improvements

- **Faster startup.** Heavy dependencies (yt-dlp, parts of rich) are imported lazily, so commands like `--version` respond noticeably faster.
- **Smaller, consistent Windows exe build.** The release build now uses the spec file, ships the logo icon, and excludes unused GUI toolkits.
- **CI covers Python 3.13 and 3.14**, and GitHub Actions were updated to their latest major versions.
- **Dependabot keeps dependencies current** in the pip and github-actions ecosystems.
- **Internal cleanup.** Duplicated ffmpeg setup logic was unified, and the update checker no longer loads yt-dlp at import time.

## v2.1.2

This release fixes repeated download failures (0 bytes, then an error) that happened even for public videos.

### New features

- **Doctor JavaScript check.** `lumenfetch --doctor` now also checks for a JavaScript runtime (Deno/Node), required for YouTube signature challenges.

### Improvements

- **Removed the forced `player_client` override.** It triggered YouTube's SABR-only experiment (5 formats served instead of about 46). yt-dlp's maintained defaults are used now.
- **Transient format errors retried.** Format errors now get backoff like connection errors.
- **Post-processing crashes no longer fail an otherwise good download.** A crash (for example thumbnail embed) keeps the video with a warning.
- **Parallel batch downloads of duplicate titles get unique filenames** instead of corrupting each other.

### Bug fixes

- **0-byte results now fail loudly with cleanup.** Empty results are no longer reported as success or left in the folder.
- **Batch files with a BOM prefix are no longer skipped silently**, and per-URL batch failures are now reported.

## v2.1.1

This release makes English the default display language and refreshes the PyPI page.

### New features

- **`lumenfetch doctor`.** Diagnoses your setup in seconds, each check with a specific fix hint.
- **Self-update notice.** Tells you when a newer lumenfetch is on PyPI.
- **`--ui-lang en|id`.** Display language via flag, `LUMENFETCH_LANG`, or the remembered `ui_lang` setting.

### Breaking changes

- **Default display language is now English.** Run `lumenfetch --ui-lang id` once to keep Bahasa Indonesia; the choice is remembered afterwards.

## v2.1.0

This release adds a setup doctor, a self-update notice, and SponsorBlock support.

### New features

- **`lumenfetch doctor`.** Diagnoses your setup in seconds: Python, ffmpeg, `curl_cffi`, yt-dlp version, lumenfetch version, YouTube reachability, browser-cookie readability, and config writability, each with a specific fix hint.
- **Self-update notice.** Tells you when a newer lumenfetch is on PyPI (`pip install --upgrade lumenfetch`), next to the existing yt-dlp notice.
- **`--sponsorblock`.** Skip SponsorBlock segments, e.g. `--sponsorblock sponsor intro outro`.
- **`--write-info-json`.** Save video metadata as `.info.json` next to the file.
- **Auto `.m3u`.** Audio playlists (`--playlist all`) now also write an `.m3u` file.

### Improvements

- **Parallel-safe downloads.** Two batch workers for the same title no longer overwrite each other's file (atomic name reservation, verified live 2/2).
- **Loud batch failures.** Batch mode now prints which URL failed and why instead of failing silently (also handles BOM-prefixed files from PowerShell).
- **Quiet terminal.** Raw yt-dlp `ERROR:` noise is redirected to `lumenfetch.log`; the terminal only shows friendly messages.
- **New `core/cli.py` and `core/doctor.py` modules.** Argument parsing and diagnostics were split out of `main.py`; `main.py` is slimmed down.
- **Coverage gate and trusted publishing.** CI enforces an 80% coverage gate and publishes to PyPI without a token.
- **Windows exe.** `lumenfetch.exe` is attached to the release, no Python needed.

### Bug fixes

- **Batch URLs with a BOM prefix are no longer silently skipped.**
- **Batch mode no longer swallows per-URL errors** (they are printed with the failing URL).
- **Parallel downloads of duplicate titles no longer corrupt each other's output.**

## v2.0.0

Lumenfetch is now a focused YouTube downloader: MP4 video and MP3 audio, nothing else.

### New features

- **MP4 video.** Quality Best/1080p/720p/480p/360p/Worst with auto-embedded thumbnail.
- **MP3 audio.** Bitrate Best/320kbps/192kbps/128kbps.
- **English and Indonesian CLI.** `--ui-lang en|id`; menus, prompts, tables, error messages, and `--help` are fully translatable. English is the default, remembered afterwards. Also via `LUMENFETCH_LANG` or the `ui_lang` config value.
- **Bilingual documentation.** `README.md` and `CONTRIBUTING.md` in English, with Indonesian versions in `README.id.md` and `CONTRIBUTING.id.md`.

### Breaking changes

- **YouTube-only.** Only `youtube.com`, `youtu.be`, and `music.youtube.com` links are accepted. Other platforms are rejected with a clear message instead of a misleading error.
- **Removed dependencies.** `instaloader` and `browser-cookie3` are gone; install is lighter. Browser/file cookies for YouTube still work.
- **Output filename template.** Filenames follow `%(platform)s_%(title)s_%(year)s`, e.g. `YouTube_Lofi-Hip-Hop-Radio_2026.mp4`.

### Improvements

- **New `core/i18n.py` module.** A pure dictionary of display text (en/id); all user-facing text goes through `t("key")`.
- **New `core/errors.py` taxonomy.** Every yt-dlp failure maps to a specific kind (bot-check, cookies, rate-limit, removed, etc.) with an actionable message, including automatic retry without cookies when the cookie database is locked.
- **`curl_cffi` is now a required dependency** so YouTube bot-checks pass.
- **User config moved** to the OS config dir (`%APPDATA%` on Windows, `~/.config` on Linux, `~/Library/Application Support` on macOS), with one-time migration from the old location.

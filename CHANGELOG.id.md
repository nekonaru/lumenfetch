# Changelog

## v2.4.8

Pengerasan keamanan output, CI, dan rilis.

### Peningkatan

- **Action CI dipin.** Setiap GitHub Action dipin ke commit SHA penuh, bukan tag yang bergerak.
- **Aset rilis terverifikasi.** Setiap rilis sekarang melampirkan checksum SHA256 di samping `lumenfetch.exe`.
- **Audit dependency di CI.** `pip-audit` mengecek dependency runtime di setiap push.
- **Penjaga secret di test.** Test gagal kalau ada format token umum atau blok private key yang ter-commit.

### Perbaikan bug

- **Output terminal dari teks remote dicetak apa adanya.** Judul video, nama file, path, dan URL di-escape, jadi judul yang berisi Rich markup tidak bisa lagi menyamar sebagai pesan aplikasi sendiri di terminal.

## v2.4.7

Nilai quality divalidasi, tidak lagi diam-diam jatuh ke default.

### Peningkatan

- **Quality lintas-jenis memberi peringatan.** Quality yang hanya ada untuk jenis output lain (mis. `-q 320kbps` dengan output video) sekarang diberitahukan dan memakai Best, bukan diam-diam berperilaku seperti Best.

### Perbaikan bug

- **`--quality` yang salah ketik sekarang ditolak.** Sebelumnya `-q 1080` (kurang `p`) diam-diam berperilaku seperti `Best`; sekarang errornya menampilkan nilai yang valid. Pencocokan tetap case-insensitive (`-q best`, `-q 720P` tetap jalan dan dipetakan ke label kanonik).

## v2.4.6

Download playlist di mode interaktif dan penjaga drift dokumentasi.

### Fitur baru

- **Pilihan playlist di mode interaktif.** URL playlist murni sekarang menanyakan video pertama saja (default) atau semua, pilihan yang sama dengan CLI, bukan sekadar warning yang tidak bisa ditindaklanjuti user.

### Peningkatan

- **Menu yang tidak dipakai dihapus.** Fungsi prompt subtitle dan metadata yang tidak dipanggil siapa pun (flag CLI sudah mencakupnya) dihapus beserta string yatimnya.
- **Penjaga dokumentasi.** Test baru gagal kalau ada flag CLI yang hilang dari salah satu README, atau kalau README.md dan README.id.md berbeda jumlah section, baris tabel, atau blok details.

## v2.4.5

Refresh metadata paket, tanpa perubahan kode atau perilaku.

### Peningkatan

- **Metadata license PEP 639.** `pyproject.toml` sekarang mendeklarasikan `license = "MIT"` dengan `license-files = ["LICENSE"]`, menggantikan tabel dan classifier license yang deprecated.
- **Link project PyPI lebih lengkap.** Halaman paket sekarang menautkan PyPI, Issues, dan Changelog di samping Homepage.
- **Extra dev lengkap.** `pip install -e .[dev]` sekarang memasang `pytest-cov`, sesuai command coverage yang didokumentasikan.

## v2.4.4

Token CI diperketat ke privilege minimum, dan jalur penyelamatan file serta config yang tersisa kini ter-cover test.

### Peningkatan

- **Token CI privilege minimum.** Workflow test sekarang hanya mendeklarasikan `contents: read`; workflow publish memberikan `contents: write` ke job exe dan `id-token: write` hanya ke job PyPI (sebelumnya kedua token diberikan di level workflow).
- **Lebih banyak test (333).** Penyelamatan/pembersihan file setelah download gagal, fallback log saat file log tidak bisa dibuat, dan koersi config korup sekarang ter-cover.

## v2.4.3

Patch pengerasan test: coverage naik ke 92% tanpa perubahan perilaku.

### Peningkatan

- **Coverage test 92%.** Test baru mencakup path config per-OS, cabang kegagalan doctor, menu prompt, jalur error detector, dan fallback i18n.

## v2.4.2

Patch bersih-bersih dan pengerasan test: internal lebih sederhana dan test bebas flake.

### Peningkatan

- **Lock config lebih sederhana.** `save_config` sekarang memakai satu lock tingkat modul, bukan satu yang dibuat saat pertama dipakai.
- **Fetch PyPI digabungkan.** Pengecekan versi yt-dlp dan lumenfetch sekarang memakai satu helper yang sama.
- **Konstanta mati dihapus.** `DOWNLOAD_TIMEOUT_SECONDS` dan `APP_NAME` tidak ada yang memakai dan sudah dihapus.

### Perbaikan bug

- **Test playlist flake diperbaiki.** Dua test mengganti `-1` di seluruh path temp (termasuk nama folder seperti `pytest-11`), sehingga file kedua terkirim ke folder yang salah; sekarang hanya index terakhir yang diganti.

## v2.4.1

Patch penyempurnaan: peringatan yang lebih jelas untuk flag yang tidak berlaku dan penghapusan kode mati.

### Peningkatan

- **Kode mati dihapus.** Helper yang tidak dipakai (`ask_again`, `ffmpeg.version`) dan string yatimnya dihapus; tidak ada perubahan perilaku.

### Perbaikan bug

- **`--playlist-items` yang tidak berlaku sekarang memberi peringatan.** `--playlist-items` untuk URL video tunggal sebelumnya diabaikan diam-diam; download sekarang memberi tahu bahwa flag itu butuh playlist dengan lebih dari satu video.

## v2.4.0

Codec audio baru, penandaan chapter SponsorBlock, dan mode dry-run.

### Fitur baru

- **Codec audio.** `--audio-format` memilih codec untuk ekstraksi audio (default `mp3`, plus `m4a`, `opus`, `aac`, `flac`, `wav`). `-f` menerima codec audio yang sama.
- **Chapter SponsorBlock.** `--sponsorblock-chapters` menandai segmen sebagai chapter di file hasil, bukan melewatinya. Kirim list kosong untuk menandai hanya kategori `sponsor`.
- **Dry run.** `--dry-run` mendeteksi dan menampilkan rencana (judul, nama file, tipe, durasi) tanpa mendownload atau membutuhkan ffmpeg.

### Peningkatan

- **Komentar kode dan log sekarang berbahasa Inggris.** Sisa string Indonesia di kode sudah diterjemahkan.

## v2.3.0

Flag kontrol download baru dan dukungan Python 3.13/3.14.

### Fitur baru

- **Batasi kecepatan download.** `--limit-rate` membatasi kecepatan download (mis. `512K`, `2M`).
- **Fragment media paralel.** `--concurrent-fragments N` (1-10) mendownload segmen media DASH/HLS dari satu stream secara paralel.
- **Jangan timpa.** `--no-overwrites` melewati download kalau file output sudah ada.
- **Pilih item playlist.** `--playlist-items "1-3,7"` hanya mendownload item yang dipilih, bukan seluruh list atau cuma video pertama.

### Peningkatan

- **Python 3.13 dan 3.14** diuji di CI dan dicantumkan di classifier package.
- **Tanpa dependency baru.** Flag baru diimplementasikan di atas opsi yt-dlp sendiri.

## v2.2.0

Startup lebih cepat dan pipeline rilis lebih ramping.

### Peningkatan

- **Startup lebih cepat.** Dependency berat (yt-dlp, sebagian rich) di-import secara lazy, jadi command seperti `--version` merespons jauh lebih cepat.
- **Build exe Windows yang lebih kecil dan konsisten.** Build rilis sekarang memakai file spec, menyertakan icon logo, dan mengecualikan toolkit GUI yang tidak dipakai.
- **CI mencakup Python 3.13 dan 3.14**, dan GitHub Actions diperbarui ke versi major terbaru.
- **Dependabot menjaga dependency tetap terkini** untuk ekosistem pip dan github-actions.
- **Bersih-bersih internal.** Logika setup ffmpeg yang duplikat digabungkan, dan update checker tidak lagi memuat yt-dlp saat import.

## v2.1.2

Rilis ini memperbaiki kegagalan download berulang (0 bytes, lalu error) yang terjadi bahkan untuk video publik.

### Fitur baru

- **Cek JavaScript di Doctor.** `lumenfetch --doctor` sekarang juga mengecek JavaScript runtime (Deno/Node), yang dibutuhkan untuk signature challenge YouTube.

### Peningkatan

- **Override `player_client` yang dipaksakan dihapus.** Itu memicu eksperimen SABR-only YouTube (cuma 5 format, bukan sekitar 46). Sekarang pakai default yt-dlp yang dirawat maintainer.
- **Error format yang transien ikut di-retry.** Error format sekarang mendapat backoff seperti error koneksi.
- **Crash post-processing tidak lagi menggagalkan video yang sebenarnya utuh.** Crash (mis. embed thumbnail) videonya tetap disimpan dengan warning.
- **Download paralel judul duplikat dapat nama file unik**, tidak saling merusak.

### Perbaikan bug

- **Hasil 0-byte sekarang gagal dengan jujur + bersih-bersih.** Hasil kosong tidak lagi dilaporkan sebagai sukses atau nyampah di folder.
- **File batch ber-prefix BOM tidak lagi dilewati diam-diam**, dan kegagalan per-URL di batch sekarang ditampilkan.

## v2.1.1

Rilis ini membuat English menjadi bahasa tampilan default dan me-refresh halaman PyPI.

### Fitur baru

- **`lumenfetch doctor`.** Mendiagnosa setup dalam hitungan detik, tiap cek dengan saran fix spesifik.
- **Notice self-update.** Memberi tahu kalau ada lumenfetch lebih baru di PyPI.
- **`--ui-lang en|id`.** Bahasa tampilan via flag, `LUMENFETCH_LANG`, atau setting `ui_lang` yang diingat.

### Breaking changes

- **Bahasa tampilan default sekarang English.** Jalankan `lumenfetch --ui-lang id` sekali untuk kembali ke Indonesia; pilihannya diingat.

## v2.1.0

Rilis ini menambahkan doctor setup, notice self-update, dan dukungan SponsorBlock.

### Fitur baru

- **`lumenfetch doctor`.** Mendiagnosa setup dalam hitungan detik: Python, ffmpeg, `curl_cffi`, versi yt-dlp, versi lumenfetch, keterjangkauan YouTube, keterbacaan cookies browser, dan keterulisan config, masing-masing dengan saran fix spesifik.
- **Notice self-update.** Memberi tahu kalau ada lumenfetch lebih baru di PyPI (`pip install --upgrade lumenfetch`), di samping notice yt-dlp yang sudah ada.
- **`--sponsorblock`.** Lewati segmen SponsorBlock, mis. `--sponsorblock sponsor intro outro`.
- **`--write-info-json`.** Simpan metadata video sebagai `.info.json` di sebelah file.
- **`.m3u` otomatis.** Playlist audio (`--playlist all`) sekarang juga nulis file `.m3u`.

### Peningkatan

- **Download paralel yang aman.** Dua worker batch untuk judul yang sama tidak lagi saling menimpa file (reservasi nama atomik, terverifikasi live 2/2).
- **Batch gagal yang bersuara.** Mode batch sekarang menampilkan URL mana yang gagal dan kenapa, bukan gagal diam-diam (termasuk file ber-prefix BOM dari PowerShell).
- **Terminal yang tenang.** Noise mentah `ERROR:` dari yt-dlp dialihkan ke `lumenfetch.log`; terminal cuma menampilkan pesan ramah.
- **Modul baru `core/cli.py` dan `core/doctor.py`.** Parsing argumen dan diagnostik dipisah dari `main.py`; `main.py` dirampingkan.
- **Coverage gate dan trusted publishing.** CI menegakkan coverage gate 80% dan publish ke PyPI tanpa token.
- **Exe Windows.** `lumenfetch.exe` terlampir di release, tanpa perlu Python.

### Perbaikan bug

- **URL batch ber-prefix BOM tidak lagi dilewati diam-diam.**
- **Mode batch tidak lagi menelan error per-URL** (ditampilkan bersama URL yang gagal).
- **Download paralel judul duplikat tidak lagi merusak output satu sama lain.**

## v2.0.0

Lumenfetch sekarang downloader YouTube yang fokus: video MP4 dan audio MP3, tidak yang lain.

### Fitur baru

- **Video MP4.** Quality Best/1080p/720p/480p/360p/Worst dengan thumbnail ter-embed otomatis.
- **Audio MP3.** Bitrate Best/320kbps/192kbps/128kbps.
- **CLI English dan Indonesia.** `--ui-lang en|id`; menu, prompt, tabel, pesan error, dan `--help` sepenuhnya bisa diterjemahkan. English menjadi default baru, diingat setelahnya. Juga via `LUMENFETCH_LANG` atau nilai `ui_lang` di config.
- **Dokumentasi dua bahasa.** `README.md` dan `CONTRIBUTING.md` berbahasa Inggris, dengan versi Indonesia di `README.id.md` dan `CONTRIBUTING.id.md`.

### Breaking changes

- **YouTube-only.** Cuma link `youtube.com`, `youtu.be`, dan `music.youtube.com` yang diterima. Platform lain ditolak dengan pesan yang jelas, bukan error menyesatkan.
- **Dependency yang dihapus.** `instaloader` dan `browser-cookie3` hilang; install jadi lebih ringan. Cookies browser/file untuk YouTube tetap jalan.
- **Template nama file output.** Nama file mengikuti `%(platform)s_%(title)s_%(year)s`, mis. `YouTube_Lofi-Hip-Hop-Radio_2026.mp4`.

### Peningkatan

- **Modul baru `core/i18n.py`.** Kamus teks tampilan (en/id); semua teks user lewat `t("key")`.
- **Taxonomy baru `core/errors.py`.** Setiap kegagalan yt-dlp dipetakan ke kind spesifik (bot-check, cookies, rate-limit, removed, dll) dengan pesan yang actionable, termasuk retry otomatis tanpa cookies kalau database cookies terkunci.
- **`curl_cffi` sekarang dependency wajib** biar lolos bot-check YouTube.
- **Config user pindah** ke folder config OS (`%APPDATA%` di Windows, `~/.config` di Linux, `~/Library/Application Support` di macOS), dengan migrasi sekali dari lokasi lama.

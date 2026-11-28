# Pinned 610.43.03 firmware

`make inputs` runs `fetch_artifacts.py`, which downloads the NVIDIA open kernel
module source archive and the exact CachyOS `nvidia-utils` package pinned in
`artifacts-610.43.03.json`. Downloads use HTTPS and are checked against their
SHA-256 before they enter the cache; cached files are rechecked on every run.
Nothing downloaded is executed or installed.

`make firmware` builds the TU102 files the kernel module loads from
`turing-unlock/610.43.03/`:

- `generate_v67.py` extracts `gsp_tu10x.bin`, preserves the NVIDIA license, and
  generates the 64,000-byte `v67-tu102-610.43.03.bin`.
- `extract_boot_assets.py` builds the TU102 Booter/GSP boot assets and
  `sec2_bl_tu102.bin` from the source archive.

Both scripts check every input and output against its pinned SHA-256 before
writing anything. See
[NOTICE.md](NOTICE.md) for provenance and licensing.

## Tester route: `make_usb_assets.py` (added 2026-11-28, run03)

The pinned CachyOS `nvidia-utils` URL above no longer serves the package (it
returns a parked "Welcome to our server" HTML page, checked 2026-11-28), so
`gsp_tu10x.bin` is now taken from NVIDIA's own driver installer instead; the
extracted file's SHA-256 is identical to the manifest pin.

`make_usb_assets.py <source.tar.xz> <NVIDIA-Linux-x86_64-610.43.03.run> <ASSETS dir>`
verifies both downloads against their pinned SHA-256, runs
`extract_boot_assets.py`'s own logic, extracts `gsp_tu10x.bin` from the `.run`,
generates the V67 image, checks all six outputs against the sizes/hashes
`internal-boot/unlock/app_io.c` enforces at boot, and only then writes them.
Needs Python 3.14+ (built-in zstd) or a `zstd` executable on PATH.
Verified by running on 2026-11-28: all six outputs matched.

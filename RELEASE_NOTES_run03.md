# TURING2080TI-EXPERIMENTAL-run03 (experimental, hardware-untested)

Replaces run02. run02 returned to firmware with nothing on screen and no log when `\RTX2080TI-UNLOCK`
was missing from the stick. Even with the folder, it could never have passed the asset check, because
three asset sizes were 0 placeholders.

- File: `TURING2080TI-EXPERIMENTAL-run03.EFI`, 59904 bytes
- SHA-256: `3de39ad9cf6924d9043dd068921d64dddec253ede5035bdb69e225273434933f`
- Profile: built from your run02 capture (TU102 10de:1e07, VBIOS hash 2816024..., GPU2 displaying).
  Run it in that same setup: both cards installed, monitor on GPU2 only, ReBAR off.

## What changed

- The log folder is now created if it is missing.
- Every stop now prints the stage, status and reason on screen, then waits for a key (or 180 s) before it
  returns to firmware. If REPORT.TXT could not be written, the screen says which step failed.
- The three missing asset sizes are now filled in (59224 / 4096 / 76 bytes). They were measured by running
  the generator on NVIDIA's source, not guessed.
- Each asset file that is missing, the wrong size or the wrong hash is now named in the log.
- No safety check was removed or relaxed.

## Expected stop (please read)

From the ownership data in your run02 capture, this build is expected to stop at `stage=ownership`
with `ACCESS_DENIED`. That stage comes **before** asset loading, arming and any GPU register write.
The cause is that your card's GOP display output is a child of the GPU. The release code deliberately
refuses to disconnect a driver that has children. This prediction comes from reading your capture
against the code, not from a run. The report will confirm it or show something else. Either way, these
stages will run on real Turing hardware for the first time: display, BAR0 descriptor, VBIOS hash and
cold state.

If it does get past ownership, it prompts: **U** starts one real unlock attempt, while **Esc** or a 30-second
wait cancels. Press Esc unless you intend to attempt it.

## Stick layout (FAT32, GPT or MBR)

```
E:\EFI\BOOT\BOOTX64.EFI                 <- TURING2080TI-EXPERIMENTAL-run03.EFI, renamed
E:\RTX2080TI-UNLOCK\ASSETS\booter_load_tu102.bin       59224 bytes
E:\RTX2080TI-UNLOCK\ASSETS\v67-tu102-610.43.03.bin     64000 bytes
E:\RTX2080TI-UNLOCK\ASSETS\gsp_tu10x.bin            29352832 bytes
E:\RTX2080TI-UNLOCK\ASSETS\gsp_boot_tu102.bin           4096 bytes
E:\RTX2080TI-UNLOCK\ASSETS\gsp_boot_desc_tu102.bin        76 bytes
E:\RTX2080TI-UNLOCK\ASSETS\sec2_bl_tu102.bin             768 bytes
```

The app creates `RTX2080TI-UNLOCK` itself, plus a new `RUNxx\REPORT.TXT` on every boot. You only need to
create `ASSETS`.

## Producing the ASSETS files (we cannot ship NVIDIA firmware)

1. Download both files from NVIDIA:
   - `https://download.nvidia.com/XFree86/NVIDIA-kernel-module-source/NVIDIA-kernel-module-source-610.43.03.tar.xz` (~26 MB)
   - `https://download.nvidia.com/XFree86/Linux-x86_64/610.43.03/NVIDIA-Linux-x86_64-610.43.03.run` (~462 MB; it is
     only unpacked, never run)
2. Install Python 3.14 or newer, which can read the `.run` file's zstd compression. Python 3.12/3.13 also
   work if `zstd.exe` is on PATH.
3. From the repo's `firmware-tools` folder:
   `py -3.14 make_usb_assets.py <path>\NVIDIA-kernel-module-source-610.43.03.tar.xz <path>\NVIDIA-Linux-x86_64-610.43.03.run E:\RTX2080TI-UNLOCK\ASSETS`
4. It checks both downloads and all six outputs against pinned SHA-256 values. It writes nothing unless
   every check passes, and it ends with `OK: 6 files written`.

## Firmware settings

- Secure Boot **off**. The app checks this and stops at `stage=secure-boot` if it is on.
- CSM/Legacy off (UEFI boot).
- Boot it once from the one-time boot menu (F8/F11/F12, depending on the board), choosing the
  `UEFI: <your USB stick>` entry, not the non-UEFI entry for the same stick.
- Turing + Windows handover: as discussed, set `EnableGpuFirmware=1` for the 2080 Ti beforehand
  (nv-uefi-unlocker's `enable-turing-unlock.ps1`). The EFI does not check this setting. It matters only if an
  unlock succeeds and Windows then has to take over the card.

## What to send back

- The whole `RTX2080TI-UNLOCK\RUNxx\` folder (REPORT.TXT) from the stick. Do not include ASSETS.
- A phone photo of the final screen. It is required if the screen says REPORT.TXT was not written.

## Tested

- QEMU/OVMF (no GPU). The folder is created, RUN00/01/02 REPORT.TXT files are written, and runs stop
  correctly at `secure-boot` (no SB variable) and at `target` (no 2080 Ti). The non-USB boot and
  "folder name is a file" errors both show on screen. The unchanged run02 file reproduced the reported
  silent return.
- The asset tool was run on the real NVIDIA downloads, and all six outputs matched the pins.
- Synthetic unlock-transaction tests and the 25 profile tests pass.
- Not tested on any real GPU.

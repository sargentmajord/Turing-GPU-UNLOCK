#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build the six ASSETS files the experimental unlock EFI loads, from two public NVIDIA downloads.

Nothing here redistributes NVIDIA firmware: the tester downloads NVIDIA's own files and this
script extracts/derives the six blobs locally, refusing anything whose SHA-256 or size differs
from the pins below (the same pins internal-boot/unlock/app_io.c checks at boot).

Inputs (both from download.nvidia.com, 610.43.03):
  NVIDIA-kernel-module-source-610.43.03.tar.xz   (~26 MB)  -> booter_load, gsp_boot, gsp_boot_desc, sec2_bl
  NVIDIA-Linux-x86_64-610.43.03.run              (~462 MB) -> gsp_tu10x.bin
v67-tu102-610.43.03.bin is generated (generate_v67.build_payload), no download.

The .run payload is zstd-compressed: needs Python 3.14+ (built-in compression.zstd) or a `zstd`
executable on PATH. The pinned CachyOS nvidia-utils URL in artifacts-610.43.03.json no longer
serves the package (checked 2026-11-28), which is why gsp_tu10x.bin is taken from NVIDIA's .run;
its sha256 is identical to the manifest pin.

Usage:  python make_usb_assets.py <source.tar.xz> <driver.run> <output ASSETS folder>
Example output folder: E:\\RTX2080TI-UNLOCK\\ASSETS
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_boot_assets  # noqa: E402
import generate_v67  # noqa: E402

SOURCE_SHA256 = "7e118923c7a23edc36114d63273a46e3e04e9af98695a42203e7ac2dfe9fc1dc"  # artifacts-610.43.03.json
RUN_SHA256 = "45e2d4c134a23c35e50f253a4aa63e7e5e8d17e3d185d4a07c8a58e9612ed392"  # NVIDIA's .run.sha256sum, 2026-11-28
# name -> (bytes, sha256); must equal Specs[] in internal-boot/unlock/app_io.c
EXPECTED = {
    "booter_load_tu102.bin": (59224, "51507de61777cf46f3703a084cdfa896c21f6bc0c8af8f245bd09b2e9c49bf54"),
    "v67-tu102-610.43.03.bin": (64000, "b0ec90294d1de3c67e024631c0a11000f281470d76eed806fc24c66b7fd1ef41"),
    "gsp_tu10x.bin": (29352832, "73065619db9ec921d19fc4e519dd04d91a9199b525eaca9b257b89fb8c5ec52c"),
    "gsp_boot_tu102.bin": (4096, "8765694cd38beaa4e2b8b1b83a31fb7aee6cb9d8b7c6bc7a86e6d931a3a056c2"),
    "gsp_boot_desc_tu102.bin": (76, "9e7cca2cfdc5ce601b0adba39967850046108df6c2d23fff95578ca3f0ccbe01"),
    "sec2_bl_tu102.bin": (768, "f21f1cfbb8fffa8067685314367fc4c50f3f84dd99eda7c19db4292d9269b9d9"),
}
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def run_payload_offset(run: Path) -> int:
    """Byte offset of the makeself payload: the line after `skip=N` header lines, which must start with zstd magic."""
    with run.open("rb") as f:
        head = f.read(4096).decode("ascii", "replace").splitlines()
        skip = next((int(l.split("=", 1)[1]) for l in head if l.startswith("skip=")), None)
        if not skip:
            raise ValueError("not a makeself .run (no skip= header)")
        f.seek(0)
        for _ in range(skip - 1):
            if not f.readline():
                raise ValueError("truncated .run header")
        offset = f.tell()
        if f.read(4) != ZSTD_MAGIC:
            raise ValueError(".run payload is not zstd where expected")
    return offset


def gsp_from_run(run: Path) -> bytes:
    offset = run_payload_offset(run)
    want = "firmware/gsp_tu10x.bin"
    with run.open("rb") as f:
        f.seek(offset)
        try:
            from compression import zstd  # Python 3.14+
            stream, proc = zstd.ZstdFile(f), None
        except ImportError:
            exe = shutil.which("zstd")
            if not exe:
                raise ValueError("needs Python 3.14+ or zstd on PATH to read the .run payload")
            proc = subprocess.Popen([exe, "-dc"], stdin=f, stdout=subprocess.PIPE)
            stream = proc.stdout
        try:
            with tarfile.open(fileobj=stream, mode="r|") as archive:
                for member in archive:
                    if member.name.lstrip("./") == want:
                        if not member.isfile() or member.size > 64 * 1024 * 1024:
                            raise ValueError("unexpected gsp_tu10x.bin entry in .run")
                        return archive.extractfile(member).read()
        finally:
            stream.close()
            if proc:
                proc.wait()
    raise ValueError("firmware/gsp_tu10x.bin not found in .run")


def boot_assets_from_source(tarball: Path) -> dict[str, bytes]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        gen = root / "src/nvidia/generated"
        gen.mkdir(parents=True)
        found = set()
        with tarfile.open(tarball, "r:xz") as archive:
            for member in archive:
                name = member.name.rsplit("/", 1)[-1]
                if name in extract_boot_assets.PINNED and member.isfile() and "/src/nvidia/generated/" in member.name:
                    (gen / name).write_bytes(archive.extractfile(member).read())
                    found.add(name)
        if found != set(extract_boot_assets.PINNED):
            raise ValueError("source archive is missing generated TU102 files: " + ", ".join(sorted(set(extract_boot_assets.PINNED) - found)))
        out = root / "out"
        extract_boot_assets.extract_assets(root, out)  # checks input and output pins itself
        return {p.name: p.read_bytes() for p in out.iterdir()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path, help="NVIDIA-kernel-module-source-610.43.03.tar.xz")
    ap.add_argument("run", type=Path, help="NVIDIA-Linux-x86_64-610.43.03.run")
    ap.add_argument("output", type=Path, help=r"ASSETS folder, e.g. E:\RTX2080TI-UNLOCK\ASSETS")
    args = ap.parse_args()
    if file_sha256(args.source) != SOURCE_SHA256:
        sys.exit("source archive SHA-256 does not match 610.43.03 pin - wrong or damaged download")
    if file_sha256(args.run) != RUN_SHA256:
        sys.exit(".run SHA-256 does not match 610.43.03 pin - wrong or damaged download")
    blobs = boot_assets_from_source(args.source)
    blobs["gsp_tu10x.bin"] = gsp_from_run(args.run)
    blobs["v67-tu102-610.43.03.bin"] = generate_v67.build_payload()
    for name, (size, digest) in EXPECTED.items():
        data = blobs.get(name)
        if data is None or len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            sys.exit(f"{name}: size/SHA-256 differs from the pin - nothing written")
    args.output.mkdir(parents=True, exist_ok=True)
    for name in EXPECTED:
        (args.output / name).write_bytes(blobs[name])
        print(f"{name} {len(blobs[name])} {EXPECTED[name][1]}")
    print(f"OK: 6 files written to {args.output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, tarfile.TarError) as error:
        sys.exit(f"failed: {error}")

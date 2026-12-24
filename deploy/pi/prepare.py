"""Prepare the offline model and ARM64 wheel cache on Windows or Linux."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SOURCES = {
    "sherpa-onnx-zipformer-vi-30M-int8-2026-02-09.tar.bz2":
        "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/",
    "silero_vad.onnx":
        "https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/",
}


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as data:
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Directory outside Git for the offline files")
    dest = parser.parse_args().cache.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    hashes = {name: sha for sha, name in (line.split() for line in
              (HERE / "models.sha256").read_text(encoding="ascii").splitlines())}
    for name, url in SOURCES.items():
        target = dest / name
        if not target.exists():
            with TemporaryDirectory(dir=dest) as temp:
                part = Path(temp) / name
                subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https",
                                "-fsSL", "--retry", "2", "-o", str(part), url + name], check=True)
                if digest(part) != hashes[name]:
                    raise SystemExit(f"SHA-256 mismatch for download: {name}")
                part.replace(target)
        if digest(target) != hashes[name]:
            raise SystemExit(f"SHA-256 mismatch in cache: {target}")
        print(f"OK {name}", flush=True)
    subprocess.run([
        sys.executable, "-m", "pip", "--disable-pip-version-check", "download",
        "--require-hashes", "--only-binary=:all:", "--platform", "manylinux2014_aarch64",
        "--implementation", "cp", "--python-version", "39", "--abi", "cp39",
        "-r", str(HERE / "requirements-arm64.txt"), "-d", str(dest),
    ], check=True)


if __name__ == "__main__":
    main()

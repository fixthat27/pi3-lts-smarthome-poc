"""One-time Orange Pi install from Windows, with offline pure-Python wheels."""

import argparse
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile


PROJECT = Path(__file__).resolve().parent
INSTALL = """
set -eu
umask 077
test "$(id -u)" = 0
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))'
if test -e /root/voice-command || test -e /etc/systemd/system/voice-command.service; then
    echo "Existing voice-command installation found. Install stopped." >&2
    exit 1
fi
stage=$(mktemp -d /root/voice-command.XXXXXX)
echo "Staging in $stage"
cd "$stage"
tar -xzf -
chmod 600 .env
export PYTHONPATH="$stage/vendor"
python3 -m unittest -v
python3 -c '
import os
from pathlib import Path
from bridge import publish
from commands import Command
os.environ.update(line.split("=", 1) for line in Path(".env").read_text().splitlines() if line and not line.startswith("#"))
publish(Command("voice-command/check", "orangepi"))
print("MQTT PUBACK voice-command/check")
'
mv -T "$stage" /root/voice-command
install -m 644 voice-command.service /etc/systemd/system/voice-command.service
systemctl daemon-reload
systemctl enable --now voice-command.service
systemctl is-active voice-command.service
ls -l /dev/serial/by-id/ || echo "Waiting for USB serial device"
"""


def package(wheels: Path) -> bytes:
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as bundle:
        for name in ("bridge.py", "commands.py", "test_bridge.py", "requirements.txt",
                     "voice-command.service", ".env", "README.md"):
            bundle.add(PROJECT / name, arcname=name)
        for wheel in wheels.glob("*.whl"):
            with zipfile.ZipFile(wheel) as source:
                for entry in source.infolist():
                    if entry.is_dir():
                        continue
                    info = tarfile.TarInfo("vendor/" + entry.filename)
                    info.size = entry.file_size
                    with source.open(entry) as content:
                        bundle.addfile(info, content)
    return archive.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="root@IP")
    parser.add_argument("--identity", type=Path, help="SSH private key path")
    parser.add_argument("--offline", type=Path, help="Directory containing the two pinned wheels")
    args = parser.parse_args()
    if not args.target.startswith("root@"):
        parser.error("use root@IP for the /root/voice-command installation")
    if not (PROJECT / ".env").exists():
        parser.error("initialize the laptop broker first")
    with tempfile.TemporaryDirectory() as temp:
        download = [sys.executable, "-m", "pip", "download", "--only-binary=:all:",
                    "--dest", temp, "-r", str(PROJECT / "requirements.txt")]
        if args.offline:
            download.extend(["--no-index", "--find-links", str(args.offline)])
        subprocess.run(download, check=True)
        data = package(Path(temp))

    ssh = ["ssh", "-T", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=8"]
    if args.identity:
        ssh.extend(["-i", str(args.identity), "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes"])
    subprocess.run([*ssh, args.target, INSTALL], input=data, check=True)


if __name__ == "__main__":
    main()

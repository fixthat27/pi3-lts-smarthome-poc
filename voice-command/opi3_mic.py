#!/usr/bin/python3 -I
"""On-demand Orange Pi 3 LTS AC200 capture for Armbian 6.6.44, no daemon."""
import argparse
import audioop
import fcntl
import os
from pathlib import Path
import resource
import signal
import subprocess as sp
import sys
from contextlib import contextmanager

CARD = Path("/proc/asound/card0")
DAPM = Path("/sys/kernel/debug/asoc/ac200-audio/ac200-codec/dapm")
I2C = "/usr/sbin/i2ctransfer"
AMIXER = "/usr/bin/amixer"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
ALSA = b"""</usr/share/alsa/alsa.conf>
pcm.opi_mic {
    type plug
    slave {
        pcm "hw:ac200audio,0"
        rate 48000
        channels 2
        format S16_LE
    }
    route_policy average
}
"""
STOP = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
CONTROLS = {
    2: ("Master Capture Volume", "156,156"),
    18: ("MIC1 Capture Switch", "on,on"),
    25: ("I2S ADC Capture Switch", "on,on"),
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*args):
    return sp.check_output(list(map(str, args)), env=ENV, text=True, timeout=3)


def mixer_get(n):
    out = run(AMIXER, "-c0", "cget", f"numid={n}")
    check(f"name='{CONTROLS[n][0]}'" in out, "Unexpected mixer layout")
    return out.split(": values=")[1].splitlines()[0]


def mixer_set(n, value):
    run(AMIXER, "-q", "-c0", "cset", f"numid={n}", value)


def guard():
    check(os.geteuid() == 0, "Run as root")
    check(os.uname().release == "6.6.44-current-sunxi64", "Recheck driver after kernel change")
    check(Path("/proc/device-tree/model").read_bytes().rstrip(b"\0") == b"OrangePi 3 LTS",
          "Wrong board")
    check(Path("/sys/bus/i2c/devices/1-0010/name").read_text().strip() == "ac200",
          "Wrong codec")
    check((CARD / "id").read_text().strip() == "ac200audio", "Wrong ALSA card")
    check("R8194(0x2002) mask 0x4" in (DAPM / "RST SYS ADC").read_text(),
          "ADC reset bug not present or driver changed")
    for direction in "cp":
        check((CARD / f"pcm0{direction}/sub0/status").read_text().strip() == "closed",
              "AC200 busy")


def transfer(*parts):
    out = run(I2C, "-f", "-y", 1, *parts)
    if out.strip():
        raw = bytes(int(z, 16) for z in out.split())
        check(len(raw) == 2, "Invalid AC200 read")
        return int.from_bytes(raw, "big")


def sysreg(offset, value=None):
    # AC200 uses a 16-bit big-endian page selector. Always restore the old page.
    page = transfer("w1@0x10", 0xfe, "r2")
    check(0 <= page <= 255, "Invalid AC200 page")
    try:
        if value is None:
            return transfer("w3@0x10", 0xfe, 0, 0x20, "w1", offset, "r2")
        check(offset == 2 and value in (0x800c, 0x8004, 0, 4, 0x8000),
              "Invalid reset value")
        transfer("w3@0x10", 0xfe, 0, 0x20, "w3", 2, value >> 8, value & 255)
    finally:
        transfer("w3@0x10", 0xfe, 0, page)


@contextmanager
def capture():
    guard()
    before = {n: mixer_get(n) for n in CONTROLS}
    check(sysreg(0) == 0 and sysreg(2) == 0, "AC200 not idle")
    fd = os.memfd_create("opi-ac200")
    child = None
    touched = False
    try:
        os.write(fd, ALSA)
        os.lseek(fd, 0, 0)
        for n, (_, value) in CONTROLS.items():
            mixer_set(n, value)
        child = sp.Popen(
            ["/usr/bin/arecord", "-q", "-D", "opi_mic", "-t", "raw", "-f", "S16_LE",
             "-c", "1", "-r", "16000", "--period-time=20000", "--buffer-time=400000"],
            env=dict(ENV, ALSA_CONFIG_PATH=f"/proc/self/fd/{fd}"), pass_fds=(fd,),
            stdout=sp.PIPE, start_new_session=True)
        source = child.stdout
        check(len(source.read(3200)) == 3200, "ALSA did not start")
        check(sysreg(0) == 0x8008 and sysreg(2) == 0x8004, "Unexpected AC200 clock/reset")
        touched = True
        sysreg(2, 0x800c)
        check(sysreg(2) == 0x800c, "ADC did not leave reset")
        check(len(source.read(9600)) == 9600, "Short startup read")
        yield source
    finally:
        for sig in STOP:
            signal.signal(sig, signal.SIG_IGN)
        try:
            if touched:
                current = sysreg(2)
                if current & 8:
                    sysreg(2, current & ~8)
                check(not sysreg(2) & 8, "Failed to restore ADC reset")
        finally:
            try:
                if child:
                    child.stdout.close()
                    if child.poll() is None:
                        child.terminate()
                        try:
                            child.wait(timeout=2)
                        except sp.TimeoutExpired:
                            child.kill()
                            child.wait()
            finally:
                os.close(fd)
                errors = []
                for n in reversed(CONTROLS):
                    try:
                        mixer_set(n, before[n])
                        check(mixer_get(n) == before[n], "Mixer restore mismatch")
                    except Exception as exc:
                        errors.append(str(exc))
                check(not errors, "Mixer restore failed: " + ", ".join(errors))
        check(sysreg(2) == 0 and sysreg(0) == 0, "AC200 did not return to idle")


stopping = False


def stop(*_):
    global stopping
    stopping = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=5, help="seconds of output (default 5)")
    parser.add_argument("--pcm", action="store_true", help="stream mono 16 kHz PCM16LE to stdout")
    args = parser.parse_args()
    if args.seconds < 1 or (args.pcm and sys.stdout.isatty()):
        parser.error("Use positive seconds and pipe --pcm to a consumer")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with open("/run/opi3-mic.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for sig in STOP:
            signal.signal(sig, stop)
        with capture() as stream:
            for _ in range(args.seconds):
                parts = []
                for _ in range(50):
                    if stopping:
                        raise KeyboardInterrupt
                    frame = stream.read(640)
                    check(len(frame) == 640, "Short audio frame")
                    if args.pcm:
                        sys.stdout.buffer.write(frame)
                        sys.stdout.buffer.flush()
                    else:
                        parts.append(frame)
                if not args.pcm:
                    samples = b"".join(parts)
                    print(f"RMS={audioop.rms(samples, 2)} peak={audioop.max(samples, 2)}",
                          flush=True)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(130)
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, sp.SubprocessError) as error:
        sys.exit(f"opi3-mic: {error}")

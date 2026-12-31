"""Launch the decoder without privileges. Only the AC200 helper needs root."""
import os
from pathlib import Path
import pwd
import grp
import signal
import select
import subprocess as sp
import sys
import time

BASE = Path(__file__).resolve().parent
STOP = False


def shutdown(*_):
    global STOP
    STOP = True


def main():
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    account = pwd.getpwnam("voicevi")
    audio_in, audio_out = os.pipe()
    ready_in, ready_out = os.pipe()
    args = [sys.executable, "-I", "-B", "-u", str(BASE / "voice_vi.py"),
            "--ready-fd", str(ready_out)]
    decoder = sp.Popen(args, stdin=audio_in, pass_fds=(ready_out,),
                       user=account.pw_uid, group=account.pw_gid,
                       extra_groups=[grp.getgrnam("audio").gr_gid])
    os.close(ready_out)
    os.close(audio_in)
    mic = None
    try:
        deadline = time.monotonic() + 90
        while not STOP:
            if select.select([ready_in], [], [], 0.25)[0]:
                if os.read(ready_in, 1) != b"R":
                    raise RuntimeError("Model failed to initialize")
                break
            if time.monotonic() > deadline:
                raise TimeoutError("Model startup timed out")
        if STOP:
            return
        device = Path("/etc/alpha-pkt/microphone").read_text().strip()
        command = ["/usr/local/sbin/opi3-mic", "--pcm", "--seconds", "2147483647"] if device=="ac200" else ["arecord","-q","-D",device,"-t","raw","-f","S16_LE","-r","16000","-c","1"]
        mic = sp.Popen(command,
                       stdout=audio_out)
        os.close(audio_out)
        audio_out = None
        time.sleep(.65)
        # AC200 uses one codec for capture and the physical jack. Do not touch mic gain.
        try:
            sp.run(['/usr/bin/amixer','-q','-c','ac200audio','sset','DAC I2S','unmute'],
                   timeout=3,check=True)
        except (OSError,sp.SubprocessError) as exc:
            print("AC200 playback setup failed",exc,flush=True)
        while not STOP:
            if mic.poll() is not None or decoder.poll() is not None:
                raise RuntimeError("Mic or decoder stopped")
            time.sleep(0.2)
    finally:
        # Stop the capture helper first so it can restore the codec. The unprivileged
        # decoder exits on EOF. The supervisor needs no cross-user signal privilege.
        if audio_out is not None:
            os.close(audio_out)
        if mic and mic.poll() is None:
            mic.terminate()
        if mic:
            mic.wait(timeout=12)
        decoder.wait(timeout=5)


if __name__ == "__main__":
    main()

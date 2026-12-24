"""Temporary authenticated MQTT broker for LAN testing on a laptop."""

import argparse
import asyncio
from pathlib import Path
import secrets
import tempfile

from amqtt.broker import Broker
from pwdlib import PasswordHash


async def serve(config):
    with tempfile.TemporaryDirectory() as directory:
        password_file = Path(directory) / "users"
        digest = PasswordHash.recommended().hash(config["MQTT_PASSWORD"])
        password_file.write_text(f"{config['MQTT_USERNAME']}:{digest}\n", encoding="utf-8")
        endpoint = f"{config['MQTT_HOST']}:{config['MQTT_PORT']}"
        broker = Broker({
            "listeners": {"default": {"type": "tcp", "bind": endpoint}},
            "plugins": {
                "amqtt.plugins.authentication.FileAuthPlugin": {"password_file": str(password_file)},
            },
        })
        await broker.start()
        print(f"Temporary MQTT broker listening at {endpoint}. Ctrl+C to stop.", flush=True)
        try:
            await asyncio.Event().wait()
        finally:
            await broker.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", metavar="LAN_IP", help="Create the Pi .env file once")
    args = parser.parse_args()
    path = Path(__file__).with_name(".env")
    if args.init:
        with path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(f"MQTT_HOST={args.init}\nMQTT_PORT=1883\n")
            output.write(f"MQTT_USERNAME=voice-command\nMQTT_PASSWORD={secrets.token_hex(24)}\n")
            output.write("SERIAL_PORT=/dev/ttyACM0\nSERIAL_FORMAT=json\n")
    settings = dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()
                    if line and not line.startswith("#"))
    try:
        asyncio.run(serve(settings))
    except KeyboardInterrupt:
        pass

"""Whole-utterance commands for the technical-office MQTT devices."""

import unicodedata
from typing import NamedTuple, Optional


class Command(NamedTuple):
    topic: str
    payload: str

    @property
    def intent(self) -> str:
        return INTENT_NAMES.get(self, f"{self.topic} {self.payload}")


LIGHT = "devices/technical-office-light"
MUSIC = "devices/technical-office-music"

# The wire values follow smarthome-edge-poc/app/mqtt/client.py.
LIGHT_MODES = {
    "off": ("0", "tắt"),
    "party": ("1", "tiệc tùng"),
    "meeting": ("2", "họp"),
    "relax": ("3", "thư giãn"),
    "work": ("4", "làm việc"),
    "break": ("5", "nghỉ ngơi"),
}
MUSIC_MODES = {
    "jazz": "1", "pop": "2", "rock": "3", "america's country": "4",
    "ur": "5", "christmasfm": "6", "alpha": "7", "vpop": "8",
    "usuk": "9", "energetic": "10",
}

INTENT_NAMES = {
    Command(f"{LIGHT}/toggle", "1"): "LIGHT_ON",
    Command(f"{LIGHT}/toggle", "0"): "LIGHT_OFF",
    Command(f"{MUSIC}/toggle", "1"): "MUSIC_ON",
    Command(f"{MUSIC}/toggle", "0"): "MUSIC_OFF",
    **{Command(f"{LIGHT}/mode", value): f"LIGHT_MODE_{name.upper()}"
       for name, (value, _) in LIGHT_MODES.items()},
    **{Command(f"{MUSIC}/mode", value): f"MUSIC_MODE_{name.upper().replace(' ', '_')}"
       for name, value in MUSIC_MODES.items()},
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    text = " ".join(text.split()).strip(" .!,")
    return text.removeprefix("please ").removesuffix(" please").strip(" ,")


def build_commands() -> dict[str, Command]:
    commands = {}
    devices = [(LIGHT, ("light", "lights"), "đèn"), (MUSIC, ("music", "music system"), "nhạc")]
    toggles = [("on", "1", "enable", ("bật", "mở")), ("off", "0", "disable", ("tắt",))]
    for base, names, vietnamese in devices:
        for state, payload, action, verbs in toggles:
            command = Command(f"{base}/toggle", payload)
            for name in names:
                commands[f"{name} {state}"] = command
                commands[f"{action} the {name}"] = command
                for verb in ("turn", "switch"):
                    for article in ("", "the "):
                        commands[f"{verb} {state} {article}{name}"] = command
                        commands[f"{verb} {article}{name} {state}"] = command
            for verb in verbs:
                for suffix in ("", " đi", " phòng kỹ thuật"):
                    commands[f"{verb} {vietnamese}{suffix}"] = command
    for phrase in ("play music", "start music", "start the music", "bật nhạc lên"):
        commands[phrase] = Command(f"{MUSIC}/toggle", "1")
    music_off = Command(f"{MUSIC}/toggle", "0")
    for phrase in ("stop music", "stop the music"):
        commands[phrase] = music_off
    for phrase in ("tắt nhạc", "dừng nhạc", "ngừng nhạc", "dừng phát nhạc", "ngừng phát nhạc"):
        for suffix in ("", " đi", " giúp tôi", " phòng kỹ thuật", " trong phòng kỹ thuật"):
            commands[phrase + suffix] = music_off
    commands["bật đèn lên"] = Command(f"{LIGHT}/toggle", "1")
    commands["tắt chế độ đèn"] = Command(f"{LIGHT}/mode", "0")
    commands["turn light mode off"] = Command(f"{LIGHT}/mode", "0")
    for mode, (payload, label) in LIGHT_MODES.items():
        command = Command(f"{LIGHT}/mode", payload)
        for phrase in (
            f"light mode {mode}", f"light {mode} mode", f"set light to {mode}",
            f"set the light to {mode}", f"set the lights to {mode}",
            f"đèn chế độ {label}", f"chế độ {label}",
        ):
            commands[phrase] = command
        if mode != "off":
            commands[f"{mode} mode"] = command
            commands[f"bật chế độ {label}"] = command
    for mode, payload in MUSIC_MODES.items():
        command = Command(f"{MUSIC}/mode", payload)
        for phrase in (
            f"play {mode}", f"play {mode} music", f"{mode} mode",
            f"set music to {mode}", f"set the music to {mode}", f"switch to {mode} music",
            f"music mode {mode}", f"nghe {mode}", f"nghe nhạc {mode}",
            f"bật nhạc {mode}", f"chế độ {mode}",
        ):
            commands[phrase] = command
    return commands


COMMANDS = build_commands()

# Only recover whole English light toggles. Do not rewrite the original text,
# mode names, music requests, negations or unrelated parts of a sentence.
LIGHT_WORDS = {"light", "lights", "lite", "line", "lines", "life", "lives", "like"}
TURN_WORDS = {"turn", "term", "tern", "switch"}


def recover_light(key: str) -> Optional[Command]:
    words = key.split()
    if words[:1] in (["uh"], ["um"]):
        words = words[1:]
    if words[:2] in (["can", "you"], ["could", "you"]):
        words = words[2:]
        if not words or words[0] not in TURN_WORDS:
            return None

    has_verb = bool(words) and words[0] in TURN_WORDS
    if has_verb:
        words = words[1:]

    # Both orders occur: "term off the line" and "turn the life off".
    states = {"on", "off"}
    if has_verb:
        states.add("of")
    if len(words) not in (2, 3):
        return None
    if words[0] in states:
        state, device = words[0], words[1:]
    elif words[-1] in states:
        state, device = words[-1], words[:-1]
    else:
        return None
    if len(device) == 2 and device[0] == "the":
        device = device[1:]
    if len(device) != 1 or device[0] not in LIGHT_WORDS:
        return None
    return COMMANDS["light off" if state == "of" else f"light {state}"]


def classify(text: str) -> Optional[Command]:
    key = normalize(text)
    return COMMANDS.get(key) or recover_light(key)

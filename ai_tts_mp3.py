from time import sleep              import asyncio                      import edge_tts
import os

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import PathCompleter
from prompt_toolkit.styles import Style

ORANGE = "\033[1;38;2;255;170;0m"
GREY = "\033[1;38;2;200;200;200m"
RESET = "\033[0m"

style = Style.from_dict({
    "completion-menu": "bg:blue fg:white bold",
    "completion-menu.completion": "bg:blue fg:white bold",
    "completion-menu.completion.current": "bg:blue fg:white",
    "prompt": "fg:#ffaa00 bold"
})


session = PromptSession(
    completer=PathCompleter(only_directories=False),
    complete_while_typing=True,
    style=style
)

filename = session.prompt([("class:prompt", "\n\nFile Name: ")]).strip()

if not os.path.exists(filename) or not os.path.isfile(filename):
    print("file not found in current directory.")
    exit()

sleep(0.7)

filename_mp3 = input("\n\nMP3 File: ").strip()

if not filename_mp3.endswith(".mp3"):
    filename_mp3 = filename_mp3.split(".")[0] + ".mp3"

with open(filename, encoding="utf-8") as file:
    text = file.read()

voices = [
    "en-US-JennyNeural",
    "en-US-AvaNeural",
    "en-US-EmmaNeural",
    "en-US-AriaNeural",
    "en-US-MichelleNeural"
]

voice = voices[0]

async def generate_audio():
    speech = edge_tts.Communicate(text, voice)
    await speech.save(f"/storage/emulated/0/{filename_mp3}")

    location = os.path.abspath(f"/storage/emulated/0/{filename_mp3}")

    print("Audio generated successfully!")
    print("File location:", location)

asyncio.run(generate_audio())



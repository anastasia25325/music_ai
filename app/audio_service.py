import os
import subprocess
from dotenv import load_dotenv

load_dotenv()

FLUIDSYNTH_PATH = os.getenv("FLUIDSYNTH_PATH")
SOUNDFONT_PATH = os.getenv("SOUNDFONT_PATH")

OUTPUT_DIR = "generated_audio"
os.makedirs(OUTPUT_DIR, exist_ok=True)


def render_midi_to_wav(midi_path: str, output_filename: str) -> str:
    if not FLUIDSYNTH_PATH:
        raise ValueError("FLUIDSYNTH_PATH не найден в .env")

    if not SOUNDFONT_PATH:
        raise ValueError("SOUNDFONT_PATH не найден в .env")

    if not os.path.exists(FLUIDSYNTH_PATH):
        raise FileNotFoundError(f"Не найден fluidsynth.exe: {FLUIDSYNTH_PATH}")

    if not os.path.exists(SOUNDFONT_PATH):
        raise FileNotFoundError(f"Не найден soundfont: {SOUNDFONT_PATH}")

    if not os.path.exists(midi_path):
        raise FileNotFoundError(f"Не найден MIDI-файл: {midi_path}")

    output_path = os.path.join(OUTPUT_DIR, output_filename)

    command = [
        FLUIDSYNTH_PATH,
        "-ni",
        SOUNDFONT_PATH,
        midi_path,
        "-F",
        output_path,
        "-r",
        "44100"
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Ошибка FluidSynth:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    if not os.path.exists(output_path):
        raise RuntimeError("WAV-файл не был создан")

    return output_path
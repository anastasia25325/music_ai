import os
from typing import Any, Dict, List, Tuple
from mido import MidiFile, MidiTrack, Message, MetaMessage, bpm2tempo

OUTPUT_DIR = "generated_midis"
os.makedirs(OUTPUT_DIR, exist_ok=True)

TICKS_PER_BEAT = 480

# Допустимые длительности в четвертях
ALLOWED_DURATIONS = {0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4, 6, 8}


def clamp(value: int, min_value: int, max_value: int) -> int:
    return max(min_value, min(value, max_value))


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def normalize_duration(duration: float) -> float:
    if duration in ALLOWED_DURATIONS:
        return duration
    return min(ALLOWED_DURATIONS, key=lambda x: abs(x - duration))


def parse_time_signature(ts: str) -> Tuple[int, int]:
    try:
        numerator, denominator = ts.split("/")
        return int(numerator), int(denominator)
    except Exception:
        return 4, 4


def get_total_length_quarters(structure: Dict[str, Any]) -> float:
    declared_length = safe_float(structure.get("duration_bars", 8), 8) * 4
    max_note_end = 0.0

    tracks = structure.get("tracks", [])
    if not isinstance(tracks, list):
        return declared_length

    for track in tracks:
        notes = track.get("notes", [])
        if not isinstance(notes, list):
            continue
        for note in notes:
            start = max(0.0, safe_float(note.get("start", 0), 0.0))
            duration = max(0.25, safe_float(note.get("duration", 1), 1.0))
            max_note_end = max(max_note_end, start + duration)

    return max(declared_length, max_note_end)


def build_track_events(
    notes: List[Dict[str, Any]],
    channel: int,
    total_length_quarters: float
) -> List[Tuple[int, str, int, int, int]]:
    events = []

    for note in notes:
        pitch = clamp(safe_int(note.get("pitch", 60), 60), 0, 127)
        start = max(0.0, safe_float(note.get("start", 0), 0.0))
        duration = max(0.25, safe_float(note.get("duration", 1), 1.0))
        duration = normalize_duration(duration)
        velocity = clamp(safe_int(note.get("velocity", 90), 90), 1, 127)

        if start >= total_length_quarters:
            continue

        end = start + duration
        if end > total_length_quarters:
            end = total_length_quarters
            duration = max(0.25, end - start)

        if end <= start:
            continue

        start_ticks = int(round(start * TICKS_PER_BEAT))
        end_ticks = int(round(end * TICKS_PER_BEAT))

        events.append((start_ticks, "note_on", channel, pitch, velocity))
        events.append((end_ticks, "note_off", channel, pitch, 0))

    # note_off раньше note_on при одинаковом времени
    events.sort(key=lambda e: (e[0], 0 if e[1] == "note_off" else 1, e[3]))
    return events


def add_events_to_track(track: MidiTrack, events: List[Tuple[int, str, int, int, int]]) -> None:
    current_ticks = 0

    for event_time, event_type, channel, pitch, velocity in events:
        delta = max(0, event_time - current_ticks)
        track.append(
            Message(
                event_type,
                channel=channel,
                note=pitch,
                velocity=velocity,
                time=delta
            )
        )
        current_ticks = event_time


def create_meta_track(title: str, tempo_bpm: int, numerator: int, denominator: int) -> MidiTrack:
    meta_track = MidiTrack()
    meta_track.append(MetaMessage("track_name", name=title, time=0))
    meta_track.append(MetaMessage("set_tempo", tempo=bpm2tempo(tempo_bpm), time=0))
    meta_track.append(
        MetaMessage(
            "time_signature",
            numerator=numerator,
            denominator=denominator,
            clocks_per_click=24,
            notated_32nd_notes_per_beat=8,
            time=0
        )
    )
    meta_track.append(MetaMessage("end_of_track", time=0))
    return meta_track


def create_midi_file(structure: dict, filename: str) -> str:
    midi = MidiFile(ticks_per_beat=TICKS_PER_BEAT)

    tempo_bpm = clamp(safe_int(structure.get("tempo", 120), 120), 40, 240)
    title = structure.get("title", "Generated Track")
    time_signature = structure.get("time_signature", "4/4")
    numerator, denominator = parse_time_signature(time_signature)
    total_length_quarters = get_total_length_quarters(structure)

    midi.tracks.append(create_meta_track(title, tempo_bpm, numerator, denominator))

    tracks_data = structure.get("tracks", [])
    if not isinstance(tracks_data, list):
        tracks_data = []

    for idx, track_data in enumerate(tracks_data):
        track = MidiTrack()
        midi.tracks.append(track)

        track_name = str(track_data.get("name", f"track_{idx + 1}"))
        role = str(track_data.get("role", "")).lower()
        channel = clamp(safe_int(track_data.get("channel", idx), idx), 0, 15)
        program = clamp(safe_int(track_data.get("program", 0), 0), 0, 127)
        notes = track_data.get("notes", [])
        if not isinstance(notes, list):
            notes = []

        track.append(MetaMessage("track_name", name=track_name, time=0))

        # Для барабанов на channel 9 program_change не обязателен
        if channel != 9 and role != "drums":
            track.append(
                Message(
                    "program_change",
                    channel=channel,
                    program=program,
                    time=0
                )
            )

        events = build_track_events(
            notes=notes,
            channel=channel,
            total_length_quarters=total_length_quarters
        )

        add_events_to_track(track, events)
        track.append(MetaMessage("end_of_track", time=0))

    path = os.path.join(OUTPUT_DIR, filename)
    midi.save(path)
    return path
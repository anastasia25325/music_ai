import copy
import hashlib
import random
from typing import Any, Dict, List, Optional

DRUM_CHANNEL = 9
DEFAULT_TIME_SIGNATURE = "4/4"


def arrange_structure(structure: dict, genre: str = "", mood: str = "") -> dict:
    result = copy.deepcopy(structure)

    result.setdefault("title", "Generated Track")
    result.setdefault("tempo", 120)
    result.setdefault("duration_bars", 8)
    result.setdefault("key", infer_key_from_mood(mood))
    result.setdefault("tracks", [])

    total_bars = safe_int(result.get("duration_bars", 8), 8)
    tempo = safe_int(result.get("tempo", 120), 120)

    style_profile = detect_style_profile(genre, mood, result)
    energy_level = detect_energy_level(tempo, mood, result)
    beats_per_bar = get_beats_per_bar(style_profile)
    total_quarters = total_bars * beats_per_bar

    result["time_signature"] = time_signature_for_profile(style_profile)
    result["sections"] = build_sections(total_bars, style_profile)
    sections = result["sections"]

    rng = make_rng(result, genre, mood)

    tracks = result.get("tracks", [])
    if not isinstance(tracks, list):
        tracks = []

    lead_track = ensure_track(tracks, "lead", 0, choose_lead_program(style_profile), "lead")
    counter_track = ensure_track(tracks, "counter", 1, choose_counter_program(style_profile), "counter")
    rhythm_guitar_track = ensure_track(
        tracks, "rhythm_guitar", 2, choose_rhythm_guitar_program(style_profile), "rhythm_guitar"
    )
    harmony_track = ensure_track(tracks, "harmony", 3, choose_harmony_program(style_profile), "harmony")
    bass_track = ensure_track(tracks, "bass", 4, choose_bass_program(style_profile), "bass")
    ostinato_track = find_track(tracks, "ostinato")
    drums_track = find_track(tracks, "drums")

    if not lead_track.get("notes"):
        lead_track["notes"] = generate_lead_line(
            total_bars=total_bars,
            beats_per_bar=beats_per_bar,
            key_name=result["key"],
            style_profile=style_profile,
            energy_level=energy_level,
            rng=rng,
            sections=sections,
        )

    if not rhythm_guitar_track.get("notes"):
        rhythm_guitar_track["notes"] = generate_rhythm_guitar_track(
            total_bars=total_bars,
            beats_per_bar=beats_per_bar,
            key_name=result["key"],
            style_profile=style_profile,
            energy_level=energy_level,
            rng=rng,
            sections=sections,
        )

    if not harmony_track.get("notes"):
        harmony_track["notes"] = generate_harmony_track(
            total_bars=total_bars,
            beats_per_bar=beats_per_bar,
            key_name=result["key"],
            style_profile=style_profile,
            energy_level=energy_level,
            rng=rng,
            sections=sections,
        )

    if not bass_track.get("notes"):
        source_for_bass = rhythm_guitar_track["notes"] if style_profile in ("punk_rock", "rock", "aggressive_rock") else harmony_track["notes"]
        bass_track["notes"] = generate_bass_from_harmony(
            harmony_notes=source_for_bass,
            total_quarters=total_quarters,
            beats_per_bar=beats_per_bar,
            style_profile=style_profile,
            energy_level=energy_level,
            rng=rng,
        )

    if not counter_track.get("notes"):
        counter_track["notes"] = generate_counter_line(
            lead_notes=lead_track["notes"],
            key_name=result["key"],
            total_quarters=total_quarters,
            beats_per_bar=beats_per_bar,
            style_profile=style_profile,
            energy_level=energy_level,
            rng=rng,
        )

    if ostinato_track is None:
        ostinato_track = {
            "name": "ostinato",
            "channel": 5,
            "program": choose_ostinato_program(style_profile),
            "role": "ostinato",
            "notes": generate_ostinato_layer(
                harmony_notes=harmony_track["notes"],
                total_quarters=total_quarters,
                beats_per_bar=beats_per_bar,
                style_profile=style_profile,
                energy_level=energy_level,
                rng=rng,
            ),
        }
        tracks.append(ostinato_track)
    else:
        ostinato_track["channel"] = 5
        ostinato_track["program"] = choose_ostinato_program(style_profile)
        ostinato_track["role"] = "ostinato"
        if not ostinato_track.get("notes"):
            ostinato_track["notes"] = generate_ostinato_layer(
                harmony_notes=harmony_track["notes"],
                total_quarters=total_quarters,
                beats_per_bar=beats_per_bar,
                style_profile=style_profile,
                energy_level=energy_level,
                rng=rng,
            )

    harmony_track["notes"] = thicken_harmony(
        harmony_notes=harmony_track["notes"],
        total_quarters=total_quarters,
        style_profile=style_profile,
    )

    for track in [lead_track, counter_track, rhythm_guitar_track, harmony_track, bass_track, ostinato_track]:
        track["notes"] = humanize_line(
            track["notes"],
            total_quarters=total_quarters,
            style_profile=style_profile,
            energy_level=energy_level,
            role=track["role"],
            rng=rng,
        )

    for track in [lead_track, counter_track, rhythm_guitar_track, harmony_track, bass_track, ostinato_track]:
        track["notes"] = apply_section_dynamics(
            track["notes"],
            sections=sections,
            beats_per_bar=beats_per_bar,
            role=track["role"],
            style_profile=style_profile,
            energy_level=energy_level,
        )

    content_end_quarters = get_content_end_quarters(tracks, total_bars, beats_per_bar)
    content_bars = max(1, int(content_end_quarters // beats_per_bar))

    drum_notes = create_drum_track(
        total_bars=content_bars,
        beats_per_bar=beats_per_bar,
        style_profile=style_profile,
        energy_level=energy_level,
        energy=estimate_energy(style_profile, mood, tempo),
        rng=rng,
    )["notes"]

    drum_notes = apply_section_dynamics(
        drum_notes,
        sections=sections,
        beats_per_bar=beats_per_bar,
        role="drums",
        style_profile=style_profile,
        energy_level=energy_level,
    )

    if drums_track is None:
        drums_track = {
            "name": "drums",
            "channel": DRUM_CHANNEL,
            "program": 0,
            "role": "drums",
            "notes": drum_notes,
        }
        tracks.append(drums_track)
    else:
        drums_track["name"] = "drums"
        drums_track["channel"] = DRUM_CHANNEL
        drums_track["program"] = 0
        drums_track["role"] = "drums"
        drums_track["notes"] = drum_notes

    apply_section_layering(
        tracks=tracks,
        sections=sections,
        beats_per_bar=beats_per_bar,
        style_profile=style_profile,
        energy_level=energy_level,
    )
    add_transition_accents(
        tracks=tracks,
        sections=sections,
        key_name=result["key"],
        beats_per_bar=beats_per_bar,
        style_profile=style_profile,
        energy_level=energy_level,
    )
    add_pre_chorus_fill(
        tracks=tracks,
        sections=sections,
        key_name=result["key"],
        beats_per_bar=beats_per_bar,
        style_profile=style_profile,
        energy_level=energy_level,
        rng=rng,
    )
    increase_chorus_density(
        tracks=tracks,
        sections=sections,
        beats_per_bar=beats_per_bar,
        style_profile=style_profile,
        energy_level=energy_level,
        rng=rng,
    )
    apply_section_register_shift(
        tracks=tracks,
        sections=sections,
        beats_per_bar=beats_per_bar,
        style_profile=style_profile,
        energy_level=energy_level,
    )

    for track in tracks:
        track["notes"] = trim_notes_to_length(track.get("notes", []), content_end_quarters)

    result["tracks"] = tracks
    return result


def make_rng(structure: dict, genre: str, mood: str) -> random.Random:
    seed_source = "|".join(
        [
            str(structure.get("title", "")),
            str(structure.get("tempo", "")),
            str(structure.get("duration_bars", "")),
            str(structure.get("key", "")),
            genre,
            mood,
        ]
    )
    digest = hashlib.sha256(seed_source.encode("utf-8")).hexdigest()
    seed = int(digest[:16], 16)
    return random.Random(seed)


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def clamp(value: int, min_value: int, max_value: int) -> int:
    return max(min_value, min(value, max_value))


def find_track(tracks: List[Dict[str, Any]], name: str) -> Optional[Dict[str, Any]]:
    for track in tracks:
        if str(track.get("name", "")).lower() == name.lower():
            return track
    return None


def ensure_track(tracks: List[dict], name: str, channel: int, program: int, role: str) -> dict:
    track = find_track(tracks, name)
    if track is None:
        track = {
            "name": name,
            "channel": channel,
            "program": program,
            "role": role,
            "notes": [],
        }
        tracks.append(track)
    else:
        track["channel"] = channel
        track["program"] = program
        track["role"] = role
    return track


def detect_style_profile(genre: str, mood: str, structure: Optional[dict] = None) -> str:
    text = f"{genre} {mood}".lower()
    if structure:
        text = f"{text} {str(structure.get('title', '')).lower()}"

    if any(x in text for x in ["dark waltz", "мрачный вальс", "тёмный вальс"]):
        return "dark_waltz"
    if any(x in text for x in ["waltz", "вальс"]):
        return "waltz"
    if any(x in text for x in ["classical lyrical", "lyrical piano", "классическая лирика", "classical"]):
        return "classical_lyrical"
    if any(x in text for x in ["mysterious classical", "таинственная классика", "ancient magic", "mystery piano"]):
        return "mysterious_classical"
    if any(x in text for x in ["heroic cinematic", "героический", "heroic", "victory", "epic preparation"]):
        return "heroic_cinematic"
    if any(x in text for x in ["daft punk", "french touch", "nu disco", "disco house", "funky electronic"]):
        return "french_touch"
    if any(x in text for x in ["панк", "punk", "punk-rock", "панк-рок"]):
        return "punk_rock"
    if any(x in text for x in ["dramatic electronic", "cinematic electronic", "dramatic", "cinematic", "dark electronic", "драмат", "мрач"]):
        return "dramatic_electronic"
    if any(x in text for x in ["ambient", "эмбиент", "lullaby", "колыбель", "soft", "rainy", "dreamy"]):
        return "calm_ambient"
    if any(x in text for x in ["aggressive electronic", "industrial", "hard electronic", "резкий", "агрессив", "взрыв"]):
        return "aggressive_rhythm"
    if any(x in text for x in ["metal", "hard rock", "aggressive rock", "heavy rock", "метал"]):
        return "aggressive_rock"
    if any(x in text for x in ["rock", "рок"]):
        return "rock"
    return "generic_electronic"


def detect_energy_level(tempo: int, mood: str, structure: Optional[dict] = None) -> str:
    text = mood.lower()
    if structure:
        text = f"{text} {str(structure.get('title', '')).lower()}"

    if tempo >= 145 or any(x in text for x in ["aggressive", "explosive", "резкий", "взрыв", "мощный", "бунтар"]):
        return "high"
    if tempo <= 90 or any(x in text for x in ["calm", "soft", "спокой", "нежн", "романтич", "warm"]):
        return "low"
    return "medium"


def time_signature_for_profile(style_profile: str) -> str:
    if style_profile in ("waltz", "dark_waltz"):
        return "3/4"
    return "4/4"


def get_beats_per_bar(style_profile: str) -> int:
    return 3 if style_profile in ("waltz", "dark_waltz") else 4


def infer_key_from_mood(mood: str) -> str:
    mood_lower = (mood or "").lower()
    dark_words = [
        "груст", "печал", "мрач", "трев", "депресс", "dark", "sad",
        "melanch", "dramatic", "anx", "ominous",
    ]
    romantic_words = ["romantic", "романтич", "warm", "неж", "люб"]
    if any(word in mood_lower for word in dark_words):
        return "A minor"
    if any(word in mood_lower for word in romantic_words):
        return "C major"
    return "C minor"


def estimate_energy(style_profile: str, mood: str, tempo: int) -> float:
    text = f"{style_profile} {mood}".lower()
    energy = 0.55
    if tempo >= 130:
        energy += 0.15
    if tempo >= 150:
        energy += 0.1
    if tempo <= 85:
        energy -= 0.15
    if any(word in text for word in ["aggressive", "explosive", "punk", "dramatic", "энерг", "мощ", "бунтар"]):
        energy += 0.15
    if style_profile in ("waltz", "dark_waltz", "calm_ambient", "classical_lyrical", "mysterious_classical"):
        energy -= 0.08
    return max(0.2, min(1.0, energy))


def choose_lead_program(style_profile: str) -> int:
    return {
        "waltz": 0,
        "dark_waltz": 0,
        "classical_lyrical": 0,
        "mysterious_classical": 0,
        "heroic_cinematic": 48,
        "french_touch": 80,
        "punk_rock": 29,
        "aggressive_rock": 30,
        "rock": 29,
        "calm_ambient": 89,
        "dramatic_electronic": 52,
        "aggressive_rhythm": 81,
        "generic_electronic": 81,
    }.get(style_profile, 62)


def choose_counter_program(style_profile: str) -> int:
    return {
        "waltz": 40,
        "dark_waltz": 40,
        "classical_lyrical": 40,
        "mysterious_classical": 40,
        "heroic_cinematic": 49,
        "french_touch": 81,
        "punk_rock": 30,
        "aggressive_rock": 31,
        "rock": 30,
        "calm_ambient": 91,
        "dramatic_electronic": 49,
        "aggressive_rhythm": 88,
        "generic_electronic": 88,
    }.get(style_profile, 52)


def choose_rhythm_guitar_program(style_profile: str) -> int:
    return {
        "punk_rock": 29,
        "aggressive_rock": 30,
        "rock": 29,
        "french_touch": 4,
    }.get(style_profile, 29)


def choose_harmony_program(style_profile: str) -> int:
    return {
        "waltz": 0,
        "dark_waltz": 0,
        "classical_lyrical": 0,
        "mysterious_classical": 48,
        "heroic_cinematic": 48,
        "french_touch": 4,
        "punk_rock": 30,
        "aggressive_rock": 30,
        "rock": 30,
        "calm_ambient": 89,
        "dramatic_electronic": 48,
        "aggressive_rhythm": 81,
        "generic_electronic": 81,
    }.get(style_profile, 48)


def choose_bass_program(style_profile: str) -> int:
    return {
        "waltz": 32,
        "dark_waltz": 32,
        "classical_lyrical": 32,
        "mysterious_classical": 33,
        "heroic_cinematic": 33,
        "french_touch": 39,
        "punk_rock": 34,
        "aggressive_rock": 34,
        "rock": 34,
        "calm_ambient": 38,
        "dramatic_electronic": 38,
        "aggressive_rhythm": 38,
        "generic_electronic": 38,
    }.get(style_profile, 33)


def choose_ostinato_program(style_profile: str) -> int:
    return {
        "dramatic_electronic": 46,
        "aggressive_rhythm": 82,
        "generic_electronic": 82,
        "heroic_cinematic": 46,
        "mysterious_classical": 46,
        "french_touch": 82,
    }.get(style_profile, 14)


def get_scale_pitches(key_name: str) -> List[int]:
    key_name = (key_name or "C minor").lower()
    major_map = {
        "c major": [60, 62, 64, 65, 67, 69, 71],
        "g major": [67, 69, 71, 72, 74, 76, 78],
        "d major": [62, 64, 66, 67, 69, 71, 73],
    }
    minor_map = {
        "a minor": [57, 59, 60, 62, 64, 65, 67],
        "c minor": [60, 62, 63, 65, 67, 68, 70],
        "d minor": [62, 64, 65, 67, 69, 70, 72],
        "e minor": [64, 66, 67, 69, 71, 72, 74],
    }
    if key_name in major_map:
        return major_map[key_name]
    if key_name in minor_map:
        return minor_map[key_name]
    return minor_map["c minor"] if "minor" in key_name else major_map["c major"]


def build_sections(total_bars: int, style_profile: str) -> List[dict]:
    if total_bars <= 8:
        return [
            {"name": "intro", "start_bar": 0, "bars": 2},
            {"name": "main", "start_bar": 2, "bars": max(2, total_bars - 4)},
            {"name": "outro", "start_bar": total_bars - 2, "bars": 2},
        ]

    if style_profile in ("waltz", "dark_waltz", "classical_lyrical", "mysterious_classical"):
        if total_bars <= 16:
            return [
                {"name": "intro", "start_bar": 0, "bars": 4},
                {"name": "theme", "start_bar": 4, "bars": 4},
                {"name": "variation", "start_bar": 8, "bars": 4},
                {"name": "outro", "start_bar": 12, "bars": total_bars - 12},
            ]
        return [
            {"name": "intro", "start_bar": 0, "bars": 4},
            {"name": "theme", "start_bar": 4, "bars": 8},
            {"name": "variation", "start_bar": 12, "bars": 8},
            {"name": "bridge", "start_bar": 20, "bars": 4},
            {"name": "theme", "start_bar": 24, "bars": min(8, total_bars - 24)},
            {"name": "outro", "start_bar": max(28, total_bars - 4), "bars": total_bars - max(28, total_bars - 4)},
        ]

    if total_bars <= 16:
        return [
            {"name": "intro", "start_bar": 0, "bars": 4},
            {"name": "verse", "start_bar": 4, "bars": 4},
            {"name": "chorus", "start_bar": 8, "bars": 4},
            {"name": "outro", "start_bar": 12, "bars": total_bars - 12},
        ]

    if total_bars <= 32:
        return [
            {"name": "intro", "start_bar": 0, "bars": 4},
            {"name": "verse", "start_bar": 4, "bars": 8},
            {"name": "chorus", "start_bar": 12, "bars": 8},
            {"name": "bridge", "start_bar": 20, "bars": 4},
            {"name": "chorus", "start_bar": 24, "bars": 4},
            {"name": "outro", "start_bar": 28, "bars": total_bars - 28},
        ]

    return [
        {"name": "intro", "start_bar": 0, "bars": 8},
        {"name": "verse", "start_bar": 8, "bars": 16},
        {"name": "chorus", "start_bar": 24, "bars": 16},
        {"name": "bridge", "start_bar": 40, "bars": 8},
        {"name": "chorus", "start_bar": 48, "bars": 16},
        {"name": "outro", "start_bar": 64, "bars": max(4, total_bars - 64)},
    ]


def get_section_name_for_bar(bar: int, sections: List[dict]) -> str:
    for section in sections:
        start_bar = section["start_bar"]
        end_bar = start_bar + section["bars"]
        if start_bar <= bar < end_bar:
            return section["name"]
    return "main"


def _progression_for_key(key_name: str, style_profile: str, rng: random.Random) -> List[List[int]]:
    key_lower = (key_name or "").lower()
    if "minor" in key_lower:
        choices = [
            [[60, 63, 67], [68, 72, 75], [65, 68, 72], [67, 70, 74]],
            [[60, 63, 67], [65, 68, 72], [67, 70, 74], [68, 72, 75]],
            [[60, 63, 67], [67, 70, 74], [65, 68, 72], [68, 72, 75]],
        ]
    else:
        choices = [
            [[60, 64, 67], [57, 60, 65], [53, 57, 60], [55, 59, 62]],
            [[60, 64, 67], [55, 59, 62], [57, 60, 65], [53, 57, 60]],
            [[60, 64, 67], [53, 57, 60], [57, 60, 65], [55, 59, 62]],
        ]
    return choices[rng.randrange(len(choices))]


def build_power_chord(root: int) -> List[int]:
    root = clamp(root, 40, 76)
    return [root, clamp(root + 7, 47, 83), clamp(root + 12, 52, 88)]


def generate_rhythm_guitar_track(
    total_bars: int,
    beats_per_bar: int,
    key_name: str,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
    sections: List[dict],
) -> List[dict]:
    if style_profile not in ("punk_rock", "rock", "aggressive_rock", "french_touch"):
        return []

    progression = _progression_for_key(key_name, style_profile, rng)
    notes: List[dict] = []

    for bar in range(total_bars):
        base = bar * beats_per_bar
        section = get_section_name_for_bar(bar, sections)
        chord = progression[bar % len(progression)]
        root = min(chord)

        if style_profile in ("punk_rock", "aggressive_rock", "rock"):
            power = build_power_chord(clamp(root, 45, 64))
            if style_profile == "punk_rock":
                hits = [(0.0, 0.32, 96), (1.0, 0.28, 86), (2.0, 0.32, 98), (3.0, 0.28, 88)]
            elif style_profile == "aggressive_rock":
                hits = [(0.0, 0.4, 90), (1.0, 0.35, 82), (2.0, 0.4, 92), (3.0, 0.35, 84)]
            else:
                hits = [(0.0, 0.6, 80), (2.0, 0.6, 82)]

            if section == "chorus":
                hits = [(s, max(0.25, d - 0.02), min(110, v + 6)) for s, d, v in hits]

            for start, duration, velocity in hits:
                for pitch in power:
                    notes.append(
                        {
                            "pitch": clamp(pitch, 45, 88),
                            "start": round(base + start, 2),
                            "duration": duration,
                            "velocity": velocity,
                        }
                    )

        elif style_profile == "french_touch":
            for hit_start in [0.0, 1.0, 2.0, 3.0]:
                for pitch in [clamp(p, 52, 84) for p in chord]:
                    notes.append(
                        {
                            "pitch": pitch,
                            "start": round(base + hit_start, 2),
                            "duration": 0.3,
                            "velocity": 74 if hit_start in (0.0, 2.0) else 68,
                        }
                    )

    return notes


def generate_lead_line(
    total_bars: int,
    beats_per_bar: int,
    key_name: str,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
    sections: List[dict],
) -> List[dict]:
    scale = get_scale_pitches(key_name)
    notes: List[dict] = []

    motif_pool = get_lead_motif_pool(scale, style_profile, beats_per_bar)
    variation_pool = get_lead_variation_pool(scale, style_profile, beats_per_bar)

    motif = rng.choice(motif_pool)
    variation = rng.choice(variation_pool)

    for bar in range(total_bars):
        base = bar * beats_per_bar
        section = get_section_name_for_bar(bar, sections)

        if section in ("chorus", "theme"):
            source = variation if (bar % 2 == 1 or rng.random() < 0.45) else motif
        elif section in ("bridge", "variation"):
            source = variation
        else:
            source = motif

        for pitch, start, duration, velocity in mutate_phrase(
            source, style_profile, energy_level, rng, beats_per_bar
        ):
            if start + base >= total_bars * beats_per_bar:
                continue
            notes.append(
                {
                    "pitch": clamp(int(pitch), 58 if style_profile in ("waltz", "dark_waltz", "classical_lyrical", "mysterious_classical") else 68, 92),
                    "start": round(base + start, 2),
                    "duration": duration,
                    "velocity": velocity,
                }
            )

    return notes


def get_lead_motif_pool(scale: List[int], style_profile: str, beats_per_bar: int) -> List[List[tuple]]:
    if style_profile == "punk_rock":
        return [
            [(scale[0] + 12, 0.0, 0.5, 108), (scale[0] + 12, 0.5, 0.5, 102), (scale[3] + 12, 1.0, 0.5, 108), (scale[2] + 12, 2.0, 1.0, 104), (scale[0] + 12, 3.0, 1.0, 102)],
            [(scale[0] + 12, 0.0, 0.5, 110), (scale[2] + 12, 0.5, 0.5, 100), (scale[4] + 12, 1.0, 0.5, 108), (scale[3] + 12, 2.0, 1.0, 102), (scale[0] + 12, 3.0, 1.0, 104)],
        ]
    if style_profile == "rock":
        return [
            [(scale[0] + 12, 0.0, 1.0, 100), (scale[2] + 12, 1.0, 1.0, 94), (scale[4] + 12, 2.0, 1.0, 102), (scale[2] + 12, 3.0, 1.0, 90)],
            [(scale[0] + 12, 0.0, 0.5, 98), (scale[2] + 12, 0.5, 0.5, 92), (scale[4] + 12, 1.0, 1.0, 104), (scale[3] + 12, 2.0, 1.0, 90), (scale[5] + 12, 3.0, 1.0, 94)],
        ]
    if style_profile == "dramatic_electronic":
        return [
            [(scale[0] + 12, 0.0, 1.5, 90), (scale[2] + 12, 1.5, 0.5, 84), (scale[4] + 12, 2.5, 1.0, 96)],
            [(scale[0] + 12, 0.0, 1.0, 92), (scale[3] + 12, 1.0, 1.0, 86), (scale[5] + 12, 2.0, 1.0, 98), (scale[2] + 12, 3.0, 1.0, 84)],
        ]
    if style_profile == "generic_electronic":
        return [
            [(scale[0] + 12, 0.0, 0.5, 96), (scale[2] + 12, 0.5, 0.5, 90), (scale[4] + 12, 1.0, 1.0, 100), (scale[2] + 12, 2.0, 0.5, 92), (scale[5] + 12, 2.5, 0.5, 98), (scale[4] + 12, 3.0, 1.0, 90)],
            [(scale[0] + 12, 0.0, 0.5, 94), (scale[3] + 12, 0.5, 0.5, 90), (scale[5] + 12, 1.0, 1.0, 102), (scale[4] + 12, 2.0, 0.5, 94), (scale[2] + 12, 2.5, 0.5, 88), (scale[6] + 12, 3.0, 1.0, 98)],
        ]
    if style_profile == "french_touch":
        return [
            [(scale[0] + 12, 0.0, 0.5, 96), (scale[2] + 12, 0.5, 0.5, 92), (scale[4] + 12, 1.0, 0.5, 100), (scale[2] + 12, 1.5, 0.5, 94), (scale[5] + 12, 2.0, 0.5, 98), (scale[4] + 12, 2.5, 0.5, 92), (scale[2] + 12, 3.0, 1.0, 96)],
            [(scale[4] + 12, 0.0, 0.5, 98), (scale[2] + 12, 0.5, 0.5, 92), (scale[0] + 12, 1.0, 0.5, 96), (scale[2] + 12, 1.5, 0.5, 90), (scale[5] + 12, 2.0, 0.5, 100), (scale[4] + 12, 2.5, 0.5, 94), (scale[0] + 12, 3.0, 1.0, 98)],
        ]
    if style_profile == "aggressive_rhythm":
        return [
            [(scale[0] + 12, 0.0, 0.5, 110), (scale[0] + 12, 0.5, 0.5, 104), (scale[3] + 12, 1.0, 0.5, 108), (scale[2] + 12, 1.5, 0.5, 98), (scale[4] + 12, 2.0, 0.5, 112), (scale[3] + 12, 2.5, 0.5, 104), (scale[2] + 12, 3.0, 0.5, 96), (scale[0] + 12, 3.5, 0.5, 110)],
            [(scale[0] + 12, 0.0, 0.5, 112), (scale[4] + 12, 0.5, 0.5, 104), (scale[3] + 12, 1.0, 0.5, 108), (scale[2] + 12, 1.5, 0.5, 98), (scale[5] + 12, 2.0, 0.5, 114), (scale[4] + 12, 2.5, 0.5, 106), (scale[2] + 12, 3.0, 0.5, 100), (scale[0] + 12, 3.5, 0.5, 112)],
        ]
    if style_profile in ("waltz", "dark_waltz"):
        return [
            [(scale[0] + 12, 0.0, 1.0, 84), (scale[2] + 12, 1.0, 1.0, 80), (scale[4] + 12, 2.0, 1.0, 86)],
            [(scale[4] + 12, 0.0, 1.0, 82), (scale[2] + 12, 1.0, 1.0, 78), (scale[0] + 12, 2.0, 1.0, 84)],
        ]
    if style_profile in ("classical_lyrical", "mysterious_classical", "heroic_cinematic", "calm_ambient"):
        return [
            [(scale[0] + 12, 0.0, 2.0, 76), (scale[2] + 12, 2.0, 2.0, 70)] if beats_per_bar == 4 else [(scale[0] + 12, 0.0, 1.5, 76), (scale[2] + 12, 1.5, 1.5, 72)],
            [(scale[4] + 12, 0.0, 2.0, 78), (scale[2] + 12, 2.0, 2.0, 70)] if beats_per_bar == 4 else [(scale[4] + 12, 0.0, 1.5, 78), (scale[2] + 12, 1.5, 1.5, 72)],
        ]
    return [[(scale[0] + 12, 0.0, 1.0, 90), (scale[2] + 12, 1.0, 1.0, 88), (scale[4] + 12, 2.0, 1.0, 92), (scale[2] + 12, 3.0, 1.0, 86)]]


def get_lead_variation_pool(scale: List[int], style_profile: str, beats_per_bar: int) -> List[List[tuple]]:
    return get_lead_motif_pool(scale, style_profile, beats_per_bar)


def mutate_phrase(
    phrase: List[tuple],
    style_profile: str,
    energy_level: str,
    rng: random.Random,
    beats_per_bar: int,
) -> List[tuple]:
    result = []
    for pitch, start, duration, velocity in phrase:
        new_pitch = pitch
        new_start = start
        new_duration = duration
        new_velocity = velocity

        if style_profile in ("generic_electronic", "dramatic_electronic", "heroic_cinematic", "french_touch") and rng.random() < 0.35:
            new_pitch += rng.choice([-2, 0, 2])
        if style_profile in ("punk_rock", "rock", "aggressive_rock") and rng.random() < 0.20:
            new_start = max(0.0, round(start + rng.choice([0.0, 0.0, 0.0, 0.25]), 2))
            new_duration = max(0.25, round(duration - rng.choice([0.0, 0.0, 0.25]), 2))
        if style_profile in ("waltz", "dark_waltz", "classical_lyrical", "mysterious_classical") and rng.random() < 0.30:
            new_pitch += rng.choice([-1, 0, 1, 2])

        if energy_level == "high":
            new_velocity = min(118, new_velocity + rng.choice([0, 2, 4]))
        elif energy_level == "low":
            new_velocity = max(58, new_velocity - rng.choice([0, 2, 4]))

        if new_start < beats_per_bar:
            result.append((new_pitch, round(new_start, 2), round(new_duration, 2), new_velocity))

    result.sort(key=lambda x: x[1])
    return result


def generate_counter_line(
    lead_notes: List[dict],
    key_name: str,
    total_quarters: float,
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
) -> List[dict]:
    scale = get_scale_pitches(key_name)
    if style_profile in ("punk_rock", "waltz", "dark_waltz") and rng.random() < 0.7:
        return []
    if style_profile == "calm_ambient":
        return []

    counter: List[dict] = []
    grouped = group_notes_by_bar(lead_notes, beats_per_bar)
    for bar in grouped.keys():
        base = bar * beats_per_bar

        if style_profile in ("generic_electronic", "dramatic_electronic", "heroic_cinematic", "french_touch"):
            pattern = [(scale[4] + 5, 1.0, 0.5, 74), (scale[2] + 5, max(1.5, beats_per_bar - 1.0), 0.5, 70)]
        elif style_profile in ("aggressive_rhythm", "aggressive_rock"):
            pattern = [(scale[3] + 5, max(1.0, beats_per_bar - 2.0), 0.5, 78)]
        elif style_profile == "rock":
            pattern = [(scale[2] + 5, max(1.0, beats_per_bar - 2.0), 1.0, 72)]
        elif style_profile in ("classical_lyrical", "mysterious_classical"):
            pattern = [(scale[3] + 5, max(1.0, beats_per_bar - 2.0), 1.0, 68)]
        else:
            pattern = []

        for pitch, start, duration, velocity in pattern:
            if base + start < total_quarters:
                if rng.random() < 0.85:
                    counter.append(
                        {
                            "pitch": clamp(int(pitch + rng.choice([-1, 0, 1])), 55, 84),
                            "start": round(base + start, 2),
                            "duration": duration,
                            "velocity": velocity,
                        }
                    )

    return counter


def generate_harmony_track(
    total_bars: int,
    beats_per_bar: int,
    key_name: str,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
    sections: List[dict],
) -> List[dict]:
    progression = _progression_for_key(key_name, style_profile, rng)
    notes: List[dict] = []

    for bar in range(total_bars):
        chord = progression[bar % len(progression)]
        base = bar * beats_per_bar
        section = get_section_name_for_bar(bar, sections)

        if style_profile == "generic_electronic":
            beats = [(0.0, 0.5, 64), (1.0, 0.5, 62), (2.0, 0.5, 66), (3.0, 0.5, 62)]
        elif style_profile == "dramatic_electronic":
            beats = [(0.0, 2.0, 68), (2.0, 2.0, 74)]
        elif style_profile == "aggressive_rhythm":
            beats = [(0.0, 0.5, 76), (1.0, 0.5, 68), (2.0, 0.5, 78), (3.0, 0.5, 70)]
        elif style_profile == "calm_ambient":
            beats = [(0.0, float(beats_per_bar), 48)]
        elif style_profile == "waltz":
            beats = [(1.0, 0.75, 68), (2.0, 0.75, 66)]
        elif style_profile == "dark_waltz":
            beats = [(1.0, 0.75, 72), (2.0, 0.75, 70)]
        elif style_profile == "classical_lyrical":
            beats = [(0.0, float(beats_per_bar), 62)]
        elif style_profile == "mysterious_classical":
            beats = [(0.0, float(beats_per_bar), 64)]
        elif style_profile == "heroic_cinematic":
            beats = [(0.0, 1.0, 72), (2.0, 1.0, 80)]
        elif style_profile == "french_touch":
            beats = [(0.0, 0.35, 76), (1.0, 0.35, 70), (2.0, 0.35, 78), (3.0, 0.35, 72)]
        else:
            beats = []

        if section in ("chorus", "theme") and style_profile in ("generic_electronic", "heroic_cinematic", "french_touch"):
            beats = [(b, max(0.35, d), min(90, v + 6)) for b, d, v in beats]

        for beat, duration, velocity in beats:
            for pitch in chord:
                notes.append(
                    {
                        "pitch": clamp(pitch + rng.choice([0, 0, 12]) if style_profile in ("heroic_cinematic",) and rng.random() < 0.15 else pitch, 42, 84),
                        "start": round(base + beat, 2),
                        "duration": duration,
                        "velocity": velocity,
                    }
                )
    return notes


def generate_bass_from_harmony(
    harmony_notes: List[dict],
    total_quarters: float,
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
) -> List[dict]:
    grouped = group_notes_by_bar(harmony_notes, beats_per_bar)
    bass_notes: List[dict] = []

    patterns = {
        "punk_rock": [(0.0, 0.35, 108), (1.0, 0.35, 100), (2.0, 0.35, 110), (3.0, 0.35, 102)],
        "aggressive_rock": [(0.0, 0.45, 104), (1.0, 0.45, 96), (2.0, 0.45, 106), (3.0, 0.45, 98)],
        "rock": [(0.0, 0.8, 94), (1.0, 0.8, 84), (2.0, 0.8, 96), (3.0, 0.8, 86)],
        "calm_ambient": [(0.0, 2.0, 64), (2.0, 2.0, 60)] if beats_per_bar == 4 else [(0.0, 1.5, 64), (1.5, 1.5, 60)],
        "generic_electronic": [(0.0, 0.9, 86), (1.0, 0.9, 80), (2.0, 0.9, 88), (3.0, 0.9, 82)],
        "dramatic_electronic": [(0.0, 1.5, 80), (2.0, 1.0, 74)],
        "aggressive_rhythm": [(0.0, 0.5, 102), (1.0, 0.5, 94), (2.0, 0.5, 104), (3.0, 0.5, 96)],
        "waltz": [(0.0, 1.0, 82), (1.5, 0.5, 70)] if beats_per_bar == 3 else [(0.0, 1.0, 82)],
        "dark_waltz": [(0.0, 1.0, 88), (1.5, 0.5, 74)] if beats_per_bar == 3 else [(0.0, 1.0, 88)],
        "classical_lyrical": [(0.0, float(beats_per_bar), 72)],
        "mysterious_classical": [(0.0, float(beats_per_bar), 76)],
        "heroic_cinematic": [(0.0, 1.0, 86), (2.0, 1.0, 80)],
        "french_touch": [(0.0, 0.5, 92), (1.0, 0.4, 84), (2.0, 0.5, 94), (3.0, 0.4, 86)],
    }

    pattern = patterns.get(style_profile, patterns["generic_electronic"])

    for bar, notes in grouped.items():
        if not notes:
            continue
        root = min(note["pitch"] for note in notes)
        bass_pitch = clamp(root - 12 + rng.choice([0, 0, -12]) if style_profile in ("mysterious_classical",) and rng.random() < 0.2 else root - 12, 30, 55)
        base = bar * beats_per_bar

        for start, duration, velocity in pattern:
            if base + start < total_quarters:
                bass_notes.append(
                    {
                        "pitch": bass_pitch,
                        "start": round(base + start, 2),
                        "duration": duration,
                        "velocity": velocity,
                    }
                )

    return bass_notes


def generate_ostinato_layer(
    harmony_notes: List[dict],
    total_quarters: float,
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
) -> List[dict]:
    if style_profile in (
        "calm_ambient",
        "punk_rock",
        "rock",
        "aggressive_rock",
        "waltz",
        "dark_waltz",
        "classical_lyrical",
    ):
        return []

    grouped = group_notes_by_bar(harmony_notes, beats_per_bar)
    notes: List[dict] = []

    for bar, chord_notes in grouped.items():
        if not chord_notes:
            continue
        unique = sorted(set(clamp(safe_int(n.get("pitch", 60)), 48, 84) for n in chord_notes))
        base = bar * beats_per_bar
        chosen = unique[:3] if len(unique) >= 3 else unique

        if not chosen:
            continue

        if style_profile in ("generic_electronic", "dramatic_electronic", "heroic_cinematic", "mysterious_classical", "french_touch"):
            step = 0.5
            times = [round(i * step, 2) for i in range(int(beats_per_bar / step))]
            seq = []
            while len(seq) < len(times):
                seq.extend([chosen[0], chosen[min(1, len(chosen) - 1)], chosen[min(2, len(chosen) - 1)], chosen[min(1, len(chosen) - 1)]])
            seq = seq[: len(times)]

            for t, p in zip(times, seq):
                if base + t < total_quarters:
                    notes.append(
                        {
                            "pitch": clamp(p + 12 + rng.choice([0, 0, 0, 12]), 60, 92),
                            "start": round(base + t, 2),
                            "duration": 0.25 if beats_per_bar == 4 else 0.3,
                            "velocity": 64 if style_profile == "french_touch" else 56,
                        }
                    )

        elif style_profile == "aggressive_rhythm":
            times = [round(i * 0.25, 2) for i in range(beats_per_bar * 4)]
            seq = []
            while len(seq) < len(times):
                seq.extend([chosen[0], chosen[min(1, len(chosen) - 1)], chosen[min(2, len(chosen) - 1)], chosen[min(1, len(chosen) - 1)]])
            seq = seq[: len(times)]

            for t, p in zip(times, seq):
                if base + t < total_quarters:
                    notes.append(
                        {
                            "pitch": clamp(p + 12, 60, 90),
                            "start": round(base + t, 2),
                            "duration": 0.18,
                            "velocity": 64,
                        }
                    )

    return notes


def thicken_harmony(
    harmony_notes: List[dict],
    total_quarters: float,
    style_profile: str,
) -> List[dict]:
    result: List[dict] = []

    for note in harmony_notes:
        start = safe_float(note.get("start", 0))
        duration = safe_float(note.get("duration", 1))
        pitch = clamp(safe_int(note.get("pitch", 60)), 40, 84)
        velocity = clamp(safe_int(note.get("velocity", 60)), 35, 90)

        if start >= total_quarters:
            continue

        result.append(
            {
                "pitch": pitch,
                "start": round(start, 2),
                "duration": duration,
                "velocity": velocity,
            }
        )

        if style_profile in (
            "dramatic_electronic",
            "generic_electronic",
            "heroic_cinematic",
            "mysterious_classical",
            "french_touch",
        ):
            upper_pitch = pitch + 12
            if upper_pitch <= 90:
                result.append(
                    {
                        "pitch": upper_pitch,
                        "start": round(start, 2),
                        "duration": duration,
                        "velocity": max(35, velocity - 14),
                    }
                )

    return result


def humanize_line(
    notes: List[dict],
    total_quarters: float,
    style_profile: str,
    energy_level: str,
    role: str,
    rng: random.Random,
) -> List[dict]:
    result: List[dict] = []

    for i, note in enumerate(notes):
        pitch = safe_int(note.get("pitch", 72), 72)
        start = max(0.0, safe_float(note.get("start", 0.0)))
        duration = max(0.15, safe_float(note.get("duration", 1.0)))
        velocity = safe_int(note.get("velocity", 80), 80)

        if start >= total_quarters:
            continue

        if role == "lead":
            velocity += 6 if i % 4 == 0 else 0
        elif role == "counter":
            velocity -= 6
        elif role == "harmony":
            velocity -= 8
        elif role == "rhythm_guitar":
            velocity += 4
        elif role == "ostinato":
            velocity -= 10
        elif role == "bass":
            velocity += 2

        if style_profile == "calm_ambient":
            velocity -= 8

        if style_profile in ("punk_rock", "aggressive_rhythm", "aggressive_rock") and role == "lead":
            velocity += 4

        if rng.random() < 0.25 and role != "drums":
            velocity += rng.choice([-3, -2, 0, 2, 3])

        result.append(
            {
                "pitch": pitch,
                "start": round(start, 2),
                "duration": duration,
                "velocity": clamp(velocity, 35, 118),
            }
        )

    return result


def apply_section_dynamics(
    notes: List[dict],
    sections: List[dict],
    beats_per_bar: int,
    role: str,
    style_profile: str,
    energy_level: str,
) -> List[dict]:
    result = []

    for note in notes:
        start = safe_float(note.get("start", 0))
        bar = int(start // beats_per_bar)
        section = get_section_name_for_bar(bar, sections)
        pitch = safe_int(note.get("pitch", 60), 60)
        velocity = safe_int(note.get("velocity", 70), 70)
        duration = safe_float(note.get("duration", 0.5), 0.5)

        if role == "drums":
            if section == "intro":
                velocity -= 12
            elif section in ("chorus", "theme"):
                velocity += 10
            elif section in ("variation", "bridge"):
                velocity += 3
            elif section == "outro":
                if pitch in (49, 57):
                    continue
                velocity -= 10
        else:
            if section == "intro":
                velocity -= 10 if role != "lead" else 12
            elif section in ("verse",):
                velocity -= 2 if role == "lead" else 0
            elif section in ("chorus", "theme"):
                velocity += 10 if role in ("lead", "counter", "bass", "rhythm_guitar") else 8
                if style_profile in ("punk_rock", "aggressive_rhythm", "dramatic_electronic", "french_touch") and role in ("harmony", "ostinato"):
                    duration = max(0.2, min(duration, 0.5))
            elif section in ("variation", "bridge"):
                if role == "lead":
                    velocity += 2
            elif section == "outro":
                velocity -= 10

        result.append(
            {
                **note,
                "duration": round(duration, 2),
                "velocity": clamp(velocity, 35, 120),
            }
        )

    return result


def apply_section_layering(
    tracks: List[dict],
    sections: List[dict],
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
) -> None:
    for track in tracks:
        name = track.get("name")
        filtered = []

        for note in track.get("notes", []):
            start = safe_float(note.get("start", 0))
            bar = int(start // beats_per_bar)
            section = get_section_name_for_bar(bar, sections)

            if name == "counter" and section == "intro":
                continue
            if name == "ostinato" and section in ("intro", "outro"):
                continue
            if name == "harmony" and section == "intro" and safe_float(note.get("duration", 1)) < 1:
                continue
            if style_profile == "calm_ambient" and name in ("counter", "ostinato") and section in ("verse", "theme"):
                continue
            if style_profile == "punk_rock" and name == "counter":
                continue
            if style_profile == "punk_rock" and name == "ostinato":
                continue
            if style_profile in ("waltz", "dark_waltz", "classical_lyrical") and name == "ostinato":
                continue
            if style_profile == "french_touch" and name == "counter" and section == "verse":
                continue

            filtered.append(note)

        track["notes"] = filtered


def add_transition_accents(
    tracks: List[dict],
    sections: List[dict],
    key_name: str,
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
) -> None:
    lead = find_track(tracks, "lead")
    if lead is None:
        return

    scale = get_scale_pitches(key_name)
    accents = []

    target_sections = ("chorus", "theme")
    for section in sections:
        if section["name"] in target_sections:
            accent_time = max(0.0, section["start_bar"] * beats_per_bar - 0.5)
            accents.append(
                {
                    "pitch": clamp(scale[4] + 12, 66 if beats_per_bar == 3 else 72, 88),
                    "start": round(accent_time, 2),
                    "duration": 0.5,
                    "velocity": 108 if energy_level == "high" else 100,
                }
            )

    lead["notes"].extend(accents)


def add_pre_chorus_fill(
    tracks: List[dict],
    sections: List[dict],
    key_name: str,
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
) -> None:
    if style_profile in ("calm_ambient", "classical_lyrical"):
        return

    lead = find_track(tracks, "lead")
    drums = find_track(tracks, "drums")
    if lead is None:
        return

    scale = get_scale_pitches(key_name)
    target_sections = ("chorus", "theme")

    for section in sections:
        if section["name"] not in target_sections:
            continue

        fill_start = max(0.0, section["start_bar"] * beats_per_bar - 1.0)

        lead_fill = [
            {"pitch": clamp(scale[2] + 12, 60, 88), "start": round(fill_start + 0.0, 2), "duration": 0.25, "velocity": 98},
            {"pitch": clamp(scale[3] + 12, 60, 88), "start": round(fill_start + 0.25, 2), "duration": 0.25, "velocity": 102},
            {"pitch": clamp(scale[4] + 12, 60, 88), "start": round(fill_start + 0.5, 2), "duration": 0.25, "velocity": 106},
            {"pitch": clamp(scale[5] + 12, 60, 88), "start": round(fill_start + 0.75, 2), "duration": 0.25, "velocity": 110},
        ]
        lead["notes"].extend(lead_fill)

        if drums is not None and style_profile not in ("waltz", "dark_waltz", "mysterious_classical"):
            drum_fill = [
                {"pitch": 38, "start": round(fill_start + 0.0, 2), "duration": 0.2, "velocity": 92},
                {"pitch": 38, "start": round(fill_start + 0.25, 2), "duration": 0.2, "velocity": 96},
                {"pitch": 42, "start": round(fill_start + 0.5, 2), "duration": 0.1, "velocity": 74},
                {"pitch": 49, "start": round(fill_start + 0.75, 2), "duration": 0.3, "velocity": 108},
            ]
            drums["notes"].extend(drum_fill)


def increase_chorus_density(
    tracks: List[dict],
    sections: List[dict],
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
    rng: random.Random,
) -> None:
    for track in tracks:
        name = track.get("name")
        extra_notes = []

        for note in track.get("notes", []):
            start = safe_float(note.get("start", 0))
            bar = int(start // beats_per_bar)
            section = get_section_name_for_bar(bar, sections)

            if section not in ("chorus", "theme"):
                continue

            if name == "ostinato":
                new_note = dict(note)
                new_note["start"] = round(start + 0.25, 2)
                new_note["duration"] = max(0.15, safe_float(note.get("duration", 0.25)) * 0.75)
                new_note["velocity"] = min(120, safe_int(note.get("velocity", 70)) + 6)
                extra_notes.append(new_note)

            if name == "harmony" and style_profile in ("aggressive_rhythm", "heroic_cinematic", "french_touch"):
                if rng.random() < 0.75:
                    new_note = dict(note)
                    new_note["start"] = round(start + 0.5, 2)
                    new_note["duration"] = min(0.5, safe_float(note.get("duration", 0.5)))
                    new_note["velocity"] = min(120, safe_int(note.get("velocity", 70)) + 8)
                    extra_notes.append(new_note)

            if name == "rhythm_guitar" and style_profile in ("punk_rock", "rock", "aggressive_rock"):
                if rng.random() < 0.70:
                    new_note = dict(note)
                    new_note["velocity"] = min(120, safe_int(note.get("velocity", 70)) + 8)
                    extra_notes.append(new_note)

        track["notes"].extend(extra_notes)


def apply_section_register_shift(
    tracks: List[dict],
    sections: List[dict],
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
) -> None:
    for track in tracks:
        name = track.get("name")
        shifted = []

        for note in track.get("notes", []):
            start = safe_float(note.get("start", 0))
            bar = int(start // beats_per_bar)
            section = get_section_name_for_bar(bar, sections)

            new_note = dict(note)

            if section in ("chorus", "theme") and name == "lead" and style_profile in (
                "dramatic_electronic",
                "aggressive_rhythm",
                "heroic_cinematic",
                "french_touch",
            ):
                new_note["pitch"] = clamp(safe_int(note.get("pitch", 72)) + 2, 58, 92)

            shifted.append(new_note)

        track["notes"] = shifted


def create_drum_track(
    total_bars: int,
    beats_per_bar: int,
    style_profile: str,
    energy_level: str,
    energy: float,
    rng: random.Random,
) -> dict:
    notes: List[dict] = []

    if style_profile in ("waltz", "dark_waltz", "classical_lyrical", "mysterious_classical"):
        return {
            "name": "drums",
            "channel": DRUM_CHANNEL,
            "program": 0,
            "role": "drums",
            "notes": [],
        }

    kick, snare, closed_hat, open_hat, crash, ride = 36, 38, 42, 46, 49, 51

    for bar in range(total_bars):
        base = bar * beats_per_bar
        variation_bar = (bar + 1) % 4 == 0
        fill_bar = (bar + 1) % 8 == 0

        if bar % 8 == 0 and style_profile in ("rock", "aggressive_rock", "punk_rock", "generic_electronic", "aggressive_rhythm", "heroic_cinematic", "french_touch"):
            notes.append({"pitch": crash, "start": float(base), "duration": 0.5, "velocity": 96})

        if style_profile == "punk_rock":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.3, "velocity": 114},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.3, "velocity": 102},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.3, "velocity": 116},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.3, "velocity": 104},
                ]
            )
            if variation_bar:
                notes.append({"pitch": kick, "start": base + 2.5, "duration": 0.2, "velocity": 98})
            if fill_bar:
                notes.extend(
                    [
                        {"pitch": snare, "start": base + 3.25, "duration": 0.15, "velocity": 96},
                        {"pitch": snare, "start": base + 3.5, "duration": 0.15, "velocity": 100},
                        {"pitch": crash, "start": base + 3.75, "duration": 0.25, "velocity": 112},
                    ]
                )
            for pos in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
                vel = 82 if pos in (0.0, 1.0, 2.0, 3.0) else 68
                notes.append(
                    {
                        "pitch": closed_hat if pos != 3.5 else open_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.12,
                        "velocity": vel,
                    }
                )

        elif style_profile == "aggressive_rock":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.35, "velocity": 116},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.35, "velocity": 102},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.35, "velocity": 118},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.35, "velocity": 104},
                ]
            )
            if variation_bar:
                notes.append({"pitch": kick, "start": base + 2.5, "duration": 0.25, "velocity": 102})
            if fill_bar:
                notes.extend(
                    [
                        {"pitch": snare, "start": base + 3.25, "duration": 0.15, "velocity": 96},
                        {"pitch": snare, "start": base + 3.5, "duration": 0.15, "velocity": 100},
                        {"pitch": crash, "start": base + 3.75, "duration": 0.25, "velocity": 112},
                    ]
                )
            for pos in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
                vel = 78 if pos in (0.0, 1.0, 2.0, 3.0) else 64
                notes.append(
                    {
                        "pitch": closed_hat if pos != 3.5 else open_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.12,
                        "velocity": vel,
                    }
                )

        elif style_profile == "rock":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.5, "velocity": 108},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.5, "velocity": 96},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.5, "velocity": 110},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.5, "velocity": 98},
                ]
            )
            if variation_bar:
                notes.append({"pitch": kick, "start": base + 2.5, "duration": 0.25, "velocity": 88})
            if fill_bar:
                notes.extend(
                    [
                        {"pitch": snare, "start": base + 3.25, "duration": 0.15, "velocity": 90},
                        {"pitch": crash, "start": base + 3.75, "duration": 0.25, "velocity": 106},
                    ]
                )
            for pos in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
                notes.append(
                    {
                        "pitch": closed_hat if pos != 3.5 else open_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.25,
                        "velocity": 54,
                    }
                )

        elif style_profile == "calm_ambient":
            if bar % 4 == 0:
                notes.append({"pitch": ride, "start": float(base), "duration": 0.5, "velocity": 40})

        elif style_profile == "aggressive_rhythm":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.35, "velocity": 112},
                    {"pitch": kick, "start": base + 0.75, "duration": 0.35, "velocity": 92},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.35, "velocity": 96},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.35, "velocity": 114},
                    {"pitch": kick, "start": base + 2.75, "duration": 0.35, "velocity": 96},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.35, "velocity": 98},
                ]
            )
            if fill_bar:
                notes.extend(
                    [
                        {"pitch": snare, "start": base + 3.25, "duration": 0.12, "velocity": 92},
                        {"pitch": snare, "start": base + 3.5, "duration": 0.12, "velocity": 98},
                        {"pitch": crash, "start": base + 3.75, "duration": 0.2, "velocity": 108},
                    ]
                )
            for pos in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
                vel = 68 if pos in (0.0, 1.0, 2.0, 3.0) else 60
                notes.append(
                    {
                        "pitch": closed_hat if pos not in (1.5, 3.5) else open_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.12,
                        "velocity": vel,
                    }
                )

        elif style_profile == "dramatic_electronic":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.4, "velocity": 96},
                    {"pitch": snare, "start": base + 2.0, "duration": 0.35, "velocity": 82},
                ]
            )
            if variation_bar:
                notes.append({"pitch": kick, "start": base + 3.0, "duration": 0.2, "velocity": 84})
            for pos in [0.5, 1.5, 2.5, 3.5]:
                notes.append(
                    {
                        "pitch": closed_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.12,
                        "velocity": 42,
                    }
                )

        elif style_profile == "heroic_cinematic":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.4, "velocity": 104},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.35, "velocity": 88},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.4, "velocity": 108},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.35, "velocity": 90},
                ]
            )
            for pos in [0.0, 1.0, 2.0, 3.0]:
                notes.append(
                    {
                        "pitch": ride if pos in (0.0, 2.0) else closed_hat,
                        "start": round(base + pos + 0.5, 2),
                        "duration": 0.15,
                        "velocity": 58,
                    }
                )

        elif style_profile == "french_touch":
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.35, "velocity": 102},
                    {"pitch": kick, "start": base + 1.0, "duration": 0.35, "velocity": 98},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.35, "velocity": 104},
                    {"pitch": kick, "start": base + 3.0, "duration": 0.35, "velocity": 100},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.25, "velocity": 72},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.25, "velocity": 76},
                ]
            )
            for pos in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
                notes.append(
                    {
                        "pitch": closed_hat if pos not in (1.5, 3.5) else open_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.12,
                        "velocity": 56 if pos % 1 == 0 else 46,
                    }
                )

        else:
            notes.extend(
                [
                    {"pitch": kick, "start": base + 0.0, "duration": 0.4, "velocity": 100},
                    {"pitch": kick, "start": base + 1.0, "duration": 0.4, "velocity": 96},
                    {"pitch": kick, "start": base + 2.0, "duration": 0.4, "velocity": 102},
                    {"pitch": kick, "start": base + 3.0, "duration": 0.4, "velocity": 98},
                    {"pitch": snare, "start": base + 1.0, "duration": 0.35, "velocity": 78},
                    {"pitch": snare, "start": base + 3.0, "duration": 0.35, "velocity": 80},
                ]
            )
            for pos in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
                notes.append(
                    {
                        "pitch": closed_hat if pos not in (1.5, 3.5) else open_hat,
                        "start": round(base + pos, 2),
                        "duration": 0.18,
                        "velocity": 52,
                    }
                )

    return {
        "name": "drums",
        "channel": DRUM_CHANNEL,
        "program": 0,
        "role": "drums",
        "notes": notes,
    }


def group_notes_by_bar(notes: List[dict], beats_per_bar: int) -> Dict[int, List[dict]]:
    grouped: Dict[int, List[dict]] = {}
    for note in notes:
        bar = int(safe_float(note.get("start", 0), 0) // beats_per_bar)
        grouped.setdefault(bar, []).append(note)
    return grouped


def get_last_note_end(track: dict) -> float:
    notes = track.get("notes", []) or []
    if not notes:
        return 0.0
    return max(
        safe_float(n.get("start", 0.0)) + safe_float(n.get("duration", 0.0))
        for n in notes
    )


def get_content_end_quarters(tracks: List[dict], fallback_bars: int, beats_per_bar: int) -> float:
    musical_tracks = [
        t for t in tracks
        if t.get("name") in ("lead", "counter", "rhythm_guitar", "harmony", "bass", "ostinato")
    ]
    ends = [get_last_note_end(t) for t in musical_tracks if t.get("notes")]
    if not ends:
        return fallback_bars * beats_per_bar
    raw_end = max(ends)
    return round(raw_end, 2)


def trim_notes_to_length(notes: List[dict], max_quarters: float) -> List[dict]:
    trimmed = []
    for note in notes:
        start = safe_float(note.get("start", 0.0))
        duration = safe_float(note.get("duration", 0.5))
        end = start + duration

        if start >= max_quarters:
            continue
        if end > max_quarters:
            duration = max(0.15, max_quarters - start)

        trimmed.append(
            {
                **note,
                "start": round(start, 2),
                "duration": round(duration, 2),
            }
        )
    return trimmed
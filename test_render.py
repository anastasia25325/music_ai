from app.audio_service import render_midi_to_wav

wav_path = render_midi_to_wav(
    midi_path="app/generated_midis/user_1_track_8.mid",
    output_filename="test_output.wav"
)

print("Готово:", wav_path)
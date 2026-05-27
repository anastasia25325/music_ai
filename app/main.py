import os
import json
from app.crud import get_track_by_id, delete_track
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlmodel import Session
from app.schemas import UpdateTrackRequest
from app.crud import get_track_by_id
from app.database import create_db_and_tables, get_session
from app.models import TrackRequest, User
from app.schemas import (
    GenerateTrackRequest,
    GenerateTrackResponse,
    UserRegister,
    UserLogin,
    TokenResponse,
)
from app.crud import (
    create_user,
    get_user_by_username,
    get_user_by_email,
    create_track,
    update_track_filename,
    update_track_audio_filename,
    get_tracks_by_user,
)
from app.auth import hash_password, authenticate_user, create_access_token, get_current_user
from app.openai_service import generate_music_structure
from app.midi_service import create_midi_file
from app.arranger_service import arrange_structure
from app.audio_service import render_midi_to_wav

app = FastAPI(title="Music MIDI Generator")


@app.on_event("startup")
def on_startup():
    create_db_and_tables()
    os.makedirs("generated_midis", exist_ok=True)
    os.makedirs("generated_audio", exist_ok=True)


app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.mount("/midis", StaticFiles(directory="generated_midis"), name="midis")
app.mount("/audio", StaticFiles(directory="generated_audio"), name="audio")

@app.get("/")
def root():
    return FileResponse("app/static/index.html")


@app.post("/api/register")
def register(data: UserRegister, session: Session = Depends(get_session)):
    if get_user_by_username(session, data.username):
        raise HTTPException(status_code=400, detail="Имя пользователя уже занято")

    if get_user_by_email(session, data.email):
        raise HTTPException(status_code=400, detail="Email уже используется")

    user = User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password)
    )
    create_user(session, user)

    return {"message": "Регистрация успешна"}


@app.post("/api/login", response_model=TokenResponse)
def login(data: UserLogin, session: Session = Depends(get_session)):
    user = authenticate_user(session, data.username, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")

    token = create_access_token({"sub": user.username})
    return {
        "access_token": token,
        "token_type": "bearer"
    }


@app.post("/api/generate", response_model=GenerateTrackResponse)
def generate_track(
    data: GenerateTrackRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    db_track = TrackRequest(
        prompt=data.prompt,
        genre=data.genre,
        mood=data.mood,
        tempo=data.tempo,
        duration_bars=data.duration_bars,
        user_id=current_user.id,
    )
    db_track = create_track(session, db_track)

    try:
        base_structure = generate_music_structure(
            prompt=data.prompt,
            genre=data.genre,
            mood=data.mood,
            tempo=data.tempo,
            duration_bars=data.duration_bars,
        )

        arranged_structure = arrange_structure(
            structure=base_structure,
            genre=data.genre,
            mood=data.mood,
        )

        midi_filename = f"user_{current_user.id}_track_{db_track.id}.mid"
        midi_path = create_midi_file(arranged_structure, midi_filename)
        update_track_filename(session, db_track.id, midi_filename)

        audio_filename = f"user_{current_user.id}_track_{db_track.id}.wav"
        render_midi_to_wav(midi_path, audio_filename)
        update_track_audio_filename(session, db_track.id, audio_filename)

        db_track.title = arranged_structure.get("title", f"Track {db_track.id}")
        db_track.base_structure_json = json.dumps(base_structure, ensure_ascii=False)
        db_track.arranged_structure_json = json.dumps(arranged_structure, ensure_ascii=False)
        db_track.updated_at = datetime.utcnow()

        session.add(db_track)
        session.commit()
        session.refresh(db_track)

        return GenerateTrackResponse(
            id=db_track.id,
            midi_filename=midi_filename,
            audio_filename=audio_filename,
            download_url=f"/midis/{midi_filename}",
            audio_url=f"/audio/{audio_filename}",
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {str(e)}")


@app.get("/api/tracks")
def list_tracks(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return get_tracks_by_user(session, current_user.id)

@app.put("/api/tracks/{track_id}", response_model=GenerateTrackResponse)
def update_track(
    track_id: int,
    data: UpdateTrackRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    track = get_track_by_id(session, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Трек не найден")

    if track.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому треку")

    try:
        base_structure = generate_music_structure(
            prompt=data.prompt,
            genre=data.genre,
            mood=data.mood,
            tempo=data.tempo,
            duration_bars=data.duration_bars,
        )

        arranged_structure = arrange_structure(
            structure=base_structure,
            genre=data.genre,
            mood=data.mood,
        )

        midi_filename = f"user_{current_user.id}_track_{track.id}.mid"
        midi_path = create_midi_file(arranged_structure, midi_filename)

        audio_filename = f"user_{current_user.id}_track_{track.id}.wav"
        render_midi_to_wav(midi_path, audio_filename)

        track.prompt = data.prompt
        track.genre = data.genre
        track.mood = data.mood
        track.tempo = data.tempo
        track.duration_bars = data.duration_bars
        track.title = arranged_structure.get("title", f"Track {track.id}")
        track.midi_filename = midi_filename
        track.audio_filename = audio_filename
        track.base_structure_json = json.dumps(base_structure, ensure_ascii=False)
        track.arranged_structure_json = json.dumps(arranged_structure, ensure_ascii=False)
        track.updated_at = datetime.utcnow()

        session.add(track)
        session.commit()
        session.refresh(track)

        return GenerateTrackResponse(
            id=track.id,
            midi_filename=midi_filename,
            audio_filename=audio_filename,
            download_url=f"/midis/{midi_filename}",
            audio_url=f"/audio/{audio_filename}",
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления трека: {str(e)}")

@app.get("/api/tracks/{track_id}/structure")
def get_track_structure(
    track_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    track = get_track_by_id(session, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Трек не найден")

    if track.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому треку")

    return {
        "id": track.id,
        "title": track.title,
        "prompt": track.prompt,
        "genre": track.genre,
        "mood": track.mood,
        "tempo": track.tempo,
        "duration_bars": track.duration_bars,
        "midi_filename": track.midi_filename,
        "audio_filename": track.audio_filename,
        "created_at": track.created_at,
        "updated_at": track.updated_at,
        "base_structure": json.loads(track.base_structure_json) if track.base_structure_json else None,
        "arranged_structure": json.loads(track.arranged_structure_json) if track.arranged_structure_json else None,
    }

@app.delete("/api/tracks/{track_id}")
def remove_track(
    track_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    track = get_track_by_id(session, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Трек не найден")

    if track.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому треку")

    delete_track(session, track)

    return {"message": "Трек удалён"}

@app.get("/api/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email
    }
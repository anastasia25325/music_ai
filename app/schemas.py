from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class GenerateTrackRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500)
    genre: str
    mood: str
    tempo: int = Field(..., ge=60, le=200)
    duration_bars: int = Field(..., ge=4, le=128)


class GenerateTrackResponse(BaseModel):
    id: int
    midi_filename: str
    audio_filename: str
    download_url: str
    audio_url: str

class UpdateTrackRequest(BaseModel):
    prompt: str
    genre: str
    mood: str
    tempo: int = Field(..., ge=60, le=200)
    duration_bars: int = Field(..., ge=4, le=128)
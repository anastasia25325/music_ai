from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    tracks: List["TrackRequest"] = Relationship(back_populates="user")


class TrackRequest(SQLModel, table=True):
    __tablename__ = "tracks"

    id: Optional[int] = Field(default=None, primary_key=True)

    prompt: str
    genre: str
    mood: str
    tempo: int
    duration_bars: int

    title: Optional[str] = None
    midi_filename: Optional[str] = None
    audio_filename: Optional[str] = None

    base_structure_json: Optional[str] = None
    arranged_structure_json: Optional[str] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    user_id: int = Field(foreign_key="users.id")
    user: Optional["User"] = Relationship(back_populates="tracks")
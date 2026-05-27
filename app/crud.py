from sqlmodel import Session, select
from app.models import TrackRequest, User

def create_user(session: Session, user: User) -> User:
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def get_user_by_username(session: Session, username: str):
    statement = select(User).where(User.username == username)
    return session.exec(statement).first()


def get_user_by_email(session: Session, email: str):
    statement = select(User).where(User.email == email)
    return session.exec(statement).first()


def create_track(session: Session, track: TrackRequest) -> TrackRequest:
    session.add(track)
    session.commit()
    session.refresh(track)
    return track


def update_track_filename(session: Session, track_id: int, filename: str):
    track = session.get(TrackRequest, track_id)
    if not track:
        return None

    track.midi_filename = filename
    session.add(track)
    session.commit()
    session.refresh(track)
    return track


def get_tracks_by_user(session: Session, user_id: int):
    statement = (
        select(TrackRequest)
        .where(TrackRequest.user_id == user_id)
        .order_by(TrackRequest.id.desc())
    )
    return session.exec(statement).all()

def update_track_audio_filename(session: Session, track_id: int, filename: str):
    track = session.get(TrackRequest, track_id)
    if not track:
        return None

    track.audio_filename = filename
    session.add(track)
    session.commit()
    session.refresh(track)
    return track

def get_track_by_id(session: Session, track_id: int):
    return session.get(TrackRequest, track_id)

def delete_track(session: Session, track):
    session.delete(track)
    session.commit()
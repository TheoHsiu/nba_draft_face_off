import json
import os
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Column, DateTime, String, Text, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

Base = declarative_base()


class GameRoom(Base):
    __tablename__ = "game_rooms"

    room_code = Column(String(10), primary_key=True)
    mode = Column(String(20), nullable=False)
    state_json = Column(Text, nullable=False)
    seats_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Storage:
    def __init__(self, database_url: Optional[str] = None):
        db_url = database_url or os.getenv("DATABASE_URL", "sqlite:///./draft_duel.db")
        self.engine = create_engine(db_url, future=True)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False, class_=Session)
        Base.metadata.create_all(bind=self.engine)

    def get_room(self, room_code: str) -> Optional[Dict[str, Any]]:
        with self.SessionLocal() as db:
            room = db.get(GameRoom, room_code)
            if room is None:
                return None
            return {
                "room_code": room.room_code,
                "mode": room.mode,
                "state": json.loads(room.state_json),
                "seats": json.loads(room.seats_json),
                "created_at": room.created_at,
                "updated_at": room.updated_at,
            }

    def upsert_room(self, room_code: str, mode: str, state: Dict[str, Any], seats: Dict[str, Optional[str]]) -> None:
        with self.SessionLocal() as db:
            room = db.get(GameRoom, room_code)
            state_json = json.dumps(state)
            seats_json = json.dumps(seats)
            if room is None:
                room = GameRoom(
                    room_code=room_code,
                    mode=mode,
                    state_json=state_json,
                    seats_json=seats_json,
                )
                db.add(room)
            else:
                room.mode = mode
                room.state_json = state_json
                room.seats_json = seats_json
                room.updated_at = datetime.utcnow()
            db.commit()

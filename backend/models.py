from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CreateRoomRequest(BaseModel):
    mode: str = Field(default="Snake")
    host_name: Optional[str] = Field(default=None)


class JoinRoomRequest(BaseModel):
    player_name: Optional[str] = Field(default=None)


class PickRequest(BaseModel):
    player_id: str
    position: str
    player: str
    season: int


class UpdateRoomSettingsRequest(BaseModel):
    player_id: str
    show_picker_stats: bool


class RoomResponse(BaseModel):
    room_code: str
    player_id: str
    team: str
    view: Dict[str, Any]


class PublicRoomResponse(BaseModel):
    room_code: str
    mode: str
    seats: Dict[str, Optional[str]]
    view: Dict[str, Any]


class WsEnvelope(BaseModel):
    event: str
    payload: Dict[str, Any]


class AvailablePlayersResponse(BaseModel):
    room_code: str
    players: List[Dict[str, Any]]

import os

from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from .game_service import GameService
from .models import (
    AvailablePlayersResponse,
    CreateRoomRequest,
    JoinRoomRequest,
    PickRequest,
    PublicRoomResponse,
    RoomResponse,
    UpdateRoomSettingsRequest,
)
from .storage import Storage


def create_app(storage: Storage | None = None) -> FastAPI:
    app = FastAPI(title="NBA Draft Duel API", version="0.1.0")
    storage_obj = storage or Storage()
    service = GameService(storage=storage_obj)

    allowed_origins = os.getenv("ALLOWED_ORIGINS", "*")
    cors_origins = [origin.strip() for origin in allowed_origins.split(",")] if allowed_origins != "*" else ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/rooms", response_model=RoomResponse)
    def create_room(payload: CreateRoomRequest) -> RoomResponse:
        try:
            room = service.create_room(payload.mode, payload.host_name)
            return RoomResponse(**room)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/rooms/{room_code}/join", response_model=RoomResponse)
    def join_room(room_code: str, payload: JoinRoomRequest) -> RoomResponse:
        try:
            room = service.join_room(room_code.upper(), payload.player_name)
            return RoomResponse(**room)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/rooms/{room_code}", response_model=PublicRoomResponse)
    def get_room(room_code: str) -> PublicRoomResponse:
        try:
            room = service.get_public_room(room_code.upper())
            return PublicRoomResponse(**room)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/rooms/{room_code}/available_players", response_model=AvailablePlayersResponse)
    def available_players(room_code: str) -> AvailablePlayersResponse:
        try:
            players = service.available_players(room_code.upper())
            return AvailablePlayersResponse(room_code=room_code.upper(), players=players)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/rooms/{room_code}/pick")
    async def pick(room_code: str, payload: PickRequest) -> dict:
        try:
            room_code_up = room_code.upper()
            view = service.pick(
                room_code_up,
                payload.player_id,
                payload.position,
                payload.player,
                payload.season,
            )
            await service.broadcast(room_code_up, "state_updated", {"view": view, "room_code": room_code_up})
            return {"ok": True, "view": view}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.patch("/rooms/{room_code}/settings")
    async def update_room_settings(room_code: str, payload: UpdateRoomSettingsRequest) -> dict:
        try:
            room_code_up = room_code.upper()
            view = service.update_room_settings(room_code_up, payload.player_id, payload.show_picker_stats)
            await service.broadcast(room_code_up, "state_updated", {"view": view, "room_code": room_code_up})
            return {"ok": True, "view": view}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.websocket("/ws/{room_code}/{player_id}")
    async def ws_room(websocket: WebSocket, room_code: str, player_id: str) -> None:
        try:
            await service.websocket_loop(room_code.upper(), player_id, websocket)
        except ValueError:
            await websocket.close(code=1008)

    return app

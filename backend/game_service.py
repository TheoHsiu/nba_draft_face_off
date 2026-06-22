import secrets
import string
import os
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import WebSocket
from fastapi.websockets import WebSocketDisconnect

from core.draft_logic import (
    DRAFT_MODES,
    TEAM_1,
    TEAM_2,
    apply_pick,
    available_players_for_turn,
    decade_for_current_turn,
    new_game_state,
    room_view,
)
from load_data import load_draft_pool

from .storage import Storage


class GameService:
    def __init__(self, storage: Storage):
        self.storage = storage
        self.pool = load_draft_pool()
        self.connections: Dict[str, Dict[str, WebSocket]] = defaultdict(dict)
        self.room_ttl_seconds = int(os.getenv("ROOM_TTL_SECONDS", "86400"))

    @staticmethod
    def _new_room_code() -> str:
        alphabet = string.ascii_uppercase + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(6))

    @staticmethod
    def _new_player_id() -> str:
        return secrets.token_urlsafe(10)

    def _ensure_room(self, room_code: str) -> Dict[str, Any]:
        room = self.storage.get_room(room_code)
        if room is None:
            raise ValueError("Room not found.")
        updated_at = room.get("updated_at")
        if updated_at and datetime.now(timezone.utc) - updated_at.replace(tzinfo=timezone.utc) > timedelta(
            seconds=self.room_ttl_seconds
        ):
            raise ValueError("Room expired.")
        turn_decades = room["state"].get("turn_decades", {})
        room["state"]["turn_decades"] = {int(k): int(v) for k, v in turn_decades.items()}
        turn_teams = room["state"].get("turn_teams", {})
        room["state"]["turn_teams"] = {int(k): str(v) for k, v in turn_teams.items()}
        round_constraints = room["state"].get("round_constraints", {})
        normalized_constraints: Dict[int, Dict[str, Any]] = {}
        for k, v in round_constraints.items():
            key = int(k)
            if "decade_start" in v:
                normalized_constraints[key] = {"decade_start": int(v["decade_start"]), "team": str(v["team"])}
            else:
                # Backward compatibility with old year-based constraints.
                season = int(v.get("season", 0))
                normalized_constraints[key] = {"decade_start": (season // 10) * 10, "team": str(v["team"])}
        room["state"]["round_constraints"] = normalized_constraints
        decade_for_current_turn(room["state"], self.pool)
        self.storage.upsert_room(room["room_code"], room["mode"], room["state"], room["seats"])
        return room

    def _persist(self, room: Dict[str, Any]) -> None:
        self.storage.upsert_room(room["room_code"], room["mode"], room["state"], room["seats"])

    def create_room(self, mode: str, host_name: Optional[str] = None) -> Dict[str, Any]:
        chosen_mode = mode if mode in DRAFT_MODES else "Snake"
        room_code = self._new_room_code()
        while self.storage.get_room(room_code) is not None:
            room_code = self._new_room_code()

        player_id = self._new_player_id()
        state = new_game_state(chosen_mode)
        decade_for_current_turn(state, self.pool)
        seats: Dict[str, Any] = {
            TEAM_1: player_id,
            TEAM_2: None,
            "players": {player_id: host_name or "Player 1"},
        }
        room = {"room_code": room_code, "mode": chosen_mode, "state": state, "seats": seats}
        self._persist(room)
        return {"room_code": room_code, "player_id": player_id, "team": TEAM_1, "view": room_view(state)}

    def join_room(self, room_code: str, player_name: Optional[str] = None) -> Dict[str, Any]:
        room = self._ensure_room(room_code)
        seats = room["seats"]

        if seats[TEAM_2] is not None:
            raise ValueError("Room is full.")

        player_id = self._new_player_id()
        seats[TEAM_2] = player_id
        seats["players"][player_id] = player_name or "Player 2"
        self._persist(room)
        return {"room_code": room_code, "player_id": player_id, "team": TEAM_2, "view": room_view(room["state"])}

    def get_public_room(self, room_code: str) -> Dict[str, Any]:
        room = self._ensure_room(room_code)
        seats = room["seats"]
        return {
            "room_code": room_code,
            "mode": room["mode"],
            "seats": {
                TEAM_1: "occupied" if seats[TEAM_1] else None,
                TEAM_2: "occupied" if seats[TEAM_2] else None,
            },
            "view": room_view(room["state"]),
        }

    def _team_for_player(self, seats: Dict[str, Any], player_id: str) -> Optional[str]:
        if seats.get(TEAM_1) == player_id:
            return TEAM_1
        if seats.get(TEAM_2) == player_id:
            return TEAM_2
        return None

    def pick(self, room_code: str, player_id: str, position: str, player: str, season: int) -> Dict[str, Any]:
        room = self._ensure_room(room_code)
        team = self._team_for_player(room["seats"], player_id)
        if team is None:
            raise ValueError("Player is not seated in this room.")

        updated_state = deepcopy(room["state"])
        apply_pick(updated_state, self.pool, team, position, player, season)
        room["state"] = updated_state
        self._persist(room)
        return room_view(updated_state)

    def update_room_settings(self, room_code: str, player_id: str, show_picker_stats: bool) -> Dict[str, Any]:
        room = self._ensure_room(room_code)
        team = self._team_for_player(room["seats"], player_id)
        if team is None:
            raise ValueError("Player is not seated in this room.")
        room["state"]["show_picker_stats"] = bool(show_picker_stats)
        self._persist(room)
        return room_view(room["state"])

    def available_players(self, room_code: str) -> List[Dict[str, Any]]:
        room = self._ensure_room(room_code)
        return list(available_players_for_turn(room["state"], self.pool))

    async def connect(self, room_code: str, player_id: str, websocket: WebSocket) -> None:
        room = self._ensure_room(room_code)
        if self._team_for_player(room["seats"], player_id) is None:
            raise ValueError("Unknown player_id for this room.")
        await websocket.accept()
        self.connections[room_code][player_id] = websocket
        await websocket.send_json({"event": "state_snapshot", "payload": {"view": room_view(room["state"])}})

    def disconnect(self, room_code: str, player_id: str) -> None:
        room_conns = self.connections.get(room_code, {})
        if player_id in room_conns:
            del room_conns[player_id]

    async def broadcast(self, room_code: str, event: str, payload: Dict[str, Any]) -> None:
        dead_players: List[str] = []
        for player_id, ws in self.connections.get(room_code, {}).items():
            try:
                await ws.send_json({"event": event, "payload": payload})
            except Exception:
                dead_players.append(player_id)
        for player_id in dead_players:
            self.disconnect(room_code, player_id)

    async def websocket_loop(self, room_code: str, player_id: str, websocket: WebSocket) -> None:
        try:
            await self.connect(room_code, player_id, websocket)
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            self.disconnect(room_code, player_id)

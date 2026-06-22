import { useEffect, useMemo, useRef, useState } from "react";

import DraftBoard from "./components/DraftBoard";
import DraftResults from "./components/DraftResults";
import PickPanel from "./components/PickPanel";
import { createRoomSocket, WsMessage } from "./wsClient";

const apiBase = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const wsBase = apiBase.replace("http://", "ws://").replace("https://", "wss://");

type Session = {
  roomCode: string;
  playerId: string;
  team: string;
};

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [view, setView] = useState<any | null>(null);
  const [players, setPlayers] = useState<any[]>([]);
  const [mode, setMode] = useState("Snake");
  const [roomCodeInput, setRoomCodeInput] = useState("");
  const [error, setError] = useState("");
  const [settingsSaving, setSettingsSaving] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);

  const assignedDecade = useMemo(() => {
    if (!view?.state) return null;
    const key = String(view.state.turn_index);
    return view.state.turn_decades?.[key] ?? null;
  }, [view]);
  const assignedTeam = useMemo(() => {
    if (!view?.state) return null;
    const key = String(view.state.turn_index);
    return view.state.turn_teams?.[key] ?? null;
  }, [view]);
  const roundNumber = useMemo(() => {
    if (!view?.state) return null;
    return Math.floor(Number(view.state.turn_index) / 2) + 1;
  }, [view]);
  const draftComplete = view?.current_team === null;

  const connectSocket = (roomCode: string, playerId: string) => {
    if (socketRef.current) socketRef.current.close();
    socketRef.current = createRoomSocket(wsBase, roomCode, playerId, (message: WsMessage) => {
      if (message.event === "state_snapshot" || message.event === "state_updated") {
        const payload = message.payload as any;
        setView(payload.view);
      }
    });
  };

  const refreshPlayers = async (roomCode: string) => {
    const res = await fetch(`${apiBase}/rooms/${roomCode}/available_players`);
    if (!res.ok) return;
    const data = await res.json();
    setPlayers(data.players ?? []);
  };

  useEffect(() => {
    if (!session) return;
    connectSocket(session.roomCode, session.playerId);
    void refreshPlayers(session.roomCode);
    return () => socketRef.current?.close();
  }, [session]);

  useEffect(() => {
    if (!session || !view) return;
    void refreshPlayers(session.roomCode);
  }, [view?.state?.turn_index, session]);

  const createRoom = async () => {
    setError("");
    const res = await fetch(`${apiBase}/rooms`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode }),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail ?? "Failed to create room");
      return;
    }
    setSession({ roomCode: data.room_code, playerId: data.player_id, team: data.team });
    setView(data.view);
  };

  const joinRoom = async () => {
    setError("");
    const code = roomCodeInput.trim().toUpperCase();
    const res = await fetch(`${apiBase}/rooms/${code}/join`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail ?? "Failed to join room");
      return;
    }
    setSession({ roomCode: data.room_code, playerId: data.player_id, team: data.team });
    setView(data.view);
  };

  const lockPick = async (payload: { position: string; player: string; season: number }) => {
    if (!session) return false;
    const res = await fetch(`${apiBase}/rooms/${session.roomCode}/pick`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, player_id: session.playerId }),
    });
    if (!res.ok) {
      const data = await res.json();
      setError(data.detail ?? "Pick rejected");
      return false;
    }
    const data = await res.json();
    if (data?.view) {
      // Keep UI in sync even if websocket reconnects slowly.
      setView(data.view);
    }
    await refreshPlayers(session.roomCode);
    setError("");
    return true;
  };

  const goHome = () => {
    if (socketRef.current) {
      socketRef.current.close();
      socketRef.current = null;
    }
    setSession(null);
    setView(null);
    setPlayers([]);
    setError("");
    setRoomCodeInput("");
  };

  const togglePickerStats = async (nextValue: boolean) => {
    if (!session) return;
    setSettingsSaving(true);
    const res = await fetch(`${apiBase}/rooms/${session.roomCode}/settings`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ player_id: session.playerId, show_picker_stats: nextValue }),
    });
    if (!res.ok) {
      const data = await res.json();
      setError(data.detail ?? "Failed to update room settings");
      setSettingsSaving(false);
      return;
    }
    const data = await res.json();
    if (data?.view) {
      setView(data.view);
    }
    setError("");
    setSettingsSaving(false);
  };

  if (!session || !view) {
    return (
      <div className="app-shell">
        <div className="hero">
          <h1>NBA Draft Duel Multiplayer</h1>
          <p className="muted">Create a room and battle live in a head-to-head draft.</p>
        </div>
        <div style={{ display: "grid", gap: 12 }}>
          <div className="card">
            <h3>Create New Room</h3>
            <label>
              Draft mode
              <select value={mode} onChange={(e) => setMode(e.target.value)} style={{ display: "block" }}>
                <option value="Snake">Snake</option>
                <option value="Alternating">Alternating</option>
              </select>
            </label>
            <div style={{ marginTop: 10 }}>
              <button onClick={createRoom}>Create Room</button>
            </div>
          </div>
          <div className="card">
            <h3>Join Existing Room</h3>
            <label>
              Room code
              <input
                value={roomCodeInput}
                onChange={(e) => setRoomCodeInput(e.target.value)}
                placeholder="ABC123"
                style={{ display: "block" }}
              />
            </label>
            <div style={{ marginTop: 10 }}>
              <button onClick={joinRoom}>Join Room</button>
            </div>
          </div>
          {error && <p style={{ color: "crimson" }}>{error}</p>}
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <div className="hero">
        <h1>NBA Draft Duel</h1>
        <p className="muted">
          Room: <b>{session.roomCode}</b> | You are <b>{session.team}</b> | Draft mode:{" "}
          <b>{view?.state?.draft_mode ?? "-"}</b>
        </p>
        {!draftComplete && assignedDecade && assignedTeam && (
          <p className="muted" style={{ marginTop: 6 }}>
            <b>Round {roundNumber} Pool:</b> {assignedDecade}s {assignedTeam}
          </p>
        )}
        <div style={{ marginTop: 10 }}>
          <button onClick={goHome}>Back to Home</button>
        </div>
      </div>
      <div className="card" style={{ marginBottom: 12 }}>
        <h3>Room Settings</h3>
        <p className="muted">Controls below apply to both players in this room.</p>
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            type="checkbox"
            checked={Boolean(view?.state?.show_picker_stats)}
            onChange={(e) => void togglePickerStats(e.target.checked)}
            disabled={settingsSaving}
          />
          Show statlines during player selection
        </label>
      </div>
      <hr className="line-divider" />
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {draftComplete ? (
        <DraftResults
          state={view.state}
          team1Ratings={view.team_1_ratings ?? {}}
          team2Ratings={view.team_2_ratings ?? {}}
          team1Titles={view.team_1_titles ?? []}
          team2Titles={view.team_2_titles ?? []}
          winnerText={view.winner_text ?? ""}
        />
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1.4fr", gap: 16 }}>
          <PickPanel
            myTeam={session.team}
            currentTeam={view.current_team}
            assignedDecade={assignedDecade}
            assignedTeam={assignedTeam}
            myPicks={view.state.draft[session.team] ?? {}}
            options={players}
            showPickerStats={Boolean(view?.state?.show_picker_stats)}
            onPick={lockPick}
          />
          <DraftBoard
            state={view.state}
            team1Ratings={view.team_1_ratings ?? {}}
            team2Ratings={view.team_2_ratings ?? {}}
            winnerText={view.winner_text ?? ""}
          />
        </div>
      )}
    </div>
  );
}

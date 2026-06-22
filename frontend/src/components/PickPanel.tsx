import { useEffect, useMemo, useState } from "react";

const positions = ["PG", "SG", "SF", "PF", "C"];

type PlayerOption = {
  player: string;
  season: number;
  team: string;
  pos: string;
  pts_per_game: number;
  trb_per_game: number;
  ast_per_game: number;
  stl_per_game: number;
  blk_per_game: number;
};

type PickPanelProps = {
  myTeam: string;
  currentTeam: string | null;
  assignedDecade: number | null;
  assignedTeam: string | null;
  myPicks: Record<string, any>;
  options: PlayerOption[];
  showPickerStats: boolean;
  onPick: (payload: { position: string; player: string; season: number }) => Promise<boolean>;
};

export default function PickPanel({
  myTeam,
  currentTeam,
  assignedDecade,
  assignedTeam,
  myPicks,
  options,
  showPickerStats,
  onPick,
}: PickPanelProps) {
  const availablePositions = useMemo(() => positions.filter((p) => !myPicks[p]), [myPicks]);
  const [position, setPosition] = useState(availablePositions[0] ?? "PG");
  const [playerKey, setPlayerKey] = useState("");
  const myTurn = myTeam === currentTeam;

  useEffect(() => {
    if (availablePositions.length > 0 && !availablePositions.includes(position)) {
      setPosition(availablePositions[0]);
    }
  }, [availablePositions, position]);

  const sortedOptions = [...options].sort((a, b) => a.player.localeCompare(b.player));
  const selected = sortedOptions.find((p) => `${p.player}||${p.season}` === playerKey);

  return (
    <div className="card">
      <h3>Pick Panel</h3>
      <p className="muted">Assigned decade: {assignedDecade ? `${assignedDecade}s` : "-"}</p>
      <p className="muted">Assigned team: {assignedTeam ?? "-"}</p>
      <p className="muted">Current turn: {currentTeam ?? "Draft Complete"}</p>
      {!myTurn && <p className="muted">Waiting on opponent pick.</p>}
      {myTurn && (
        <>
          <label>
            Position
            <select value={position} onChange={(e) => setPosition(e.target.value)} style={{ display: "block" }}>
              {availablePositions.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
          <label>
            Player
            <select
              value={playerKey}
              onChange={(e) => setPlayerKey(e.target.value)}
              style={{ display: "block", width: "100%", marginTop: 8 }}
            >
              <option value="">Select player</option>
              {sortedOptions.map((option) => {
                const key = `${option.player}||${option.season}`;
                return (
                  <option key={key} value={key}>
                    {option.player} ({option.team}, {option.pos})
                  </option>
                );
              })}
            </select>
          </label>
          {selected && showPickerStats && (
            <p style={{ marginTop: 8 }}>
              PTS {selected.pts_per_game} | REB {selected.trb_per_game} | AST {selected.ast_per_game} | STL{" "}
              {selected.stl_per_game} | BLK {selected.blk_per_game}
            </p>
          )}
          {!showPickerStats && <p className="muted">Picker statlines are hidden for this room.</p>}
          <button
            style={{ marginTop: 12 }}
            disabled={!selected || availablePositions.length === 0}
            onClick={async () => {
              if (!selected) return;
              const ok = await onPick({ position, player: selected.player, season: selected.season });
              if (ok) {
                setPlayerKey("");
              }
            }}
          >
            Lock In Pick
          </button>
        </>
      )}
    </div>
  );
}

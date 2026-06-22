type Ratings = Record<string, number>;

type DraftBoardProps = {
  state: any;
  team1Ratings: Ratings;
  team2Ratings: Ratings;
  winnerText: string;
};

const positions = ["PG", "SG", "SF", "PF", "C"];

function TeamCard({ title, picks }: { title: string; picks: Record<string, any> }) {
  return (
    <div className="card">
      <h3>{title}</h3>
      <div className="team-slots-grid">
        {positions.map((pos) => {
          const pick = picks[pos];
          if (!pick) {
            return (
              <div key={pos} className="team-slot-card muted">
                <strong>{pos}</strong>
                <div>Open</div>
              </div>
            );
          }
          return (
            <div key={pos} className="team-slot-card">
              <div style={{ fontWeight: 700 }}>
                {pos} - {pick.player} ({pick.season})
              </div>
              <div className="team-stat-chip-grid">
                <span className="team-stat-chip">PTS {pick.pts_per_game}</span>
                <span className="team-stat-chip">REB {pick.trb_per_game}</span>
                <span className="team-stat-chip">AST {pick.ast_per_game}</span>
                <span className="team-stat-chip">STL {pick.stl_per_game}</span>
                <span className="team-stat-chip">BLK {pick.blk_per_game}</span>
                <span className="team-stat-chip">FG% {pick.fg_percent}</span>
                <span className="team-stat-chip">3P% {pick.x3p_percent}</span>
                <span className="team-stat-chip">FT% {pick.ft_percent}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function DraftBoard({ state, team1Ratings, team2Ratings, winnerText }: DraftBoardProps) {
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <TeamCard title="Team 1" picks={state.draft["Team 1"] ?? {}} />
        <TeamCard title="Team 2" picks={state.draft["Team 2"] ?? {}} />
      </div>
      <div className="card">
        <h3>Ratings</h3>
        <table style={{ width: "100%" }}>
          <thead>
            <tr>
              <th style={{ textAlign: "left" }}>Category</th>
              <th style={{ textAlign: "left" }}>Team 1</th>
              <th style={{ textAlign: "left" }}>Team 2</th>
            </tr>
          </thead>
          <tbody>
            {["Offense", "Defense", "Playmaking", "Interior Control", "Overall"].map((category) => (
              <tr key={category}>
                <td>{category}</td>
                <td>{team1Ratings[category] ?? "-"}</td>
                <td>{team2Ratings[category] ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p style={{ fontWeight: 700 }}>{winnerText}</p>
      </div>
    </div>
  );
}

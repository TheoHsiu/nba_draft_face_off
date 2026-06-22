type Ratings = Record<string, number>;

const positions = ["PG", "SG", "SF", "PF", "C"];
const TITLE_COLORS = [
  { bg: "rgba(234, 88, 12, 0.28)", border: "rgba(251, 146, 60, 0.85)" },
  { bg: "rgba(14, 165, 233, 0.28)", border: "rgba(56, 189, 248, 0.85)" },
  { bg: "rgba(34, 197, 94, 0.24)", border: "rgba(74, 222, 128, 0.85)" },
  { bg: "rgba(168, 85, 247, 0.28)", border: "rgba(192, 132, 252, 0.85)" },
  { bg: "rgba(239, 68, 68, 0.24)", border: "rgba(248, 113, 113, 0.85)" },
];

function headshotUrl(playerId?: string): string {
  if (!playerId) return "";
  return `https://www.basketball-reference.com/req/202106291/images/headshots/${playerId}.jpg`;
}

function PlayerResultCard({ pos, pick }: { pos: string; pick?: any }) {
  if (!pick) {
    return (
      <div className="result-player-card muted">
        <strong>{pos}</strong>
        <div>Open slot</div>
      </div>
    );
  }
  const image = headshotUrl(pick.player_id);
  return (
    <div className="result-player-card">
      <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
        <img
          src={image}
          alt={pick.player}
          className="player-headshot"
          onError={(e) => {
            const target = e.currentTarget;
            target.style.display = "none";
          }}
        />
        <div>
          <div style={{ fontWeight: 700 }}>
            {pos} - {pick.player}
          </div>
          <div className="muted">
            {pick.team} | {pick.season}
          </div>
        </div>
      </div>
      <div style={{ marginTop: 8, fontSize: 14 }}>
        PTS {pick.pts_per_game} | REB {pick.trb_per_game} | AST {pick.ast_per_game} | STL {pick.stl_per_game} | BLK{" "}
        {pick.blk_per_game}
      </div>
      <div className="muted" style={{ fontSize: 13, marginTop: 4 }}>
        FG% {pick.fg_percent} | 3P% {pick.x3p_percent} | FT% {pick.ft_percent}
      </div>
    </div>
  );
}

function TeamResults({
  teamName,
  picks,
  ratings,
  titles,
}: {
  teamName: string;
  picks: Record<string, any>;
  ratings: Ratings;
  titles: string[];
}) {
  return (
    <div className="card">
      <h3>{teamName}</h3>
      {titles.length > 0 && (
        <div className="title-badge-row">
          {titles.map((title, idx) => (
            <span
              key={title}
              className="team-title-badge"
              style={{
                background: TITLE_COLORS[idx % TITLE_COLORS.length].bg,
                borderColor: TITLE_COLORS[idx % TITLE_COLORS.length].border,
              }}
            >
              {title}
            </span>
          ))}
        </div>
      )}
      <div className="rating-pills">
        <span>Overall: {ratings.Overall ?? "-"}</span>
        <span>Offense: {ratings.Offense ?? "-"}</span>
        <span>Defense: {ratings.Defense ?? "-"}</span>
        <span>Playmaking: {ratings.Playmaking ?? "-"}</span>
        <span>Interior: {ratings["Interior Control"] ?? "-"}</span>
      </div>
      <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
        {positions.map((pos) => (
          <PlayerResultCard key={pos} pos={pos} pick={picks[pos]} />
        ))}
      </div>
    </div>
  );
}

export default function DraftResults({
  state,
  team1Ratings,
  team2Ratings,
  team1Titles,
  team2Titles,
  winnerText,
}: {
  state: any;
  team1Ratings: Ratings;
  team2Ratings: Ratings;
  team1Titles: string[];
  team2Titles: string[];
  winnerText: string;
}) {
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div className="hero" style={{ marginBottom: 0 }}>
        <h2>Draft Complete</h2>
        <p className="muted" style={{ marginTop: 6 }}>
          {winnerText}
        </p>
      </div>
      <div className="card">
        <h3>Category Matchup</h3>
        <table style={{ width: "100%", marginTop: 8 }}>
          <thead>
            <tr>
              <th style={{ textAlign: "left" }}>Category</th>
              <th style={{ textAlign: "left" }}>Team 1</th>
              <th style={{ textAlign: "left" }}>Team 2</th>
              <th style={{ textAlign: "left" }}>Edge</th>
            </tr>
          </thead>
          <tbody>
            {["Offense", "Defense", "Playmaking", "Interior Control", "Overall"].map((category) => {
              const t1 = team1Ratings[category] ?? 0;
              const t2 = team2Ratings[category] ?? 0;
              const edge = t1 === t2 ? "Even" : t1 > t2 ? "Team 1" : "Team 2";
              return (
                <tr key={category}>
                  <td>{category}</td>
                  <td>{team1Ratings[category] ?? "-"}</td>
                  <td>{team2Ratings[category] ?? "-"}</td>
                  <td>{edge}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <TeamResults
          teamName="Team 1"
          picks={state.draft["Team 1"] ?? {}}
          ratings={team1Ratings}
          titles={team1Titles}
        />
        <TeamResults
          teamName="Team 2"
          picks={state.draft["Team 2"] ?? {}}
          ratings={team2Ratings}
          titles={team2Titles}
        />
      </div>
    </div>
  );
}

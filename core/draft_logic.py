import random
from copy import deepcopy
from typing import Any, Dict, List, Optional, Sequence, Set

import numpy as np
import pandas as pd

POSITIONS = ["PG", "SG", "SF", "PF", "C"]
TEAM_1 = "Team 1"
TEAM_2 = "Team 2"
MAX_PICKS = 10
DRAFT_MODES = ["Alternating", "Snake"]

# Rating weight configuration. Tune these numbers to change stat impact.
OFFENSE_WEIGHTS = {
    "pts_per_game": 2.0,
    "fg_percent": 35.0,
    "x3p_percent": 22.0,
}
DEFENSE_WEIGHTS = {
    "stl_per_game": 21.0,
    "blk_per_game": 21.0,
    "trb_per_game": 3.0,
}
PLAYMAKING_WEIGHTS = {
    "ast_per_game": 13.5,
    "tov_per_game": -4.0,
    "pts_per_game": 0.4,
}
INTERIOR_WEIGHTS = {
    "trb_per_game": 8.0,
    "blk_per_game": 15.0,
    "mp_per_game": 0.3,
}
AWARD_GENERAL_BONUS_COLUMN = "award_bonus_general"
AWARD_DEFENSE_BONUS_COLUMN = "award_bonus_defense"
SUPERSTAR_MULTIPLIER_COLUMN = "career_superstar_multiplier"

# Team construction tuning:
# - Higher spread across categories gets penalized.
# - Very low weakest category gets penalized.
BALANCE_PENALTY_STD_MULTIPLIER = 0.35
FLOOR_TARGET_SCORE = 55.0
FLOOR_PENALTY_MULTIPLIER = 0.25


def new_game_state(mode: str = "Snake") -> Dict[str, Any]:
    return {
        "draft_mode": mode if mode in DRAFT_MODES else "Snake",
        "turn_index": 0,
        "round_constraints": {},
        "turn_decades": {},
        "turn_teams": {},
        "show_picker_stats": True,
        "draft": {TEAM_1: {}, TEAM_2: {}},
    }


def pick_order(mode: str) -> List[str]:
    if mode == "Snake":
        order: List[str] = []
        for round_index in range(5):
            if round_index % 2 == 0:
                order.extend([TEAM_1, TEAM_2])
            else:
                order.extend([TEAM_2, TEAM_1])
        return order
    return [TEAM_1 if i % 2 == 0 else TEAM_2 for i in range(MAX_PICKS)]


def current_team(state: Dict[str, Any]) -> Optional[str]:
    order = pick_order(state["draft_mode"])
    if state["turn_index"] >= len(order):
        return None
    return order[state["turn_index"]]


def available_positions(state: Dict[str, Any], team_name: str) -> List[str]:
    filled = set(state["draft"][team_name].keys())
    return [pos for pos in POSITIONS if pos not in filled]


def drafted_players(state: Dict[str, Any]) -> Set[str]:
    players: Set[str] = set()
    for team in [TEAM_1, TEAM_2]:
        for pick in state["draft"][team].values():
            players.add(pick["player"])
    return players


def available_years(pool: pd.DataFrame, drafted_player_names: Set[str]) -> List[int]:
    available_rows = pool[~pool["player"].isin(drafted_player_names)]
    if available_rows.empty:
        return []
    return sorted(available_rows["season"].unique().tolist(), reverse=True)


def _round_index(state: Dict[str, Any]) -> int:
    return int(state["turn_index"]) // 2


def _remaining_picks_in_round(state: Dict[str, Any]) -> int:
    # Exactly two picks happen in each round.
    return 2 - (int(state["turn_index"]) % 2)


def _decade_start(season: int) -> int:
    return int(season) // 10 * 10


def _constraint_for_current_turn(
    state: Dict[str, Any],
    pool: pd.DataFrame,
    rng: Optional[random.Random] = None,
) -> Optional[Dict[str, Any]]:
    round_idx = _round_index(state)
    if round_idx in state["round_constraints"]:
        constraint = state["round_constraints"][round_idx]
    else:
        drafted = drafted_players(state)
        available_rows = pool[~pool["player"].isin(drafted)].copy()
        if available_rows.empty:
            return None
        available_rows["decade_start"] = available_rows["season"].astype(int).apply(_decade_start)

        remaining = _remaining_picks_in_round(state)
        grouped = (
            available_rows.groupby(["decade_start", "team"], as_index=False)
            .size()
            .rename(columns={"size": "count"})
        )
        eligible = grouped[grouped["count"] >= remaining]
        if eligible.empty:
            eligible = grouped[grouped["count"] == grouped["count"].max()]

        randomizer = rng or random
        choice = eligible.sample(n=1, random_state=randomizer.randint(0, 2**31 - 1)).iloc[0]
        constraint = {"decade_start": int(choice["decade_start"]), "team": str(choice["team"])}
        state["round_constraints"][round_idx] = constraint

    turn = int(state["turn_index"])
    state["turn_decades"][turn] = int(constraint["decade_start"])
    state["turn_teams"][turn] = str(constraint["team"])
    return constraint


def decade_for_current_turn(
    state: Dict[str, Any],
    pool: pd.DataFrame,
    rng: Optional[random.Random] = None,
) -> Optional[int]:
    constraint = _constraint_for_current_turn(state, pool, rng=rng)
    if not constraint:
        return None
    return int(constraint["decade_start"])


def year_for_current_turn(
    state: Dict[str, Any],
    pool: pd.DataFrame,
    rng: Optional[random.Random] = None,
) -> Optional[int]:
    # Backward-compatible alias; now returns assigned decade start.
    return decade_for_current_turn(state, pool, rng=rng)


def team_for_current_turn(
    state: Dict[str, Any],
    pool: pd.DataFrame,
    rng: Optional[random.Random] = None,
) -> Optional[str]:
    constraint = _constraint_for_current_turn(state, pool, rng=rng)
    if not constraint:
        return None
    return str(constraint["team"])


def to_rating(raw_score: float) -> float:
    return float(np.clip(raw_score, 0.0, 100.0))


def rate_team(picks_dict: Dict[str, Dict[str, Any]]) -> Dict[str, float]:
    rows = [picks_dict[pos] for pos in POSITIONS if pos in picks_dict]
    if len(rows) != 5:
        return {}

    frame = pd.DataFrame(rows)
    for col in [AWARD_GENERAL_BONUS_COLUMN, AWARD_DEFENSE_BONUS_COLUMN]:
        if col not in frame.columns:
            frame[col] = 0.0
    if SUPERSTAR_MULTIPLIER_COLUMN not in frame.columns:
        frame[SUPERSTAR_MULTIPLIER_COLUMN] = 1.0

    award_bonus_general = frame[AWARD_GENERAL_BONUS_COLUMN].mean()
    award_bonus_defense = frame[AWARD_DEFENSE_BONUS_COLUMN].mean()
    superstar = frame[SUPERSTAR_MULTIPLIER_COLUMN]

    offense = to_rating(
        sum((frame[stat] * superstar).mean() * weight for stat, weight in OFFENSE_WEIGHTS.items()) + award_bonus_general
    )
    defense = to_rating(
        sum((frame[stat] * superstar).mean() * weight for stat, weight in DEFENSE_WEIGHTS.items())
        + award_bonus_general
        + award_bonus_defense
    )
    playmaking = to_rating(
        sum((frame[stat] * superstar).mean() * weight for stat, weight in PLAYMAKING_WEIGHTS.items()) + award_bonus_general
    )
    size_control = to_rating(
        sum((frame[stat] * superstar).mean() * weight for stat, weight in INTERIOR_WEIGHTS.items()) + award_bonus_general
    )
    category_scores = [offense, defense, playmaking, size_control]
    base_overall = sum(category_scores) / 4.0
    balance_penalty = float(np.std(category_scores)) * BALANCE_PENALTY_STD_MULTIPLIER
    low_floor_penalty = max(0.0, FLOOR_TARGET_SCORE - min(category_scores)) * FLOOR_PENALTY_MULTIPLIER
    overall = round(to_rating(base_overall - balance_penalty - low_floor_penalty), 1)
    return {
        "Offense": round(offense, 1),
        "Defense": round(defense, 1),
        "Playmaking": round(playmaking, 1),
        "Interior Control": round(size_control, 1),
        "Overall": overall,
    }


def winner_text(team_1_ratings: Dict[str, float], team_2_ratings: Dict[str, float]) -> str:
    if not team_1_ratings or not team_2_ratings:
        return "Finish both 5-player teams to see a winner."
    if team_1_ratings["Overall"] > team_2_ratings["Overall"]:
        return f"Winner: {TEAM_1}"
    if team_2_ratings["Overall"] > team_1_ratings["Overall"]:
        return f"Winner: {TEAM_2}"
    return "Result: Tie game"


def team_titles(picks_dict: Dict[str, Dict[str, Any]], ratings: Dict[str, float]) -> List[str]:
    rows = [picks_dict[pos] for pos in POSITIONS if pos in picks_dict]
    if len(rows) != 5:
        return []

    frame = pd.DataFrame(rows)
    for col in [
        "award_winner_count",
        "dpoy_season_winner_count",
        "mvp_career_wins",
        "career_superstar_multiplier",
    ]:
        if col not in frame.columns:
            frame[col] = 0.0

    titles: List[str] = []
    if int(frame["dpoy_season_winner_count"].sum()) >= 2:
        titles.append("Defensive Wall")

    mvp_players = int((frame["mvp_career_wins"] > 0).sum())
    if mvp_players >= 3:
        titles.append("Star-Studded Roster")

    if frame["ast_per_game"].mean() >= 6.8:
        titles.append("Ball Movement Masters")

    if frame["trb_per_game"].mean() >= 10.0 and frame["blk_per_game"].mean() >= 1.3:
        titles.append("Paint Patrol")

    if frame["pts_per_game"].mean() >= 23.0 and frame["fg_percent"].mean() >= 0.50 and frame["x3p_percent"].mean() >= 0.35:
        titles.append("Efficient Firepower")

    if int(frame["award_winner_count"].sum()) >= 4:
        titles.append("Award Cabinet")

    if frame["career_superstar_multiplier"].mean() >= 1.06:
        titles.append("Superstar Core")

    if not titles:
        category_map = {
            "Offense": "Offensive Identity",
            "Defense": "Defensive Identity",
            "Playmaking": "Playmaker Identity",
            "Interior Control": "Interior Identity",
        }
        best = max(category_map.keys(), key=lambda k: ratings.get(k, 0.0))
        titles.append(category_map[best])

    return titles


def validate_pick(
    state: Dict[str, Any],
    pool: pd.DataFrame,
    team: str,
    position: str,
    player: str,
    season: int,
) -> Optional[str]:
    expected_team = current_team(state)
    if expected_team is None:
        return "Draft is complete."
    if expected_team != team:
        return "It is not this team's turn."
    if position not in POSITIONS:
        return "Invalid position."
    if position not in available_positions(state, team):
        return "Position is already filled."
    if player in drafted_players(state):
        return "Player has already been drafted."

    assigned_year = year_for_current_turn(state, pool)
    assigned_decade = decade_for_current_turn(state, pool)
    assigned_team = team_for_current_turn(state, pool)
    if assigned_year is None or assigned_decade is None or assigned_team is None:
        return "No available seasons remain."
    if int(season) < int(assigned_decade) or int(season) > int(assigned_decade) + 9:
        return "Selected season does not match assigned draft decade."

    candidate = pool[(pool["player"] == player) & (pool["season"] == int(season))]
    if candidate.empty:
        return "Player-season not found."
    if str(candidate.iloc[0]["team"]) != str(assigned_team):
        return "Selected player does not match assigned draft team."
    return None


def apply_pick(
    state: Dict[str, Any],
    pool: pd.DataFrame,
    team: str,
    position: str,
    player: str,
    season: int,
) -> Dict[str, Any]:
    error = validate_pick(state, pool, team, position, player, season)
    if error:
        raise ValueError(error)

    row = pool[(pool["player"] == player) & (pool["season"] == int(season))].iloc[0].to_dict()
    state["draft"][team][position] = row
    state["turn_index"] += 1
    # Ensure next turn has assigned decade before clients render.
    decade_for_current_turn(state, pool)
    return state


def sanitize_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Return a JSON-safe copy with deterministic key types."""
    copy_state = deepcopy(state)
    copy_state["turn_decades"] = {str(k): int(v) for k, v in copy_state["turn_decades"].items()}
    copy_state["turn_teams"] = {str(k): str(v) for k, v in copy_state["turn_teams"].items()}
    copy_state["round_constraints"] = {
        str(k): {"decade_start": int(v["decade_start"]), "team": str(v["team"])}
        for k, v in copy_state["round_constraints"].items()
    }
    copy_state["turn_index"] = int(copy_state["turn_index"])
    return copy_state


def room_view(state: Dict[str, Any]) -> Dict[str, Any]:
    team_1_ratings = rate_team(state["draft"][TEAM_1])
    team_2_ratings = rate_team(state["draft"][TEAM_2])
    team_1_titles = team_titles(state["draft"][TEAM_1], team_1_ratings)
    team_2_titles = team_titles(state["draft"][TEAM_2], team_2_ratings)
    return {
        "state": sanitize_state(state),
        "current_team": current_team(state),
        "team_1_ratings": team_1_ratings,
        "team_2_ratings": team_2_ratings,
        "team_1_titles": team_1_titles,
        "team_2_titles": team_2_titles,
        "winner_text": winner_text(team_1_ratings, team_2_ratings),
    }


def available_players_for_turn(state: Dict[str, Any], pool: pd.DataFrame) -> Sequence[Dict[str, Any]]:
    decade_start = decade_for_current_turn(state, pool)
    team = team_for_current_turn(state, pool)
    if decade_start is None or team is None:
        return []
    drafted = drafted_players(state)
    options = pool[
        (pool["season"] >= int(decade_start))
        & (pool["season"] <= int(decade_start) + 9)
        & (pool["team"] == team)
        & (~pool["player"].isin(drafted))
    ]
    options = options.sort_values(by=["player", "season"], ascending=[True, False])
    return options.to_dict(orient="records")

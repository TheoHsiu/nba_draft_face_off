import os
from copy import deepcopy

import pandas as pd
import streamlit as st

from core.draft_logic import (
    DRAFT_MODES,
    MAX_PICKS,
    POSITIONS,
    TEAM_1,
    TEAM_2,
    apply_pick,
    available_players_for_turn,
    available_positions,
    current_team,
    new_game_state,
    room_view,
    decade_for_current_turn,
)
from load_data import load_draft_pool


def _format_player_option(row, show_stats=True):
    base = f"{row['player']} ({row['team']}, {row['pos']})"
    if not show_stats:
        return base
    return (
        f"{base} - "
        f"PTS {row['pts_per_game']:.1f} | REB {row['trb_per_game']:.1f} | AST {row['ast_per_game']:.1f}"
    )


st.set_page_config(page_title="NBA Draft Duel", page_icon="🏀", layout="wide")
if "game_state" not in st.session_state:
    st.session_state.game_state = new_game_state()

pool = load_draft_pool()
multiplayer_url = os.getenv("MULTIPLAYER_APP_URL")

st.title("NBA Draft Duel")
st.caption("Two players draft one lineup each: PG, SG, SF, PF, C. Best team rating wins.")
if multiplayer_url:
    st.info(f"Online multiplayer live app: {multiplayer_url}")

top_left, top_mid, top_right, top_extra = st.columns([1.2, 1.1, 1.1, 1.1])
with top_left:
    mode_choice = st.selectbox("Draft Mode", DRAFT_MODES, index=DRAFT_MODES.index(st.session_state.game_state["draft_mode"]))
    if mode_choice != st.session_state.game_state["draft_mode"]:
        st.session_state.game_state = new_game_state(mode_choice)
with top_mid:
    if st.button("Start New Draft", use_container_width=True):
        st.session_state.game_state = new_game_state(st.session_state.game_state["draft_mode"])
with top_right:
    current_turn_team = current_team(st.session_state.game_state)
    st.metric("Current Turn", current_turn_team if current_turn_team else "Draft Complete")
with top_extra:
    show_stats = st.toggle("Show statistics", value=True)

current_decade = decade_for_current_turn(st.session_state.game_state, pool)

available_pool = pd.DataFrame()
if current_decade is not None:
    available_pool = pd.DataFrame(available_players_for_turn(st.session_state.game_state, pool))
    if not available_pool.empty:
        available_pool["pick_key"] = available_pool["player"] + "||" + available_pool["season"].astype(str)

draft_col, board_col = st.columns([1.2, 1.8])

with draft_col:
    st.subheader("Draft Controls")
    current_turn_team = current_team(st.session_state.game_state)
    if current_turn_team is None:
        st.success("Draft finished. Check ratings below.")
    else:
        st.info(f"Assigned decade for this pick: **{current_decade}s**")
        open_positions = available_positions(st.session_state.game_state, current_turn_team)
        if not open_positions:
            st.warning(f"{current_turn_team} has no open positions left.")
        else:
            selected_position = st.selectbox("Assign position", open_positions)
            available_options = available_pool.sort_values(
                by=["player", "season"],
                ascending=[True, False],
            )
            if available_options.empty:
                st.warning("No available players left in this assigned team/decade pool. Start a new draft.")
            else:
                player_pick = st.selectbox(
                    "Pick player-season",
                    available_options["pick_key"].tolist(),
                    format_func=lambda key: _format_player_option(
                        available_options.loc[available_options["pick_key"] == key].iloc[0],
                        show_stats,
                    ),
                )
                if st.button("Lock In Pick", type="primary", use_container_width=True):
                    picked_row = available_options.loc[available_options["pick_key"] == player_pick].iloc[0]
                    game_state_copy = deepcopy(st.session_state.game_state)
                    apply_pick(
                        game_state_copy,
                        pool,
                        current_turn_team,
                        selected_position,
                        str(picked_row["player"]),
                        int(picked_row["season"]),
                    )
                    st.session_state.game_state = game_state_copy
                    st.rerun()

    st.markdown("---")
    if st.session_state.game_state["draft_mode"] == "Snake":
        st.write("Draft order: snake (teams can pick twice in a row at round turns).")
    else:
        st.write("Draft order: alternating.")
    st.write(f"Pick #{min(st.session_state.game_state['turn_index'] + 1, MAX_PICKS)} of {MAX_PICKS}")

with board_col:
    st.subheader("Lineups")
    t1_col, t2_col = st.columns(2)

    def show_team(col, team_name):
        with col:
            st.markdown(f"### {team_name}")
            for pos in POSITIONS:
                if pos in st.session_state.game_state["draft"][team_name]:
                    p = st.session_state.game_state["draft"][team_name][pos]
                    if show_stats:
                        st.write(
                            f"**{pos}** - {p['player']} ({int(p['season'])}) | "
                            f"PTS {p['pts_per_game']:.1f}, REB {p['trb_per_game']:.1f}, AST {p['ast_per_game']:.1f}"
                        )
                    else:
                        st.write(f"**{pos}** - {p['player']} ({int(p['season'])})")
                else:
                    st.write(f"**{pos}** - _Open_")

    show_team(t1_col, TEAM_1)
    show_team(t2_col, TEAM_2)

view = room_view(st.session_state.game_state)
team_1_ratings = view["team_1_ratings"]
team_2_ratings = view["team_2_ratings"]

st.markdown("---")
st.subheader("Team Ratings")
if team_1_ratings and team_2_ratings:
    if show_stats:
        rating_df = pd.DataFrame(
            {
                "Category": ["Offense", "Defense", "Playmaking", "Interior Control", "Overall"],
                TEAM_1: [team_1_ratings[k] for k in ["Offense", "Defense", "Playmaking", "Interior Control", "Overall"]],
                TEAM_2: [team_2_ratings[k] for k in ["Offense", "Defense", "Playmaking", "Interior Control", "Overall"]],
            }
        )
        st.dataframe(rating_df, use_container_width=True, hide_index=True)
    st.success(view["winner_text"])
else:
    st.info("Complete both starting fives to generate ratings and a winner.")

st.markdown("---")
st.subheader("Full Player Stats")

all_picks = []
for team_name in [TEAM_1, TEAM_2]:
    for pos in POSITIONS:
        if pos in st.session_state.game_state["draft"][team_name]:
            p = st.session_state.game_state["draft"][team_name][pos]
            all_picks.append(
                {
                    "Team": team_name,
                    "Position": pos,
                    "Player": p["player"],
                    "Season": int(p["season"]),
                    "PTS": round(float(p["pts_per_game"]), 1),
                    "REB": round(float(p["trb_per_game"]), 1),
                    "AST": round(float(p["ast_per_game"]), 1),
                    "STL": round(float(p["stl_per_game"]), 1),
                    "BLK": round(float(p["blk_per_game"]), 1),
                    "FG%": round(float(p["fg_percent"]), 3),
                    "3P%": round(float(p["x3p_percent"]), 3),
                    "FT%": round(float(p["ft_percent"]), 3),
                    "TOV": round(float(p["tov_per_game"]), 1),
                    "MPG": round(float(p["mp_per_game"]), 1),
                }
            )

if all_picks:
    stats_df = pd.DataFrame(all_picks)
    st.dataframe(stats_df, use_container_width=True, hide_index=True)
else:
    st.info("Draft players to see the full stat table.")
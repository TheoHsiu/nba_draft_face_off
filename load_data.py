import pandas as pd

CORE_POSITIONS = {"PG", "SG", "SF", "PF", "C"}


def _career_superstar_multiplier(mvp_wins: int) -> float:
    """
    Diminishing-return superstar bonus from career MVP wins.
    Example with defaults:
    - 1 MVP: +6.0%
    - 2 MVPs: +9.0%
    - 3 MVPs: +10.5%
    """
    if mvp_wins <= 0:
        return 1.0

    first_bonus = 0.06
    additional_start = 0.03
    additional_decay = 0.5

    bonus = first_bonus
    for idx in range(2, int(mvp_wins) + 1):
        bonus += additional_start * (additional_decay ** (idx - 2))
    return 1.0 + bonus


def load_draft_pool():
    df = pd.read_csv("data/Player Per Game.csv")
    awards = pd.read_csv("data/Player Award Shares.csv")

    cols = [
        "player",
        "player_id",
        "season",
        "team",
        "pos",
        "g",
        "mp_per_game",
        "pts_per_game",
        "trb_per_game",
        "ast_per_game",
        "stl_per_game",
        "blk_per_game",
        "fg_percent",
        "x3p_percent",
        "ft_percent",
        "tov_per_game",
    ]
    df = df[cols]
    df = df.dropna()

    # Keep one record per player-season (prefer the row with most games played).
    df = df.sort_values("g", ascending=False).drop_duplicates(
        subset=["player", "season"],
        keep="first",
    )

    df = df[df["pos"].isin(CORE_POSITIONS)].copy()
    df["season"] = df["season"].astype(int)
    df["season_label"] = df["season"].astype(str)

    # Aggregate award-share signals with award-specific scaling:
    # - MVP awards get 1.5x boost.
    # - DPOY awards only boost defense, scaled 2x.
    awards = awards.copy()
    awards["award"] = awards["award"].astype(str).str.lower()
    awards["winner"] = awards["winner"].astype(bool)

    SHARE_WEIGHT = 6.0
    NOMINATION_WEIGHT = 0.30
    WINNER_WEIGHT = 1.50

    awards["base_award_points"] = (
        awards["share"] * SHARE_WEIGHT
        + NOMINATION_WEIGHT
        + awards["winner"].astype(float) * WINNER_WEIGHT
    )

    awards["is_mvp"] = awards["award"].str.contains("mvp")
    awards["is_dpoy"] = awards["award"].eq("nba dpoy")

    awards["award_points_general"] = awards["base_award_points"]
    awards.loc[awards["is_mvp"], "award_points_general"] *= 1.5
    awards.loc[awards["is_dpoy"], "award_points_general"] = 0.0

    awards["award_points_defense"] = 0.0
    awards.loc[awards["is_dpoy"], "award_points_defense"] = awards.loc[awards["is_dpoy"], "base_award_points"] * 2.0
    awards["is_dpoy_winner"] = (awards["is_dpoy"] & awards["winner"]).astype(int)

    award_summary = (
        awards.groupby(["player_id", "season"], as_index=False)
        .agg(
            award_bonus_general=("award_points_general", "sum"),
            award_bonus_defense=("award_points_defense", "sum"),
            award_share_total=("share", "sum"),
            award_nomination_count=("award", "count"),
            award_winner_count=("winner", "sum"),
            dpoy_season_winner_count=("is_dpoy_winner", "sum"),
        )
        .copy()
    )
    award_summary["season"] = award_summary["season"].astype(int)

    # Career-level MVP wins for superstar multiplier.
    career_mvp = (
        awards[(awards["is_mvp"]) & (awards["winner"])]
        .groupby("player_id", as_index=False)
        .agg(mvp_career_wins=("winner", "sum"))
    )
    career_mvp["mvp_career_wins"] = career_mvp["mvp_career_wins"].astype(int)
    career_mvp["career_superstar_multiplier"] = career_mvp["mvp_career_wins"].apply(_career_superstar_multiplier)

    df = df.merge(award_summary, on=["player_id", "season"], how="left")
    df = df.merge(career_mvp, on="player_id", how="left")
    df["award_bonus_general"] = df["award_bonus_general"].fillna(0.0)
    df["award_bonus_defense"] = df["award_bonus_defense"].fillna(0.0)
    df["award_share_total"] = df["award_share_total"].fillna(0.0)
    df["award_nomination_count"] = df["award_nomination_count"].fillna(0).astype(int)
    df["award_winner_count"] = df["award_winner_count"].fillna(0).astype(int)
    df["dpoy_season_winner_count"] = df["dpoy_season_winner_count"].fillna(0).astype(int)
    df["mvp_career_wins"] = df["mvp_career_wins"].fillna(0).astype(int)
    df["career_superstar_multiplier"] = df["career_superstar_multiplier"].fillna(1.0)

    return df.reset_index(drop=True)


def load_nba_data():
    # Backward-compatible subset used by earlier anomaly features.
    df = load_draft_pool().copy()
    cols = [
        "player",
        "season_label",
        "pts_per_game",
        "trb_per_game",
        "ast_per_game",
        "stl_per_game",
        "blk_per_game",
    ]
    df = df[cols]
    df = df.rename(columns={"season_label": "season"})

    return df
import os
import hashlib
from typing import Dict, List, Tuple

import pandas as pd

try:
    from openai import OpenAI
except ImportError:  # Optional dependency at runtime.
    OpenAI = None

FEATURE_LABELS = {
    "pts_per_game": "points",
    "trb_per_game": "rebounds",
    "ast_per_game": "assists",
    "stl_per_game": "steals",
    "blk_per_game": "blocks",
}


def _top_drivers(row: pd.Series, top_n: int = 3) -> List[Tuple[str, float, float]]:
    drivers = []
    for feature, label in FEATURE_LABELS.items():
        z_key = f"{feature}_z"
        z_val = float(row.get(z_key, 0.0))
        abs_z = abs(z_val)
        drivers.append((label, float(row[feature]), z_val))
    drivers.sort(key=lambda x: x[2], reverse=True)
    return drivers[:top_n]


def _season_angles(row: pd.Series) -> List[str]:
    pts = float(row.get("pts_per_game", 0.0))
    ast = float(row.get("ast_per_game", 0.0))
    reb = float(row.get("trb_per_game", 0.0))
    stl = float(row.get("stl_per_game", 0.0))
    blk = float(row.get("blk_per_game", 0.0))

    pts_z = float(row.get("pts_per_game_z", 0.0))
    ast_z = float(row.get("ast_per_game_z", 0.0))
    reb_z = float(row.get("trb_per_game_z", 0.0))
    stl_z = float(row.get("stl_per_game_z", 0.0))
    blk_z = float(row.get("blk_per_game_z", 0.0))

    angles: List[str] = []

    # Defensive identity patterns.
    if stl_z > 1.2 and blk_z > 1.2:
        angles.append("a defensive takeover season with impact across the floor")
    elif blk_z > 1.6:
        angles.append("a rim-protection heavy season")
    elif stl_z > 1.6:
        angles.append("a disruptive perimeter defense season")

    # Offense identity patterns.
    if ast_z > 1.4 and pts_z < 0.2:
        angles.append("a true playmaker-first season instead of a scoring-first role")
    elif ast_z > 1.4 and pts_z > 1.0:
        angles.append("a complete offensive engine season as both scorer and creator")
    elif pts_z > 1.6:
        angles.append("a high-usage scoring burst season")

    # Physical control / interior dominance.
    if reb_z > 1.4 and (blk_z > 0.8 or pts_z > 0.8):
        angles.append("a paint-control season driven by physical dominance")
    elif reb_z > 1.8:
        angles.append("a glass-cleaning season that changed possessions")

    # Low-scoring but high-creation edge case.
    if ast_z > 1.5 and pts_z < -0.3:
        angles.append("an uncommon low-scoring, high-orchestration profile")

    if not angles:
        angles.append("a role-defining season with a rare stat profile")

    return angles[:2]


def _fallback_explanation(row: pd.Series) -> str:
    top = _top_drivers(row, top_n=3)
    seed = int(hashlib.sha256(f"{row['player']}-{row['season']}".encode("utf-8")).hexdigest(), 16)
    angles = _season_angles(row)

    stat_line = ", ".join([f"{name} {value:.1f}" for name, value, _ in top])
    has_negative = any(z < 0 for _, _, z in top)
    intros = [
        f"{row['player']} put together a season that felt different night to night.",
        f"This version of {row['player']} looked nothing like a routine season.",
        f"You could feel {row['player']}'s impact every time this stat line showed up.",
        f"{row['player']} had a season that stood out the moment you looked at the box score.",
        f"For {row['player']}, this was one of those years that kept grabbing attention.",
        f"{row['player']} brought a profile that didn't blend in with the rest of the league.",
    ]
    closes_positive = [
        "It reads like a player controlling the game in multiple ways.",
        "The full profile tells the story better than any single category.",
        "That's the kind of line that sticks with fans.",
        "Everything in this line points to a truly uncommon season.",
    ]
    closes_mixed = [
        "The mix of loud categories and quieter ones is what makes it stand out.",
        "It feels like a unique role and a unique season rolled together.",
        "That's a stat profile you don't see very often.",
        "This blend is exactly why the season feels so different.",
    ]

    intro = intros[seed % len(intros)]
    close_pool = closes_mixed if has_negative else closes_positive
    close = close_pool[(seed // 7) % len(close_pool)]
    angle_text = angles[seed % len(angles)]

    return f"{intro} It reads like {angle_text}. Stat line highlights: {stat_line}. {close}"


def build_anomaly_context(row: pd.Series) -> Dict[str, str]:
    top = _top_drivers(row, top_n=3)
    return {
        "player": str(row["player"]),
        "season": str(row["season"]),
        "angles": "; ".join(_season_angles(row)),
        "drivers": "; ".join(
            [f"{name}: {value:.1f}" for name, value, _ in top]
        ),
    }


def explain_anomaly(row: pd.Series) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return _fallback_explanation(row)

    context = build_anomaly_context(row)
    prompt = (
        "Write a 2-3 sentence broadcast-style summary for a casual basketball fan.\n"
        f"Player: {context['player']}\n"
        f"Season: {context['season']}\n"
        f"Possible season angles: {context['angles']}\n"
        f"Top stat line notes: {context['drivers']}\n"
        "Rules: do not mention anomaly scores, percentages, averages, standard deviations, models, or technical terms. "
        "Only include numbers that are already in the stat line notes. "
        "Infer what kind of season this was (for example, defensive monster, playmaker-first, two-way engine) and weave that into commentary. "
        "Use natural variety and avoid repetitive phrasing."
    )

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model="gpt-4o-mini",
            input=prompt,
            temperature=0.3,
        )
        text = getattr(response, "output_text", "").strip()
        return text or _fallback_explanation(row)
    except Exception:
        return _fallback_explanation(row)

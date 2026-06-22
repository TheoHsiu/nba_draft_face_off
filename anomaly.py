import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

FEATURES = [
    "pts_per_game",
    "trb_per_game",
    "ast_per_game",
    "stl_per_game",
    "blk_per_game",
]

WEIGHTS = {
    "pts_per_game": 1.5,
    "trb_per_game": 1.2,
    "ast_per_game": 1.3,
    "stl_per_game": 1.0,
    "blk_per_game": 1.0,
}


def _weighted_z_score(df):
    score = np.zeros(len(df))

    for col, weight in WEIGHTS.items():
        z = np.abs((df[col] - df[col].mean()) / (df[col].std() + 1e-6))
        score += weight * z

    return score


def add_anomaly_score(df, contamination=0.02, random_state=42):
    output = df.copy()
    output["z_anomaly_score"] = _weighted_z_score(output)

    X = output[FEATURES].astype(float)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = IsolationForest(
        n_estimators=300,
        contamination=contamination,
        random_state=random_state,
    )
    model.fit(X_scaled)

    # Higher value means more anomalous.
    output["iforest_anomaly_score"] = -model.score_samples(X_scaled)
    output["is_anomaly"] = model.predict(X_scaled) == -1

    # Blend model score with weighted z-score for more stable ranking.
    output["anomaly_score"] = (
        0.75 * output["iforest_anomaly_score"] + 0.25 * output["z_anomaly_score"]
    )
    # Global percentile (all seasons); useful as a reference.
    output["anomaly_percent_global"] = output["anomaly_score"].rank(pct=True) * 100.0

    # User-facing score: percentile among model-flagged anomalies only.
    # This spreads scores so anomaly-to-anomaly comparisons are easier to read.
    output["anomaly_percent"] = output["anomaly_percent_global"]
    anomaly_mask = output["is_anomaly"]
    if anomaly_mask.any():
        anomaly_scores = output.loc[anomaly_mask, "anomaly_score"]
        output.loc[anomaly_mask, "anomaly_percent"] = anomaly_scores.rank(pct=True) * 100.0

    for col in FEATURES:
        col_mean = output[col].mean()
        output[f"{col}_z"] = (output[col] - col_mean) / (output[col].std() + 1e-6)
        output[f"{col}_avg"] = col_mean
        output[f"{col}_pct_diff"] = ((output[col] - col_mean) / (abs(col_mean) + 1e-6)) * 100.0

    return output


def get_top_outlier(df, sample_pool=30):
    anomaly_df = df[df["is_anomaly"]]
    if not anomaly_df.empty:
        return anomaly_df.sample(1, random_state=None).iloc[0]

    candidates = df.nlargest(sample_pool, "anomaly_score")
    return candidates.sample(1, random_state=None).iloc[0]
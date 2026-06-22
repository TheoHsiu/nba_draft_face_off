import requests
import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("BALLDONTLIE_API_KEY")

BASE_URL = "https://api.balldontlie.io/v1"

headers = {
    "Authorization": f"Bearer {API_KEY}"
}


def get_games():

    response = requests.get(
        f"{BASE_URL}/games",
        headers=headers,
        params={
            "seasons": [2024],
            "per_page": 25
        }
    )

    print(response.status_code)
    print(response.text[:300])

    response.raise_for_status()

    return response.json()

def stats_to_dataframe(data):

    rows = []

    for stat in data["data"]:

        rows.append({

            "player_name":
                stat["player"]["first_name"]
                + " "
                + stat["player"]["last_name"],

            "team":
                stat["team"]["abbreviation"],

            "pts":
                stat["pts"],

            "reb":
                stat["reb"],

            "ast":
                stat["ast"],

            "stl":
                stat["stl"],

            "blk":
                stat["blk"],

            "turnover":
                stat["turnover"],

            "fg_pct":
                stat["fg_pct"]
        })

    return pd.DataFrame(rows)
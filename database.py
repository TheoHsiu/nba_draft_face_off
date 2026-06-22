import sqlite3

DB_NAME = "data/nba.db"


def create_tables():

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS game_stats(
        id INTEGER PRIMARY KEY,
        player_name TEXT,
        team TEXT,
        season INTEGER,

        pts REAL,
        reb REAL,
        ast REAL,
        stl REAL,
        blk REAL,
        turnover REAL,
        fg_pct REAL,
        plus_minus REAL
    )
    """)

    conn.commit()
    conn.close()
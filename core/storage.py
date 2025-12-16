import os
import sqlite3
from typing import Optional

import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "ticks.db")

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS raw_ticks (
            timestamp TEXT NOT NULL,
            symbol TEXT NOT NULL,
            price REAL NOT NULL,
            qty REAL NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS resampled (
            timestamp TEXT NOT NULL,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL
        )
        """
    )
    conn.commit()
    conn.close()

init_db()

def persist_ticks(df: pd.DataFrame, batch_size: int = 1000):
    if df.empty:
        return
    conn = get_conn()
    df_to_write = df[["timestamp", "symbol", "price", "qty"]].copy()
    df_to_write["timestamp"] = df_to_write["timestamp"].astype(str)
    df_to_write.to_sql("raw_ticks", conn, if_exists="append", index=False, chunksize=batch_size)
    conn.close()

def persist_resampled(df: pd.DataFrame, timeframe: str):
    if df.empty:
        return
    conn = get_conn()
    out = df.reset_index().rename(columns={"index": "timestamp"})
    out["timeframe"] = timeframe
    out["timestamp"] = out["timestamp"].astype(str)
    out = out[["timestamp", "symbol", "timeframe", "open", "high", "low", "close", "volume"]]
    out.to_sql("resampled", conn, if_exists="append", index=False)
    conn.close()


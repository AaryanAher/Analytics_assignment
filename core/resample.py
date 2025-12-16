import pandas as pd

from typing import Dict

MAP = {
    "1s": "1s",
    "1m": "1min",
    "5m": "5min",
}

def ticks_to_ohlc(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "symbol"])
    df = df.copy()
    df = df.sort_values("timestamp")
    df = df.set_index("timestamp")
    ohlc = (
        df.groupby("symbol")
          .resample(MAP[timeframe])
          .agg(
              open=("price", "first"),
              high=("price", "max"),
              low=("price", "min"),
              close=("price", "last"),
              volume=("qty", "sum"),
          )
          .dropna(subset=["open", "high", "low", "close"], how="any")
          .reset_index()
    )
    ohlc = ohlc[["timestamp", "symbol", "open", "high", "low", "close", "volume"]]
    ohlc = ohlc.set_index("timestamp")
    return ohlc

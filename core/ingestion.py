import json
import threading
import time
from typing import Dict, List

import pandas as pd
from websocket import WebSocketApp

from .utils import BINANCE_WS_URL

class TickBuffer:
    def __init__(self, symbols: List[str]):
        self.symbols = [s.upper() for s in symbols]
        self.lock = threading.Lock()
        self.df = pd.DataFrame(columns=["timestamp", "symbol", "price", "qty"])  # ts in ms
        self.df["timestamp"] = pd.to_datetime(self.df["timestamp"], unit="ms", utc=True)

    def append(self, ts_ms: int, symbol: str, price: float, qty: float):
        with self.lock:
            row = {
                "timestamp": pd.to_datetime(ts_ms, unit="ms", utc=True),
                "symbol": symbol.upper(),
                "price": float(price),
                "qty": float(qty),
            }
            self.df = pd.concat([self.df, pd.DataFrame([row])], ignore_index=True)

    def get_copy(self) -> pd.DataFrame:
        with self.lock:
            return self.df.copy()

class BinanceWSIngestor:
    def __init__(self, symbols: List[str], buffer: TickBuffer):
        self.symbols = [s.upper() for s in symbols]
        self.buffer = buffer
        self.ws: WebSocketApp | None = None
        self.thread: threading.Thread | None = None
        self._stop = threading.Event()

    def _on_message(self, ws, message):
        try:
            data = json.loads(message)
            if "stream" in data and "data" in data:
                d = data["data"]
            else:
                d = data
            if "p" in d and "q" in d and "T" in d and "s" in d:
                self.buffer.append(d["T"], d["s"], float(d["p"]), float(d["q"]))
        except Exception:
            pass

    def _on_error(self, ws, error):
        time.sleep(1)

    def _on_close(self, ws, code, msg):
        pass

    def _on_open(self, ws):
        pass

    def start(self):
        streams = "/".join([f"{s.lower()}@trade" for s in self.symbols])
        url = f"wss://stream.binance.com:9443/stream?streams={streams}"
        self.ws = WebSocketApp(
            url,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
            on_open=self._on_open,
        )
        self.thread = threading.Thread(target=self.ws.run_forever, kwargs={"ping_interval":20}, daemon=True)
        self.thread.start()

    def stop(self):
        self._stop.set()
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass

from typing import List
import threading

BINANCE_WS_URL = "wss://stream.binance.com:9443/ws"

class RepeatingTimer:
    def __init__(self, interval: float, target, args=None, kwargs=None):
        self.interval = interval
        self.target = target
        self.args = args or []
        self.kwargs = kwargs or {}
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop_event.is_set():
            self.target(*self.args, **self.kwargs)
            self._stop_event.wait(self.interval)

    def start(self):
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self):
        self._stop_event.set()

DEFAULT_SYMBOLS: List[str] = ["BTCUSDT", "ETHUSDT"]
TIMEFRAMES = {
    "1s": "1s",
    "1m": "1min",
    "5m": "5min",
}

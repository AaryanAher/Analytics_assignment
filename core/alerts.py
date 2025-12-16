from dataclasses import dataclass
from typing import Callable, Dict, Any

import pandas as pd

@dataclass
class Rule:
    name: str
    metric: str
    operator: Callable[[float, float], bool]
    threshold: float

class AlertEngine:
    def __init__(self):
        self.rules: list[Rule] = []

    def add_rule(self, rule: Rule):
        self.rules.append(rule)

    def evaluate(self, metrics: dict) -> list[dict]:
        alerts = []
        for r in self.rules:
            val = metrics.get(r.metric)
            if val is None:
                continue
            try:
                if r.operator(val, r.threshold):
                    alerts.append({"name": r.name, "metric": r.metric, "value": val, "threshold": r.threshold})
            except Exception:
                pass
        return alerts

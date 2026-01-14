import time
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class TimeframeScheduler:
    intervals_seconds: Dict[str, int]
    last_run: Dict[str, int] = field(default_factory=dict)

    def should_run(self, timeframe: str, now_ts: int | None = None) -> bool:
        if now_ts is None:
            now_ts = int(time.time())
        interval = self.intervals_seconds.get(timeframe)
        if interval is None:
            return False
        last = self.last_run.get(timeframe)
        if last is None or now_ts - last >= interval:
            self.last_run[timeframe] = now_ts
            return True
        return False


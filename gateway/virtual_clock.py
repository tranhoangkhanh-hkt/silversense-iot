"""Virtual clock: the ONLY source of time for every time-based feature (pills, bathroom, wake-up, AI).

    virtual_now = virtual_start + (real_now - real_start) * scale

scale = 1   -> virtual time == real time (normal use)
scale = 120 -> 1 real second = 2 virtual minutes (demo: a whole morning in ~2 real minutes)
"""
import time
from datetime import datetime, timedelta


class VirtualClock:
    def __init__(self, scale: float = 1.0, real=time.time):
        self._real = real                    # injectable, so tests can fake the real clock
        self._real0 = real()
        self._virt0 = self._real0            # start equal to real time
        self.scale = scale

    def now(self) -> float:
        """Current virtual time (epoch seconds)."""
        return self.to_virtual(self._real())

    def to_virtual(self, real_ts: float) -> float:
        """Convert a real timestamp (e.g. telemetry ts from CoreIOT) to virtual time."""
        return self._virt0 + (real_ts - self._real0) * self.scale

    def _rebase(self, virt_now: float):
        """Restart the formula from 'now' so changing scale or jumping does not shift the past."""
        self._real0, self._virt0 = self._real(), virt_now

    def set_scale(self, scale: float):
        self._rebase(self.now())
        self.scale = scale

    def pause_at(self, vts: float):
        """Stop the virtual clock at vts (end of a scripted scenario). set_scale() starts it again."""
        self._rebase(vts)
        self.scale = 0.0

    def jump(self, hhmm: str) -> float:
        """Jump FORWARD to the next HH:MM (today if still ahead, otherwise tomorrow). Returns the new time."""
        now = datetime.fromtimestamp(self.now())
        hour, minute = (int(x) for x in hhmm.split(":"))
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        self._rebase(target.timestamp())
        return target.timestamp()

    def reset_to_real(self):
        """Leave demo mode: virtual time == real time again, scale 1."""
        self._real0 = self._virt0 = self._real()
        self.scale = 1.0

    def hhmm(self) -> str:
        return datetime.fromtimestamp(self.now()).strftime("%H:%M")

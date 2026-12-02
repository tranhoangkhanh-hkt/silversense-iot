"""REST client for ss-room-node (the room-node talks to CoreIOT directly, not through this gateway).

The gateway logs in like a user (tenant account) and:
  - reads the room-node's recent events  (GET  /api/plugins/telemetry/DEVICE/{id}/values/timeseries)
  - sends it commands                     (POST /api/plugins/rpc/oneway/{id})
"""
import logging
import time

import requests

log = logging.getLogger("room")


class RoomClient:
    def __init__(self, host: str, username: str, password: str, device_id: str):
        self.base = f"https://{host}"
        self.credentials = {"username": username, "password": password}
        self.device_id = device_id
        self.headers = {}

    def _login(self):
        r = requests.post(f"{self.base}/api/auth/login", json=self.credentials, timeout=10)
        r.raise_for_status()
        self.headers = {"X-Authorization": f"Bearer {r.json()['token']}"}

    def _call(self, method: str, path: str, **kwargs) -> requests.Response:
        """One REST call; log in first if needed, and once more if the JWT expired (HTTP 401)."""
        if not self.headers:
            self._login()
        r = requests.request(method, self.base + path, headers=self.headers, timeout=10, **kwargs)
        if r.status_code == 401:
            self._login()
            r = requests.request(method, self.base + path, headers=self.headers, timeout=10, **kwargs)
        return r

    def events_since(self, keys: list[str], since_ms: int) -> list[tuple[int, str, object]]:
        """Every value of these keys stored after since_ms, oldest first: [(ts_ms, key, value), ...].
        Reading the HISTORY (not just the latest value) matters: a motion pulse true->false
        inside one polling period would otherwise be lost."""
        r = self._call("GET", f"/api/plugins/telemetry/DEVICE/{self.device_id}/values/timeseries", params={
            "keys": ",".join(keys), "startTs": since_ms, "endTs": int(time.time() * 1000) + 86_400_000,
            "limit": 100, "useStrictDataTypes": "true"})
        r.raise_for_status()
        rows = [(p["ts"], key, p["value"]) for key, points in r.json().items() for p in points]
        return sorted(rows, key=lambda row: row[0])

    def latest(self, keys: list[str]) -> dict:
        """Latest value of each key: {"temperature": 27.3, ...} (for the web UI)."""
        r = self._call("GET", f"/api/plugins/telemetry/DEVICE/{self.device_id}/values/timeseries",
                       params={"keys": ",".join(keys), "useStrictDataTypes": "true"})
        r.raise_for_status()
        return {key: points[0]["value"] for key, points in r.json().items() if points}

    def rpc(self, method: str, params: dict):
        """Fire-and-forget command to the room-node (one-way RPC)."""
        r = self._call("POST", f"/api/plugins/rpc/oneway/{self.device_id}",
                       json={"method": method, "params": params, "timeout": 5000})
        if r.status_code >= 400:
            log.warning("RPC %s -> room-node failed: HTTP %s %s", method, r.status_code, r.text[:120])
        else:
            log.info("RPC -> room-node: %s %s", method, params)

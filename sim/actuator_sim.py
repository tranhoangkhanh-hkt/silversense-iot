"""Actuator simulator: pretends to be bridge-node + actuator-node (relay board) until the hardware is ready.

It listens on TCP localhost:7000 and speaks EXACTLY the serial JSON-lines protocol of docs/contracts.md §6,
so the gateway (TRANSPORT=tcp:localhost:7000) cannot tell it from the real USB serial link.

Run:  python sim/actuator_sim.py
Console: 1 = press button 1 (ceiling fan), 2 = press button 2 (night light), status, quit
"""
import json
import socket
import threading
import time

PORT = 7000
HEARTBEAT_S = 30


class ActuatorSim:
    def __init__(self):
        self.state = {"ceiling_fan": False, "night_light": False}
        self.conn = None
        self.lock = threading.Lock()

    def send(self, msg: dict):
        """Write one JSON line to the gateway (if connected)."""
        with self.lock:
            if self.conn:
                self.conn.sendall((json.dumps(msg) + "\n").encode())
        print(f"[ -> gw] {msg}")

    def send_state(self, extra: dict | None = None):
        self.send({"dev": "actuator", "type": "telemetry", "data": {**self.state, **(extra or {})}})

    def handle_rpc(self, msg: dict):
        """Switch the 'relays' like the real firmware, then reply with the same id."""
        method, params = msg.get("method"), msg.get("params")
        # RuleChain sends {"on": true}; dashboard switch widgets send a bare true/false -> accept both
        on = bool(params.get("on")) if isinstance(params, dict) else bool(params)
        if method == "setCeilingFan":
            self.state["ceiling_fan"] = on
        elif method == "setNightLight":
            self.state["night_light"] = on
        elif method != "getState":
            self.send({"dev": "actuator", "type": "rpc_resp", "id": msg.get("id"),
                       "data": {"error": f"unknown method {method}"}})
            return
        print(f"[relay ] ceiling_fan={'ON' if self.state['ceiling_fan'] else 'off'}  "
              f"night_light={'ON' if self.state['night_light'] else 'off'}")
        self.send({"dev": "actuator", "type": "rpc_resp", "id": msg.get("id"), "data": dict(self.state)})
        self.send_state()

    def serve(self):
        """Accept the gateway, read its lines; when it leaves, wait for it to come back."""
        server = socket.create_server(("localhost", PORT))
        print(f"actuator sim listening on localhost:{PORT}, waiting for the gateway...")
        while True:
            conn, _ = server.accept()
            with self.lock:
                self.conn = conn
            print("[link  ] gateway connected")
            self.send({"dev": "bridge", "type": "log", "msg": "bridge sim ready"})
            self.send_state()
            buffer = b""
            try:
                while chunk := conn.recv(1024):
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        try:
                            msg = json.loads(line)
                            print(f"[gw -> ] {msg}")
                            if msg.get("type") == "rpc" and msg.get("dev") == "actuator":
                                self.handle_rpc(msg)
                        except Exception as e:   # one bad message must not kill the simulator
                            print(f"[error ] {e!r} while handling {line!r}")
            except OSError:
                pass
            with self.lock:
                self.conn = None
            print("[link  ] gateway disconnected")

    def heartbeat(self):
        """Real firmware reports its state periodically; so does the simulator."""
        while True:
            time.sleep(HEARTBEAT_S)
            self.send_state()

    def run(self):
        threading.Thread(target=self.serve, daemon=True).start()
        threading.Thread(target=self.heartbeat, daemon=True).start()
        try:
            while (cmd := input().strip().lower()) != "quit":
                if cmd in ("1", "2"):
                    key = "ceiling_fan" if cmd == "1" else "night_light"
                    self.state[key] = not self.state[key]
                    print(f"[button] {cmd} pressed -> {key}={'ON' if self.state[key] else 'off'}")
                    self.send_state({"button": int(cmd)})
                elif cmd == "status":
                    print(self.state)
                elif cmd:
                    print("commands: 1 | 2 | status | quit")
        except EOFError:                 # started without a console: keep serving
            threading.Event().wait()


if __name__ == "__main__":
    ActuatorSim().run()

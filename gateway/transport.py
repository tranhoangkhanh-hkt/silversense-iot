"""Line-based link between the gateway and the local devices (docs/contracts.md §6).

One JSON object per line, both directions. Two interchangeable implementations:
  serial:COM5         -> real bridge-node (or actuator-node plugged in directly = fallback)
  tcp:localhost:7000  -> sim/actuator_sim.py while there is no hardware
The rest of the gateway only calls read_line() / send_line(), so it never knows which one it uses.
"""
import socket

import serial  # pyserial


class SerialTransport:
    def __init__(self, port: str, baud: int = 115200):
        self.port = serial.Serial(port, baud, timeout=1)

    def read_line(self) -> str | None:
        """Return one line, or None if nothing arrived within 1 s."""
        raw = self.port.readline()
        return raw.decode("utf-8", "replace").strip() if raw else None

    def send_line(self, line: str):
        self.port.write((line + "\n").encode("utf-8"))

    def close(self):
        self.port.close()


class TcpTransport:
    def __init__(self, host: str, port: int):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.settimeout(1)
        self.buffer = b""

    def read_line(self) -> str | None:
        """TCP is a byte stream: collect bytes until a full line ('\\n') is there."""
        while b"\n" not in self.buffer:
            try:
                chunk = self.sock.recv(1024)
            except socket.timeout:
                return None
            if not chunk:
                raise ConnectionError("simulator closed the connection")
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        return line.decode("utf-8", "replace").strip()

    def send_line(self, line: str):
        self.sock.sendall((line + "\n").encode("utf-8"))

    def close(self):
        self.sock.close()


def open_transport(spec: str):
    """'serial:COM5' or 'tcp:localhost:7000' -> an object with read_line/send_line/close."""
    kind, _, target = spec.partition(":")
    if kind == "serial":
        return SerialTransport(target)
    if kind == "tcp":
        host, _, port = target.rpartition(":")
        return TcpTransport(host, int(port))
    raise ValueError(f"unknown TRANSPORT '{spec}' (use serial:COMx or tcp:host:port)")

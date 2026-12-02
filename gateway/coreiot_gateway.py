"""The gateway's side of CoreIOT: ThingsBoard **Gateway MQTT API** (T15).

The gateway logs in ONCE with the token of `ss-gateway` (a device with "Is gateway" ticked)
and then speaks on behalf of its child devices through the v1/gateway/* topics:
  v1/gateway/connect     {"device": name, "type": profile}   -> CoreIOT creates/marks the child online
  v1/gateway/disconnect  {"device": name}                    -> child shown offline
  v1/gateway/telemetry   {name: [{"ts": ms, "values": {...}}]}
  v1/gateway/rpc         in : {"device": name, "data": {"id", "method", "params"}}
                         out: {"device": name, "id": id, "data": {...}}
"""
import json
import logging
import threading
import time

import paho.mqtt.client as mqtt

log = logging.getLogger("coreiot")


class CoreIOTGateway:
    def __init__(self, host: str, port: int, token: str, on_device_rpc):
        self.host, self.port = host, port
        self.on_device_rpc = on_device_rpc          # callback(device_name, rpc_id, method, params)
        self.online = {}                            # child name -> device profile (type)
        self.ready = threading.Event()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ss-gateway")
        self.client.username_pw_set(token)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def start(self):
        """Connect to CoreIOT and keep the connection alive in a background thread."""
        self.client.connect(self.host, self.port, keepalive=60)
        self.client.loop_start()
        if not self.ready.wait(timeout=10):
            raise SystemExit("CoreIOT did not answer (port 1883 blocked? wrong GATEWAY_TOKEN?)")

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        """Subscribe to RPCs for children; after a reconnect, announce online children again."""
        if reason_code.is_failure:
            log.error("CoreIOT refused the gateway: %s", reason_code)
            return
        client.subscribe("v1/gateway/rpc", qos=1)
        for name, dev_type in self.online.items():
            self._publish("v1/gateway/connect", {"device": name, "type": dev_type})
        log.info("connected to CoreIOT as ss-gateway")
        self.ready.set()

    def _on_message(self, client, userdata, msg):
        """An RPC for one of our children arrived: hand it to the gateway logic."""
        if msg.topic != "v1/gateway/rpc":
            return
        payload = json.loads(msg.payload)
        data = payload.get("data", {})
        log.info("RPC from CoreIOT -> %s: %s %s", payload.get("device"), data.get("method"), data.get("params"))
        self.on_device_rpc(payload.get("device"), data.get("id"), data.get("method"), data.get("params"))

    # ---------------------------------------------------------------- what the gateway sends
    def connect_device(self, name: str, dev_type: str):
        """Tell CoreIOT this child is online (CoreIOT auto-creates it the first time)."""
        self.online[name] = dev_type
        self._publish("v1/gateway/connect", {"device": name, "type": dev_type})
        log.info("child online: %s (%s)", name, dev_type)

    def disconnect_device(self, name: str):
        if self.online.pop(name, None) is not None:
            self._publish("v1/gateway/disconnect", {"device": name})
            log.info("child offline: %s", name)

    def send_telemetry(self, name: str, values: dict):
        self._publish("v1/gateway/telemetry", {name: [{"ts": int(time.time() * 1000), "values": values}]})
        log.info("telemetry %s -> CoreIOT: %s", name, values)

    def reply_rpc(self, name: str, rpc_id, data: dict):
        """Answer an RPC; without this the dashboard widget / RuleChain waits until timeout."""
        self._publish("v1/gateway/rpc", {"device": name, "id": rpc_id, "data": data})
        log.info("RPC reply %s id=%s: %s", name, rpc_id, data)

    def _publish(self, topic: str, payload: dict):
        self.client.publish(topic, json.dumps(payload), qos=1)

    def stop(self):
        for name in list(self.online):
            self.disconnect_device(name)
        self.client.loop_stop()
        self.client.disconnect()

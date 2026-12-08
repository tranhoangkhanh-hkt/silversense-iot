"""Caregiver web UI + demo panel (K8, T10), served by the gateway itself: http://localhost:5000

  GET  /               the page (templates/index.html); it asks /api/status every 2 s
  GET  /api/status     room values, fan/light state, virtual time, today's routine
  POST /api/actuator   {"method": "setCeilingFan" | "setNightLight", "on": true}  -> local link, no Internet needed
  POST /api/demo       {"action": "speed", "value": 120} | {"action": "jump", "value": "06:55"} | {"action": "real"}
                       | {"action": "scenario", "value": "normal_morning"} | {"action": "stop_scenario"}
                       | {"action": "clear_alarms"} | {"action": "heat"} | {"action": "heat_reset"}
"""
import logging
import threading
import time

from flask import Flask, jsonify, render_template, request

log = logging.getLogger("web")

ROOM_KEYS = ["temperature", "humidity", "light", "motion", "bathroom_occupied", "bedside_fan"]
ACTUATOR_METHODS = {"setCeilingFan", "setNightLight"}


def create_app(gateway, service, room) -> Flask:
    app = Flask(__name__)
    cache = {"at": 0.0, "values": {}, "error": None}       # room values: ask CoreIOT at most every 3 s

    def room_values():
        if time.time() - cache["at"] > 3:
            cache["at"] = time.time()
            try:
                cache["values"], cache["error"] = room.latest(ROOM_KEYS), None
            except Exception as e:                          # no Internet: the page still works locally
                cache["error"] = f"CoreIOT unreachable ({type(e).__name__})"
        return cache["values"], cache["error"]

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        values, error = room_values()
        return jsonify({
            "room": values, "room_error": error,
            "actuator": {**gateway.state.get("actuator", {}), "online": gateway.link_up},
            **service.status(),
        })

    @app.post("/api/actuator")
    def actuator():
        body = request.get_json(silent=True) or {}
        if body.get("method") not in ACTUATOR_METHODS:
            return jsonify(error="unknown method"), 400
        if not gateway.send_local_rpc("actuator", body["method"], {"on": bool(body.get("on"))}):
            return jsonify(error="actuator offline"), 503
        return jsonify(ok=True)

    @app.post("/api/demo")
    def demo():
        body = request.get_json(silent=True) or {}
        action, value = body.get("action"), body.get("value")
        try:
            if action == "speed":
                result = service.on_rpc("setTimeScale", {"scale": float(value)})
            elif action == "jump":
                result = service.on_rpc("demoJump", {"hhmm": str(value)})
            elif action == "real":
                result = service.on_rpc("demoReal", {})
            elif action == "scenario":
                result = service.play_scenario(str(value))
                if "error" in result:
                    return jsonify(result), 400
            elif action == "stop_scenario":
                result = service.stop_scenario()
            elif action == "clear_alarms":
                cleared = service.clear_alarms()
                if cleared is None:
                    return jsonify(error="CoreIOT unreachable"), 502
                result = {"alarms_cleared": cleared}
            elif action in ("heat", "heat_reset"):
                result = heat_thresholds(action == "heat")
            else:
                return jsonify(error="unknown action"), 400
        except (TypeError, ValueError, LookupError) as e:   # "abc" as speed, "25:99" as time, no temperature...
            return jsonify(error=f"bad value: {e}"), 400
        except OSError as e:                                # requests errors (CoreIOT unreachable) are OSErrors
            return jsonify(error=f"CoreIOT unreachable ({type(e).__name__})"), 502
        return jsonify(result)

    def heat_thresholds(for_demo: bool) -> dict:
        """Heat scene: temp_warm / temp_hot = room temperature now + 1 / + 2 C, so holding the DHT20 in
        a hand crosses them within a minute. heat_reset puts the normal values (30 / 33) back."""
        if for_demo:
            temperature = room.latest(["temperature"])["temperature"]
            values = {"temp_warm": round(temperature + 1, 1), "temp_hot": round(temperature + 2, 1)}
        else:
            values = {"temp_warm": 30, "temp_hot": 33}
        room.set_shared(values)
        log.info("heat thresholds -> %s", values)
        return values

    return app


def start_web(gateway, service, room, host: str, port: int):
    """Run Flask in a background thread next to the gateway loop."""
    app = create_app(gateway, service, room)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)   # hide one log line per page refresh
    threading.Thread(target=lambda: app.run(host=host, port=port, threaded=True, use_reloader=False),
                     daemon=True, name="web").start()
    log.info("web UI on http://%s:%d", "localhost" if host in ("127.0.0.1", "0.0.0.0") else host, port)

// actuator_logic.h — xử lý trạng thái relay và giao thức JSON RPC (docs/contracts.md §5, §6)
#pragma once

#include <ArduinoJson.h>
#include <string.h>

struct ActuatorState {
    bool ceiling_fan = false; // CH1
    bool night_light = false; // CH2
    bool ch3 = false;         // CH3 (dự phòng)
    bool ch4 = false;         // CH4 (dự phòng)

    bool getChannel(int ch) const {
        switch (ch) {
            case 1: return ceiling_fan;
            case 2: return night_light;
            case 3: return ch3;
            case 4: return ch4;
            default: return false;
        }
    }

    bool toggleChannel(int ch) {
        switch (ch) {
            case 1: ceiling_fan = !ceiling_fan; return true;
            case 2: night_light = !night_light; return true;
            case 3: ch3 = !ch3; return true;
            case 4: ch4 = !ch4; return true;
            default: return false;
        }
    }
};

struct RpcProcessResult {
    bool valid_rpc = false;
    bool state_changed = false;
    char response_json[220] = {0};
};

// Parse {"on": true} (RuleChain) hoặc giá trị trần true/false/1/0 (widget dashboard)
inline bool parseBoolParam(JsonVariantConst params, bool current_val) {
    if (params.is<JsonObjectConst>()) {
        JsonVariantConst on_val = params["on"];
        if (!on_val.isNull()) {
            return on_val.as<bool>();
        }
        return current_val;
    }
    if (params.is<bool>()) {
        return params.as<bool>();
    }
    if (params.is<int>()) {
        return params.as<int>() != 0;
    }
    return current_val;
}

inline void buildTelemetryJson(const ActuatorState &state, int button_pressed, char *out, size_t out_size) {
    JsonDocument doc;
    doc["dev"] = "actuator";
    doc["type"] = "telemetry";
    JsonObject data = doc["data"].to<JsonObject>();
    data["ceiling_fan"] = state.ceiling_fan;
    data["night_light"] = state.night_light;
    if (button_pressed >= 1 && button_pressed <= 4) {
        data["button"] = button_pressed;
    }
    serializeJson(doc, out, out_size);
}

inline RpcProcessResult processIncomingJson(const char *line, ActuatorState &state) {
    RpcProcessResult res;
    if (!line || line[0] == '\0') {
        return res;
    }

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, line);
    if (err || !doc.is<JsonObject>()) {
        return res;
    }

    const char *dev = doc["dev"] | "";
    const char *type = doc["type"] | "";
    if (strcmp(dev, "actuator") != 0 || strcmp(type, "rpc") != 0) {
        return res;
    }

    const char *method = doc["method"] | "";
    if (method[0] == '\0') {
        return res;
    }

    res.valid_rpc = true;
    JsonVariantConst id_var = doc["id"];
    JsonVariantConst params = doc["params"];

    JsonDocument resp;
    resp["dev"] = "actuator";
    resp["type"] = "rpc_resp";
    if (!id_var.isNull()) {
        resp["id"].set(id_var);
    } else {
        resp["id"] = 0;
    }
    JsonObject data = resp["data"].to<JsonObject>();

    if (strcmp(method, "setCeilingFan") == 0) {
        bool next_val = parseBoolParam(params, state.ceiling_fan);
        res.state_changed = (next_val != state.ceiling_fan);
        state.ceiling_fan = next_val;
        data["ceiling_fan"] = state.ceiling_fan;
    } else if (strcmp(method, "setNightLight") == 0) {
        bool next_val = parseBoolParam(params, state.night_light);
        res.state_changed = (next_val != state.night_light);
        state.night_light = next_val;
        data["night_light"] = state.night_light;
    } else if (strcmp(method, "getState") == 0) {
        data["ceiling_fan"] = state.ceiling_fan;
        data["night_light"] = state.night_light;
    } else {
        char err_msg[64];
        snprintf(err_msg, sizeof(err_msg), "unknown method %s", method);
        data["error"] = err_msg;
    }

    serializeJson(resp, res.response_json, sizeof(res.response_json));
    return res;
}

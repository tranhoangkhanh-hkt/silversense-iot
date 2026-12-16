# SilverSense

[![CI](https://github.com/tranhoangkhanh-hkt/silversense-iot/actions/workflows/ci.yml/badge.svg)](https://github.com/tranhoangkhanh-hkt/silversense-iot/actions/workflows/ci.yml)

**An IoT system using ambient sensors to support older adults living alone**
Course project, Internet of Things, HCMUT, Semester 261.

The YoloUNO room node publishes sensor readings to CoreIOT. The Python gateway connects CoreIOT to the actuator through a USB serial bridge and ESP-NOW. The system provides a caregiver dashboard, local relay control and Telegram alerts.

## Start here

| Who | Read |
|---|---|
| New team member / firmware | [docs/HANDOVER.md](docs/HANDOVER.md) → [docs/contracts.md](docs/contracts.md) → [docs/hardware.md](docs/hardware.md) |
| Plan and task status | [docs/PLAN.md](docs/PLAN.md) |
| How each part works (oral exam notes) | [docs/learn/](docs/learn/) |
| Install, configure and run the system | [Report Chapter 6](report/chapters/ch6_user_guide.tex) |
| Test scenarios and results | [Report Chapter 4](report/chapters/ch4_testing.tex) |

## Implementation and evidence

| Part | Implementation and validation |
|---|---|
| CoreIOT and Telegram (T11–T13, N01) | Dashboard commands, automation rules, alerts and the assistant are shown in the demo. |
| Python gateway (T08, T10, T15) | Integrates CoreIOT with the actuator, serves the caregiver interface and runs the scripted morning scenarios. |
| Routine anomaly detector (T09) | Evaluated on 30 labelled synthetic days. See the [confusion matrix and scores](ai/results/metrics.md). |
| Firmware (T06, T07, T14) | The room, bridge and actuator nodes were integrated in the lab. The demo includes local relay control and the OTA update from version 1.0 to 1.1. |
| Validation | CI runs gateway tests and firmware builds. Chapter 4 reports the measured timings; the raw timestamps are in [timing-evidence.md](docs/lab/timing-evidence.md). |

[Full demo video (10:27)](https://drive.google.com/file/d/1uN_J0CmuuTJr68BhYlEXMDURQmIvdVKz/view) · [Video chapters and timestamps](report/backmatter/appendix.tex#L129)

## Run the system

Use Python 3.12 for the gateway and PlatformIO for the firmware. Run the commands from the repository root.

1. Install the Python dependencies.

   ~~~powershell
   python -m pip install -r gateway/requirements.txt
   ~~~

2. Copy the sample settings listed under [Secrets](#secrets). In CoreIOT, create the room device and the gateway device with the gateway flag enabled. Use Chapter 6 to configure the device profiles, rule chains, dashboard and Telegram. For hardware, configure the bridge's serial port in `gateway/.env` (for example, `TRANSPORT=serial:COM17`) and set the ESP-NOW peer MAC addresses in the firmware.

3. Flash each board, replacing the example COM ports with the ports shown on your computer.

   ~~~powershell
   pio run -d firmware/room-node -e yolo_uno -t upload --upload-port COM18
   pio run -d firmware/actuator-node -e esp32c3 -t upload --upload-port COM19
   pio run -d firmware/bridge-node -e esp32c6 -t upload --upload-port COM17
   ~~~

4. Power the nodes, connect the bridge by USB and start the gateway with `python gateway/main.py`. Open the caregiver interface at [http://127.0.0.1:5000](http://127.0.0.1:5000) and check `ss-room-node` in CoreIOT Latest Telemetry.

**With simulators.** Keep the CoreIOT configuration, set `TRANSPORT=tcp:localhost:7000` and start `python sim/actuator_sim.py`, `python sim/room_node_sim.py` and `python gateway/main.py` in separate terminals. The room simulator needs `ROOM_NODE_TOKEN`. Disconnect the corresponding physical room node before simulating with the same device token.

**Run the gateway tests.** Use `python -m pytest gateway -q`. The unit tests exercise the gateway without the boards.

## Repository structure

```
silversense-iot/
├── firmware/
│   ├── room-node/       # YoloUNO (ESP32-S3): sensors, LCD, servo, fan, OTA — direct MQTT to CoreIOT
│   ├── actuator-node/   # YD-ESP32-C3: relays, buttons, local web server, ESP-NOW
│   ├── bridge-node/     # QSZNTEC: ESP-NOW <-> USB serial bridge
│   └── lab-tests/       # smoke tests: I2C scanner, GPIO finder, IR dump, relay test
├── gateway/             # Python IoT gateway (PC): CoreIOT Gateway API, scheduler, AI, web UI
├── sim/                 # Python device simulators (develop without hardware)
├── ai/                  # synthetic data generator, anomaly model evaluation
├── coreiot/             # exported dashboard and RuleChain JSON
├── docs/                # contracts, plan, lab checklist, learning notes
└── report/              # report sources and figures
```

## Secrets

Never commit real tokens or passwords. Copy each `*.example` file and fill in your own values:

- `firmware/room-node/include/secrets.example.h` → `secrets.h`
- `firmware/actuator-node/include/secrets.example.h` → `secrets.h`
- `gateway/.env.example` → `gateway/.env`

## Team

| Member | Student ID | Role |
|---|---|---|
| Trần Hoàng Khánh | 2352533 | Cloud, Gateway, AI, DevOps |
| Võ Quang Huy | 2352416 | Room-node, OTA, shared report |
| Trần Thanh Như Ý | 2353370 | Actuator-node, bridge-node, shared report, video |

## Acknowledgements

Parts of the firmware are based on the course sample projects
[nhanksd85/YoloUNO_PlatformIO](https://github.com/nhanksd85/YoloUNO_PlatformIO); reused parts are marked in the source and in the report.

# SilverSense

[![CI](https://github.com/tranhoangkhanh-hkt/silversense-iot/actions/workflows/ci.yml/badge.svg)](https://github.com/tranhoangkhanh-hkt/silversense-iot/actions/workflows/ci.yml)

**A Privacy-First IoT System for Monitoring and Assisting Elderly People Living Alone**
Course project, Internet of Things, HCMUT, Semester 261.

> Work in progress. Full installation guide will match Chapter 6 of the report.

## Start here

| Who | Read |
|---|---|
| New team member / firmware | [docs/HANDOVER.md](docs/HANDOVER.md) → [docs/contracts.md](docs/contracts.md) → [docs/hardware.md](docs/hardware.md) |
| Plan and task status | [docs/PLAN.md](docs/PLAN.md) |
| How each part works (oral exam notes) | [docs/learn/](docs/learn/) |

## Status (3 Dec 2026)

| Part | State |
|---|---|
| CoreIOT: devices, dashboard, rule chains, alarms, Telegram (T11–T13) | Done, tested with simulators |
| Python gateway: Gateway API, scheduler + virtual clock, web UI (T08, T10, T15) | Done, tested with simulators |
| AI routine anomaly detection (T09), LLM Telegram assistant (N01) | Done |
| CI: tests, firmware builds, secret scanning | Done |
| Firmware: room-node, actuator-node, bridge-node, OTA (T06, T07, T14) | Not started |
| Lab bring-up, measurements, report, video | Not started |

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

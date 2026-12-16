# Timing evidence for Chapter 4 (Table "Timing observations and targets")

The intervals below were read on 17 December 2026 from records that CoreIOT kept of the lab sessions, and from
the uncut phone recordings of 8 December. Nothing was measured again and nothing was estimated from memory.
All times are UTC+7.

## Sources and clocks

| Source | What it gives | Clock |
|---|---|---|
| CoreIOT audit log, `RPC_CALL` | When the server handled a dashboard command | Server |
| CoreIOT time series of `ss-room-node` | When the server received a sensor sample or `sos`; `fw_state`, `target_fw_version` | Server |
| CoreIOT time series of `ss-actuator-node` | When the gateway received the relay state from the actuator | Gateway laptop |
| Uncut phone recordings (60 frames/s) | Relay LED and Telegram message in one picture | Position in the clip |

**Laptop against server.** The scheduler sends `setClock` with the laptop time, and the audit log stores the server
time of the same command. Over the 176 commands of 8 December the two clocks agree within about 0.2 s, so every
interval that uses both clocks carries an uncertainty of ±0.2 s.

## Row 3. Dashboard command to relay, through CoreIOT (8 December)

| Server handled the command | Command | Relay state back at the gateway | Interval |
|---|---|---|---|
| 12:09:23.050 | `setCeilingFan true` | 12:09:23.662 | 612 ms |
| 12:09:25.063 | `setNightLight true` | 12:09:25.659 | 596 ms |
| 12:09:27.145 | `setCeilingFan false` | 12:09:27.750 | 605 ms |
| 12:09:29.252 | `setNightLight false` | 12:09:29.858 | 606 ms |

Mean 605 ms. The browser's own request to the server is not included.
Left out: 11:26 and 14:31, when the bridge or the actuator was switched off and no relay answered.

## Row 4. First sample above `temp_hot` to relay CH1 (8 December)

| Sample received, alarm raised | Sample | Relay state back at the gateway | Interval |
|---|---|---|---|
| 12:21:05.746 | 32.08 °C | 12:21:06.421 | 675 ms |
| 12:26:35.587 | 30.69 °C | 12:26:36.307 | 720 ms |
| 12:29:55.621 | 30.66 °C | 12:29:56.347 | 726 ms |

Mean 707 ms. The room node samples every 10 s, so a real crossing can wait up to 10 s more.
Left out: alarms of 5 and 7 December where the relay was already on or the gateway was not running, and two runs
that used the simulators.

## Row 5. SOS to Telegram (8 December)

| Event received by CoreIOT | Recording | Telegram message on the phone | Interval |
|---|---|---|---|
| 13:06:45.764 | `S06_T13_sos_phone` (uncut), event at 15.4 s | 16.0 s | 0.6 s (±0.2 s) |

- Alignment of the clip: *Clear* at 13:07:04.685 is seen at 34.3 s and *Acknowledge* at 13:07:09.000 at 38.7 s.
  Both give the same start time within 0.1 s.
- The thumb covers button C from 3.75 s to 13 s, so the press that reached the receiver cannot be identified. The
  interval from the **press** to the message is therefore only known to lie between 2.6 s and 12.3 s.
- Delivery: CoreIOT has SOS events at 13:02:00, 13:02:03, 13:02:08, 13:02:10, 13:04:48 and two at 13:06:45.
  The chat (`figures/fig_20_sos_telegram.jpg`) holds seven messages, stamped 13:02 (four), 13:04 (one) and 13:06 (two).

## Row 6. First sample above `temp_hot` to Telegram (8 December, 12:29)

Relay LED CH1 lights at 59.4 s of the uncut clip, the Telegram message appears at 59.7 s. With the 726 ms of row 4:
0.73 + 0.3 = about 1.0 s.

## Row 7. OTA from 1.0 to 1.1

| Step | 5 December | 8 December |
|---|---|---|
| Package assigned (`QUEUED`) | 17:29:00.306 | 13:56:41.386 |
| `DOWNLOADING` | 17:29:27.576 | 13:57:03.772 |
| `DOWNLOADED` | 17:32:33.752 | 13:59:16.610 |
| `UPDATED`, version 1.1 reported | 17:32:45.036 | 13:59:23.339 |
| **Total** | **224.7 s** | **162.0 s** |
| of which download | 186.2 s | 132.8 s |

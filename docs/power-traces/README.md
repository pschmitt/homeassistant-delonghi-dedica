# Coffee machine power traces

High-resolution (1 Hz) power traces of the espresso machine, captured to
**redesign the `coffee_cycle` Home Assistant integration**, whose classifier was
counting heat-ups as brews and discarding real brews (see _Why_ below).

Captured **2026-06-19**. Device: `shelly-coffee-machine` / `#SLY-0003`
(Shelly Plus 1PM Gen2, `10.5.1.63`). Machine: **De'Longhi Dedica** (thermoblock,
~1300 W) — heats fast, so heat-ups are short/choppy and peak power & energy do
*not* discriminate; the power **shape** does.

## How the data is captured

The default Shelly integration only pushes power on-change (~6 s, change-only),
which aliases the thermostatic ~1400 W heater into garbage. Instead, an on-device
JS script samples `apower` and publishes it over MQTT, bypassing the throttle:

- **Ansible role** `shelly_power_logger` in `~/devel/private/pschmitt/ansible-stuff.git`
  (template `power-logger.js.j2`, wired into `shelly-setup.yaml`, enabled in
  `host_vars/shelly-coffee-machine.yaml`). Install/remove = `shelly_power_logger_enable`.
- Publishes JSON to MQTT topic **`shellies/coffee-machine/power`** (broker `10.5.1.1:1883`).
- **Sampling = 1000 ms.** The ADE7953 metering chip refreshes `apower` only ~1×/s —
  measured: 250 ms sampling returned every value 4×. 1 Hz is the hardware ceiling.

Payload per sample: `{"seq":N,"ts":<unix s>,"w":<W>,"v":<V>,"i":<A>,"e":<Wh total>}`.
Use `seq` for ordering; the MQTT receive timestamp gives fine timing.

> Note: the Shelly `*_temperature` sensor is the device's own chip temp (~59 °C),
> **not** boiler temp — useless for detection.

## Trace files

Each file: `{device, sample_ms, note, phases:[{label,start,end}], samples:[...]}`.
`phases` carry the ground-truth labels (from live narration while pulling shots).

| file | contents |
| --- | --- |
| `2026-06-19T2105_heatup+brew.json` | a "heat-up" (SUSPECT — brew-like choppiness, probably not a clean cold start) + a brew + a 46 W ready-hold |
| `2026-06-19T2114_two_single_shots.json` | two single shots ~5 s apart (**merged** by current detector) |
| `2026-06-19T2119_2single+double.json` | two single shots ~14 s apart (clean, no merge) |
| `2026-06-19T2127_double.json` | one double shot |
| `2026-06-19T2136_steam+flush.json` | steam pre-heat → steam → cooling flush |
| `2026-06-19T2142_steam+flush_2.json` | steam routine, round 2 (reproduces round 1) |
| `2026-06-19T2354_cold_heatup.json` | **clean cold start**: ~15 s solid 1355 W plateau + PID maintenance tail |

Totals: **7 brews**, **2× steam pre-heat**, **2× steam**, **2× flush**, 1 clean cold
heat-up (+ 1 early ambiguous one). All 8 distinct cycle types classify correctly.

## What we learned

**The old 30–300 W "extraction signature band" is wrong for this machine.** Pump and
heater run together, so brew power lands 389–1410 W (never in-band → no signature),
while a heat-up's heater switch-off transients alias *into* the band (fake signature).
That's why classification was inverted.

**Average power, idle fraction, and volatility (CV) all FAIL** to separate brew from
heating, because a brew on an already-hot machine fires the heater hard (~650–750 W
avg) and looks heater-dominated.

**What works — three cheap features with clean margins (10/10 on this dataset):**

1. **Max power** isolates the **flush / hot-water**: flat **~35 W** (pump only, heater
   off) vs everything else >1370 W. Rule: `max < ~400 W` → not a brew.
2. **Longest continuous run > 1 kW** is the **decisive** heat/steam signal: a
   pump-chopped brew physically can't hold >1 kW past ~3 s, while heat-ups/steam
   hold it 6–15 s. This alone settles heat/steam vs brew — do **not** also gate on
   low transitions: a cold heat-up's PID maintenance tail adds a few crossings
   (the cold start had exactly 4, which originally tipped it into "brew" — bug fixed).
3. **High↔low transition count** (+ % time < 100 W) confirms a **brew**: the pump
   repeatedly crashes power to ~0 between strokes → **≥4–5** crossings + a ~1400 W peak.

Per-class fingerprint observed:

| class | max W | % time <100 W | high↔low transitions | longest >1 kW run |
| --- | --- | --- | --- | --- |
| brew | ~1410 | 9–56 % | 5–18 | 2–3 s |
| **cold heat-up** | ~1360 | low | ~4 (PID tail) | **~15 s** |
| steam pre-heat | ~1375 | 0 % | 1 | 10–12 s |
| steam (active) | ~1380 | 0 % | 1 | 3–10 s |
| flush / hot water | ~50 | 100 % | 0 | 0 |

## Status / open items

- ✅ **Clean cold heat-up captured** (`…2354_cold_heatup.json`) — ~15 s solid plateau,
  confirmed the sustained-plateau model and fixed a boundary bug. All 8 cycle types
  now classify correctly (12/12 brew-vs-not on these traces).
- ✅ Classifier rewritten (`profile.py`/`tracker.py`), tunables in `parameters.yaml`,
  integration committed/pushed, and **live** on the 1 Hz `sensor.coffee_cycle_power`.
- ⏳ **Back-to-back merge:** shots ~5 s apart can still merge. `idle_confirm_seconds`
  lowered to 6 (from 25), but ~5 s gaps remain borderline — needs per-stroke awareness.
- ⏳ **Durable capture+labeling:** traces here were logged ad-hoc via `mosquitto_sub`
  on the workstation (dies on sleep). A persistent MQTT→JSONL logger would be better.
- **Steam is user-controlled / unbounded** — cannot be bounded by duration.

Integration source: `/mnt/hass/custom_components-local/homeassistant-coffee-cycle`.
Tunable thresholds live in `custom_components/coffee_cycle/parameters.yaml` (edit +
restart HA to retune the curves — no code changes needed).

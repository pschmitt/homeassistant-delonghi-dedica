# Home Assistant De'Longhi Dedica

[![Open this integration in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=pschmitt&repository=homeassistant-delonghi-dedica&category=integration)

Detects coffee-machine cycles — **brew** vs **heat-up / steam** vs **flush / hot
water** — from a single power sensor. Built and tuned for a **De'Longhi Dedica**
(thermoblock, ~1300 W), where brewing, steaming, warm-up and reheat pulses all
look heater-dominated and overlap.

It is designed to be fed a **high-rate (≈1 Hz) power feed** (e.g. a Shelly
publishing `apower` over MQTT); the default throttled, change-only power push
from most plugs is too coarse to resolve the cycle shape.

It also detects the **coffee grinder** as a separate device — and that part needs
none of the fancy hardware below (see [Grinder](#coffee-grinder)).

## Installation

For Home Assistant 2026.11 and later, use the Marketplace badge to add this
repository as a custom repository and install the integration. For older
versions, add `https://github.com/pschmitt/homeassistant-delonghi-dedica` to
HACS as an **Integration**, install it, and restart Home Assistant.

## Supported devices

Built for and tested with this specific De'Longhi pairing:

| | Device | Role |
| --- | --- | --- |
| <img src="docs/images/dedica-ec685m.png" width="240" alt="De'Longhi Dedica Style EC 685.M"> | **De'Longhi Dedica Style EC 685.M** espresso machine — [product page](https://www.delonghi.com/de-de/produkte/kaffee/kaffeemaschinen/espressomaschinen/dedica-style-ec-685m-0132106138) | Cycle detector: brew / steam / heating-up / flush. Thermoblock, ~1300 W. |
| <img src="docs/images/grinder-kg520m.png" width="240" alt="De'Longhi Dedica KG520.M grinder"> | **De'Longhi Dedica KG520.M** coffee grinder — [product page](https://www.delonghi.com/de-de/kg520-m-dedica-elektrische-kaffeemuehle/p/KG520.M) | Grinder device: grind run detection. |

**Power meter (espresso machine):** developed on a **Shelly 2PM Gen4** (`S2PMG4`),
wired inline. A coherent 2-channel meter like this is **required** for the espresso
machine — a **Shelly Plus 1PM / 1PM (Mini) will NOT work**. See
[Hardware requirements](#hardware-requirements) for exactly which Shelly models do
and don't work, and why. (The grinder has no such requirement.)

Other De'Longhi Dedica / thermoblock espresso machines (and similar grinders) will
most likely work too, but are **untested** — the thresholds in
[`parameters.yaml`](custom_components/delonghi_dedica/parameters.yaml) can be
retuned for your unit.

## Hardware requirements

> **These requirements are for the espresso machine only.** The grinder works with
> any ordinary power sensor — see [Grinder](#coffee-grinder).

Separating a **brew from steam** is the hard part: on a warm machine both fire the
heater hard, so power level/energy alone can't tell them apart. The tell is the
**vibratory pump**, which only runs while water is dispensed and shows up as a low
(~40 W) floor with a distinct **power factor** (~0.6, inductive) in the heater-off
gaps. Detecting it needs:

- **A coherent power meter wired inline on the machine** — one whose per-sample
  `apower`, `current`, `voltage` and `pf` agree (`w ≈ v·i·pf`). That coherence is
  what makes the pump resolvable.
  - ✅ **Works (tested):** **Shelly 2PM Gen4** (model `S2PMG4`) — the meter this
    was developed on. **Shelly Plus 2PM** (`SNSW-102P16EU`) is also verified
    coherent. Both are 2-channel with a relay, so one device meters the machine on
    one channel and the grinder on the other.
  - ❌ **Does NOT work:** the single-channel **Shelly Plus 1PM** (Gen2) and
    **Shelly 1PM Mini Gen4** — they refresh `w` and `i` independently, so the
    per-sample power factor is meaningless and the pump cannot be detected. A
    plain/older Shelly **1PM** is likewise unusable for brew-vs-steam. (They'll
    still load the integration, but only via the degraded fallback below.)
- **A ≈1 Hz feed.** The default change-only MQTT push (~6 s during a brew) aliases
  the chopping heater; you need roughly per-second samples (the on-device script
  below). 1 Hz is the meter's practical ceiling and is enough.

With a coarse or incoherent meter the integration still runs, but the pump-based
separation degrades to a power-shape/warm-cold heuristic (warm steam may read as a
brew).

## Setup (espresso machine)

1. **Wire** the machine through a coherent 2PM channel (e.g. `switch:0`).
2. **Enable MQTT** on the Shelly (Settings → MQTT), pointing at the broker Home
   Assistant uses.
3. **Install the on-device logger:** copy [`docs/shelly-power-logger.js`](docs/shelly-power-logger.js)
   into the Shelly (Settings → Scripts → Add), edit the `USER CONFIG` block
   (topic + `switch:N`), Save, Start, and enable *Run on boot*. It publishes
   `{seq,ts,w,v,i,e,pf,f}` to your topic at 1 Hz.
4. **Add the MQTT sensors** in Home Assistant (e.g. a package under `config.d/`):

   ```yaml
   mqtt:
     sensor:
       - name: "Coffee machine power"
         unique_id: coffee_machine_power_hires
         state_topic: "shellies/coffee-machine/power"
         value_template: "{{ value_json.w }}"
         unit_of_measurement: "W"
         device_class: power
         state_class: measurement
         expire_after: 30
         # current/voltage/pf/frequency as attributes -> the detector reads them
         # to find the inductive pump (the brew-vs-steam signal).
         json_attributes_topic: "shellies/coffee-machine/power"
         json_attributes_template: >-
           {{ {'current': value_json.i, 'voltage': value_json.v,
               'pf': value_json.pf, 'frequency': value_json.f} | tojson }}
       - name: "Coffee machine energy"
         unique_id: coffee_machine_energy_total
         state_topic: "shellies/coffee-machine/power"
         value_template: "{{ (value_json.e | float / 1000) | round(6) }}"
         unit_of_measurement: "kWh"
         device_class: energy
         state_class: total_increasing
   ```

5. **Add the integration** (Settings → Devices & Services → Add → De'Longhi Dedica)
   and point its **power sensor** at the MQTT power sensor above (and the **energy
   sensor** at the energy one).

## Detection model

A cycle is classified into **brew**, **steam**, **heating_up**, **flush**, or
**ignored** (`event.<...>_cycle` fires `started` → `brewing` → the final type; a
`reason` attribute explains every verdict). The logic, in order:

1. **Heater never engaged** (low peak power) → pump running = **flush**; no pump =
   ignored.
2. **Pump floor** (the primary signal): the inductive pump's low-power, low-pf
   floor in the heater-off gaps means water was dispensed → **brew**. Counted as
   seconds in the pump band and, more robustly, **pump "chops"** (a heater-off gap
   holding pump floor that's flanked by heater on both sides — a real mid-cycle
   stroke). A saturated double's pre-infusion pump is recovered by replaying the
   pre-roll at cycle start. Only the pump signature counts (gated on current + pf),
   so a cold heat-up's heater ramp transients don't fake a brew.
3. **No pump** → heater-only: a **cold** machine (long idle) is **heating_up**; a
   **warm** machine is **steam**.

Because the pump is positively identifiable, a brew is confirmed **mid-cycle** (it
doesn't wait for the cycle to end). Steam/heat-up have no early signal — they are
decided by the *absence* of pump, i.e. at the end.

All thresholds live in [`parameters.yaml`](custom_components/delonghi_dedica/parameters.yaml)
— edit and restart Home Assistant to retune without touching code.

## Water estimates and descaling

Three sensors expose **Estimated water used** (cumulative), **Last estimated
water use**, and **Estimated tank remaining**, in mL. Press **Tank refilled**
after filling to MAX. Remaining water stays unknown until the first confirmed
refill; partial top-ups cannot be inferred. Accounting survives HA restarts and
is independent of resetting the coffee counters. Values update after each cycle.

**Water low** (problem binary sensor) turns on when the estimated tank level is
at or below **Low water threshold** (default 150 mL, a few shots).

These are rough estimates from power-classified cycles, not measured flow. The
starting calibration in `parameters.yaml` is a 1000 mL tank (MAX line), 1.55 mL/s for
brewing (calibrated 2026-10-24 against a measured 772 mL tank depletion), 6 mL/s for
pump-only flushing, and 0.5 mL/s for steaming. The brew rate and low-water threshold
are also **number** entities (configuration category) that override `parameters.yaml`
at runtime and survive restarts: to recalibrate, measure what is left before a refill
and scale **Brew water rate** by `actual used / estimated used`. Brew and steam use cycle
duration minus the idle-confirmation tail. Flush uses observed pump-floor time,
which misses pumping hidden by the heater. Heat-up and ignored cycles add zero.
Coffee absorption, pre-infusion, steam preparation, missed cycles and power-feed
outages cause drift. Adjust the other rates against actual tank depletion, then
restart Home Assistant. No historical usage is backfilled. A long pumped hot-water cycle
uses the flush rate; the estimate is especially uncertain during descaling.

**Descaling suspected** is an experimental binary sensor: at least eight pump
bursts separated by >5 seconds, spanning at least three minutes, with at least
30 seconds of observed pumping in a rolling 15-minute window. It needs coherent
current/PF attributes. It clears after three minutes without observed pumping.
Repeated flushing can produce the same pattern. It does not confirm completion,
reset maintenance reminders, or change coffee classification/counters.

For the upcoming descale, turn **Descaling recording** on immediately before
starting, and off once the entire program including rinsing has finished. This
saves a manually labelled full-session trace under
`/config/delonghi_dedica_traces/descaling/`, including pauses across individual
cycles. Recording is capped at the most recent 7200 samples (about two hours at
1 Hz); the newest 20 files are retained. The switch starts off after a restart;
finish recording before restarting HA. With **Debug recording** enabled,
automatically suspected sessions also save a trace when the suspicion clears.
The first labelled run can be used to tune the detector against the real machine.

## Predicting the next descaling warning

DeLonghi's [descaling FAQ](https://www.delonghi.com/en-us/faqs/Descale-Light-is-always-flashing-or-not-turning-off/a/570261)
relates the warning to water use and the selected water hardness. The EC685
instructions describe an operating interval adjusted by hardness. The official
sources checked do not publish a volume/count threshold or identify exactly
what the firmware accumulates (flow pulses, pump runtime or dispensing counts).
The manual's separate 200-coffee spout-cleaning interval is not a descaling
threshold. We therefore do not assume a factory number of coffees or litres.

Press **Descaling completed** after the full program including rinsing finishes.
It records the completion time and resets independent counters for brews,
estimated water, and observed pump time since maintenance. Ordinary coffee-counter
resets and tank refills do not reset maintenance. Maintenance state and the last
12 learned intervals persist via the Active entity's restore attributes. While
**Descaling recording** is on, water/pump/brew maintenance counters pause so the
cleaning program does not consume the next interval's budget. Confirm completion
separately after stopping recording; a power-pattern suspicion never resets it.

When the machine's orange warning next appears, press **Descale warning seen**
as soon as practical. The first press in each interval captures its usage budget;
repeated presses do not add samples. Forecasts remain unknown until there is a
valid observed interval. Afterwards **Estimated brews until descale warning**
uses the median observed brew budget; **Estimated next descale warning** uses
the median estimated-water budget and the current interval's water use per day,
waiting at least seven days to estimate that rate. These predict the reported
LED warning, not measured limescale, and one learned interval is a weak estimate.
Usage continues accumulating between the warning and completed maintenance,
but that delay does not increase the learned budget.

**Observed pump time since descaling** counts only coherent heater-off pump
samples with intervals at most five seconds. It is a partial observation, not
full pump runtime. Its `pump_tracking_started_at` attribute identifies when
collection actually began. Estimated water and detected coffees remain subject
to classifier errors, feed outages and calibration drift.

An optional `/config/delonghi_dedica_maintenance_baselines.json` seeds a confirmed
completion recorded before this version loads. It is a map keyed by config entry
ID; each record has `last_descaled_at` (timezone-aware ISO timestamp),
`total_brews_baseline`, `water_used_baseline_ml`, `water_source`, and
`hardness_setting`. It is only used when there is no restored completion.
Differences in existing cumulative counters recover brew/water usage while a
restart is postponed; pump history cannot be recovered that way. Counter resets
during this pending period can make the recovered usage incomplete. Subsequent
completion markers use the button, not the seed file. The seed stores the user's
reported facts; no hardness value is inferred from their location or water type.

Learning applies only to unchanged water and machine settings. If hardness,
water treatment or flow calibration changes, previous budgets may no longer
apply. The history keeps source/setting labels and only uses matching intervals;
currently these labels are set by the optional baseline file on first setup
(defaults: unknown). Do not change a machine setting just to move its warning.

## Coffee grinder

The grinder is detected as a **separate device** ("Coffee Grinder") and needs
**none** of the espresso-machine hardware above — no coherent meter, no 1 Hz MQTT
feed, no on-device script. A grind is just a clean block of power (~130 W) with
nothing in between, so plain threshold detection on an **ordinary power sensor**
(even the throttled, change-only one from the Shelly integration) is enough.

Point `grinder_power_sensor` at the grinder's power sensor (defaults to
`sensor.kitchen_coffee_grinder_power`, i.e. the other channel of the same Shelly).
It exposes `binary_sensor.<...>_grinding` plus `last_grind` (timestamp),
`last_duration`, `last_energy`, `grinds_today`, and `total_grinds`. **Grind
duration is recorded for info only and never gates detection** — it's configurable
on the grinder itself. Grinder thresholds (`grind_start_w`, `grind_idle_w`, …) are
also in `parameters.yaml`.

### Bean estimate

Beans ground are estimated as grind duration × **Grind rate** (default 1.0 g/s:
the KG520.M doses by time, so a ~13 s double is ~13 g). Like the water tank,
the hopper level is only known once you confirm a fill:

- **Beans refilled** (button): the hopper is full (**Bean hopper capacity**,
  default 350 g, the KG520.M's).
- `delonghi_dedica.set_bean_counters` with `beans_remaining_g`: after a partial
  refill or weighing what's left. `beans_used_g` overwrites the running total.
- **Estimated beans remaining** (with `percent` and `grinds_remaining` at the
  last dose), **Estimated beans used** (total), **Last estimated dose**.
- **Beans low** turns on at or below **Low beans threshold** (default 50 g).

Calibrate the rate the same way as the water: when you refill, compare what
was actually used with the estimate and scale **Grind rate** by actual /
estimated. The three numbers are config entities on the grinder device and
survive restarts.

## Cards

The integration ships two Lovelace cards and registers them as a dashboard
resource itself: nothing to install.

```yaml
type: custom:delonghi-dedica-card   # the espresso machine
type: custom:delonghi-grinder-card  # the grinder
```

Three variants each:

**`full`** (default): the machine drawn from its sensors. Espresso machine:
panel LEDs (steady when heated up, blinking while heating), the coffee stream
and a filling cup while brewing, a steaming cup for a while after, the water
tank at its estimated level (red when low), an orange LED when a descale is
due. Grinder: the clear hopper filled to the bean level (red edge when low),
the buttons lit, the grinder shaking and grounds falling into the container
while grinding.
Under the drawing: today, total, water / beans left, last brew / grind.

![Espresso machine card](docs/images/card-machine.png)
![Grinder card](docs/images/card-grinder.png)

**`compact`**: one row with a mini drawing, the status and pills, for popups.

![Espresso machine card, compact](docs/images/card-machine-compact.png)
![Grinder card, compact](docs/images/card-grinder-compact.png)

**`tile`**: looks like a native/mushroom tile and follows their theme
variables. The badge is a cup filled to the water tank level (steaming when
hot) or the grinder with its hopper filled to the bean level; red when water
or beans are low.

![Espresso machine card, tile](docs/images/card-machine-tile.png)
![Grinder card, tile](docs/images/card-grinder-tile.png)

*(Screenshots: example states.)*

| Option | Default | |
|---|---|---|
| `device` | the integration's machine / grinder device | Which device |
| `title` | device name | |
| `variant` | `full` | `full`, `compact` or `tile` |
| `show_header` | `true` | Full: title, chips and buttons |
| `show_chips` | `true` | Status chips (full) / pills (compact) |
| `show_stats` | `true` | Full: the numbers under the drawing |
| `show_buttons` | `true` | Power (the configured power switch), force preheat (full) and tank / beans refilled. Refilled asks for a second tap |
| `hold_action` | none | Long press, like native cards: `navigate` (`navigation_path`), `more-info` (`entity`), `url` (`url_path`), `none` |

Tap a part of the drawing, a chip or a number for its entity. All options are
in the card editor as well.

## Service

`delonghi_dedica.reset_counters` resets counters for all entries, or for a single
entry when `entry_id` is provided.

| Field | Default | Description |
| --- | --- | --- |
| `entry_id` | unset | Optional config entry ID to reset. |
| `reset_today` | `true` | Reset the current-day counter. |
| `reset_total` | `false` | Reset the lifetime counter. |

## Development

Run the pure profile tests without a full Home Assistant test environment:

```sh
python3 -m unittest
```

## Branding / logo

The integration code is licensed **GPL-3.0-or-later** (see below). The **brand and
logo images** under [`custom_components/delonghi_dedica/brand/`](custom_components/delonghi_dedica/brand/)
are **NOT covered by the GPL**. "De'Longhi" and "Dedica" are trademarks of
De'Longhi S.p.A.; any De'Longhi logo placed here is the property of its owner and
is used only for nominative identification of the supported device. The shipped
`icon.svg` is a generic espresso-cup placeholder — replace the `brand/` assets
with the official logo as desired.

## License

GPL-3.0-or-later (code only; see **Branding / logo** above for image assets).

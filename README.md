# Home Assistant De'Longhi Dedica

Detects coffee-machine cycles — **brew** vs **heat-up / steam** vs **flush / hot
water** — from a single power sensor. Built and tuned for a **De'Longhi Dedica**
(thermoblock, ~1300 W), where brewing, steaming, warm-up and reheat pulses all
look heater-dominated and overlap.

It is designed to be fed a **high-rate (≈1 Hz) power feed** (e.g. a Shelly
publishing `apower` over MQTT); the default throttled, change-only power push
from most plugs is too coarse to resolve the cycle shape.

## Detection model

The classifier works on the **power shape**, not on average power, energy or an
"extraction band" (all of which fail on a warm machine, where a brew fires the
heater hard and looks heater-dominated). Three cheap features, in order:

1. **Max power** — if the heating element never really engages (low peak), it's a
   **flush / hot water** (the Dedica's cooling flush is a flat ~35 W).
2. **Longest continuous run above ~1 kW** — a sustained heating plateau is decisive
   for **heat-up / steam**. A pump-chopped brew physically can't hold >1 kW for
   more than ~3 s; heat-ups and steam hold it 6–15 s.
3. **High↔low transition count** — a **brew**'s pump repeatedly crashes power toward
   zero between strokes (many crossings) while spiking to ~1400 W.

Cycles that don't match the brew shape are classified `steam_or_hot_water` or
`ignored`, with a `reason` attribute for transparency.

All thresholds live in [`parameters.yaml`](custom_components/delonghi_dedica/parameters.yaml)
— edit and restart Home Assistant to retune the curves without touching code.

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

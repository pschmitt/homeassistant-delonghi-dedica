# Home Assistant Coffee Cycle

Coffee Cycle detects real coffee-machine brew cycles from a power sensor without
using long appliance-cycle assumptions. It is designed for espresso machines
where brewing, steaming, hot water, warm-up, and reheat pulses can overlap.

## Features

- Configurable power, duration, energy, and signature thresholds.
- Distinguishes likely brew cycles from heater-only sessions such as milk steam.
- Requires a configurable amount of cumulative extraction-band time, not just a
  single low-power blip.
- Rejects extraction-like signatures that first appear too late in the candidate
  cycle, which helps avoid counting steam/hot-water follow-up activity.
- Tracks active cycle state, last classification, duration, and energy.
- Exposes a today counter and total counter.
- Exposes a reset button and a `coffee_cycle.reset_counters` service.
- Provides config flow, options flow, diagnostics, translations, icons, and repairs.

## Detection Model

The integration starts a candidate when power remains above the start threshold.
The candidate is counted as `brew` only after it completes and matches all of the
configured profile limits:

- duration is between the minimum and maximum brew duration.
- energy is between the minimum and maximum brew energy, when an energy sensor is configured.
- power enters the extraction signature band.
- cumulative time in the extraction signature band reaches the minimum extraction-band time.
- the first extraction-band sample appears before the latest extraction-band start limit.

Candidates that look like appliance activity but do not match the brew profile
are classified as `steam_or_hot_water` or `ignored` with a reason attribute.

## Service

`coffee_cycle.reset_counters` resets counters for all Coffee Cycle entries, or
for a single entry when `entry_id` is provided.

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

## License

GPL-3.0-or-later.

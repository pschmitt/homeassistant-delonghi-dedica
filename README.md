# Home Assistant Coffee Cycle

Coffee Cycle detects real coffee-machine brew cycles from a power sensor without
using long appliance-cycle assumptions. It is designed for espresso machines
where brewing, steaming, hot water, warm-up, and reheat pulses can overlap.

## Features

- Configurable power, duration, energy, and signature thresholds.
- Distinguishes likely brew cycles from heater-only sessions such as milk steam.
- Tracks active cycle state, last classification, duration, and energy.
- Exposes a today counter and total counter.
- Provides config flow, options flow, diagnostics, translations, icons, and repairs.

## License

GPL-3.0-or-later.

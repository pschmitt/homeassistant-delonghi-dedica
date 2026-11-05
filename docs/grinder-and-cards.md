# Grinder and cards

The separate Coffee Grinder device only needs an ordinary power sensor: its
run is a block of power, not a subtle pump signature. Select a grinder
power sensor during setup; thresholds live in
[`parameters.yaml`](../custom_components/delonghi_dedica/parameters.yaml).
Entities include a grinding binary sensor, last grind time and duration,
last energy, and daily and lifetime grind counts. Grind duration is
informational and does not gate detection.

Estimated beans use equals grind duration times **Grind rate** (default
1.0 g/s). The remaining hopper estimate is unknown until **Beans refilled**
is pressed; default capacity is 350 g. For a partial refill or measured
remaining amount, call `delonghi_dedica.set_bean_counters` with
`beans_remaining_g`; `beans_used_g` can override the used total. The
grinder exposes estimated beans used, last estimated dose and a **Beans low**
indicator (default threshold 50 g). To calibrate, scale **Grind rate** by
`actual used / estimated used` after weighing a refill.

The integration registers two dashboard cards as resources:

```yaml
type: custom:delonghi-dedica-card
```

```yaml
type: custom:delonghi-grinder-card
variant: compact
```

Both cards offer `full`, `compact` and `tile` variants. The full machine card
shows heater, brew, steam, tank and descaling state; the grinder card shows
hopper, grinding and dose totals. Compact fits a popup and tile follows
native-style theme variables. Each supports `device`, `title`, `variant`,
`show_header`, `show_chips`, `show_stats`, `show_buttons` and `hold_action`.
Tap a depicted element for its entity; refill buttons ask for confirmation.

![Espresso machine full card with example states](images/card-machine.png)
![Grinder full card with example states](images/card-grinder.png)
![Espresso machine compact card](images/card-machine-compact.png)
![Grinder compact card](images/card-grinder-compact.png)
![Espresso machine tile card](images/card-machine-tile.png)
![Grinder tile card](images/card-grinder-tile.png)

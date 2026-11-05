# Water and descaling

The integration estimates cumulative water use, last-cycle use and remaining
tank water. Press **Tank refilled** after filling to MAX; remaining water is
unknown before a confirmed refill, and partial top-ups cannot be inferred.
The default calibration assumes a 1000 mL tank, 1.55 mL/s for brewing,
6 mL/s for pump-only flushing and 0.5 mL/s for steaming. The brew rate and
low-water threshold (150 mL by default) can be adjusted through number
entities; other rates are in
[`parameters.yaml`](../custom_components/delonghi_dedica/parameters.yaml).
To calibrate, measure actual water used and scale the brew rate by
`actual used / estimated used`. These are estimates from power cycles, not
measured flow: missed cycles, outages, pre-infusion, absorption and steam
cause drift. Descaling hot-water use is especially uncertain.

**Descaling suspected** is an experimental signal based on repeated pump
bursts; ordinary flushing can look similar. It does not mark maintenance as
complete. Turn **Descaling recording** on before a full program and off after
rinsing to save a labeled trace under
`/config/delonghi_dedica_traces/descaling/`. Recording retains up to 7200
samples per trace and the latest 20 files. It starts off after an HA restart.
The optional debug recording can also save suspected sessions.

Press **Descaling completed** after the whole program and rinsing. This
records completion and resets maintenance-specific brew, estimated-water and
observed-pump-time counters, not ordinary coffee counts or tank state. While
recording, maintenance counters pause so cleaning does not consume the next
interval. When the machine's warning LED appears later, press **Descale
warning seen** to record its observed usage budget once. The integration
learns from user-reported intervals; it does not assume a factory threshold.
The estimated brews-until-warning sensor uses the median observed brew
budget. The next-warning date also needs at least seven days of water-use
history. One interval is a weak estimate, and changing water hardness,
treatment or flow calibration invalidates comparisons with older intervals.
Observed pump time covers only coherent heater-off samples, not all pumping.

An optional `/config/delonghi_dedica_maintenance_baselines.json` can seed a
confirmed earlier completion if no state has been restored. It is keyed by
config entry ID and records `last_descaled_at`, `total_brews_baseline`,
`water_used_baseline_ml`, `water_source` and `hardness_setting`. Counter
resets while a baseline is pending can make reconstructed usage incomplete.
Subsequent completions should be marked with the button instead. Neither a
suspected pattern nor a recorded warning completes maintenance on its own.

# Cycle detection

A cycle emits a `started` event, may progress to `brewing` and ends as
`brew`, `steam`, `heating_up`, `flush` or `ignored`. Its `reason` attribute
explains the decision. A low-power cycle with a pump is a flush; without a
pump it is ignored. For heater cycles, an inductive, low-power pump floor in
heater-off gaps identifies water dispensing as a brew. Pump chops flanked by
heater activity and pre-roll help recognize saturated brews. A heater-only
cycle after a long idle is heat-up; on a warm machine it is steam.

A positive pump signature can confirm brewing before a cycle ends. Steam and
heat-up lack that signal, so their final classification waits for the end.
The detector gates the pump signature on current and power factor to avoid
classifying heater ramp transients as a brew. Without a coherent meter or a
fast feed, the classifier falls back to power shape and warm/cold heuristics;
these can confuse steam with brew. Edit
[`parameters.yaml`](../custom_components/delonghi_dedica/parameters.yaml) and
restart Home Assistant if thresholds need retuning for another device.

The `delonghi_dedica.reset_counters` action can reset today's count (default)
or the lifetime count (off by default) for all entries, or one specified
`entry_id`. These coffee counters are independent of maintenance learning.

The pure profile tests can run with `python3 -m unittest`; the repository's
fixture suite covers decoding of recorded power profiles. See [Power traces](power-traces/README.md)
for sample analysis.

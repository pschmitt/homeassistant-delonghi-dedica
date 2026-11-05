# Hardware and setup

The espresso classifier was developed with a De'Longhi Dedica Style EC
685.M and a coherent Shelly 2PM Gen4 (`S2PMG4`) meter wired inline. Shelly
Plus 2PM (`SNSW-102P16EU`) is also verified coherent. The companion grinder
is a KG520.M, but its simpler power-only detector works with ordinary
meters. Other espresso machines and grinders are untested; thresholds are in
[`parameters.yaml`](../custom_components/delonghi_dedica/parameters.yaml).

A brew and warm steam both fire the thermoblock heater. To separate them,
measure `apower`, current, voltage and power factor coherently in the same
sample (`w ≈ v·i·pf`): the inductive pump is detectable in heater-off gaps.
Shelly Plus 1PM, 1PM Mini Gen4 and older single-channel 1PM devices do not
provide coherent readings for this purpose. They can load the integration,
but warm steam may be mistaken for brew by the degraded power-shape fallback.
A roughly 1 Hz power feed is also needed; typical change-only plug reports
are too sparse to capture heater and pump transitions.

1. Wire the espresso machine through one channel of a coherent 2PM meter.
2. Enable MQTT on the Shelly and configure the broker used by Home Assistant.
3. Install and start [the on-device power logger](shelly-power-logger.js),
   configure its topic and channel, and enable **Run on boot**. It publishes
   `{seq,ts,w,v,i,e,pf,f}` at roughly 1 Hz.
4. Define a Home Assistant MQTT power sensor from that topic, including
   `current`, `voltage`, `pf` and `frequency` attributes; optionally define an
   energy sensor.
5. Add **De'Longhi Dedica** under **Settings → Devices & services** and select
   those sensors.

Example MQTT sensors (replace the topic to match the logger):

```yaml
mqtt:
  sensor:
    - name: Coffee machine power
      state_topic: shellies/example-machine/power
      value_template: "{{ value_json.w }}"
      unit_of_measurement: W
      device_class: power
      state_class: measurement
      expire_after: 30
      json_attributes_topic: shellies/example-machine/power
      json_attributes_template: >-
        {{ {'current': value_json.i, 'voltage': value_json.v,
            'pf': value_json.pf, 'frequency': value_json.f} | tojson }}
    - name: Coffee machine energy
      state_topic: shellies/example-machine/power
      value_template: "{{ (value_json.e | float / 1000) | round(6) }}"
      unit_of_measurement: kWh
      device_class: energy
      state_class: total_increasing
```

Meter installation involves mains wiring; use a qualified person where
required. See [Cycle detection](cycle-detection.md) for classifier limits.

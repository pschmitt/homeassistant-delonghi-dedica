// Shelly high-rate power logger for the De'Longhi Dedica integration.
//
// Paste this into the Shelly web UI under Scripts (Settings -> Scripts -> Add),
// edit the USER CONFIG block, Save, Start, and enable "Run on boot".
//
// It samples the switch's power every SAMPLE_MS and publishes compact JSON to an
// MQTT topic. This bypasses the Shelly's throttled, change-only NotifyStatus push
// (~6 s during a brew, which aliases the thermostatic heater) so the real
// brew-vs-heat-up-vs-steam power *shape* — and the inductive-pump power factor —
// are actually visible to the integration.
//
// Requires: MQTT enabled on the Shelly (Settings -> MQTT), pointing at the same
// broker Home Assistant uses.
//
// Payload: {"seq":N,"ts":<unix s>,"w":<W>,"v":<V>,"i":<A>,"e":<Wh total>,
//           "pf":<power factor>,"f":<freq Hz>}
// pf/f are present only on a coherent meter (Plus/Gen4 2PM); they are the signal
// that separates the inductive pump from the resistive heater. Use seq for
// ordering within a second; rely on the MQTT receive time for fine timing.

// ----------------------- USER CONFIG -----------------------
let TOPIC = "shellies/coffee-machine/power"; // MQTT topic to publish to
let SWITCH_KEY = "switch:0";                 // the relay the machine is wired to
let SAMPLE_MS = 1000;                        // 1 Hz; the meter refresh ceiling
let ONLY_WHEN_ON = false;                    // true = skip publishing while idle
let IDLE_W = 5;                              // "idle" threshold if ONLY_WHEN_ON
let QOS = 0;
let RETAIN = false;
// --------------------- END USER CONFIG ---------------------

let seq = 0;

function sample() {
  if (!MQTT.isConnected()) return;

  let st = Shelly.getComponentStatus(SWITCH_KEY);
  if (st === null || st === undefined) return;

  let w = st.apower;
  if (ONLY_WHEN_ON && (w === null || w < IDLE_W)) return;

  let sys = Shelly.getComponentStatus("sys");
  let ts = (sys && sys.unixtime) ? sys.unixtime : 0;
  let e = (st.aenergy && typeof st.aenergy.total === "number") ? st.aenergy.total : null;

  MQTT.publish(TOPIC, JSON.stringify({
    seq: seq,
    ts: ts,
    w: w,
    v: st.voltage,
    i: st.current,
    e: e,
    pf: (typeof st.pf === "number") ? st.pf : null,
    f: (typeof st.freq === "number") ? st.freq : null
  }), QOS, RETAIN);
  seq = seq + 1;
}

print("[power-logger] publishing " + SWITCH_KEY + " to " + TOPIC + " every " + SAMPLE_MS + "ms");
Timer.set(SAMPLE_MS, true, sample);

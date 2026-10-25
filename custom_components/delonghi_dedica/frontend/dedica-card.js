/*
 * De'Longhi Dedica cards: the espresso machine and the grinder drawn from the
 * integration's sensors. Two cards, three variants each:
 *
 *   type: custom:delonghi-dedica-card   # the espresso machine
 *   type: custom:delonghi-grinder-card  # the grinder
 *   device: <device id>        # optional, the integration's device otherwise
 *   title: Dedica              # optional, device name otherwise
 *   variant: full              # full (the whole machine) | compact (one row,
 *                              # for popups) | tile (native/mushroom look)
 *   show_header: true          # full: title, chips and buttons
 *   show_chips: true           # status chips (full) / pills (compact)
 *   show_stats: true           # full: the numbers under the drawing
 *   show_buttons: true         # power, preheat and refill buttons
 *   hold_action:               # optional, like native cards: navigate,
 *     action: navigate         # more-info (entity), url or none
 *     navigation_path: /dashboard-debug/coffee-machine
 *
 * Refill buttons ask for a second tap, a stray tap would reset the estimate.
 *
 * Part of the delonghi_dedica integration, which serves it and registers it
 * as a dashboard resource: nothing to install.
 */

const PLATFORM = "delonghi_dedica";

const MACHINE_KEYS = [
  "state",
  "active",
  "heated_up",
  "water_low",
  "tank_remaining",
  "coffees_today",
  "total_brews",
  "last_brew_at",
  "last_classification",
  "last_water",
  "tank_refilled",
  "force_preheat",
  "brews_until_descaling",
  "descaling_suspected",
];
const GRINDER_KEYS = [
  "grinding",
  "beans_low",
  "beans_refilled",
  "grinder_beans_remaining",
  "grinder_beans_used",
  "grinder_last_beans",
  "grinder_grinds_today",
  "grinder_total_grinds",
  "grinder_last_run",
  "grinder_last_duration",
];

const UNAVAILABLE = ["unavailable", "unknown", undefined];

const num = (state) => {
  if (!state || UNAVAILABLE.includes(state.state)) return undefined;
  const value = Number(state.state);
  return isNaN(value) ? undefined : value;
};

const ago = (iso) => {
  if (!iso || UNAVAILABLE.includes(iso)) return undefined;
  const seconds = (Date.now() - new Date(iso).getTime()) / 1000;
  if (isNaN(seconds)) return undefined;
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`;
  return `${Math.round(seconds / 86400)} d ago`;
};

const minutesSince = (iso) => {
  if (!iso || UNAVAILABLE.includes(iso)) return Infinity;
  const minutes = (Date.now() - new Date(iso).getTime()) / 60000;
  return isNaN(minutes) ? Infinity : minutes;
};

const clamp = (value, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, value));

class DedicaBaseCard extends HTMLElement {
  static getStubConfig() {
    return { variant: "full" };
  }

  static _form(deviceLabel) {
    const labels = {
      device: deviceLabel,
      title: "Title",
      variant: "Variant",
      show_header: "Header",
      show_chips: "Status chips / pills",
      show_stats: "Numbers under the drawing",
      show_buttons: "Buttons",
    };
    return {
      schema: [
        { name: "device", selector: { device: { integration: PLATFORM } } },
        { name: "title", selector: { text: {} } },
        {
          name: "variant",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "full", label: "Full: the whole machine" },
                { value: "compact", label: "Compact: one row, for popups" },
                { value: "tile", label: "Tile: native look, half width" },
              ],
            },
          },
        },
        {
          type: "grid",
          name: "",
          schema: [
            { name: "show_header", selector: { boolean: {} } },
            { name: "show_chips", selector: { boolean: {} } },
            { name: "show_stats", selector: { boolean: {} } },
            { name: "show_buttons", selector: { boolean: {} } },
          ],
        },
      ],
      computeLabel: (schema) => labels[schema.name],
    };
  }

  setConfig(config) {
    this._config = {
      variant: "full",
      show_header: true,
      show_chips: true,
      show_stats: true,
      show_buttons: true,
      ...config,
    };
    if (!["full", "compact", "tile"].includes(this._config.variant)) {
      throw new Error(`Unknown variant: ${this._config.variant}`);
    }
    this._signature = undefined;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  connectedCallback() {
    // Relative times ("5 min ago") age without a state change
    this._tick = setInterval(() => {
      this._signature = undefined;
      this._render();
    }, 60000);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
  }

  get _variant() {
    return this._config.variant;
  }

  getCardSize() {
    if (this._variant === "tile") return 1;
    return this._variant === "compact" ? 2 : 6;
  }

  getGridOptions() {
    if (this._variant === "tile") return { columns: 6, min_columns: 4, rows: "auto" };
    return this._variant === "compact"
      ? { columns: 12, min_columns: 6, rows: "auto", min_rows: 2 }
      : { columns: 12, min_columns: 6, rows: "auto" };
  }

  // The device whose entities carry `anchor` (a translation key), unless set
  _entities(anchor, keys) {
    const all = Object.values(this._hass.entities || {}).filter(
      (entity) => entity.platform === PLATFORM
    );
    const device =
      this._config.device ||
      (all.find((entity) => entity.translation_key === anchor) || {}).device_id;
    const mine = all.filter((entity) => !device || entity.device_id === device);
    const ids = { device };
    for (const key of keys) {
      const entity = mine.find((e) => e.translation_key === key);
      ids[key] = entity ? entity.entity_id : undefined;
    }
    return ids;
  }

  _state(entityId) {
    return entityId ? this._hass.states[entityId] : undefined;
  }

  _title(ids, fallback) {
    const device = ids.device && this._hass.devices ? this._hass.devices[ids.device] : undefined;
    return this._config.title || (device && (device.name_by_user || device.name)) || fallback;
  }

  _render() {
    if (!this._hass || !this._config) return;
    const model = this._model();
    const signature = JSON.stringify([model, this._config, this._armed]);
    if (signature === this._signature) return;
    this._signature = signature;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (event) => this._onClick(event));
      this._listenForHold();
    }
    const body =
      this._variant === "tile"
        ? this._renderTile(model)
        : this._variant === "compact"
          ? this._renderCompact(model)
          : this._renderFull(model);
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>${body}`;
  }

  _chips(chips) {
    return chips
      .map(
        ([text, tone, entity]) =>
          `<span class="chip ${tone || ""}" data-entity="${entity || ""}">${text}</span>`
      )
      .join("");
  }

  _stats(stats) {
    return `<div class="stats">${stats
      .map(
        ([label, value, sub, entity, tone]) =>
          `<div class="stat ${tone || ""}" data-entity="${entity || ""}">
             <div class="value">${value ?? "–"}</div>
             <div class="label">${label}</div>
             ${sub ? `<div class="sub">${sub}</div>` : ""}
           </div>`
      )
      .join("")}</div>`;
  }

  // [action, icon, title, entity]; "press:*" buttons need a confirming tap
  _buttons(buttons) {
    if (!this._config.show_buttons) return "";
    return buttons
      .filter(([, , , entity]) => entity)
      .map(([action, icon, title, entity, extra]) => {
        const armed = this._armed === action;
        return `<button class="toggle ${armed ? "armed" : ""} ${extra || ""}" data-action="${action}"
                        data-target="${entity}" title="${armed ? "Tap again to confirm" : title}"
                        aria-label="${title}">${armed ? "✓?" : icon}</button>`;
      })
      .join("");
  }

  _tileCard(tone, glyph, title, secondary, entity, badgeEntity) {
    return `
      <ha-card class="tile tone-${tone}">
        <div class="tile-row" data-entity="${entity || ""}">
          <div class="badge" ${badgeEntity ? `data-entity="${badgeEntity}"` : ""}>
            <svg viewBox="0 0 24 24" aria-hidden="true">${glyph}</svg>
          </div>
          <div class="tile-text">
            <div class="primary">${title}</div>
            <div class="secondary">${secondary}</div>
          </div>
        </div>
      </ha-card>`;
  }

  _compactCard(model, svg, status, tone, pills, buttons, entity) {
    return `
      <ha-card class="compact">
        <div class="row" data-entity="${entity || ""}">
          <div class="mini">${svg}</div>
          <div class="info">
            <div class="title">${model.title}</div>
            <div class="status ${tone}">${status}</div>
            ${this._config.show_chips && pills.length ? `<div class="pills">${this._chips(pills)}</div>` : ""}
          </div>
          ${buttons}
        </div>
      </ha-card>`;
  }

  _fullCard(model, svg, chips, stats, buttons) {
    const header = this._config.show_header
      ? `<div class="header">
           <div class="title">${model.title}</div>
           <div class="chips">${this._config.show_chips ? this._chips(chips) : ""}</div>
           ${buttons}
         </div>`
      : "";
    return `
      <ha-card class="full ${this._config.show_header ? "" : "bare"}">
        ${header}
        <div class="scene">${svg}</div>
        ${this._config.show_stats ? this._stats(stats) : ""}
      </ha-card>`;
  }

  async _act(button) {
    const action = button.dataset.action;
    const target = button.dataset.target;
    if (action.startsWith("press:")) {
      if (this._armed !== action) {
        this._armed = action;
        clearTimeout(this._armTimer);
        this._armTimer = setTimeout(() => {
          this._armed = undefined;
          this._render();
        }, 3000);
        this._render();
        return;
      }
      this._armed = undefined;
      clearTimeout(this._armTimer);
      this._render();
      await this._hass.callService("button", "press", { entity_id: target });
    } else if (action === "press") {
      await this._hass.callService("button", "press", { entity_id: target });
    } else if (action === "toggle") {
      await this._hass.callService("homeassistant", "toggle", { entity_id: target });
    }
  }

  _moreInfo(entityId) {
    const event = new Event("hass-more-info", { bubbles: true, composed: true });
    event.detail = { entityId };
    this.dispatchEvent(event);
  }

  // Long press (hold_action): fires after 500 ms, and swallows the click that
  // follows the release
  _listenForHold() {
    const root = this.shadowRoot;
    const cancel = () => clearTimeout(this._holdTimer);
    root.addEventListener("pointerdown", (event) => {
      if (!this._config.hold_action || event.button > 0) return;
      if (event.target.closest("button")) return;
      this._held = false;
      this._holdStart = [event.clientX, event.clientY];
      cancel();
      this._holdTimer = setTimeout(() => {
        this._held = true;
        this._runAction(this._config.hold_action);
      }, 500);
    });
    root.addEventListener("pointermove", (event) => {
      if (!this._holdStart) return;
      const [x, y] = this._holdStart;
      if (Math.abs(event.clientX - x) > 10 || Math.abs(event.clientY - y) > 10) cancel();
    });
    for (const type of ["pointerup", "pointercancel"]) {
      root.addEventListener(type, () => {
        cancel();
        this._holdStart = undefined;
      });
    }
    root.addEventListener("contextmenu", (event) => {
      if (this._config.hold_action) event.preventDefault();
    });
  }

  _runAction(action) {
    if (!action || action.action === "none") return;
    if (action.action === "navigate" && action.navigation_path) {
      if (action.navigation_replace) history.replaceState(null, "", action.navigation_path);
      else history.pushState(null, "", action.navigation_path);
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    } else if (action.action === "url" && action.url_path) {
      window.open(action.url_path);
    } else if (action.action === "more-info" && action.entity) {
      this._moreInfo(action.entity);
    }
  }

  _onClick(event) {
    if (this._held) {
      this._held = false;
      event.stopPropagation();
      return;
    }
    const button = event.target.closest("button[data-action]");
    if (button) {
      event.stopPropagation();
      this._act(button);
      return;
    }
    const target = event.target.closest("[data-entity]");
    if (target && target.dataset.entity) this._moreInfo(target.dataset.entity);
  }
}

// --- the espresso machine ---

class DedicaCard extends DedicaBaseCard {
  static getConfigForm() {
    return DedicaBaseCard._form("Espresso machine (device)");
  }

  _model() {
    const ids = this._entities("active", MACHINE_KEYS);
    const st = (key) => this._state(ids[key]);
    const powerSwitch = st("state")?.attributes.power_switch;
    const power = powerSwitch ? this._state(powerSwitch) : undefined;
    const tank = st("tank_remaining");
    const remaining = num(tank);
    const capacity = tank?.attributes.capacity_ml || 1000;
    const lastBrew = st("last_brew_at")?.state;
    const untilDescale = num(st("brews_until_descaling"));
    return {
      ids,
      powerSwitch,
      title: this._title(ids, "Dedica"),
      off: power ? power.state === "off" : false,
      known: Boolean(st("state")) && !UNAVAILABLE.includes(st("state").state),
      state: st("state")?.state,
      ready: st("heated_up")?.state === "on",
      waterLow: st("water_low")?.state === "on",
      water: remaining,
      waterPct: remaining === undefined ? undefined : clamp(remaining / capacity),
      today: num(st("coffees_today")),
      total: num(st("total_brews")),
      lastBrew,
      lastBrewAgo: ago(lastBrew),
      // A fresh cup on the tray for a while after a brew
      freshCup: minutesSince(lastBrew) < 10,
      lastWater: num(st("last_water")),
      untilDescale,
      descaleDue: untilDescale !== undefined && untilDescale <= 0,
      descaling: st("descaling_suspected")?.state === "on",
    };
  }

  _status(m) {
    if (!m.known) return ["Unavailable", "off"];
    if (m.off) return ["Off", "off"];
    if (m.state === "brewing") return ["Brewing", "brew"];
    if (m.descaling) return ["Descaling", "heat"];
    if (m.state === "active") return [m.ready ? "Working" : "Heating up", "heat"];
    if (m.ready) return ["Ready", "ready"];
    return ["Idle", "idle"];
  }

  _waterText(m) {
    return m.water === undefined ? "?" : `${Math.round(m.water)} mL`;
  }

  _buttonList(m, full) {
    const list = [];
    if (m.powerSwitch) {
      list.push(["toggle", "⏻", m.off ? "Turn on" : "Turn off", m.powerSwitch, m.off ? "" : "lit"]);
    }
    if (full) list.push(["press", "🔥", "Force preheat", m.ids.force_preheat]);
    list.push(["press:refill", "💧", "Tank refilled", m.ids.tank_refilled, m.waterLow ? "warn" : ""]);
    return this._buttons(list);
  }

  _renderFull(m) {
    const [status, tone] = this._status(m);
    const chips = [[status, tone, m.ids.state]];
    if (m.waterLow) chips.push([`💧 ${this._waterText(m)} left`, "danger", m.ids.water_low]);
    if (m.descaleDue) chips.push(["Descale due", "heat", m.ids.brews_until_descaling]);
    else if (m.untilDescale !== undefined && m.untilDescale <= 20) {
      chips.push([`Descale in ${m.untilDescale}`, "", m.ids.brews_until_descaling]);
    }
    const stats = [
      ["Today", m.today, undefined, m.ids.coffees_today],
      ["Total", m.total, undefined, m.ids.total_brews],
      [
        "Water",
        this._waterText(m),
        m.waterPct !== undefined ? `${Math.round(m.waterPct * 100)} %` : "refill to start",
        m.ids.tank_remaining,
        m.waterLow ? "danger" : "",
      ],
      [
        "Last brew",
        m.lastBrewAgo,
        m.lastWater ? `${Math.round(m.lastWater)} mL` : undefined,
        m.ids.last_brew_at,
      ],
    ];
    return this._fullCard(m, this._svg(m, tone), chips, stats, this._buttonList(m, true));
  }

  _renderCompact(m) {
    let [status, tone] = this._status(m);
    if (m.today) status += ` · ${m.today} today`;
    const pills = [
      [`💧 <b>${this._waterText(m)}</b>`, m.waterLow ? "danger" : "water", m.ids.tank_remaining],
    ];
    if (m.lastBrewAgo) pills.push([`☕ ${m.lastBrewAgo}`, "", m.ids.last_brew_at]);
    if (m.descaleDue) pills.push(["Descale due", "heat", m.ids.brews_until_descaling]);
    return this._compactCard(
      m,
      this._svg(m, tone, true),
      status,
      tone,
      pills,
      this._buttonList(m, false),
      m.ids.state
    );
  }

  _renderTile(m) {
    let [status, tone] = this._status(m);
    const parts = [status];
    if (m.today) parts.push(`${m.today} today`);
    if (m.water !== undefined) parts.push(`${m.waterLow ? "⚠ " : ""}${this._waterText(m)}`);
    if (m.waterLow && tone !== "brew") tone = "danger";
    // Badge: a cup, steaming while hot, its fill the water tank level
    const level = m.waterPct ?? 0;
    const top = 9 + (1 - level) * 10;
    const steam =
      tone === "ready" || tone === "brew" || tone === "heat"
        ? `<path d="M8.5 6.5c-1-1.2 1-2 0-3.4M12 6.5c-1-1.2 1-2 0-3.4" class="g-steam"/>`
        : "";
    const glyph = `
      <defs><clipPath id="cup"><path d="M4 9h13v6.5a4.5 4.5 0 0 1-4.5 4.5h-4A4.5 4.5 0 0 1 4 15.5z"/></clipPath></defs>
      <rect x="0" y="${top.toFixed(1)}" width="24" height="24" clip-path="url(#cup)" class="g-fill"/>
      <path d="M4 9h13v6.5a4.5 4.5 0 0 1-4.5 4.5h-4A4.5 4.5 0 0 1 4 15.5z" class="g-line"/>
      <path d="M17 11h1.5a2.5 2.5 0 0 1 0 5H17" class="g-line"/>
      ${steam}`;
    return this._tileCard(
      tone,
      glyph,
      m.title,
      parts.join(" · "),
      m.ids.state,
      m.ids.tank_remaining
    );
  }

  _svg(m, tone, mini = false) {
    const pct = m.waterPct ?? 0;
    const tankTop = 104;
    const tankBottom = 240;
    const waterY = tankBottom - pct * (tankBottom - tankTop - 4);
    const brewing = m.state === "brewing";
    const leds = m.off ? "led" : tone === "heat" ? "led blink" : m.ready || brewing ? "led on" : "led dim";
    const cup = brewing || m.freshCup;
    // Coffee in the cup: rising while brewing, full after
    const coffeeY = brewing ? 226 : 212;
    const coffee = cup
      ? `<g clip-path="url(#cupInside)"><rect x="128" y="${coffeeY}" width="46" height="40" class="${
          brewing ? "coffee filling" : "coffee"
        }"/></g>
         <ellipse cx="150" cy="${coffeeY}" rx="${brewing ? 13.5 : 14.8}" ry="2" class="${brewing ? "crema filling" : "crema"}"/>`
      : "";
    const stream = brewing
      ? `<line x1="144" y1="182" x2="146.5" y2="222" class="stream"/>
         <line x1="156" y1="182" x2="153.5" y2="222" class="stream" style="animation-delay:.3s"/>`
      : "";
    const steam =
      m.freshCup && !brewing
        ? [-6, 0, 6]
            .map(
              (dx, i) =>
                `<path d="M${150 + dx},204 c-5,-7 5,-10 0,-18 c-4,-6 3,-9 0,-14" class="steam" style="animation-delay:${(
                  i * 0.8
                ).toFixed(1)}s"/>`
            )
            .join("")
        : "";
    const tankClass = m.waterLow ? "tank low" : m.water === undefined ? "tank unknown" : "tank";
    // Single shot, double shot, steam
    const icons = [
      "M-2.8,-2 h5 v2.4 a2.5,2.5 0 0 1 -5,0z M2.2,-1.3 h0.9 a1.15,1.15 0 0 1 0,2.3 h-0.9",
      "M-4.9,-1.8 h3.7 v2 a1.85,1.85 0 0 1 -3.7,0z M1.2,-1.8 h3.7 v2 a1.85,1.85 0 0 1 -3.7,0z",
      "M-2.4,2.6 c-1.4,-1.8 1.4,-2.6 0,-5.2 M0,2.6 c-1.4,-1.8 1.4,-2.6 0,-5.2 M2.4,2.6 c-1.4,-1.8 1.4,-2.6 0,-5.2",
    ];
    return `
      <svg viewBox="${mini ? "26 18 228 264" : "0 0 300 290"}" role="img" aria-label="Espresso machine"
           class="${m.off ? "machine off" : "machine"}">
        <defs>
          ${MATERIALS}
          <clipPath id="tankClip"><rect x="204" y="${tankTop}" width="36" height="${tankBottom - tankTop}" rx="7"/></clipPath>
          <clipPath id="cupInside"><path d="M135,209 h30 l-2.4,22.5 a6,6 0 0 1 -6,5 h-13.2 a6,6 0 0 1 -6,-5z"/></clipPath>
        </defs>
        <ellipse cx="150" cy="279" rx="104" ry="6" class="floor"/>

        <!-- water tank, at the back: shows to the right of the body -->
        <g class="${tankClass}" data-entity="${m.ids.tank_remaining || ""}">
          <rect x="204" y="${tankTop}" width="36" height="${tankBottom - tankTop}" rx="7" class="tank-glass"/>
          <g clip-path="url(#tankClip)">
            <rect x="196" y="${waterY.toFixed(1)}" width="50" height="${tankBottom}" fill="url(#water)" class="water"/>
            <path d="M188,${waterY.toFixed(1)} q8,-3 16,0 t16,0 t16,0 t16,0 t16,0 v5 h-80z" class="wave"/>
          </g>
          ${[0.25, 0.5, 0.75]
            .map((f) => {
              const y = tankBottom - f * (tankBottom - tankTop - 4);
              return `<line x1="233" x2="240" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" class="tick"/>`;
            })
            .join("")}
          <rect x="204" y="${tankTop}" width="36" height="${tankBottom - tankTop}" rx="7" class="tank-edge"/>
          ${m.water === undefined ? `<text x="231" y="182" class="tank-q">?</text>` : ""}
        </g>

        <!-- body column, in the shade of the head -->
        <rect x="96" y="112" width="110" height="136" fill="url(#steelDim)"/>
        <rect x="96" y="112" width="110" height="40" fill="url(#ao)"/>

        <!-- base: black plinth, drip plate, rocker switch -->
        <g filter="url(#soft)">
          <rect x="62" y="244" width="176" height="32" rx="15" fill="url(#plastic)"/>
        </g>
        <rect x="62" y="244" width="176" height="32" rx="15" class="sheen-line"/>
        <rect x="70" y="236" width="160" height="13" rx="6" fill="url(#chrome)"/>
        <rect x="70" y="236" width="160" height="13" rx="6" fill="url(#topLight)"/>
        <ellipse cx="96" cy="242.5" rx="11" ry="2.4" class="hole"/>
        <ellipse cx="204" cy="242.5" rx="11" ry="2.4" class="hole"/>
        <ellipse cx="117" cy="242.5" rx="4" ry="1.6" class="hole"/>
        <g class="rocker"><rect x="213" y="255" width="12" height="13" rx="2.5"/><circle cx="219" cy="261.5" r="2.4"/></g>

        <!-- steam wand, on the right -->
        <rect x="209" y="116" width="14" height="14" rx="4" fill="url(#plastic)"/>
        <rect x="214" y="129" width="4" height="13" fill="#1b1d20"/>
        <rect x="210" y="141" width="12" height="66" rx="5" fill="url(#chrome)"/>
        <rect x="210" y="199" width="12" height="4" fill="#000" opacity="0.22"/>

        <!-- group head and portafilter, handle angled out to the left -->
        <rect x="116" y="114" width="68" height="17" fill="url(#chrome)"/>
        <rect x="112" y="130" width="76" height="14" rx="3" fill="url(#chrome)"/>
        <rect x="112" y="130" width="76" height="14" rx="3" fill="url(#topLight)"/>
        <path d="M120,144 h60 l-5,19 a6,6 0 0 1 -6,4 h-38 a6,6 0 0 1 -6,-4z" fill="url(#chrome)"/>
        <rect x="140" y="166" width="20" height="9" rx="2" fill="url(#chromeDim)"/>
        <rect x="141" y="174" width="6" height="8" rx="1.5" fill="url(#chromeDim)"/>
        <rect x="153" y="174" width="6" height="8" rx="1.5" fill="url(#chromeDim)"/>
        <g filter="url(#soft)">
          <path d="M116,134 L50,156 a8.5,8.5 0 0 0 5,16 L118,150z" fill="url(#rubber)"/>
          <circle cx="49" cy="164.5" r="10" fill="url(#chromeBall)"/>
        </g>
        ${stream}

        <!-- head: cup warmer on top, the three buttons, the badge, steam knob -->
        <g filter="url(#soft)">
          <path d="M78,110 V64 C78,40 92,30 116,30 H184 C208,30 222,40 222,64 V110 a8,8 0 0 1 -8,8 H86 a8,8 0 0 1 -8,-8z" fill="url(#chrome)"/>
        </g>
        <path d="M78,110 V64 C78,40 92,30 116,30 H184 C208,30 222,40 222,64 V110 a8,8 0 0 1 -8,8 H86 a8,8 0 0 1 -8,-8z" fill="url(#headLight)"/>
        <path d="M110,32.5 H190" class="grille-band"/>
        ${Array.from({ length: 21 }, (_, i) => `<line x1="${110 + i * 4}" y1="31.2" x2="${110 + i * 4}" y2="34" class="grille"/>`).join("")}
        <path d="M85,64 C85,44 97,36 116,36 H184 C203,36 215,44 215,64" class="highlight"/>
        <line x1="80" y1="111" x2="220" y2="111" class="crease"/>
        <rect x="220" y="73" width="12" height="13" rx="3" fill="url(#chromeDim)"/>
        <circle cx="235" cy="79.5" r="6.5" fill="url(#chromeBall)"/>
        <g class="panel" data-entity="${m.ids.heated_up || ""}">
          ${icons
            .map(
              (icon, i) => `
            <g transform="translate(${120 + i * 30} 56)">
              <circle r="9.4" fill="url(#chromeBall)"/>
              <circle r="7" fill="url(#recess)"/>
              <circle r="7.6" class="${leds}" style="animation-delay:${(i * 0.15).toFixed(2)}s" filter="url(#glow)"/>
              <path d="${icon}" class="icon"/>
            </g>`
            )
            .join("")}
          ${
            m.descaleDue || m.descaling
              ? `<circle cx="203" cy="56" r="2.2" class="led-descale" filter="url(#glow)"/>`
              : ""
          }
        </g>
        ${
          mini
            ? ""
            : `<ellipse cx="150" cy="88" rx="31" ry="9.5" fill="url(#recess)" stroke="url(#chrome)" stroke-width="1.6"/>
               <text x="150" y="91.3" class="badge-text">De'Longhi</text>`
        }

        <!-- cup on the drip plate -->
        <g class="cup ${cup ? "" : "empty"}" data-entity="${m.ids.last_brew_at || ""}">
          <path d="M166,214 h4 a7,7 0 0 1 0,14 h-5.5" class="cup-handle"/>
          <path d="M133,208 h34 l-2.6,24 a7,7 0 0 1 -7,6 h-14.8 a7,7 0 0 1 -7,-6z" fill="url(#ceramic)"/>
          ${coffee}
          <ellipse cx="150" cy="208" rx="17" ry="2.4" class="cup-rim"/>
        </g>
        <g class="steamgroup">${steam}</g>
      </svg>`;
  }
}

// --- the grinder ---

class GrinderCard extends DedicaBaseCard {
  static getConfigForm() {
    return DedicaBaseCard._form("Grinder (device)");
  }

  _model() {
    const ids = this._entities("grinding", GRINDER_KEYS);
    const st = (key) => this._state(ids[key]);
    const remainingState = st("grinder_beans_remaining");
    const remaining = num(remainingState);
    const capacity = remainingState?.attributes.capacity_g || 350;
    const lastRun = st("grinder_last_run")?.state;
    return {
      ids,
      title: this._title(ids, "Grinder"),
      known: Boolean(st("grinding")) && !UNAVAILABLE.includes(st("grinding").state),
      grinding: st("grinding")?.state === "on",
      low: st("beans_low")?.state === "on",
      beans: remaining,
      beansPct: remaining === undefined ? undefined : clamp(remaining / capacity),
      grindsLeft: remainingState?.attributes.grinds_remaining,
      today: num(st("grinder_grinds_today")),
      total: num(st("grinder_total_grinds")),
      lastRun,
      lastRunAgo: ago(lastRun),
      // Grounds in the basket for a while after a grind
      fresh: minutesSince(lastRun) < 5,
      lastDose: num(st("grinder_last_beans")),
      lastDuration: num(st("grinder_last_duration")),
    };
  }

  _status(m) {
    if (!m.known) return ["Unavailable", "off"];
    if (m.grinding) return ["Grinding", "grind"];
    if (m.beans === undefined) return ["Hopper level unknown", "idle"];
    if (m.low) return [m.beans <= 0 ? "Out of beans" : "Beans low", "danger"];
    return ["Ready", "beans"];
  }

  _beansText(m) {
    return m.beans === undefined ? "?" : `${Math.round(m.beans)} g`;
  }

  _buttonList(m) {
    return this._buttons([
      ["press:refill", "🫘", "Beans refilled", m.ids.beans_refilled, m.low ? "warn" : ""],
    ]);
  }

  _renderFull(m) {
    const [status, tone] = this._status(m);
    const chips = [[status, tone, m.ids.grinding]];
    if (m.beans !== undefined) {
      chips.push([`🫘 ${this._beansText(m)}`, m.low ? "danger" : "beans", m.ids.grinder_beans_remaining]);
    }
    if (m.today) chips.push([`${m.today} today`, "", m.ids.grinder_grinds_today]);
    const stats = [
      [
        "Beans",
        this._beansText(m),
        m.beansPct !== undefined ? `${Math.round(m.beansPct * 100)} %` : "refill to start",
        m.ids.grinder_beans_remaining,
        m.low ? "danger" : "",
      ],
      ["Grinds left", m.grindsLeft !== undefined && m.grindsLeft !== null ? `≈ ${m.grindsLeft}` : undefined, undefined, m.ids.grinder_beans_remaining],
      ["Today", m.today, m.total !== undefined ? `${m.total} total` : undefined, m.ids.grinder_grinds_today],
      [
        "Last grind",
        m.lastRunAgo,
        m.lastDose ? `${m.lastDose.toFixed(1)} g · ${Math.round(m.lastDuration || 0)} s` : undefined,
        m.ids.grinder_last_run,
      ],
    ];
    return this._fullCard(m, this._svg(m), chips, stats, this._buttonList(m));
  }

  _renderCompact(m) {
    let [status, tone] = this._status(m);
    if (m.today) status += ` · ${m.today} today`;
    const pills = [[`🫘 <b>${this._beansText(m)}</b>`, m.low ? "danger" : "beans", m.ids.grinder_beans_remaining]];
    if (m.grindsLeft) pills.push([`≈ ${m.grindsLeft} grinds`, "", m.ids.grinder_beans_remaining]);
    if (m.lastRunAgo) pills.push([`⏱ ${m.lastRunAgo}`, "", m.ids.grinder_last_run]);
    return this._compactCard(m, this._svg(m, true), status, tone, pills, this._buttonList(m), m.ids.grinding);
  }

  _renderTile(m) {
    const [status, tone] = this._status(m);
    const parts = [m.grinding || m.beans === undefined ? status : `${m.low ? "⚠ " : ""}${this._beansText(m)} beans`];
    if (m.grindsLeft && !m.grinding) parts.push(`≈ ${m.grindsLeft} grinds`);
    if (m.today) parts.push(`${m.today} today`);
    // Badge: the hopper, filled to the bean level
    const level = m.beansPct ?? 0;
    const top = 4 + (1 - level) * 7.5;
    const glyph = `
      <defs><clipPath id="hop"><path d="M7 4h10v6.5a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 7 10.5z"/></clipPath></defs>
      <rect x="0" y="${top.toFixed(1)}" width="24" height="24" clip-path="url(#hop)" class="g-fill"/>
      <path d="M6 2.6h12" class="g-line"/>
      <path d="M7 4h10v6.5a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 7 10.5z" class="g-line"/>
      <path d="M5.5 14a1.5 1.5 0 0 1 1.5-1.5h10a1.5 1.5 0 0 1 1.5 1.5v6.5a1.5 1.5 0 0 1-1.5 1.5H7a1.5 1.5 0 0 1-1.5-1.5z" class="g-line"/>
      <path d="M8.5 16.5h5" class="g-line"/>
      ${m.grinding ? `<path d="M11 19.5h2" class="g-steam"/>` : ""}`;
    return this._tileCard(tone, glyph, m.title, parts.join(" · "), m.ids.grinding, m.ids.grinder_beans_remaining);
  }

  _svg(m, mini = false) {
    const pct = m.beansPct ?? 0;
    // Clear, straight-sided hopper under a black lid
    const top = 30;
    const bottom = 104;
    const beanY = bottom - pct * (bottom - top - 4);
    const showGrounds = m.grinding || m.fresh;
    const grounds = m.grinding
      ? Array.from({ length: 10 }, (_, i) => {
          const x = 143 + ((i * 37) % 9);
          return `<circle cx="${x}" cy="196" r="${(0.9 + (i % 3) * 0.45).toFixed(1)}" class="ground" style="animation-delay:${(i * 0.12).toFixed(2)}s"/>`;
        }).join("")
      : "";
    const hopperClass = m.low ? "hopper low" : m.beans === undefined ? "hopper unknown" : "hopper";
    const hopper = `M114,${top} h92 v${bottom - top - 10} a10,10 0 0 1 -10,10 h-72 a10,10 0 0 1 -10,-10z`;
    const head = "M96,176 V136 C96,120 106,112 122,112 H198 C214,112 224,120 224,136 V176z";
    const jar = "M108,196 h78 v44 a8,8 0 0 1 -8,8 h-62 a8,8 0 0 1 -8,-8z";
    return `
      <svg viewBox="${mini ? "64 8 192 272" : "0 0 320 290"}" role="img" aria-label="Coffee grinder"
           class="grinder ${m.grinding ? "running" : ""}">
        <defs>
          ${MATERIALS}
          <pattern id="beans" width="16" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(-12)">
            <rect width="16" height="12" fill="#1e0f07"/>
            <g class="bean"><ellipse cx="4.5" cy="3.6" rx="4" ry="2.8" transform="rotate(25 4.5 3.6)"/><path d="M2.2,2.4 q2.3,0.5 4.6,2.5" class="seam"/></g>
            <g class="bean"><ellipse cx="12" cy="8.8" rx="4" ry="2.8" transform="rotate(-30 12 8.8)"/><path d="M9.8,10.2 q2.3,-0.5 4.4,-2.7" class="seam"/></g>
            <g class="bean"><ellipse cx="12.6" cy="1.8" rx="3.2" ry="2.3" transform="rotate(70 12.6 1.8)"/></g>
            <g class="bean"><ellipse cx="3.6" cy="10.4" rx="3.2" ry="2.3" transform="rotate(-60 3.6 10.4)"/></g>
          </pattern>
          <linearGradient id="clear" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#ffffff" stop-opacity="0.22"/>
            <stop offset="0.1" stop-color="#ffffff" stop-opacity="0.05"/>
            <stop offset="0.85" stop-color="#ffffff" stop-opacity="0.03"/>
            <stop offset="1" stop-color="#ffffff" stop-opacity="0.2"/>
          </linearGradient>
          <linearGradient id="smokeJar" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#0d0f12" stop-opacity="0.85"/>
            <stop offset="0.2" stop-color="#2a2e34" stop-opacity="0.6"/>
            <stop offset="0.6" stop-color="#3a3f46" stop-opacity="0.5"/>
            <stop offset="1" stop-color="#0d0f12" stop-opacity="0.85"/>
          </linearGradient>
          <linearGradient id="cavity" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#050506"/>
            <stop offset="1" stop-color="#1e2125"/>
          </linearGradient>
          <clipPath id="hopperClip"><path d="${hopper}"/></clipPath>
          <clipPath id="jarClip"><path d="${jar}"/></clipPath>
        </defs>
        <ellipse cx="160" cy="279" rx="82" ry="6" class="floor"/>

        <!-- bean hopper: clear jar on a black neck, black lid -->
        <rect x="124" y="98" width="72" height="18" rx="3" fill="url(#plastic)"/>
        <g class="${hopperClass}" data-entity="${m.ids.grinder_beans_remaining || ""}">
          <g clip-path="url(#hopperClip)">
            <rect x="110" y="${top}" width="100" height="${bottom - top}" class="hopper-glass"/>
            <g class="beans-fill">
              <rect x="110" y="${beanY.toFixed(1)}" width="100" height="${bottom}" fill="url(#beans)"/>
              <path d="M104,${beanY.toFixed(1)} q8,-4 16,0 t16,0 t16,0 t16,0 t16,0 t16,0 t16,0 v4 h-112z" fill="url(#beans)"/>
            </g>
            <rect x="110" y="${top}" width="100" height="${bottom - top}" fill="url(#clear)"/>
          </g>
          <path d="${hopper}" class="hopper-edge"/>
          <rect x="119" y="${top + 6}" width="3.5" height="${bottom - top - 18}" rx="1.7" class="glint"/>
          ${m.beans === undefined ? `<text x="160" y="74" class="tank-q">?</text>` : ""}
          <g filter="url(#soft)">
            <rect x="109" y="${top - 13}" width="102" height="17" rx="8" fill="url(#plastic)"/>
          </g>
          <rect x="109" y="${top - 13}" width="102" height="17" rx="8" fill="url(#topLight)"/>
        </g>

        <g class="body">
          <!-- stainless side column and the dark back of the jar bay -->
          <rect x="102" y="176" width="96" height="74" fill="url(#cavity)"/>
          <rect x="196" y="176" width="28" height="76" fill="url(#steelDim)"/>
          <rect x="196" y="176" width="28" height="18" fill="url(#ao)"/>
          <!-- head: buttons, badge, dose knob -->
          <g filter="url(#soft)"><path d="${head}" fill="url(#chrome)"/></g>
          <path d="${head}" fill="url(#headLight)"/>
          <path d="M103,136 C103,124 110,118 122,118 H198 C210,118 217,124 217,136" class="highlight"/>
          <rect x="98" y="174" width="124" height="7" rx="2" fill="url(#chromeDim)"/>
          ${[108, 128]
            .map(
              (x) => `<rect x="${x}" y="124" width="13" height="8" rx="3" class="key ${m.grinding ? "start on" : ""}"/>`
            )
            .join("")}
          ${
            mini
              ? ""
              : `<ellipse cx="134" cy="152" rx="24" ry="7.5" fill="url(#recess)" stroke="url(#chrome)" stroke-width="1.3"/>
                 <text x="134" y="154.6" class="badge-text small">De'Longhi</text>`
          }
          <g data-entity="${m.ids.grinder_last_beans || ""}" class="controls">
            ${Array.from({ length: 9 }, (_, i) => {
              const a = ((-200 + i * 30) * Math.PI) / 180;
              return `<circle cx="${(198 + Math.cos(a) * 13.5).toFixed(1)}" cy="${(150 + Math.sin(a) * 13.5).toFixed(1)}" r="0.8" class="dial-dot"/>`;
            }).join("")}
            <circle cx="198" cy="150" r="10" fill="url(#chromeDim)"/>
            <circle cx="198" cy="150" r="7" fill="url(#chromeBall)"/>
            <line x1="198" y1="150" x2="${m.lastDose ? (198 + 6 * Math.cos(((-200 + clamp(m.lastDose / 20) * 240) * Math.PI) / 180)).toFixed(1) : 192}" y2="${m.lastDose ? (150 + 6 * Math.sin(((-200 + clamp(m.lastDose / 20) * 240) * Math.PI) / 180)).toFixed(1) : 148}" class="dial-mark"/>
          </g>
          <rect x="140" y="181" width="16" height="7" rx="2" fill="url(#plastic)"/>
        </g>

        <!-- ground coffee jar: smoked, black handle on the left -->
        <g class="grounds">${grounds}</g>
        <g class="basket" data-entity="${m.ids.grinder_last_run || ""}">
          <path d="M108,204 h-8 a9,9 0 0 0 -9,9 v14 a9,9 0 0 0 9,9 h8" class="jar-handle-edge"/>
          <path d="M108,204 h-8 a9,9 0 0 0 -9,9 v14 a9,9 0 0 0 9,9 h8" class="jar-handle"/>
          ${
            showGrounds
              ? `<g clip-path="url(#jarClip)"><rect x="104" y="${m.grinding ? 238 : 228}" width="90" height="24" class="${
                  m.grinding ? "pile growing" : "pile"
                }"/></g>`
              : ""
          }
          <path d="${jar}" fill="url(#smokeJar)"/>
          <path d="${jar}" class="jar-edge"/>
          <rect x="106" y="190" width="82" height="8" rx="3" fill="url(#plastic)"/>
          <rect x="112" y="206" width="2.6" height="30" rx="1.3" class="glint"/>
          ${[214, 224, 234].map((y) => `<line x1="180" x2="185" y1="${y}" y2="${y}" class="tick"/>`).join("")}
        </g>

        <!-- base: black plinth with chrome lip and power switch -->
        <g filter="url(#soft)"><rect x="92" y="248" width="138" height="28" rx="13" fill="url(#plastic)"/></g>
        <rect x="100" y="246" width="122" height="5" rx="2.5" fill="url(#chromeDim)"/>
        <g class="rocker"><rect x="205" y="257" width="11" height="12" rx="2.5"/><circle cx="210.5" cy="263" r="2.2"/></g>
      </svg>`;
  }
}

// Shared materials: brushed steel, chrome, black plastic, soft shadows
const MATERIALS = `
  <linearGradient id="chrome" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#5b6168"/>
    <stop offset="0.07" stop-color="#9aa1a9"/>
    <stop offset="0.2" stop-color="#e4e8eb"/>
    <stop offset="0.34" stop-color="#b3bac1"/>
    <stop offset="0.52" stop-color="#f3f5f7"/>
    <stop offset="0.72" stop-color="#a7aeb6"/>
    <stop offset="0.9" stop-color="#cdd2d7"/>
    <stop offset="1" stop-color="#686e76"/>
  </linearGradient>
  <linearGradient id="chromeDim" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#4c5157"/>
    <stop offset="0.35" stop-color="#b9bfc5"/>
    <stop offset="0.6" stop-color="#e6e9ec"/>
    <stop offset="1" stop-color="#5a5f66"/>
  </linearGradient>
  <linearGradient id="steelDim" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#4f545b"/>
    <stop offset="0.2" stop-color="#8f969e"/>
    <stop offset="0.5" stop-color="#c3c9ce"/>
    <stop offset="0.8" stop-color="#8f969e"/>
    <stop offset="1" stop-color="#4f545b"/>
  </linearGradient>
  <radialGradient id="chromeBall" cx="0.35" cy="0.3" r="0.75">
    <stop offset="0" stop-color="#ffffff"/>
    <stop offset="0.35" stop-color="#cfd4d9"/>
    <stop offset="0.75" stop-color="#7b8189"/>
    <stop offset="1" stop-color="#4a4f55"/>
  </radialGradient>
  <linearGradient id="headLight" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#fff" stop-opacity="0.35"/>
    <stop offset="0.22" stop-color="#fff" stop-opacity="0"/>
    <stop offset="0.78" stop-color="#000" stop-opacity="0"/>
    <stop offset="1" stop-color="#000" stop-opacity="0.3"/>
  </linearGradient>
  <linearGradient id="topLight" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#fff" stop-opacity="0.4"/>
    <stop offset="0.5" stop-color="#fff" stop-opacity="0"/>
    <stop offset="1" stop-color="#000" stop-opacity="0.25"/>
  </linearGradient>
  <linearGradient id="ao" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#000" stop-opacity="0.55"/>
    <stop offset="1" stop-color="#000" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="plastic" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#3b3e43"/>
    <stop offset="0.35" stop-color="#1d1f22"/>
    <stop offset="1" stop-color="#0b0c0d"/>
  </linearGradient>
  <linearGradient id="smokeLid" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#4a4038"/>
    <stop offset="1" stop-color="#1a1613"/>
  </linearGradient>
  <linearGradient id="rubber" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#4a4e54"/>
    <stop offset="0.3" stop-color="#1c1e21"/>
    <stop offset="1" stop-color="#060607"/>
  </linearGradient>
  <radialGradient id="recess" cx="0.5" cy="0.35" r="0.7">
    <stop offset="0" stop-color="#2c3036"/>
    <stop offset="1" stop-color="#0a0b0d"/>
  </radialGradient>
  <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#3a3e44"/>
    <stop offset="0.12" stop-color="#16181b"/>
    <stop offset="1" stop-color="#0b0c0e"/>
  </linearGradient>
  <linearGradient id="water" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#8fd0ff" stop-opacity="0.7"/>
    <stop offset="1" stop-color="#2b78d6" stop-opacity="0.8"/>
  </linearGradient>
  <linearGradient id="ceramic" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#b9bdc3"/>
    <stop offset="0.35" stop-color="#ffffff"/>
    <stop offset="0.7" stop-color="#eef0f2"/>
    <stop offset="1" stop-color="#a9aeb5"/>
  </linearGradient>
  <filter id="glow" x="-80%" y="-80%" width="260%" height="260%">
    <feGaussianBlur stdDeviation="1.6" result="b"/>
    <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="soft" x="-20%" y="-20%" width="140%" height="150%">
    <feDropShadow dx="0" dy="3" stdDeviation="3.5" flood-color="#000" flood-opacity="0.5"/>
  </filter>`;

const STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; }
  .header {
    display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
    padding: 14px 16px 6px;
  }
  .title { font-size: 1.15em; font-weight: 500; flex: 1 1 auto; }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .chip {
    font-size: 0.8em; padding: 3px 10px; border-radius: 999px; cursor: pointer;
    background: var(--secondary-background-color); color: var(--secondary-text-color);
  }
  .chip b { font-weight: 700; }
  .chip.ready { background: rgba(76, 175, 80, 0.18); color: #66bb6a; }
  .chip.brew { background: rgba(176, 122, 79, 0.25); color: #d39a6a; }
  .chip.heat { background: rgba(255, 154, 60, 0.18); color: #ff9a3c; }
  .chip.grind { background: rgba(255, 154, 60, 0.18); color: #ff9a3c; }
  .chip.water { background: rgba(80, 160, 240, 0.18); color: #6fb2f2; }
  .chip.beans { background: rgba(176, 122, 79, 0.22); color: #c99068; }
  .chip.danger { background: rgba(244, 67, 54, 0.2); color: #ff5252; font-weight: 600; }
  .toggle {
    border: none; background: var(--secondary-background-color); border-radius: 999px;
    width: 32px; height: 32px; cursor: pointer; font-size: 15px; flex: 0 0 auto;
    color: var(--primary-text-color); padding: 0;
  }
  .toggle.lit { color: #66bb6a; box-shadow: inset 0 0 0 1.5px rgba(102, 187, 106, 0.6); }
  .toggle.warn { box-shadow: inset 0 0 0 1.5px #ff5252; }
  .toggle.armed { background: #ff9a3c; color: #000; font-size: 12px; font-weight: 700; }

  .scene {
    margin: 4px 12px 0; border-radius: 18px;
    background: radial-gradient(120% 90% at 50% 10%, #2a2e36 0%, #15171c 70%);
  }
  ha-card.bare .scene { margin-top: 12px; }
  svg { width: 100%; height: auto; display: block; }
  .full svg { max-height: 300px; }
  .stats {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px;
    padding: 10px 12px 14px;
  }
  .stat {
    background: var(--secondary-background-color); border-radius: 12px;
    padding: 8px 6px; text-align: center; cursor: pointer; min-width: 0;
  }
  .stat .value { font-size: 1.05em; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .stat .label { font-size: 0.72em; color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: 0.4px; }
  .stat .sub { font-size: 0.72em; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .stat.danger .value { color: #ff5252; }

  /* scene parts */
  .floor { fill: #000; opacity: 0.45; filter: blur(3px); }
  .sheen-line { fill: none; stroke: rgba(255, 255, 255, 0.08); stroke-width: 1; }
  .highlight { fill: none; stroke: rgba(255, 255, 255, 0.6); stroke-width: 1; }
  .crease { stroke: rgba(0, 0, 0, 0.3); stroke-width: 1; }
  .grille-band { stroke: #3a3f46; stroke-width: 3.2; stroke-linecap: round; }
  .grille { stroke: #9aa1a9; stroke-width: 0.8; }
  .hole { fill: #0b0c0e; stroke: rgba(255, 255, 255, 0.35); stroke-width: 0.6; }
  .rocker rect { fill: #121315; stroke: rgba(255, 255, 255, 0.18); stroke-width: 0.8; }
  .rocker circle { fill: none; stroke: rgba(255, 255, 255, 0.55); stroke-width: 0.9; }
  .badge-text { fill: #eef1f4; font: italic 700 9px Georgia, "Times New Roman", serif; text-anchor: middle; letter-spacing: 0.2px; }
  .icon { fill: none; stroke: #e8ebee; stroke-width: 0.9; stroke-linecap: round; stroke-linejoin: round; }
  .led { fill: none; stroke: transparent; stroke-width: 1.4; }
  .led.dim { stroke: rgba(255, 255, 255, 0.08); }
  .led.on { stroke: #ffffff; }
  .led.blink { stroke: #ffffff; animation: blink 1.1s ease-in-out infinite; }
  @keyframes blink { 0%, 100% { opacity: 0.15; } 50% { opacity: 1; } }
  .led-descale { fill: #ff9a3c; animation: blink 1.4s ease-in-out infinite; }
  .machine.off .panel .icon { opacity: 0.45; }
  .tank-glass { fill: rgba(170, 210, 255, 0.07); }
  .tank-edge { fill: none; stroke: rgba(200, 225, 255, 0.4); stroke-width: 1.2; }
  .tick { stroke: rgba(255, 255, 255, 0.35); stroke-width: 0.8; }
  .wave { fill: #b5ddff; opacity: 0.45; animation: wave 3.5s linear infinite; }
  @keyframes wave { from { transform: translateX(0); } to { transform: translateX(-32px); } }
  .tank.low .tank-edge { stroke: #ff5252; animation: blink 1.6s ease-in-out infinite; }
  .tank.low .water { filter: hue-rotate(150deg) saturate(1.4); }
  .tank.unknown .water, .tank.unknown .wave { display: none; }
  .tank-q { fill: rgba(255, 255, 255, 0.5); font: 700 18px sans-serif; text-anchor: middle; }
  .tank, .panel, .cup, .hopper, .controls, .basket { cursor: pointer; }
  .cup-handle { fill: none; stroke: #e4e7ea; stroke-width: 3.2; }
  .cup-rim { fill: rgba(0, 0, 0, 0.18); stroke: rgba(255, 255, 255, 0.95); stroke-width: 1; }
  .coffee { fill: #2e170b; }
  .crema { fill: #a8703f; }
  .coffee.filling, .crema.filling { animation: rise 18s ease-out forwards; }
  @keyframes rise { from { transform: translateY(0); } to { transform: translateY(-14px); } }
  .stream {
    stroke: #5a2f17; stroke-width: 1.8; stroke-linecap: round;
    stroke-dasharray: 5 3; animation: pour 0.45s linear infinite;
  }
  @keyframes pour { to { stroke-dashoffset: -8; } }
  .steam {
    fill: none; stroke: rgba(255, 255, 255, 0.5); stroke-width: 2; stroke-linecap: round;
    opacity: 0; animation: steam 2.6s ease-out infinite; pointer-events: none;
  }
  @keyframes steam {
    0% { opacity: 0; transform: translateY(4px); }
    30% { opacity: 0.6; }
    100% { opacity: 0; transform: translateY(-20px); }
  }

  .hopper-glass { fill: rgba(220, 230, 240, 0.05); }
  .hopper-edge { fill: none; stroke: rgba(235, 240, 245, 0.45); stroke-width: 1.2; }
  .glint { fill: rgba(255, 255, 255, 0.16); }
  .bean ellipse { fill: #5e351b; stroke: #1f1007; stroke-width: 0.5; }
  .bean .seam { fill: none; stroke: #1f1007; stroke-width: 0.8; stroke-linecap: round; }
  .hopper.low .hopper-edge { stroke: #ff5252; stroke-width: 1.6; animation: blink 1.6s ease-in-out infinite; }
  .hopper.unknown .beans-fill { display: none; }
  .grinder.running .beans-fill { animation: jitter 0.18s linear infinite; }
  .grinder.running .body { animation: shake 0.12s linear infinite; }
  @keyframes jitter { 0%, 100% { transform: translate(0, 0); } 50% { transform: translate(0.5px, 0.7px); } }
  @keyframes shake { 0%, 100% { transform: translateX(0); } 50% { transform: translateX(0.5px); } }
  .dial-dot { fill: rgba(30, 33, 37, 0.75); }
  .dial-mark { stroke: #2a2e34; stroke-width: 1.6; stroke-linecap: round; }
  .badge-text.small { font-size: 7px; }
  .jar-handle-edge { fill: none; stroke: rgba(255, 255, 255, 0.18); stroke-width: 7.6; stroke-linecap: round; }
  .jar-handle { fill: none; stroke: #111214; stroke-width: 6; stroke-linecap: round; }
  .jar-edge { fill: none; stroke: rgba(255, 255, 255, 0.22); stroke-width: 1; }
  .key { fill: #22252a; stroke: rgba(255, 255, 255, 0.2); stroke-width: 0.6; }
  .key.start.on { fill: #ff9a3c; stroke: #ffbe7a; }
  .ground { fill: #3e2312; animation: fall 0.6s linear infinite; }
  @keyframes fall { from { transform: translateY(0); opacity: 1; } to { transform: translateY(16px); opacity: 0.2; } }
  .pile { fill: #3e2312; }
  .pile.growing { animation: heap 10s ease-out forwards; }
  @keyframes heap { from { transform: translateY(0); } to { transform: translateY(-8px); } }

  /* compact */
  ha-card.compact { padding: 10px 14px; height: 100%; box-sizing: border-box; }
  .row { display: flex; align-items: center; gap: 14px; cursor: pointer; }
  .row .info { flex: 1 1 auto; }
  .row .toggle + .toggle { margin-left: -6px; }
  .mini {
    flex: 0 0 auto; width: 78px; border-radius: 12px; overflow: hidden;
    background: radial-gradient(120% 90% at 50% 10%, #2a2e36 0%, #15171c 70%);
  }
  .info { min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .compact .title { font-size: 1em; font-weight: 500; }
  .status { font-size: 0.9em; color: var(--secondary-text-color); }
  .status.ready { color: #66bb6a; font-weight: 500; }
  .status.brew { color: #d39a6a; font-weight: 500; }
  .status.heat, .status.grind { color: #ff9a3c; font-weight: 500; }
  .status.danger { color: #ff5252; font-weight: 600; }
  .status.beans { color: #c99068; }
  .pills { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 2px; }
  .pills .chip { font-size: 0.75em; padding: 2px 8px; }

  /* tile: mimics mushroom/tile cards (and follows their theme variables) */
  ha-card.tile {
    --tone: var(--secondary-text-color, #9b9b9b);
    padding: var(--spacing, 12px); box-sizing: border-box; height: 100%;
  }
  ha-card.tile.tone-ready { --tone: var(--green-color, #4caf50); }
  ha-card.tile.tone-brew { --tone: #b07a4f; }
  ha-card.tile.tone-beans { --tone: #b07a4f; }
  ha-card.tile.tone-heat, ha-card.tile.tone-grind { --tone: var(--orange-color, #ff9800); }
  ha-card.tile.tone-danger { --tone: var(--red-color, #f44336); }
  .tile-row { display: flex; align-items: center; gap: var(--spacing, 12px); cursor: pointer; min-width: 0; }
  .badge {
    flex: 0 0 auto; width: var(--icon-size, 40px); height: var(--icon-size, 40px);
    border-radius: var(--icon-border-radius, 50%);
    background: color-mix(in srgb, var(--tone) 20%, transparent);
    color: var(--tone);
    display: flex; align-items: center; justify-content: center;
  }
  .badge svg { width: 62%; height: 62%; overflow: visible; }
  .g-line { fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linejoin: round; stroke-linecap: round; }
  .g-fill { fill: currentColor; opacity: 0.55; }
  .g-steam { fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; animation: blink 2s ease-in-out infinite; }
  .tile-text { min-width: 0; display: flex; flex-direction: column; }
  .tile .primary {
    font-weight: var(--card-primary-font-weight, 500);
    font-size: var(--card-primary-font-size, 14px);
    line-height: var(--card-primary-line-height, 20px);
    color: var(--card-primary-color, var(--primary-text-color));
    letter-spacing: var(--card-primary-letter-spacing, 0.1px);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .tile .secondary {
    font-weight: var(--card-secondary-font-weight, 400);
    font-size: var(--card-secondary-font-size, 12px);
    line-height: var(--card-secondary-line-height, 16px);
    color: var(--card-secondary-color, var(--secondary-text-color));
    letter-spacing: var(--card-secondary-letter-spacing, 0.4px);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  @media (prefers-reduced-motion: reduce) {
    * { animation: none !important; }
  }
`;

const CARDS = [
  ["delonghi-dedica-card", DedicaCard, "De'Longhi Dedica", "The espresso machine: state, water tank, brews and descaling."],
  ["delonghi-grinder-card", GrinderCard, "De'Longhi Dedica grinder", "The grinder: bean hopper level, grinds and the last dose."],
];
window.customCards = window.customCards || [];
for (const [type, cls, name, description] of CARDS) {
  if (customElements.get(type)) continue;
  customElements.define(type, cls);
  window.customCards.push({
    type,
    name,
    description,
    preview: true,
    documentationURL: "https://github.com/pschmitt/homeassistant-delonghi-dedica",
  });
}

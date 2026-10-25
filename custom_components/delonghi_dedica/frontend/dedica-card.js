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
    const tankTop = 46;
    const tankBottom = 246;
    const waterY = tankBottom - pct * (tankBottom - tankTop - 6);
    const brewing = m.state === "brewing";
    const leds = m.off ? "led" : tone === "heat" ? "led blink" : m.ready || brewing ? "led on" : "led dim";
    const cup = brewing || m.freshCup;
    // Coffee in the cup: rising while brewing, full after
    const coffee = cup
      ? `<g clip-path="url(#cupInside)"><rect x="124" y="${brewing ? 214 : 206}" width="56" height="48" class="${
          brewing ? "coffee filling" : "coffee"
        }"/></g>
         <ellipse cx="152" cy="${brewing ? 214 : 206}" rx="21" ry="3" class="${brewing ? "crema filling" : "crema"}"/>`
      : "";
    const stream = brewing
      ? `<line x1="146" y1="158" x2="148" y2="212" class="stream"/>
         <line x1="158" y1="158" x2="156" y2="212" class="stream" style="animation-delay:.3s"/>`
      : "";
    const steam =
      m.freshCup && !brewing
        ? [-8, 0, 8]
            .map(
              (dx, i) =>
                `<path d="M${152 + dx},198 c-6,-8 6,-12 0,-22 c-5,-7 4,-11 0,-17" class="steam" style="animation-delay:${(
                  i * 0.8
                ).toFixed(1)}s"/>`
            )
            .join("")
        : "";
    const tankClass = m.waterLow ? "tank low" : m.water === undefined ? "tank unknown" : "tank";
    return `
      <svg viewBox="${mini ? "30 10 260 270" : "0 0 320 290"}" role="img" aria-label="Espresso machine"
           class="${m.off ? "machine off" : "machine"}">
        <defs>
          <linearGradient id="steel" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#6f767f"/>
            <stop offset="0.18" stop-color="#c9ced4"/>
            <stop offset="0.45" stop-color="#eef1f4"/>
            <stop offset="0.75" stop-color="#aab1b9"/>
            <stop offset="1" stop-color="#5f656d"/>
          </linearGradient>
          <linearGradient id="dark" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#3a3f47"/>
            <stop offset="1" stop-color="#16181c"/>
          </linearGradient>
          <linearGradient id="water" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#7cc4ff" stop-opacity="0.85"/>
            <stop offset="1" stop-color="#1f6fd1" stop-opacity="0.9"/>
          </linearGradient>
          <linearGradient id="ceramic" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#c9ccd1"/>
            <stop offset="0.4" stop-color="#ffffff"/>
            <stop offset="1" stop-color="#b9bdc3"/>
          </linearGradient>
          <clipPath id="tankClip"><rect x="232" y="${tankTop}" width="40" height="${tankBottom - tankTop}" rx="9"/></clipPath>
          <clipPath id="cupInside"><path d="M131,206 h42 l-4,34 a8,8 0 0 1 -8,7 h-18 a8,8 0 0 1 -8,-7z"/></clipPath>
          <filter id="glow" x="-80%" y="-80%" width="260%" height="260%">
            <feGaussianBlur stdDeviation="2.2" result="b"/>
            <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
          <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
            <feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#000" flood-opacity="0.45"/>
          </filter>
        </defs>
        <ellipse cx="160" cy="276" rx="130" ry="8" class="floor"/>

        <!-- water tank, at the back (shows at the side) -->
        <g class="${tankClass}" data-entity="${m.ids.tank_remaining || ""}">
          <rect x="232" y="${tankTop}" width="40" height="${tankBottom - tankTop}" rx="9" class="tank-glass"/>
          <g clip-path="url(#tankClip)">
            <rect x="220" y="${waterY.toFixed(1)}" width="70" height="${tankBottom}" fill="url(#water)" class="water"/>
            <path d="M212,${waterY.toFixed(1)} q8,-4 16,0 t16,0 t16,0 t16,0 t16,0 v6 h-80z" class="wave"/>
          </g>
          ${[0.25, 0.5, 0.75]
            .map((f) => {
              const y = tankBottom - f * (tankBottom - tankTop - 6);
              return `<line x1="262" x2="272" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" class="tick"/>`;
            })
            .join("")}
          <rect x="232" y="${tankTop}" width="40" height="${tankBottom - tankTop}" rx="9" class="tank-edge"/>
          <rect x="236" y="${tankTop - 8}" width="32" height="10" rx="4" class="tank-lid"/>
          ${m.water === undefined ? `<text x="252" y="152" class="tank-q">?</text>` : ""}
        </g>

        <g filter="url(#shadow)">
          <!-- cup warmer tray -->
          <rect x="62" y="20" width="176" height="14" rx="4" fill="url(#dark)"/>
          ${Array.from({ length: 9 }, (_, i) => `<line x1="${76 + i * 18}" y1="24" x2="${84 + i * 18}" y2="30" class="grille"/>`).join("")}
          <!-- body -->
          <rect x="68" y="32" width="164" height="236" rx="10" fill="url(#steel)"/>
          <rect x="68" y="32" width="164" height="236" rx="10" class="edge"/>
        </g>

        <!-- control panel -->
        <g class="panel" data-entity="${m.ids.heated_up || ""}">
          <rect x="84" y="46" width="132" height="40" rx="12" class="panel-glass"/>
          ${[
            [106, `<path d="M-4,-4 h8 v4 a4,4 0 0 1 -8,0z M4,-2 h2 a1.6,1.6 0 0 1 0,3.2 h-2" class="icon"/>`],
            [134, `<path d="M-8,-4 h6 v4 a3,3 0 0 1 -6,0z M2,-4 h6 v4 a3,3 0 0 1 -6,0z" class="icon"/>`],
            [162, `<path d="M-4,4 c-2,-3 2,-4 0,-8 M0,4 c-2,-3 2,-4 0,-8 M4,4 c-2,-3 2,-4 0,-8" class="icon"/>`],
            [194, `<path d="M-3.2,-3.6 a5,5 0 1 0 6.4,0 M0,-6 v5" class="icon"/>`],
          ]
            .map(
              ([x, icon], i) => `
            <g transform="translate(${x} 66)">
              <circle r="12" class="btn"/>
              <circle r="12" class="${leds}" style="animation-delay:${(i * 0.15).toFixed(2)}s" filter="url(#glow)"/>
              ${icon}
            </g>`
            )
            .join("")}
          ${
            m.descaleDue || m.descaling
              ? `<circle cx="210" cy="52" r="3" class="led-descale" filter="url(#glow)"/>`
              : ""
          }
        </g>
        ${mini ? "" : `<text x="150" y="106" class="brand">D E D I C A</text>`}

        <!-- group head + portafilter -->
        <rect x="116" y="116" width="72" height="16" rx="5" fill="url(#dark)"/>
        <path d="M120,132 h64 l-6,18 a6,6 0 0 1 -6,4 h-40 a6,6 0 0 1 -6,-4z" fill="url(#steel)" class="edge"/>
        <path d="M180,136 L268,150 a7,7 0 0 1 -2,13 L178,150z" class="handle"/>
        <rect x="142" y="152" width="8" height="7" rx="2" fill="#555b63"/>
        <rect x="154" y="152" width="8" height="7" rx="2" fill="#555b63"/>
        ${stream}

        <!-- steam wand -->
        <path d="M70,112 q-14,4 -16,24 l-6,74" class="wand"/>
        <circle cx="48" cy="212" r="3" fill="#8b9199"/>

        <!-- cup -->
        <g class="cup ${cup ? "" : "empty"}" data-entity="${m.ids.last_brew_at || ""}">
          <path d="M173,214 h6 a9,9 0 0 1 0,18 h-6" class="cup-handle"/>
          <path d="M128,204 h48 l-4,37 a10,10 0 0 1 -10,9 h-20 a10,10 0 0 1 -10,-9z" fill="url(#ceramic)"/>
          ${coffee}
          <ellipse cx="152" cy="204" rx="24" ry="3.5" class="cup-rim"/>
        </g>
        <g class="steamgroup">${steam}</g>

        <!-- drip tray -->
        <rect x="76" y="250" width="148" height="18" rx="5" fill="url(#dark)"/>
        ${Array.from({ length: 7 }, (_, i) => `<rect x="${88 + i * 18}" y="254" width="12" height="3" rx="1.5" class="slot"/>`).join("")}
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
    const top = 3 + (1 - level) * 11;
    const glyph = `
      <defs><clipPath id="hop"><path d="M4 3h16l-4 11H8z"/></clipPath></defs>
      <rect x="0" y="${top.toFixed(1)}" width="24" height="24" clip-path="url(#hop)" class="g-fill"/>
      <path d="M4 3h16l-4 11H8z" class="g-line"/>
      <path d="M8 14h8v6.5a1.5 1.5 0 0 1-1.5 1.5h-5A1.5 1.5 0 0 1 8 20.5z" class="g-line"/>
      ${m.grinding ? `<path d="M12 22v1.6" class="g-steam"/>` : ""}`;
    return this._tileCard(tone, glyph, m.title, parts.join(" · "), m.ids.grinding, m.ids.grinder_beans_remaining);
  }

  _svg(m, mini = false) {
    const pct = m.beansPct ?? 0;
    // Hopper: a truncated cone, wide at the top
    const top = 26;
    const bottom = 124;
    const beanY = bottom - pct * (bottom - top - 8);
    const showGrounds = m.grinding || m.fresh;
    const grounds = m.grinding
      ? Array.from({ length: 9 }, (_, i) => {
          const x = 154 + ((i * 37) % 13);
          return `<circle cx="${x}" cy="226" r="${(1.2 + (i % 3) * 0.5).toFixed(1)}" class="ground" style="animation-delay:${(i * 0.13).toFixed(2)}s"/>`;
        }).join("")
      : "";
    const hopperClass = m.low ? "hopper low" : m.beans === undefined ? "hopper unknown" : "hopper";
    const dose = m.lastDose ? `${Math.round(m.lastDose)}g` : "--";
    return `
      <svg viewBox="${mini ? "70 4 180 276" : "0 0 320 290"}" role="img" aria-label="Coffee grinder"
           class="grinder ${m.grinding ? "running" : ""}">
        <defs>
          <linearGradient id="gsteel" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#6f767f"/>
            <stop offset="0.2" stop-color="#cfd4da"/>
            <stop offset="0.5" stop-color="#f1f3f5"/>
            <stop offset="0.8" stop-color="#a5acb4"/>
            <stop offset="1" stop-color="#5c626a"/>
          </linearGradient>
          <linearGradient id="gdark" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#3a3f47"/>
            <stop offset="1" stop-color="#15171b"/>
          </linearGradient>
          <linearGradient id="smoke" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#ffffff" stop-opacity="0.05"/>
            <stop offset="0.3" stop-color="#ffffff" stop-opacity="0.22"/>
            <stop offset="0.38" stop-color="#ffffff" stop-opacity="0.04"/>
            <stop offset="1" stop-color="#ffffff" stop-opacity="0.08"/>
          </linearGradient>
          <pattern id="beans" width="18" height="13" patternUnits="userSpaceOnUse" patternTransform="rotate(-12)">
            <rect width="18" height="13" fill="#3b2314"/>
            <g class="bean"><ellipse cx="5" cy="4" rx="4.6" ry="3.2" transform="rotate(25 5 4)"/><path d="M2.4,2.6 q2.6,0.6 5.2,2.8" class="seam"/></g>
            <g class="bean"><ellipse cx="13.5" cy="9.5" rx="4.6" ry="3.2" transform="rotate(-30 13.5 9.5)"/><path d="M11,11 q2.6,-0.6 5,-3" class="seam"/></g>
            <g class="bean"><ellipse cx="14" cy="2" rx="3.6" ry="2.6" transform="rotate(70 14 2)"/></g>
            <g class="bean"><ellipse cx="4" cy="11.5" rx="3.6" ry="2.6" transform="rotate(-60 4 11.5)"/></g>
          </pattern>
          <clipPath id="hopperClip"><path d="M98,${top} h124 l-26,${bottom - top} h-72z"/></clipPath>
          <clipPath id="basketClip"><path d="M134,236 h52 l-4,14 a6,6 0 0 1 -6,4 h-32 a6,6 0 0 1 -6,-4z"/></clipPath>
          <filter id="gshadow" x="-20%" y="-20%" width="140%" height="140%">
            <feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#000" flood-opacity="0.45"/>
          </filter>
          <filter id="lcd" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="1.2" result="b"/>
            <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
        </defs>
        <ellipse cx="160" cy="278" rx="90" ry="7" class="floor"/>

        <!-- hopper with beans -->
        <g class="${hopperClass}" data-entity="${m.ids.grinder_beans_remaining || ""}">
          <g clip-path="url(#hopperClip)">
            <rect x="90" y="${top}" width="140" height="${bottom - top}" class="hopper-glass"/>
            <g class="beans-fill">
              <rect x="90" y="${beanY.toFixed(1)}" width="140" height="${bottom}" fill="url(#beans)"/>
              <path d="M90,${beanY.toFixed(1)} q10,-5 20,0 t20,0 t20,0 t20,0 t20,0 t20,0 t20,0 v4 h-140z" fill="url(#beans)"/>
            </g>
          </g>
          <path d="M98,${top} h124 l-26,${bottom - top} h-72z" fill="url(#smoke)" class="hopper-edge"/>
          ${m.beans === undefined ? `<text x="160" y="86" class="tank-q">?</text>` : ""}
          <!-- lid -->
          <rect x="92" y="${top - 12}" width="136" height="14" rx="6" fill="url(#gdark)"/>
          <rect x="146" y="${top - 18}" width="28" height="7" rx="3" fill="#2a2e34"/>
        </g>

        <g class="body" filter="url(#gshadow)">
          <rect x="120" y="${bottom}" width="80" height="12" rx="3" fill="url(#gdark)"/>
          <path d="M112,${bottom + 10} h96 a8,8 0 0 1 8,8 v128 a8,8 0 0 1 -8,8 h-96 a8,8 0 0 1 -8,-8 v-128 a8,8 0 0 1 8,-8z" fill="url(#gsteel)"/>
        </g>
        <!-- dial and display -->
        <g data-entity="${m.ids.grinder_last_beans || ""}" class="controls">
          <circle cx="160" cy="164" r="17" fill="url(#gdark)"/>
          <circle cx="160" cy="164" r="17" class="dial-ring"/>
          <line x1="160" y1="164" x2="160" y2="151" class="dial-mark"/>
          <rect x="136" y="190" width="48" height="18" rx="4" class="lcd-bg"/>
          <text x="160" y="203.5" class="lcd ${m.grinding ? "on" : ""}" filter="url(#lcd)">${m.grinding ? "≡≡≡" : dose}</text>
        </g>
        ${mini ? "" : `<text x="160" y="146" class="brand">D E D I C A</text>`}

        <!-- spout, holder fork and basket -->
        <rect x="150" y="214" width="20" height="10" rx="2" fill="url(#gdark)"/>
        <path d="M124,232 h16 M180,232 h16" class="fork"/>
        <g class="grounds">${grounds}</g>
        <g class="basket" data-entity="${m.ids.grinder_last_run || ""}">
          <path d="M130,234 h60 l-5,18 a7,7 0 0 1 -7,5 h-36 a7,7 0 0 1 -7,-5z" fill="url(#gsteel)"/>
          ${
            showGrounds
              ? `<g clip-path="url(#basketClip)"><rect x="128" y="${m.grinding ? 244 : 236}" width="64" height="30" class="${
                  m.grinding ? "pile growing" : "pile"
                }"/></g>`
              : ""
          }
          <path d="M190,240 L252,252 a6,6 0 0 1 -2,11 L188,252z" class="handle"/>
        </g>
        <rect x="100" y="270" width="120" height="8" rx="3" fill="url(#gdark)"/>
      </svg>`;
  }
}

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
  .floor { fill: #000; opacity: 0.35; }
  .edge { fill: none; stroke: rgba(255, 255, 255, 0.25); stroke-width: 1; }
  .grille { stroke: #555b63; stroke-width: 2; stroke-linecap: round; }
  .slot { fill: #0b0c0e; }
  .brand { fill: rgba(40, 44, 50, 0.55); font: 700 8px sans-serif; text-anchor: middle; letter-spacing: 1px; }
  .handle { fill: #1d1f23; stroke: #34383f; stroke-width: 1; }
  .wand { fill: none; stroke: #9aa1a9; stroke-width: 5; stroke-linecap: round; }
  .panel-glass { fill: #121418; stroke: rgba(255, 255, 255, 0.12); }
  .btn { fill: #22252b; stroke: rgba(255, 255, 255, 0.15); }
  .icon { fill: none; stroke: #d6dadf; stroke-width: 1.2; stroke-linecap: round; stroke-linejoin: round; }
  .led { fill: none; stroke: transparent; stroke-width: 2.2; }
  .led.dim { stroke: rgba(255, 255, 255, 0.12); }
  .led.on { stroke: #f4f7fb; }
  .led.blink { stroke: #f4f7fb; animation: blink 1.1s ease-in-out infinite; }
  @keyframes blink { 0%, 100% { opacity: 0.15; } 50% { opacity: 1; } }
  .led-descale { fill: #ff9a3c; animation: blink 1.4s ease-in-out infinite; }
  .machine.off .panel, .machine.off .cup { opacity: 0.6; }
  .tank-glass { fill: rgba(170, 210, 255, 0.08); }
  .tank-edge { fill: none; stroke: rgba(190, 220, 255, 0.45); stroke-width: 1.5; }
  .tank-lid { fill: #2a2e34; }
  .tick { stroke: rgba(255, 255, 255, 0.35); stroke-width: 1; }
  .wave { fill: #9ed3ff; opacity: 0.55; animation: wave 3.5s linear infinite; }
  @keyframes wave { from { transform: translateX(0); } to { transform: translateX(-32px); } }
  .tank.low .tank-edge { stroke: #ff5252; animation: blink 1.6s ease-in-out infinite; }
  .tank.low .water { filter: hue-rotate(150deg) saturate(1.4); }
  .tank.unknown .water, .tank.unknown .wave { display: none; }
  .tank-q { fill: rgba(255, 255, 255, 0.5); font: 700 20px sans-serif; text-anchor: middle; }
  .tank, .panel, .cup, .hopper, .controls, .basket { cursor: pointer; }
  .cup-handle { fill: none; stroke: #e2e5e9; stroke-width: 4; }
  .cup-rim { fill: none; stroke: rgba(255, 255, 255, 0.9); stroke-width: 1.2; }
  .cup.empty { opacity: 0.85; }
  .coffee { fill: #3b2012; }
  .crema { fill: #b77a45; }
  .coffee.filling, .crema.filling { animation: fill 18s ease-out forwards; }
  @keyframes fill { from { transform: translateY(0); } to { transform: translateY(-8px); } }
  .stream {
    stroke: #6b3a1e; stroke-width: 2.4; stroke-linecap: round;
    stroke-dasharray: 5 4; animation: pour 0.5s linear infinite;
  }
  @keyframes pour { to { stroke-dashoffset: -9; } }
  .steam {
    fill: none; stroke: rgba(255, 255, 255, 0.55); stroke-width: 2.5; stroke-linecap: round;
    opacity: 0; animation: steam 2.6s ease-out infinite; pointer-events: none;
  }
  @keyframes steam {
    0% { opacity: 0; transform: translateY(4px); }
    30% { opacity: 0.7; }
    100% { opacity: 0; transform: translateY(-22px); }
  }

  .hopper-glass { fill: rgba(200, 210, 225, 0.06); }
  .hopper-edge { stroke: rgba(220, 230, 245, 0.45); stroke-width: 1.5; }
  .bean ellipse { fill: #6b3f22; stroke: #2a160b; stroke-width: 0.6; }
  .bean .seam { fill: none; stroke: #2a160b; stroke-width: 0.9; stroke-linecap: round; }
  .hopper.low .hopper-edge { stroke: #ff5252; animation: blink 1.6s ease-in-out infinite; }
  .hopper.unknown .beans-fill { display: none; }
  .grinder.running .beans-fill { animation: jitter 0.18s linear infinite; }
  .grinder.running .body, .grinder.running .controls { animation: shake 0.12s linear infinite; }
  @keyframes jitter { 0%, 100% { transform: translate(0, 0); } 50% { transform: translate(0.6px, 0.8px); } }
  @keyframes shake { 0%, 100% { transform: translateX(0); } 50% { transform: translateX(0.7px); } }
  .dial-ring { fill: none; stroke: rgba(255, 255, 255, 0.25); stroke-width: 1.5; }
  .dial-mark { stroke: #ff9a3c; stroke-width: 2.5; stroke-linecap: round; }
  .lcd-bg { fill: #0b0d10; stroke: rgba(255, 255, 255, 0.1); }
  .lcd { fill: #7fd1ff; font: 700 11px monospace; text-anchor: middle; opacity: 0.75; }
  .lcd.on { fill: #ffb36b; opacity: 1; }
  .fork { stroke: #2a2e34; stroke-width: 5; stroke-linecap: round; }
  .ground { fill: #4a2a16; animation: fall 0.7s linear infinite; }
  @keyframes fall { from { transform: translateY(0); opacity: 1; } to { transform: translateY(16px); opacity: 0.2; } }
  .pile { fill: #4a2a16; }
  .pile.growing { animation: fill 10s ease-out forwards; }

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

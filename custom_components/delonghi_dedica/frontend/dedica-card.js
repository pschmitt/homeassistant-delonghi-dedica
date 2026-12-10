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

// Stroke icons on a 24 grid, inline: emoji and the U+23FB power glyph render
// differently (or not at all) across platforms.
const ICONS = {
  power: '<path d="M12 3v9"/><path d="M7.05 6.05a7 7 0 1 0 9.9 0"/>',
  flame: '<path d="M12 3c.8 3.2 5 5.2 5 10a5 5 0 0 1-10 0c0-2.2 1.1-3.7 2.3-4.7.1 1.9.9 3 2 3.2C11.6 9 10.9 6 12 3z"/>',
  drop: '<path d="M12 3.5s-6 6.6-6 10.5a6 6 0 0 0 12 0c0-3.9-6-10.5-6-10.5z"/>',
  bean: '<ellipse cx="12" cy="12" rx="6" ry="8.5" transform="rotate(35 12 12)"/><path d="M8.6 6.6c3.4 2.2-.4 8.6 6.8 10.8"/>',
  cup: '<path d="M5 9h11v5a5 5 0 0 1-5 5h-1a5 5 0 0 1-5-5z"/><path d="M16 11h1.5a2.5 2.5 0 0 1 0 5H16"/>',
  clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l2.5 1.5"/>',
  refill: '<path d="M4.5 12a7.5 7.5 0 0 1 13-5.1"/><path d="M18 3v4h-4"/><path d="M19.5 12a7.5 7.5 0 0 1-13 5.1"/><path d="M6 21v-4h4"/>',
  wrench: '<path d="M14.5 5.5a4 4 0 0 0 4.9 4.9l-8.9 8.9a2.1 2.1 0 0 1-3-3l8.9-8.9z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
};
const icon = (name) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;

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

  // One quiet row of numbers with hairline dividers; [label, value, sub,
  // entity, tone, level (0..1, drawn as a bar)]
  _stats(stats) {
    return `<div class="stats">${stats
      .map(
        ([label, value, sub, entity, tone, level]) =>
          `<div class="stat ${tone || ""}" data-entity="${entity || ""}">
             <div class="value">${value ?? "–"}</div>
             <div class="label">${label}</div>
             ${level !== undefined ? `<div class="bar"><div style="width: ${Math.round(clamp(level) * 100)}%"></div></div>` : sub ? `<div class="sub">${sub}</div>` : ""}
           </div>`
      )
      .join("")}</div>`;
  }

  // [action, icon name, title, entity, extra class]; "press:*" buttons need
  // a confirming tap
  _buttons(buttons) {
    if (!this._config.show_buttons) return "";
    const html = buttons
      .filter(([, , , entity]) => entity)
      .map(([action, name, title, entity, extra]) => {
        const armed = this._armed === action;
        return `<button class="toggle ${armed ? "armed" : ""} ${extra || ""}" data-action="${action}"
                        data-target="${entity}" title="${armed ? "Tap again to confirm" : title}"
                        aria-label="${armed ? "Tap again to confirm" : title}">${icon(armed ? "check" : name)}</button>`;
      })
      .join("");
    return html ? `<div class="buttons">${html}</div>` : "";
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

  _compactCard(model, svg, status, tone, meta, pills, buttons, entity) {
    return `
      <ha-card class="compact">
        <div class="row" data-entity="${entity || ""}">
          <div class="mini">${svg}</div>
          <div class="info">
            <div class="title">${model.title}</div>
            <div class="status"><span class="dot ${tone}"></span><span class="word ${tone}">${status}</span>${meta.length ? `<span class="meta">· ${meta.join(" · ")}</span>` : ""}</div>
            ${this._config.show_chips && pills.length ? `<div class="pills">${this._chips(pills)}</div>` : ""}
          </div>
          ${buttons}
        </div>
      </ha-card>`;
  }

  // The drawing fills the card; title, status and buttons float on top of it
  _fullCard(model, svg, status, tone, chips, stats, buttons) {
    const header = this._config.show_header
      ? `<div class="overlay">
           <div class="head">
             <div class="title">${model.title}</div>
             <div class="status"><span class="dot ${tone}"></span>${status}</div>
             ${this._config.show_chips && chips.length ? `<div class="chips">${this._chips(chips)}</div>` : ""}
           </div>
           ${buttons}
         </div>`
      : "";
    return `
      <ha-card class="full ${this._config.show_header ? "" : "bare"}">
        <div class="hero">
          <div class="scene">${svg}</div>
          ${header}
        </div>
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
      list.push(["toggle", "power", m.off ? "Turn on" : "Turn off", m.powerSwitch, m.off ? "" : "lit"]);
    }
    if (full) list.push(["press", "flame", "Force preheat", m.ids.force_preheat]);
    list.push(["press:refill", "drop", "Tank refilled", m.ids.tank_refilled, m.waterLow ? "warn" : ""]);
    return this._buttons(list);
  }

  _renderFull(m) {
    const [status, tone] = this._status(m);
    const chips = [];
    if (m.waterLow) chips.push([`${icon("drop")} ${this._waterText(m)} left`, "danger", m.ids.water_low]);
    if (m.descaleDue) chips.push([`${icon("wrench")} Descale due`, "heat", m.ids.brews_until_descaling]);
    else if (m.untilDescale !== undefined && m.untilDescale <= 20) {
      chips.push([`${icon("wrench")} Descale in ${m.untilDescale}`, "", m.ids.brews_until_descaling]);
    }
    const stats = [
      ["Today", m.today, undefined, m.ids.coffees_today],
      ["Total", m.total, undefined, m.ids.total_brews],
      ["Water", this._waterText(m), undefined, m.ids.tank_remaining, m.waterLow ? "danger" : "water", m.waterPct],
      [
        "Last brew",
        m.lastBrewAgo?.replace(/ ago$/, ""),
        m.lastWater ? `${Math.round(m.lastWater)} mL` : undefined,
        m.ids.last_brew_at,
      ],
    ];
    return this._fullCard(m, machineSvg(m, tone), status, tone, chips, stats, this._buttonList(m, true));
  }

  _renderCompact(m) {
    const [status, tone] = this._status(m);
    const meta = [];
    if (m.water !== undefined) meta.push(this._waterText(m));
    if (m.today) meta.push(`${m.today} today`);
    const pills = [];
    if (m.waterLow) pills.push([`${icon("drop")} Water low`, "danger", m.ids.water_low]);
    if (m.lastBrewAgo) pills.push([`${icon("cup")} ${m.lastBrewAgo}`, "", m.ids.last_brew_at]);
    if (m.descaleDue) pills.push([`${icon("wrench")} Descale due`, "heat", m.ids.brews_until_descaling]);
    return this._compactCard(
      m,
      machineSvg(m, tone, true),
      status,
      tone,
      meta,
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
    return this._buttons([["press:refill", "refill", "Beans refilled", m.ids.beans_refilled, m.low ? "warn" : ""]]);
  }

  _renderFull(m) {
    const [status, tone] = this._status(m);
    const chips = [];
    if (m.low) chips.push([`${icon("bean")} ${this._beansText(m)} left`, "danger", m.ids.beans_low]);
    const stats = [
      ["Beans", this._beansText(m), undefined, m.ids.grinder_beans_remaining, m.low ? "danger" : "beans", m.beansPct],
      ["Grinds left", m.grindsLeft !== undefined && m.grindsLeft !== null ? `≈ ${m.grindsLeft}` : undefined, undefined, m.ids.grinder_beans_remaining],
      ["Today", m.today, m.total !== undefined ? `${m.total} total` : undefined, m.ids.grinder_grinds_today],
      [
        "Last grind",
        m.lastRunAgo?.replace(/ ago$/, ""),
        m.lastDose ? `${m.lastDose.toFixed(1)} g` : undefined,
        m.ids.grinder_last_run,
      ],
    ];
    return this._fullCard(m, grinderSvg(m), status, tone, chips, stats, this._buttonList(m));
  }

  _renderCompact(m) {
    const [status, tone] = this._status(m);
    const meta = [];
    if (m.beans !== undefined && !m.low) meta.push(this._beansText(m));
    if (m.grindsLeft) meta.push(`≈ ${m.grindsLeft} grinds`);
    if (m.today) meta.push(`${m.today} today`);
    const pills = [];
    if (m.lastRunAgo) pills.push([`${icon("clock")} ${m.lastRunAgo}`, "", m.ids.grinder_last_run]);
    return this._compactCard(m, grinderSvg(m, true), status, tone, meta, pills, this._buttonList(m), m.ids.grinding);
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
}

// --- the drawings ---
//
// Stylized De'Longhi Dedica EC685M and KG520M: soft rounded forms, flat
// banded shading, one palette. Front view with the depth running back to
// the upper right. The states (water, LEDs, cup, beans, grounds) follow the
// card's model.
const f1 = (n) => n.toFixed(1);

// Banded horizontal gradient: crisp flat-shading stops
const band = (id, stops) => `<linearGradient id="${id}" x1="0" y1="0" x2="1" y2="0">${stops
  .map(([o, c]) => `<stop offset="${o}" stop-color="${c}"/>`).join("")}</linearGradient>`;

const DEFS = `
  ${band("sSteel", [[0, "#c9d0d7"], [0.1, "#c9d0d7"], [0.1, "#f2f5f8"], [0.26, "#f2f5f8"], [0.26, "#dde3e9"], [0.72, "#dde3e9"], [0.72, "#c3cbd3"], [1, "#b3bcc5"]])}
  ${band("sSteelDim", [[0, "#9aa4ae"], [0.12, "#aeb7c0"], [0.3, "#c4ccd4"], [0.7, "#b2bbc4"], [1, "#98a2ac"]])}
  ${band("sSide", [[0, "#aab3bc"], [1, "#8f99a3"]])}
  ${band("sChrome", [[0, "#aab3bc"], [0.18, "#aab3bc"], [0.18, "#ffffff"], [0.34, "#ffffff"], [0.34, "#d6dce2"], [0.75, "#d6dce2"], [0.75, "#b8c1ca"], [1, "#b8c1ca"]])}
  ${band("sBlack", [[0, "#22262c"], [0.14, "#22262c"], [0.14, "#3b414a"], [0.3, "#3b414a"], [0.3, "#2b3037"], [0.8, "#2b3037"], [0.8, "#1d2025"], [1, "#1d2025"]])}
  ${band("sTank", [[0, "#2a2f36"], [0.5, "#353b43"], [1, "#22262c"]])}
  <linearGradient id="sTop" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.55"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>
  <linearGradient id="sFoot" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.16"/></linearGradient>
  <linearGradient id="sWater" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7cc0f5"/><stop offset="1" stop-color="#4d9be0"/></linearGradient>
  <linearGradient id="sGlass" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0.32"/><stop offset="0.2" stop-color="#fff" stop-opacity="0.1"/><stop offset="0.8" stop-color="#fff" stop-opacity="0.06"/><stop offset="1" stop-color="#fff" stop-opacity="0.24"/></linearGradient>
  <linearGradient id="sCoffee" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5a3118"/><stop offset="1" stop-color="#2e170a"/></linearGradient>
  <radialGradient id="sCap" cx="0.4" cy="0.38" r="0.65"><stop offset="0" stop-color="#ffffff"/><stop offset="0.45" stop-color="#d9dfe5"/><stop offset="0.85" stop-color="#9aa4ae"/><stop offset="1" stop-color="#7d8792"/></radialGradient>
  <filter id="sGlow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="1.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="sBlur"><feGaussianBlur stdDeviation="5"/></filter>`;

// Rounded rect path with separate top / bottom radii
const rr = (x, y, w, h, rt, rb = rt) =>
  `M${x + rt},${y} H${x + w - rt} Q${x + w},${y} ${x + w},${y + rt} V${y + h - rb} Q${x + w},${y + h} ${x + w - rb},${y + h} H${x + rb} Q${x},${y + h} ${x},${y + h - rb} V${y + rt} Q${x},${y} ${x + rt},${y} Z`;
// A shape plus its soft top light and foot shade
const part = (d, fill, extra = "") => `<path d="${d}" fill="${fill}" ${extra}/><path d="${d}" fill="url(#sTop)" opacity="0.6"/><path d="${d}" fill="url(#sFoot)"/>`;
// Depth toward the back right: stacked copies of the outline, back to front
const V = [22, -9];
const ext = (d, fill, t0 = 0, t1 = 1, n = 16) => Array.from({ length: n + 1 }, (_, i) => {
  const t = t1 - (i * (t1 - t0)) / n;
  return `<path d="${d}" fill="${fill}" transform="translate(${f1(V[0] * t)} ${f1(V[1] * t)})"/>`;
}).join("");
// Polygon with rounded corners (screen-space radius r)
const rpoly = (pts, r) => {
  const n = pts.length, P = (i) => pts[(i + n) % n];
  const towards = (a, b, d) => { const L = Math.hypot(b[0] - a[0], b[1] - a[1]); const k = Math.min(d, L / 2) / L; return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k]; };
  let d = "";
  for (let i = 0; i < n; i++) {
    const c = P(i), a = towards(c, P(i - 1), r), b = towards(c, P(i + 1), r);
    d += `${i ? "L" : "M"}${f1(a[0])},${f1(a[1])} Q${f1(c[0])},${f1(c[1])} ${f1(b[0])},${f1(b[1])} `;
  }
  return d + "Z";
};
const pq = (x, y, t) => [x + V[0] * t, y + V[1] * t];
const ptq = (x, y, t) => `${f1(x + V[0] * t)},${f1(y + V[1] * t)}`;
const badge = (cx, cy, w, h, size) => `<rect x="${cx - w / 2}" y="${cy - h / 2}" width="${w}" height="${h}" rx="${h / 2}" fill="#1f2328" stroke="#eef1f4" stroke-width="1.2"/>
  <text x="${cx}" y="${f1(cy + size * 0.36)}" class="badge-word" style="font-size:${size}px" textLength="${f1(w * 0.74)}" lengthAdjust="spacingAndGlyphs">DeLonghi</text>`;

const CUP = "M136,214 L138,247 Q138.5,250.5 142,250.5 H158 Q161.5,250.5 162,247 L164,214 Z";

function machineSvg(m, tone, mini = false) {
  const ids = m.ids || {};
  const pct = m.waterPct ?? 0;
  const brewing = m.state === "brewing";
  const cup = brewing || m.freshCup;
  const leds = m.off ? "led" : tone === "heat" ? "led blink" : m.ready || brewing ? "led on" : "led dim";
  // Water tank: smoked, behind the body on the right
  // The tank runs down to the base; the water inside stops above its foot
  const tTop = 60, tBot = 258, wBot = 240;
  const wy = wBot - pct * (wBot - tTop - 10);
  const tankD = rpoly([pq(196, tTop, 0.55), pq(196, tTop, 1.25), pq(196, tBot, 1.25), pq(196, tBot, 0.55)], 9);
  const tankClass = m.waterLow ? "tank low" : m.water === undefined ? "tank unknown" : "tank";
  const coffeeY = 211;
  const stream = brewing
    ? `<path d="M146.5,172 V${coffeeY + 3}" class="stream"/><path d="M153.5,172 V${coffeeY + 3}" class="stream" style="animation-delay:.25s"/>`
    : "";
  const steam = m.freshCup && !brewing
    ? [-6, 0, 6].map((dx, i) => `<path d="M${150 + dx},208 c-5,-7 5,-10 0,-18 c-4,-6 3,-9 0,-14" class="steam" style="animation-delay:${(i * 0.8).toFixed(1)}s"/>`).join("")
    : "";
  return `
<svg viewBox="${mini ? "58 14 212 274" : "0 0 300 300"}" role="img" aria-label="Espresso machine" class="${m.off ? "machine off" : "machine"}">
  <defs>${DEFS}<clipPath id="sTankClip"><path d="${tankD}"/></clipPath>
    <pattern id="sTiles" width="9" height="9" patternUnits="userSpaceOnUse" x="136" y="216">
      <rect width="9" height="9" fill="#2456a6"/>
      <path d="M4.5,0.6 L8.4,4.5 L4.5,8.4 L0.6,4.5 Z" fill="#e8823c"/>
      <path d="M4.5,2.4 L6.6,4.5 L4.5,6.6 L2.4,4.5 Z" fill="#3fb3a6"/>
      <circle cx="4.5" cy="4.5" r="0.9" fill="#f6e7c8"/>
      <path d="M0,0 h1.6 v1.6 h-1.6z M7.4,0 h1.6 v1.6 h-1.6z M0,7.4 h1.6 v1.6 h-1.6z M7.4,7.4 h1.6 v1.6 h-1.6z" fill="#f6e7c8"/>
    </pattern>
    <linearGradient id="sCupShade" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity="0.25"/><stop offset="0.25" stop-color="#fff" stop-opacity="0.22"/><stop offset="0.45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.38"/></linearGradient>
    <radialGradient id="sCremaTop" cx="0.45" cy="0.45" r="0.6"><stop offset="0" stop-color="#d39256"/><stop offset="0.7" stop-color="#a8642f"/><stop offset="1" stop-color="#6b3a18"/></radialGradient>
    <clipPath id="sCupMouth"><ellipse cx="150" cy="214.3" rx="12.2" ry="3.6"/></clipPath>
    <clipPath id="sGlassClip"><path d="M135,204 H165 L162,244 Q161.5,250 155,250 H145 Q138.5,250 138,244 Z"/></clipPath></defs>
  <ellipse cx="160" cy="280" rx="96" ry="9" fill="#000" opacity="0.45" filter="url(#sBlur)"/>

  <!-- smoked water tank: the back of the machine, seen from the right -->
  <g class="${tankClass}" data-entity="${ids.tank_remaining || ""}">
    <path d="${tankD}" fill="url(#sTank)"/>
    <g clip-path="url(#sTankClip)">
      <path d="M${ptq(196, wy, 0.55)} L${ptq(196, wy, 1.25)} L${ptq(196, wBot, 1.25)} L${ptq(196, wBot, 0.55)} Z" fill="url(#sWater)" opacity="0.55" class="water"/>
      <path d="M${ptq(196, wy, 0.55)} L${ptq(196, wy, 1.25)}" stroke="#bfe2ff" stroke-width="1.6" opacity="0.85" class="surface"/>
      <path d="M${ptq(196, wBot, 0.55)} L${ptq(196, wBot, 1.25)}" stroke="#0e1013" stroke-width="1.2" opacity="0.6"/>
    </g>
    <path d="${tankD}" fill="none" class="tank-edge"/>
    ${m.water === undefined ? `<text x="${f1(196 + V[0] * 0.9)}" y="160" class="tank-q">?</text>` : ""}
  </g>

  <!-- black base with the round drip grate -->
  ${ext(rr(76, 258, 120, 18, 5, 9), "#2a2f36", 0, 1.3, 24)}${part(rr(76, 258, 120, 18, 5, 9), "url(#sBlack)")}
  <ellipse cx="151" cy="252" rx="31" ry="5" fill="#121418"/>
  <ellipse cx="151" cy="251.6" rx="26" ry="3.8" fill="url(#sChrome)"/>
  <ellipse cx="151" cy="251.6" rx="16" ry="2.3" fill="none" stroke="#8d97a1" stroke-width="1"/>

  <!-- body column and head -->
  ${ext(rr(112, 110, 76, 140, 8, 4), "#7f8993", 0, 0.55)}${part(rr(112, 110, 76, 140, 8, 4), "url(#sSteelDim)")}
  ${ext(rr(100, 36, 100, 96, 34, 18), "#a3adb7", 0, 0.55)}${ext(rr(100, 36, 100, 96, 34, 18), "#c3cad1", 0.5, 0.55, 1)}${part(rr(100, 36, 100, 96, 34, 18), "url(#sSteel)")}
  ${[0, 1, 2, 3, 4, 5].map((i) => `<path d="M${ptq(122, 37.5, 0.08 + i * 0.08)} L${ptq(178, 37.5, 0.08 + i * 0.08)}" stroke="#7f8993" stroke-width="1.4" stroke-linecap="round"/>`).join("")}
  <path d="M120,40 H180" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" opacity="0.9"/>
  <path d="M126,46 H174" stroke="#9aa4ae" stroke-width="1.6" stroke-linecap="round"/>
  <g class="panel" data-entity="${ids.heated_up || ""}">
    ${[128, 150, 172].map((x, i) => `<g transform="translate(${x} 64)">
      <circle r="7.5" fill="#262a30"/>
      <circle r="5.6" class="${leds}" style="animation-delay:${(i * 0.15).toFixed(2)}s" filter="url(#sGlow)"/>
      <path d="${["M-2.2,-1.3 h3.6 v1.7 a1.8,1.8 0 0 1 -3.6,0z M1.4,-.8 h.6 a.85,.85 0 0 1 0,1.7 h-.6", "M-3.4,-1.2 h2.6 v1.4 a1.3,1.3 0 0 1 -2.6,0z M.8,-1.2 h2.6 v1.4 a1.3,1.3 0 0 1 -2.6,0z", "M-1.7,1.9 c-1,-1.3 1,-1.9 0,-3.8 M0,1.9 c-1,-1.3 1,-1.9 0,-3.8 M1.7,1.9 c-1,-1.3 1,-1.9 0,-3.8"][i]}" class="icon"/>
    </g>`).join("")}
    ${m.descaleDue || m.descaling ? `<circle cx="186" cy="64" r="2" class="led-descale" filter="url(#sGlow)"/>` : ""}
  </g>
  ${mini ? "" : badge(150, 100, 50, 14, 8)}
  <!-- steam knob on the side -->
  ${part(rr(198, 66, 12, 18, 5), "url(#sChrome)")}

  <!-- group housing, basket, portafilter handle -->
  ${ext(rr(116, 128, 68, 18, 4, 9), "#9aa4ae", 0, 0.3, 6)}${part(rr(116, 128, 68, 18, 4, 9), "url(#sChrome)")}
  ${part(rr(135, 144, 30, 20, 3, 8), "url(#sSteelDim)")}
  <rect x="143.5" y="163" width="5" height="8" rx="2" fill="#8d97a1"/>
  <rect x="151.5" y="163" width="5" height="8" rx="2" fill="#8d97a1"/>
  ${stream}
  <!-- portafilter: handle runs straight out of the front along the machine's depth axis -->
  ${(() => { const h0 = [150, 155], h1 = [h0[0] + V[0] * -1.35, h0[1] + V[1] * -1.35 + 3];
    return `<path d="M${h0[0] - 7},${h0[1] - 2} h14 v6 h-14z" fill="url(#sChrome)"/>
    <line x1="${h0[0]}" y1="${h0[1] + 1}" x2="${f1(h1[0])}" y2="${f1(h1[1])}" stroke="#23272d" stroke-width="11" stroke-linecap="round"/>
    <line x1="${h0[0] - 2}" y1="${h0[1] - 2.6}" x2="${f1(h1[0] + 5)}" y2="${f1(h1[1] - 4.6)}" stroke="#4a515b" stroke-width="1.6" stroke-linecap="round"/>
    <circle cx="${f1(h1[0])}" cy="${f1(h1[1])}" r="6.2" fill="url(#sCap)"/>`; })()}

  <!-- steam wand: black sleeve, chrome tube -->
  <path d="M196,126 H206 Q210,126 210,130 V134" fill="none" stroke="#c6ced6" stroke-width="5" stroke-linecap="round"/>
  ${part(rr(203, 132, 14, 32, 5), "url(#sBlack)")}
  <path d="M206,141 H214 M206,150 H214" stroke="#e8ecef" stroke-width="1.2" stroke-linecap="round"/>
  ${part(rr(206.5, 162, 7, 50, 3.5), "url(#sChrome)")}

  <!-- glass on the grate -->
  <g transform="translate(0 3)"><g class="cup ${cup ? "" : "empty"}" data-entity="${ids.last_brew_at || ""}">
    <!-- small ceramic espresso cup with a mosaic tile pattern, handle on the right -->
    <path d="M163,222 q10,0 10,8 q0,8 -11,8" fill="none" stroke="#f3efe8" stroke-width="3.6" stroke-linecap="round"/>
    <path d="${CUP}" fill="url(#sTiles)"/>
    <path d="${CUP}" fill="url(#sCupShade)"/>
    <path d="M136,214 Q136,211 150,211 Q164,211 164,214 L164,217 Q150,220 136,217 Z" fill="#f3efe8"/>
    <path d="M137.5,249.5 Q150,252 162.5,249.5" fill="none" stroke="#f3efe8" stroke-width="1.6" stroke-linecap="round"/>
    <ellipse cx="150" cy="214" rx="14" ry="4.6" fill="#f3efe8"/>
    <ellipse cx="150" cy="214.3" rx="12.2" ry="3.6" fill="#cfc7ba"/><ellipse cx="150" cy="215.6" rx="11.6" ry="2.6" fill="#e6e0d6"/>
  </g>
  </g><g class="steamgroup" transform="translate(0 3)">${steam}</g>
</svg>`;
}

function grinderSvg(m, mini = false) {
  const ids = m.ids || {};
  const pct = m.beansPct ?? 0;
  // Round, straight-sided hopper, centred on the head's top face
  const hx = 164, top = 56, bottom = 102, rT = 52, rB = 52, k = 0.22;
  const rAt = (y) => rB + ((bottom - y) / (bottom - top)) * (rT - rB);
  const by = bottom - 4 - pct * (bottom - top - 10);
  const hopperD = `M${hx - rT},${top} L${hx - rB},${bottom} A${rB},${f1(rB * k)} 0 0 0 ${hx + rB},${bottom} L${hx + rT},${top} A${rT},${f1(rT * k)} 0 0 0 ${hx - rT},${top} Z`;
  const ell = (y, r, extra) => `<ellipse cx="${hx}" cy="${f1(y)}" rx="${f1(r)}" ry="${f1(r * k)}" ${extra}/>`;
  const hopperClass = m.low ? "hopper low" : m.beans === undefined ? "hopper unknown" : "hopper";
  const show = m.grinding || m.fresh;
  const grounds = m.grinding
    ? Array.from({ length: 10 }, (_, i) => `<circle cx="${146 + ((i * 37) % 8)}" cy="198" r="${(0.9 + (i % 3) * 0.5).toFixed(1)}" class="ground" style="animation-delay:${(i * 0.12).toFixed(2)}s"/>`).join("")
    : "";
  const jarD = rr(116, 200, 64, 50, 6, 10);
  return `
<svg viewBox="${mini ? "76 22 184 264" : "0 0 300 300"}" role="img" aria-label="Coffee grinder" class="grinder ${m.grinding ? "running" : ""}">
  <defs>${DEFS}
    <pattern id="sBeans" width="14" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(-14)">
      <rect width="14" height="10" fill="#3a1f0e"/>
      <g class="bean"><ellipse cx="3.6" cy="2.8" rx="3.4" ry="2.4"/><path d="M1.6,2.8 q2,-1 4,0" class="seam"/></g>
      <g class="bean"><ellipse cx="10.4" cy="7.4" rx="3.4" ry="2.4"/><path d="M8.4,7.4 q2,1 4,0" class="seam"/></g>
      <g class="bean dark"><ellipse cx="10.6" cy="1.4" rx="2.8" ry="2"/></g>
      <g class="bean dark"><ellipse cx="3.4" cy="8.6" rx="2.8" ry="2"/></g>
    </pattern>
    <clipPath id="sHopperClip"><path d="${hopperD}"/></clipPath>
    <linearGradient id="sSmokeGlass" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#0e1013" stop-opacity="0.55"/><stop offset="0.2" stop-color="#fff" stop-opacity="0.08"/><stop offset="0.6" stop-color="#fff" stop-opacity="0.02"/><stop offset="1" stop-color="#0e1013" stop-opacity="0.6"/></linearGradient>
    <pattern id="sGrounds" width="6" height="6" patternUnits="userSpaceOnUse">
      <rect width="6" height="6" fill="#4a2711"/>
      <circle cx="1" cy="1.2" r=".7" fill="#7a4624"/><circle cx="4" cy="2.4" r=".6" fill="#2a1408"/>
      <circle cx="2.4" cy="4.4" r=".7" fill="#8a5530"/><circle cx="5.2" cy="5.2" r=".5" fill="#2a1408"/>
      <circle cx="3.2" cy=".4" r=".4" fill="#6b3b1d"/><circle cx=".4" cy="3.6" r=".4" fill="#341a0b"/>
    </pattern>
    <clipPath id="sJarClip"><path d="${jarD}"/></clipPath>
  </defs>
  <ellipse cx="166" cy="280" rx="78" ry="9" fill="#000" opacity="0.45" filter="url(#sBlur)"/>
  <g transform="translate(160 0) scale(0.78 1) translate(-160 0)">

  <!-- black base, power switch -->
  ${ext(rr(88, 258, 130, 18, 5, 9), "#2a2f36", 0, 1.3, 24)}${part(rr(88, 258, 130, 18, 5, 9), "url(#sBlack)")}

  <g class="body">
    <!-- spine on the right, dark bay for the jar -->
    ${part(rr(110, 186, 104, 64, 4, 6), "#3a4048")}
    ${ext(rr(184, 186, 30, 64, 4, 6), "#7f8993", 0, 0.8)}${part(rr(184, 186, 30, 64, 4, 6), "url(#sSteelDim)")}
    <!-- head -->
    ${ext(rr(104, 110, 116, 80, 24, 10), "#a3adb7", 0, 0.8)}${ext(rr(104, 110, 116, 80, 24, 10), "#c3cad1", 0.75, 0.8, 1)}${part(rr(104, 110, 116, 80, 24, 10), "url(#sSteel)")}
    <path d="M126,114 H198" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" opacity="0.9"/>
    <g class="controls" data-entity="${ids.grinder_last_beans || ""}">

    </g>
    <rect x="140" y="188" width="24" height="7" rx="3" fill="#262a30"/>
  </g>

  <!-- ground coffee container: smoked, black handle -->
  <g class="grounds">${grounds}</g>
  <g class="basket" transform="translate(0 4)" data-entity="${ids.grinder_last_run || ""}">
    <path d="M118,212 Q100,212 100,226 Q100,240 118,240" fill="none" stroke="#4a515b" stroke-width="8" stroke-linecap="round"/>
    <path d="${jarD}" fill="#2a2f36" opacity="0.85"/>
    ${show ? `<g clip-path="url(#sJarClip)"><g transform="translate(0 ${m.grinding ? 9 : 0})"><path d="M112,262 V241 Q122,239 130,235 q3,-1.6 5,-3 q3,-1 5,-3.4 q3,-2.6 6,-4.6 q3,-1.6 6,-1.4 q3,.2 6,2 q3,2 5,4.4 q3,1.6 5,3.4 q4,2.6 8,4.6 Q178,239 184,241 V262 Z" fill="url(#sGrounds)" class="${m.grinding ? "pile growing" : "pile"}"/></g></g>` : ""}
    <path d="${jarD}" fill="url(#sGlass)" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1"/>
    ${part(rr(112, 196, 72, 8, 3), "url(#sChrome)")}
    <path d="M124,212 V242" stroke="#fff" stroke-opacity="0.4" stroke-width="2" stroke-linecap="round"/>
  </g>

  <!-- hopper: black collar, smoked round container of beans, black lid -->
  <path d="M${hx - 24},96 V${bottom + 6} A24,${f1(24 * k)} 0 0 0 ${hx + 24},${bottom + 6} V96 Z" fill="url(#sBlack)"/>
  <g class="${hopperClass}" data-entity="${ids.grinder_beans_remaining || ""}">
    <path d="${hopperD}" fill="#2a2f36" opacity="0.55"/>
    ${ell(top, rT, 'fill="#1d2126" opacity="0.6"')}
    <g clip-path="url(#sHopperClip)"><g class="beans-fill">
      <rect x="${hx - rT}" y="${f1(by)}" width="${2 * rT}" height="${bottom - by + 12}" fill="url(#sBeans)"/>
      ${ell(by, rAt(by) - 0.5, 'fill="url(#sBeans)"')}
      ${ell(by, rAt(by) - 0.5, 'fill="#000" opacity="0.18"')}
    </g></g>
    <path d="${hopperD}" fill="url(#sSmokeGlass)" class="hopper-edge" stroke="#ffffff" stroke-opacity="0.3" stroke-width="1"/>
    <path d="M${hx - rT + 8},${top + 10} L${hx - rB + 6},${bottom - 6}" stroke="#fff" stroke-opacity="0.45" stroke-width="2.6" stroke-linecap="round"/>
    ${m.beans === undefined ? `<text x="${hx}" y="86" class="tank-q">?</text>` : ""}
    <!-- lid -->
    <path d="M${hx - rT - 2},${top - 2} V${top - 10} A${rT + 2},${f1((rT + 2) * k)} 0 0 1 ${hx + rT + 2},${top - 10} V${top - 2} A${rT + 2},${f1((rT + 2) * k)} 0 0 1 ${hx - rT - 2},${top - 2} Z" fill="url(#sBlack)"/>
    ${ell(top - 10, rT + 2, 'fill="#3b414a"')}
    ${ell(top - 11, rT - 6, 'fill="#2b3037"')}
    <path d="M${hx - 26},${top - 15} Q${hx},${top - 20} ${hx + 26},${top - 15}" fill="none" stroke="#6a727c" stroke-width="1.4" stroke-linecap="round"/>
  </g>
  </g>
  ${mini ? "" : badge(160, 148, 46, 13, 7.5)}
</svg>`;
}

const SCENE_CSS = `
  .tank-edge { stroke: rgba(255, 255, 255, 0.25); stroke-width: 1; }
  .tank.low .tank-edge { stroke: #ff5252; stroke-width: 1.6; animation: blink 1.6s ease-in-out infinite; }
  .tank.low .water { fill: #ff7a59; }
  .tank.unknown .water, .tank.unknown .surface { display: none; }
  .tank-q { fill: rgba(255, 255, 255, 0.7); font: 700 15px sans-serif; text-anchor: middle; }
  .badge-word { fill: #f2f4f7; font-family: Georgia, "Times New Roman", serif; font-style: italic; font-weight: 700; text-anchor: middle; }
  .icon { fill: none; stroke: #c9d0d7; stroke-width: 0.9; stroke-linecap: round; stroke-linejoin: round; }
  .led { fill: none; stroke: transparent; stroke-width: 1.4; }
  .led.dim { stroke: rgba(255, 255, 255, 0.12); }
  .led.on { stroke: #ffffff; }
  .led.blink { stroke: #ffffff; animation: blink 1.1s ease-in-out infinite; }
  .machine:not(.off) .led.on ~ .icon { stroke: #ffffff; }
  .led-descale { fill: #ff9a3c; animation: blink 1.4s ease-in-out infinite; }
  @keyframes blink { 0%, 100% { opacity: 0.15; } 50% { opacity: 1; } }
  .machine.off .icon { opacity: 0.45; }
  .coffee.filling { animation: fillup 18s ease-out forwards; }
  @keyframes fillup { from { opacity: 0.25; } to { opacity: 1; } }
  .stream { stroke: #5a3118; stroke-width: 2; stroke-linecap: round; stroke-dasharray: 5 3; animation: pour .45s linear infinite; }
  @keyframes pour { to { stroke-dashoffset: -8; } }
  .steam { fill: none; stroke: rgba(255, 255, 255, 0.55); stroke-width: 2.2; stroke-linecap: round; opacity: 0; animation: steam 2.6s ease-out infinite; pointer-events: none; }
  @keyframes steam { 0% { opacity: 0; transform: translateY(4px); } 30% { opacity: .6; } 100% { opacity: 0; transform: translateY(-20px); } }
  .bean ellipse { fill: #7a4a2a; }
  .bean.dark ellipse { fill: #5e351b; }
  .bean .seam { fill: none; stroke: #2e170a; stroke-width: .8; stroke-linecap: round; }
  .hopper.low .hopper-edge { stroke: #ff5252; stroke-opacity: 1; stroke-width: 1.6; animation: blink 1.6s ease-in-out infinite; }
  .hopper.unknown .beans-fill { display: none; }
  .grinder.running .beans-fill { animation: jitter .18s linear infinite; }
  .grinder.running .body { animation: shake .12s linear infinite; }
  @keyframes jitter { 0%, 100% { transform: translate(0, 0); } 50% { transform: translate(.5px, .7px); } }
  @keyframes shake { 0%, 100% { transform: translateX(0); } 50% { transform: translateX(.5px); } }
  .key { fill: #262a30; }
  .key.on { fill: #3b414a; stroke: #ffffff; stroke-width: 1; }
  .key-icon { fill: #dfe4ea; stroke: #dfe4ea; stroke-width: .9; stroke-linecap: round; stroke-linejoin: round; }
  .lcd { fill: #4a525c; font: 700 8px ui-monospace, monospace; text-anchor: middle; }
  .lcd.on { fill: #ffffff; }
  .ground { fill: #5a3118; animation: fall .6s linear infinite; }
  @keyframes fall { from { transform: translateY(0); opacity: 1; } to { transform: translateY(14px); opacity: .2; } }
  .pile.growing { animation: heap 10s ease-out forwards; }
  @keyframes heap { from { transform: translateY(0); } to { transform: translateY(-8px); } }
  .tank, .panel, .cup, .hopper, .controls, .basket { cursor: pointer; }
`;

const STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; }
  .ic {
    width: 1em; height: 1em; flex: 0 0 auto; vertical-align: -0.14em;
    fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex: 0 0 auto; background: #9aa1a8; }
  .dot.ready, .dot.beans { background: #66bb6a; }
  .dot.brew { background: #e0a36d; }
  .dot.heat, .dot.grind { background: #ff9a3c; }
  .dot.danger { background: #ff5252; }
  .dot.heat, .dot.grind, .dot.brew { animation: blink 1.6s ease-in-out infinite; }

  /* buttons: round, one stroke icon each */
  .buttons { display: flex; gap: 8px; flex: 0 0 auto; }
  .toggle {
    width: 40px; height: 40px; border-radius: 50%; padding: 0; cursor: pointer; flex: 0 0 auto;
    display: flex; align-items: center; justify-content: center; font-size: 18px;
    border: 1px solid transparent;
    background: var(--secondary-background-color); color: var(--primary-text-color);
  }
  .toggle.lit { background: rgba(102, 187, 106, 0.18); color: #66bb6a; }
  .toggle.warn { border-color: #ff5252; color: #ff5252; }
  .toggle.armed { background: #ff9a3c; border-color: #ff9a3c; color: #000; }

  /* full: the drawing owns the card */
  .hero { position: relative; background: radial-gradient(120% 90% at 50% 0%, #2c3139 0%, #14161a 72%); }
  .scene { padding: 44px 32px 4px; }
  ha-card.bare .scene { padding-top: 16px; }
  .scene svg, .mini svg { width: 100%; height: auto; display: block; }
  .scene svg { max-height: 300px; }
  .overlay {
    position: absolute; left: 0; right: 0; top: 0;
    display: flex; align-items: flex-start; gap: 12px; padding: 14px 14px 0 18px;
    color: #fff;
  }
  .head { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .full .title { font-size: 17px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .full .status { display: flex; align-items: center; gap: 7px; font-size: 13px; font-weight: 500; color: rgba(255, 255, 255, 0.85); }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 2px; }
  .chip {
    display: inline-flex; align-items: center; gap: 4px; cursor: pointer;
    font-size: 12px; font-weight: 500; padding: 3px 9px; border-radius: 999px;
    background: var(--secondary-background-color); color: var(--secondary-text-color);
  }
  .chip.danger { color: #ff5252; }
  .chip.heat { color: #ff9a3c; }
  .overlay .chip { background: rgba(255, 255, 255, 0.12); color: rgba(255, 255, 255, 0.85); }
  .overlay .chip.danger { background: rgba(255, 82, 82, 0.22); color: #ff8a80; }
  .overlay .chip.heat { background: rgba(255, 154, 60, 0.2); color: #ffb26b; }
  .overlay .toggle { background: rgba(255, 255, 255, 0.14); border-color: rgba(255, 255, 255, 0.18); color: #fff; }
  .overlay .toggle.lit { background: rgba(102, 187, 106, 0.25); border-color: rgba(102, 187, 106, 0.4); color: #a5d6a7; }
  .overlay .toggle.warn { border-color: #ff5252; color: #ff8a80; }
  .overlay .toggle.armed { background: #ff9a3c; border-color: #ff9a3c; color: #000; }

  .stats { display: flex; padding: 14px 4px 16px; }
  .stat {
    flex: 1 1 0; min-width: 0; padding: 0 12px; cursor: pointer;
    display: flex; flex-direction: column; gap: 3px;
  }
  .stat + .stat { border-left: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25)); }
  .stat .value {
    font-size: 18px; font-weight: 600; letter-spacing: -0.01em; font-variant-numeric: tabular-nums;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .stat .label { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .stat .sub { font-size: 12px; color: var(--secondary-text-color); opacity: 0.75; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .stat.danger .value { color: #ff5252; }
  .bar { height: 4px; border-radius: 4px; margin-top: 3px; overflow: hidden; background: var(--divider-color, rgba(127, 127, 127, 0.25)); }
  .bar > div { height: 100%; border-radius: 4px; background: #64b5f6; }
  .stat.beans .bar > div { background: #c9976c; }
  .stat.danger .bar > div { background: #ff5252; }

  /* the drawings */
${SCENE_CSS}

  /* compact */
  ha-card.compact { padding: 12px 14px; height: 100%; box-sizing: border-box; }
  .row { display: flex; align-items: center; gap: 14px; cursor: pointer; }
  .mini {
    flex: 0 0 auto; width: 60px; height: 60px; border-radius: 14px; overflow: hidden;
    box-sizing: border-box; padding: 3px;
    background: radial-gradient(120% 90% at 50% 0%, #2c3139 0%, #14161a 72%);
  }
  .mini svg { height: 100%; }
  .info { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .compact .title { font-size: 15px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .compact .status {
    display: flex; align-items: center; gap: 7px; font-size: 13px; min-width: 0;
    color: var(--secondary-text-color); white-space: nowrap;
  }
  .compact .status .meta { overflow: hidden; text-overflow: ellipsis; font-variant-numeric: tabular-nums; }
  .word { font-weight: 600; }
  .word.ready, .word.beans { color: #43a047; }
  .word.brew { color: #b0784a; }
  .word.heat, .word.grind { color: #ef8a2c; }
  .word.danger { color: #e53935; }
  .pills { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 2px; }
  .pills .chip { font-size: 11px; padding: 2px 8px; }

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

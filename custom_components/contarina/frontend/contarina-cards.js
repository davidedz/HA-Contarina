/* Dashboard cards of the Contarina integration. Loaded automatically. */

// Colors of the Contarina bins.
const WASTE = {
  secco: { label: "Secco", name: "Secco non riciclabile", color: "#7f827b", lid: "#696c66", glyph: "#fff", icon: "mdi:trash-can" },
  umido: { label: "Umido", name: "Umido", color: "#7e3a13", lid: "#622c0d", glyph: "#fff", icon: "mdi:food-apple", bucket: true },
  carta: { label: "Carta", name: "Carta", color: "#fdbe0f", lid: "#e0a500", glyph: "#3a2f00", icon: "mdi:newspaper-variant" },
  vpl: { label: "VPL", name: "Vetro Plastica Lattine", color: "#0e6bb8", lid: "#0a5593", glyph: "#fff", icon: "mdi:bottle-soda" },
  vegetale: { label: "Vegetale", name: "Vegetale", color: "#c08511", lid: "#a06d0a", glyph: "#fff", icon: "mdi:leaf" },
};

const BIN = (w) => `
  <path d="M10 14 H38 L35.5 45 H12.5 Z" fill="${w.color}"/>
  <rect x="8" y="39" width="5" height="8" rx="2" fill="#666a6e"/>
  <rect x="35" y="39" width="5" height="8" rx="2" fill="#666a6e"/>
  <path d="M11 9 Q12 5 15 5 H33 Q36 5 37 9 Z" fill="${w.lid}"/>
  <rect x="7" y="9" width="34" height="5" rx="1.5" fill="${w.lid}"/>`;

// The "umido" bin is a small bucket with a handle.
const BUCKET = (w) => `
  <path d="M9 18 L11 6 Q11.5 3 14 3 H34 Q36.5 3 37 6 L39 18" fill="none" stroke="#666a6e" stroke-width="2"/>
  <path d="M10 19 H38 L35 46 H13 Z" fill="${w.color}"/>
  <path d="M12 15 Q13 12 16 12 H32 Q35 12 36 15 Z" fill="${w.lid}"/>
  <rect x="8" y="15" width="32" height="5" rx="1.5" fill="${w.lid}"/>`;

const escapeHtml = (text) =>
  String(text).replace(/[&<>"']/g, (char) => `&#${char.charCodeAt(0)};`);

const binIcon = (type) => {
  const w = WASTE[type];
  if (!w) return "";
  return `<div class="bin ${w.bucket ? "bucket" : ""}" role="img" title="${w.name}" aria-label="${w.name}">
    <svg viewBox="0 0 48 48" aria-hidden="true">${w.bucket ? BUCKET(w) : BIN(w)}</svg>
    <ha-icon icon="${w.icon}" style="color:${w.glyph}"></ha-icon>
  </div>`;
};

const countdown = (days) =>
  days <= 0 ? "Oggi" : days === 1 ? "Domani" : `${days} giorni`;

// "date" is a plain YYYY-MM-DD: format it in UTC so that the day never shifts.
const formatDate = (date, options) => {
  const text = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", ...options })
    .format(new Date(`${date}T00:00:00Z`));
  return text.charAt(0).toUpperCase() + text.slice(1);
};

const LONG_DATE = { weekday: "long", day: "numeric", month: "long" };

const rowDate = (date, days) => {
  const text = formatDate(date, LONG_DATE);
  return days <= 1 ? `<b>${countdown(days)}</b>, ${text.toLowerCase()}` : text;
};

const contarinaSensors = (hass, translationKey) =>
  Object.values(hass?.entities || {}).filter(
    (entity) =>
      entity.platform === "contarina" && entity.translation_key === translationKey
  );

// Each municipality is a device with two sensors: whichever is configured, return
// the requested one of the same municipality.
const findEntity = (hass, configured, translationKey) => {
  const sensors = contarinaSensors(hass, translationKey);
  if (!configured) return sensors[0]?.entity_id;
  const device = hass.entities?.[configured]?.device_id;
  const sibling = device && sensors.find((entity) => entity.device_id === device);
  return sibling ? sibling.entity_id : configured;
};

// Offers only the sensors that the card can use.
const entityField = (translationKey) => {
  const hass = document.querySelector("home-assistant")?.hass;
  const sensors = contarinaSensors(hass, translationKey).map((e) => e.entity_id);
  return {
    name: "entity",
    selector: {
      entity: sensors.length
        ? { include_entities: sensors }
        : { filter: { integration: "contarina", domain: "sensor" } },
    },
  };
};

const HOLD_TIME = 500;

const actionField = (name) => ({
  name,
  selector: { ui_action: { default_action: "none" } },
});

const ACTION_FIELDS = [actionField("tap_action"), actionField("hold_action")];

const STYLE = `
  :host([hidden]) { display: none !important; }
  ha-card { padding: 16px; box-sizing: border-box; height: 100%; }
  ha-card.clickable { cursor: pointer; -webkit-touch-callout: none; user-select: none; }
  ha-card.clickable:focus-visible { outline: 2px solid var(--primary-color); }
  .title { font-size: 1.2em; font-weight: 500; margin-bottom: 12px; }
  .muted { color: var(--secondary-text-color); }
  .bin { position: relative; width: var(--bin-size, 40px); height: var(--bin-size, 40px); flex: none; }
  .bin svg { width: 100%; height: 100%; display: block; }
  .bin ha-icon {
    position: absolute; left: 50%; top: 58%; transform: translate(-50%, -50%);
    --mdc-icon-size: calc(var(--bin-size, 40px) * 0.42);
    display: flex;
  }
  .bin.bucket ha-icon { top: 68%; }
`;

class ContarinaCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._listenActions(this.shadowRoot);
  }

  setConfig(config) {
    this._config = { ...config };
    this._rendered = undefined;
    if (this._hass) this._update();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._config) this._update();
  }

  // Set by the dashboard editor: the card must stay visible while editing.
  set preview(preview) {
    this._preview = preview;
    this._rendered = undefined;
    if (this._hass && this._config) this._update();
  }

  _update() {
    const state = this._state(this.constructor.sensor);
    const upcoming = this._state("upcoming");
    if (this._rendered?.state === state && this._rendered?.upcoming === upcoming) return;
    this._rendered = { state, upcoming };

    let content;
    if (!state) {
      content = this._message("Sensore Contarina non trovato.");
    } else if (state.state === "unavailable") {
      content = this._message("Calendario Contarina non disponibile.");
    } else {
      content = this.render(state);
    }

    this._setHidden(content === null);
    this.shadowRoot.innerHTML = content === null
      ? ""
      : `<style>${STYLE}${this.constructor.style || ""}</style>
        <ha-card ${this._clickable() ? 'class="clickable" tabindex="0" role="button"' : ""}>${content}</ha-card>`;
  }

  _hasAction(action) {
    const config = this._config?.[`${action}_action`];
    return Boolean(config) && config.action !== "none";
  }

  _clickable() {
    return this._hasAction("tap") || this._hasAction("hold");
  }

  // Home Assistant runs the action, including confirmations and navigation.
  _runAction(action) {
    if (!this._hasAction(action)) return;
    const entity = findEntity(this._hass, this._config.entity, this.constructor.sensor);
    this.dispatchEvent(
      new CustomEvent("hass-action", {
        detail: { config: { ...this._config, entity }, action },
        bubbles: true,
        composed: true,
      })
    );
  }

  _listenActions(root) {
    let timer;
    let held = false;
    const cancel = () => clearTimeout(timer);

    root.addEventListener("pointerdown", (event) => {
      cancel();
      held = false;
      if (event.button !== 0 || !this._hasAction("hold")) return;
      timer = setTimeout(() => {
        held = true;
        this._runAction("hold");
      }, HOLD_TIME);
    });
    for (const type of ["pointerup", "pointercancel", "pointerleave"]) {
      this.addEventListener(type, cancel);
    }
    // A long press on a touch screen would open the browser menu.
    root.addEventListener("contextmenu", (event) => {
      if (this._hasAction("hold")) event.preventDefault();
    });
    root.addEventListener("click", () => {
      if (!held) this._runAction("tap");
      held = false;
    });
    root.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      if (!event.repeat) this._runAction("tap");
    });
  }

  _state(translationKey) {
    return this._hass.states[
      findEntity(this._hass, this._config.entity, translationKey)
    ];
  }

  _message(text) {
    return `<div class="muted">${escapeHtml(text)}</div>`;
  }

  _title() {
    return this._config.title
      ? `<div class="title">${escapeHtml(this._config.title)}</div>`
      : "";
  }

  _setHidden(hidden) {
    if (this.hidden === hidden) return;
    this.hidden = hidden;
    // Tells the dashboard to also remove the space reserved for the card.
    this.dispatchEvent(
      new CustomEvent("card-visibility-changed", {
        detail: { value: !hidden },
        bubbles: true,
        composed: true,
      })
    );
  }

  getGridOptions() {
    return { columns: 12, rows: "auto", min_columns: 6 };
  }

  static getStubConfig() {
    return {};
  }
}

/* Tomorrow's collection: visible only while the reminder is active. */
class ContarinaReminderCard extends ContarinaCard {
  static sensor = "reminder";

  static style = `
    .reminder { display: flex; align-items: center; gap: 16px; }
    .bins { display: flex; flex: none; gap: 4px; --bin-size: 48px; }
    .when { font-size: 0.95em; }
    .what { font-size: 1.3em; font-weight: 500; line-height: 1.3; }
  `;

  render(state) {
    const { active, types = [], days, until, Date: date } = state.attributes;
    if (!active) {
      return this._config.show_when_inactive || this._preview
        ? this._title() + this._message("Nessun bidone da esporre.")
        : null;
    }
    const end = new Intl.DateTimeFormat("it-IT", {
      hour: "2-digit",
      minute: "2-digit",
      timeZone: this._hass.config.time_zone,
    }).format(new Date(until));
    const day = formatDate(date, LONG_DATE);
    return `${this._title()}
      <div class="reminder">
        <div class="bins">${types.map(binIcon).join("")}</div>
        <div>
          <div class="when muted">Raccolta di ${countdown(days).toLowerCase()}</div>
          <div class="what">${types.map((t) => escapeHtml(WASTE[t]?.name ?? t)).join(" + ")}</div>
          <div class="when muted">${day}, entro le ${end}</div>
        </div>
      </div>`;
  }

  getCardSize() {
    return this.hidden ? 0 : 2;
  }

  static getConfigForm() {
    return {
      schema: [
        entityField(this.sensor),
        { name: "title", selector: { text: {} } },
        { name: "show_when_inactive", selector: { boolean: {} } },
        ...ACTION_FIELDS,
      ],
      computeLabel,
      computeHelper,
    };
  }
}

/* One-row version of the reminder, readable even when it is very narrow. */
class ContarinaCompactCard extends ContarinaCard {
  static sensor = "reminder";

  static style = `
    ha-card { padding: 0; min-height: 56px; container-type: inline-size; overflow: hidden; }
    .compact, ha-card > .muted { display: flex; align-items: center; height: 100%; min-height: 54px; box-sizing: border-box; padding: 0 12px; }
    .compact { gap: 10px; }
    .bins { display: flex; flex: none; gap: 2px; --bin-size: 34px; }
    .text { min-width: 0; line-height: 1.35; }
    .text div { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .when { font-weight: 500; }
    .what { font-size: 0.85em; }
    @container (max-width: 190px) {
      .compact { gap: 8px; padding: 0 8px; }
      .bins { --bin-size: 28px; }
    }
    @container (max-width: 135px) {
      .compact { flex-direction: column; justify-content: center; gap: 0; padding: 0 2px; }
      .bins { gap: 0; --bin-size: 30px; }
      .bins.many { --bin-size: 22px; }
      .text { max-width: 100%; font-size: 0.8em; }
      .what { display: none; }
    }
    @container (max-width: 72px) {
      .bins { --bin-size: 24px; }
      .bins.many { --bin-size: 16px; }
    }
  `;

  render(state) {
    let { active, types = [], days, Date: date } = state.attributes;
    if (!active) {
      if (!this._config.show_when_inactive && !this._preview) return null;
      const next = this._state("upcoming")?.attributes.upcoming?.[0];
      if (!next) return this._message("Nessuna raccolta");
      ({ types, days, date } = next);
    }
    const what = types.map((t) => WASTE[t]?.label ?? t).join(", ");
    const when =
      days <= 1 ? countdown(days) : formatDate(date, { weekday: "short", day: "numeric", month: "short" });
    return `
      <div class="compact" title="${escapeHtml(`${formatDate(date, LONG_DATE)}: ${what}`)}">
        <div class="bins ${types.length > 2 ? "many" : ""}">${types.map(binIcon).join("")}</div>
        <div class="text">
          <div class="when">${when}</div>
          <div class="what muted">${escapeHtml(what)}</div>
        </div>
      </div>`;
  }

  getCardSize() {
    return this.hidden ? 0 : 1;
  }

  getGridOptions() {
    return { columns: 6, rows: 1, min_columns: 2, min_rows: 1, max_rows: 1 };
  }

  static getConfigForm() {
    return {
      schema: [
        entityField(this.sensor),
        { name: "show_when_inactive", selector: { boolean: {} } },
        ...ACTION_FIELDS,
      ],
      computeLabel: (schema) =>
        schema.name === "show_when_inactive"
          ? "Fuori orario mostra la prossima raccolta"
          : computeLabel(schema),
      computeHelper,
    };
  }
}

/* Countdown for each waste type and list of the next collections. */
class ContarinaCalendarCard extends ContarinaCard {
  static sensor = "upcoming";

  static style = `
    .countdowns { display: flex; justify-content: space-around; gap: 4px; text-align: center; }
    .countdown { display: flex; flex-direction: column; align-items: center; min-width: 0; flex: 1; --bin-size: 48px; }
    .countdown .days { font-weight: 500; margin-top: 4px; }
    .countdown .label { font-size: 0.85em; }
    .soon .days { color: var(--primary-color); }
    .list { margin-top: 12px; border-top: 1px solid var(--divider-color); }
    .row { display: flex; align-items: center; gap: 12px; padding: 8px 0; --bin-size: 32px; }
    .row + .row { border-top: 1px solid var(--divider-color); }
    .row .date { flex: 1; min-width: 0; }
    .row .types { font-size: 0.9em; }
    .row .bins { display: flex; gap: 2px; }
    .list > .muted { padding-top: 12px; }
  `;

  render(state) {
    const { upcoming = [], next_by_type: next = {} } = state.attributes;
    const limit = this._config.days ?? 7;

    const countdowns = Object.entries(next)
      .filter(([type]) => WASTE[type])
      .sort(([, a], [, b]) => a.days - b.days)
      .map(
        ([type, { days, date }]) => `
        <div class="countdown ${days <= 1 ? "soon" : ""}" title="${formatDate(date, { dateStyle: "full" })}">
          ${binIcon(type)}
          <div class="days">${countdown(days)}</div>
          <div class="label muted">${WASTE[type].label}</div>
        </div>`
      );

    const rows = upcoming
      .filter(({ days }) => days <= limit)
      .map(
        ({ date, days, types }) => `
        <div class="row">
          <div class="date">
            <div>${rowDate(date, days)}</div>
            <div class="types muted">${types.map((t) => escapeHtml(WASTE[t]?.name ?? t)).join(" + ")}</div>
          </div>
          <div class="bins">${types.map(binIcon).join("")}</div>
        </div>`
      );

    return `${this._title()}
      <div class="countdowns">${countdowns.join("")}</div>
      <div class="list">${rows.join("") || this._message("Nessuna raccolta nei prossimi giorni.")}</div>`;
  }

  getCardSize() {
    return 6;
  }

  static getStubConfig() {
    return { days: 7 };
  }

  static getConfigForm() {
    return {
      schema: [
        entityField(this.sensor),
        { name: "title", selector: { text: {} } },
        { name: "days", selector: { number: { min: 1, max: 31, mode: "box" } } },
        ...ACTION_FIELDS,
      ],
      computeLabel,
      computeHelper,
    };
  }
}

const LABELS = {
  entity: "Sensore",
  title: "Titolo",
  show_when_inactive: "Mostra anche quando non c'è nulla da esporre",
  days: "Giorni da mostrare",
  tap_action: "Azione al tocco",
  hold_action: "Azione alla pressione prolungata",
};

function computeLabel(schema) {
  return LABELS[schema.name];
}

function computeHelper(schema) {
  return schema.name === "entity"
    ? "Da indicare solo se hai configurato più comuni."
    : undefined;
}

const CARDS = [
  {
    type: "contarina-reminder-card",
    element: ContarinaReminderCard,
    name: "Contarina: raccolta di domani",
    description: "I bidoni da esporre, visibile solo negli orari del promemoria.",
  },
  {
    type: "contarina-compact-card",
    element: ContarinaCompactCard,
    name: "Contarina: raccolta di domani (compatta)",
    description: "I bidoni da esporre in una sola riga, anche su due colonne.",
  },
  {
    type: "contarina-calendar-card",
    element: ContarinaCalendarCard,
    name: "Contarina: prossime raccolte",
    description: "Giorni mancanti per ogni rifiuto e calendario dei prossimi giorni.",
  },
];

window.customCards = window.customCards || [];
for (const { type, name, description } of CARDS) {
  window.customCards.push({
    type,
    name,
    description,
    preview: true,
    documentationURL: "https://github.com/davidedz/HA-Contarina",
  });
}

// Home Assistant replaces window.customElements while starting: elements defined
// before that are lost, so wait for the app and then use the current registry.
window.customElements.whenDefined("home-assistant").then(() => {
  for (const { type, element } of CARDS) {
    if (!window.customElements.get(type)) {
      window.customElements.define(type, element);
    }
  }
});

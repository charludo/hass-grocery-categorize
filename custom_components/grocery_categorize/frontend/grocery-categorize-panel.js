const DOMAIN = "grocery_categorize";
const TEXT = `component.${DOMAIN}.selector.texts.options.`;
const ERROR = `component.${DOMAIN}.exceptions.`;
const OPTIONS_URL = `/config/integrations/integration/${DOMAIN}`;
const PRODUCTS = "products";
// ha-markdown renders asynchronously: poll until it has content
const PRINT_POLLS = 40;
const PRINT_POLL_MS = 50;
const ELEMENT_TIMEOUT_MS = 3000;
const ELEMENTS = [
  "ha-top-app-bar-fixed",
  "ha-menu-button",
  "ha-card",
  "ha-icon",
  "ha-icon-button",
  "ha-button",
  "ha-input",
  "ha-icon-picker",
  "ha-selector",
  "ha-dialog",
  "ha-dialog-footer",
  "ha-dropdown",
  "ha-dropdown-item",
  "ha-tab-group",
  "ha-tab-group-tab",
  "ha-input-chip",
  "ha-chip-set",
  "ha-checkbox",
  "ha-sortable",
  "ha-markdown",
];
const PRINT_CSS = `
  @page { margin: 12mm; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         font-size: 14pt; line-height: 1.4; color: #000; background: #fff; }
  h3 { margin: 16pt 0 4pt 0; padding-bottom: 2pt; border-bottom: 1pt solid #000; font-size: 16pt; }
  p { margin: 0; }
`;
const STYLE = `
  :host { --max-list: 40vh; display: block; min-height: 100vh; background: var(--primary-background-color);
          color: var(--primary-text-color); }
  main { max-width: 960px; margin: 0 auto; padding: 16px; display: grid; gap: 16px; }
  h2 { margin: 0; font-size: 1.2rem; font-weight: 500; }
  ha-card { display: block; }
  .pad { padding: 16px; grid-template-columns: minmax(0, 1fr); }
  .stack { display: grid; gap: 12px; }
  .row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .products { display: flex; flex-wrap: wrap; gap: 6px; min-height: 2rem; align-content: flex-start; }
  .chip { display: inline-flex; align-items: center; line-height: 1.5; padding: 4px 12px; border-radius: 16px; background: var(--secondary-background-color);
          border: 1px solid var(--divider-color); cursor: pointer; user-select: none; }
  .chip:hover { border-color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 14%, var(--secondary-background-color)); }
  .chip.small { padding: 2px 8px; font-size: 0.85rem; cursor: grab; }
  .group { display: grid; gap: 6px; }
  .section .head { display: flex; align-items: center; gap: 4px; padding: 4px 8px; }
  .section .head .toggle { flex: 1; display: flex; align-items: center; gap: 8px; background: none;
          border: 0; color: inherit; font: inherit; text-align: start; cursor: pointer; padding: 8px 0; }
  .section .head ha-input { flex: 1; }
  .handle { cursor: grab; color: var(--secondary-text-color); }
  .muted { color: var(--secondary-text-color); }
  [hidden] { display: none !important; }
  .section.open .chevron { transform: rotate(90deg); }
  .section .products { padding: 0 16px 16px; }
  .section:not(.open):not(.searching) .products { display: none; }
  .section { position: relative; }
  .dragging .section { outline: 2px dashed var(--divider-color); outline-offset: -2px; }
  .dragging .section:not(.open) .products { display: flex; height: 0; min-height: 0; padding: 0; overflow: hidden; }
  .dragging .section .products::after { content: ""; position: absolute; inset: 0; }
  .store { border-inline-start: 6px solid var(--store-color, transparent); display: flex; align-items: center; gap: 12px; padding: 12px 16px; }
  .grow { flex: 1; min-width: 160px; }
  .summary { min-width: 0; }
  main > *, .dlg > * { min-width: 0; }
  .ellipsis { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .end { justify-content: flex-end; }
  .lists .products { padding: 8px; border: 1px dashed var(--divider-color); border-radius: 8px; }
  .error { padding: 12px 16px; border-radius: 8px; background: var(--error-color);
           color: var(--text-primary-color); }
  .print { white-space: pre-wrap; padding: 16px; background: var(--card-background-color); }
  .pick { display: grid; gap: 4px; max-height: var(--max-list); overflow: auto; }
  .item { cursor: grab; }
  .item::part(base) { padding-inline-end: var(--ha-space-1); }
  .item::part(remove-button) { width: calc(var(--ha-chip-icon-size, 18px) + var(--ha-space-3)); padding-inline: var(--ha-space-1) var(--ha-space-2); }
  .sticky { position: sticky; top: 0; z-index: 3; max-height: var(--max-list); overflow: auto; }
  .alias-count { font-size: 0.8em; margin-inline-start: 6px; }
  .drop { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .cols { display: grid; grid-template-columns: 1fr auto 1fr; gap: 16px; align-items: start; }
  .divider { align-self: stretch; width: 1px; background: var(--divider-color); }
  @media (max-width: 600px) {
    .cols { grid-template-columns: 1fr; }
    .divider { width: auto; height: 1px; }
  }
  .dlg { min-width: min(420px, 80vw); }
`;

const h = (tag, props = {}, ...children) => {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key.startsWith(".")) el[key.slice(1)] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(
    ...children.flat().filter((child) => child != null && child !== false),
  );
  return el;
};

const defined = (tag) => !!customElements.get(tag);
const norm = (text) => text.trim().toLowerCase();
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const own = (ev) => ev.target === ev.currentTarget;
const reordered = (ids, { oldIndex, newIndex }) => {
  const next = [...ids];
  next.splice(newIndex, 0, ...next.splice(oldIndex, 1));
  return next;
};
const inlineError = () => h("div", { class: "error", hidden: true });

async function loadElements() {
  try {
    const helpers = await window.loadCardHelpers();
    await helpers.createCardElement({ type: "entities", entities: [] });
    await customElements.whenDefined("hui-entities-card");
    await customElements.get("hui-entities-card").getConfigElement();
  } catch (_) {
    // the elements below are looked up individually; missing ones degrade
  }
  await Promise.all(
    ELEMENTS.map((tag) =>
      Promise.race([
        customElements.whenDefined(tag),
        sleep(ELEMENT_TIMEOUT_MS),
      ]),
    ),
  );
}

class GroceryCategorizePanel extends HTMLElement {
  constructor() {
    super();
    this._state = null;
    this._review = null;
    this._open = new Set();
    this._query = "";
    this._tab = "sections";
    this._print = null;
    this._narrow = false;
    this._todoState = undefined;
    this._dragItem = null;
    this._root = this.attachShadow({ mode: "open" });
    this._onLocation = () => this._checkPrint();
    this._root.addEventListener(
      "drag-start",
      (ev) =>
        ev.target.options?.group?.name === PRODUCTS &&
        this._body?.classList.add("dragging"),
    );
    this._root.addEventListener("drag-end", () =>
      this._body?.classList.remove("dragging"),
    );
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._init();
      return;
    }
    this._localize = hass.localize;
    if (this._menu) this._menu.hass = hass;
    const todo = this._state && hass.states[this._state.todo_entity]?.state;
    if (this._admin && this._ready && todo !== this._todoState) {
      this._todoState = todo;
      this._loadReview();
    }
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._bar) this._bar.narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  set route(_route) {
    this._checkPrint();
  }

  connectedCallback() {
    window.addEventListener("location-changed", this._onLocation);
  }

  disconnectedCallback() {
    window.removeEventListener("location-changed", this._onLocation);
    this._unsubscribe?.();
    this._unsubscribe = null;
    this._session = null;
    this._ready = false;
    this._hass = undefined;
  }

  localize(key, placeholders) {
    return (this._localize ?? this._hass.localize)(key, placeholders);
  }

  t(key, placeholders) {
    return this.localize(TEXT + key, placeholders) || key;
  }

  errorText(err) {
    if (err.translation_domain === DOMAIN && err.translation_key) {
      const text = this.localize(
        `${ERROR}${err.translation_key}.message`,
        err.translation_placeholders,
      );
      if (text) return text;
    }
    return err.message || String(err);
  }

  _setState(state) {
    const language = this._hass?.language;
    const byKey = (a, b) =>
      a.key.localeCompare(b.key, language, { sensitivity: "base" });
    this._state = state;
    this._yamlStores = state.stores.filter((store) => store.yaml);
    this._uiStores = state.stores.filter((store) => !store.yaml);
    this._sections = state.sections.filter(
      (section) => section.id !== state.fallback,
    );
    this._sectionOptions = this._sections.map((section) => ({
      value: section.id,
      label: section.name,
    }));
    this._sectionById = new Map(
      state.sections.map((section) => [section.id, section]),
    );
    this._productByKey = new Map(
      state.products.map((product) => [product.key, product]),
    );
    this._productsBySection = Map.groupBy(
      [...state.products].sort(byKey),
      (product) => product.section,
    );
  }

  async _init() {
    const hass = this._hass;
    const session = (this._session = {});
    this._admin = hass.user.is_admin;
    this._buildShell();
    await loadElements();
    await hass.loadBackendTranslation("selector", DOMAIN);
    this._localize = await hass.loadBackendTranslation("exceptions", DOMAIN);
    if (this._session !== session) return;
    this._title.textContent = this.t("panel_title");
    this._buildEditor();
    let unsubscribe;
    try {
      unsubscribe = await hass.connection.subscribeMessage(
        async (state) => {
          const first = !this._state;
          this._setState(state);
          if (this._admin && first) await this._fetchReview();
          this._render();
          if (this._admin && !first) this._loadReview();
        },
        { type: `${DOMAIN}/subscribe` },
      );
    } catch (err) {
      this._showError(this.errorText(err));
    }
    if (this._session !== session) {
      unsubscribe?.();
      return;
    }
    this._unsubscribe = unsubscribe;
    this._ready = true;
    this._render();
    this._checkPrint();
  }

  _buildEditor() {
    this._search = h("ha-input", {
      ".label": this.t("search"),
      oninput: (ev) => {
        this._query = ev.target.value;
        this._applyFilter();
      },
    });
    this._addSection = this._button(
      this.t("add_section"),
      () => this._sectionDialog(),
      { icon: "mdi:plus" },
    );
    this._toSortBox = h("div");
    this._closeCallsBox = h("div");
    this._sectionList = h("div");
    this._sectionsBox = h(
      "div",
      { class: "stack pad" },
      h(
        "div",
        { class: "row" },
        h("div", { class: "grow" }, this._search),
        this._addSection,
      ),
      this._sectionList,
    );
    this._storesBox = h("div");
    this._tabPanels = { sections: this._sectionsBox, stores: this._storesBox };
    this._tabs = h(
      "ha-tab-group",
      { "onwa-tab-show": (ev) => this._showTab(ev.detail.name) },
      Object.keys(this._tabPanels).map((name) =>
        h(
          "ha-tab-group-tab",
          { slot: "nav", panel: name, active: name === this._tab },
          this.t(name),
        ),
      ),
    );
    if (this._admin) this._showTab(this._tab);
  }

  _buildShell() {
    this._mode = null;
    this._errorBox = inlineError();
    this._menu = h("ha-menu-button", {
      slot: "navigationIcon",
      ".hass": this._hass,
    });
    this._menu.narrow = this._narrow;
    this._title = h("div", { slot: "title" });
    this._body = h("main");
    this._bar = h(
      "ha-top-app-bar-fixed",
      {},
      this._menu,
      this._title,
      this._admin &&
        h(
          "ha-icon-button",
          { slot: "actionItems", onclick: () => this._navigate(OPTIONS_URL) },
          h("ha-icon", { icon: "mdi:cog" }),
        ),
      this._body,
    );
    this._bar.narrow = this._narrow;
    this._root.replaceChildren(h("style", {}, STYLE), this._bar);
  }

  _navigate(path) {
    history.pushState(null, "", path);
    window.dispatchEvent(new Event("location-changed"));
  }

  _showError(text, box = this._errorBox) {
    box.textContent = text;
    box.hidden = false;
  }

  async _callWS(message, box = this._errorBox) {
    try {
      return { result: await this._hass.callWS(message) };
    } catch (err) {
      this._showError(this.errorText(err), box);
      return null;
    }
  }

  _call(type, data = {}, box = this._errorBox) {
    box.hidden = true;
    return this._callWS({ type: `${DOMAIN}/${type}`, ...data }, box);
  }

  async _fetchReview() {
    this._review =
      (await this._callWS({ type: `${DOMAIN}/review` }))?.result ?? null;
  }

  async _loadReview() {
    await this._fetchReview();
    this._renderToSort();
  }

  _layout(mode) {
    if (mode === "print") return this._printView();
    if (mode === "empty") return [];
    return this._admin
      ? [
          this._toSortBox,
          this._closeCallsBox,
          this._tabs,
          ...Object.values(this._tabPanels),
        ]
      : [this._storesBox];
  }

  _render() {
    const mode = this._print ? "print" : this._state ? "editor" : "empty";
    if (mode === "print" || mode !== this._mode) {
      this._mode = mode;
      this._body.replaceChildren(this._errorBox, ...this._layout(mode));
    }
    if (mode !== "editor") return;
    this._body.classList.remove("dragging");
    this._renderStores();
    if (this._admin) {
      this._renderToSort();
      this._renderSections();
    }
  }

  _showTab(name) {
    this._tab = name;
    for (const [panel, box] of Object.entries(this._tabPanels)) {
      box.hidden = panel !== name;
    }
  }

  _renderToSort() {
    this._toSortBox.replaceChildren(this._toSortView());
    this._closeCallsBox.replaceChildren(this._closeCallsView());
    this._toSortBox.classList.toggle(
      "sticky",
      !!this._review?.unmatched.length,
    );
  }

  _renderSections() {
    const { sortable, cards } = this._sectionsView();
    this._sectionSortable = sortable;
    this._cards = cards;
    this._sectionList.replaceChildren(this._sectionSortable);
    this._applyFilter();
  }

  _renderStores() {
    this._storesBox.replaceChildren(this._storesView());
  }

  _button(label, onclick, { icon, ...props } = {}) {
    return h(
      "ha-button",
      { onclick, ...props },
      icon && h("ha-icon", { slot: "start", icon }),
      label,
    );
  }

  _primary(label, onclick, icon) {
    return this._button(label, onclick, { slot: "primaryAction", icon });
  }

  _secondary(label, onclick, props = {}) {
    return this._button(label, onclick, {
      slot: "secondaryAction",
      appearance: "plain",
      ...props,
    });
  }

  _iconButton(icon, onclick, props = {}) {
    return h("ha-icon-button", { onclick, ...props }, h("ha-icon", { icon }));
  }

  _input(label, { value = "", submit, cancel, blur, focus, ...props } = {}) {
    const input = h("ha-input", { ".label": label, ".value": value, ...props });
    if (focus) requestAnimationFrame(() => input.focus());
    let running = null;
    const once = (handler) => {
      running ??= Promise.resolve(handler(input.value)).finally(() => {
        running = null;
      });
    };
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && submit) {
        ev.preventDefault();
        once(submit);
      } else if (ev.key === "Escape" && cancel) {
        ev.stopPropagation();
        cancel();
      }
    });
    if (blur) input.addEventListener("change", () => once(blur));
    return input;
  }

  _reorderable(draggable, onMove, children) {
    return h(
      "ha-sortable",
      {
        "handle-selector": ".handle",
        "draggable-selector": draggable,
        "onitem-moved": (ev) => own(ev) && onMove(ev.detail),
      },
      h("div", { class: "stack" }, children),
    );
  }

  _sortable(options, handlers, ...children) {
    const merged = {
      group: { name: PRODUCTS },
      ...options,
    };
    return h(
      "ha-sortable",
      {
        ".options": merged,
        ...Object.fromEntries(
          Object.entries(handlers).map(([name, handler]) => [
            `on${name}`,
            (ev) => own(ev) && handler(ev.detail),
          ]),
        ),
      },
      h("div", { class: "products" }, ...children),
    );
  }

  _itemChip(entry) {
    return h("ha-input-chip", {
      class: "item",
      draggable: "true",
      removable: true,
      ".label": entry.item,
      onclick: () =>
        this._assignDialog(
          entry.item,
          entry.candidates.map((c) => c.product),
        ),
      onremove: async (ev) => {
        ev.stopPropagation();
        await this._call("review/dismiss", { item: entry.item });
        this._loadReview();
      },
      ondragstart: (ev) => {
        this._dragItem = entry.item;
        ev.dataTransfer.effectAllowed = "copy";
        ev.dataTransfer.setData("text/plain", entry.item);
      },
      ondragend: () => {
        this._dragItem = null;
      },
    });
  }

  _dropZone(el, onDrop) {
    const over = (ev) => {
      if (!this._dragItem) return;
      ev.preventDefault();
      ev.stopPropagation();
      el.classList.add("drop");
    };
    el.addEventListener("dragover", over);
    el.addEventListener("dragleave", () => el.classList.remove("drop"));
    el.addEventListener("drop", (ev) => {
      if (!this._dragItem) return;
      ev.preventDefault();
      ev.stopPropagation();
      el.classList.remove("drop");
      onDrop(this._dragItem);
    });
  }

  _reviewCard(name, rows, rowsClass) {
    return h(
      "ha-card",
      { class: "stack pad" },
      h("h2", {}, this.t(name)),
      rows.length
        ? [
            h("div", { class: "muted" }, this.t(`${name}_hint`)),
            h("div", { class: rowsClass }, rows),
          ]
        : h("div", { class: "muted" }, this.t(`${name}_empty`)),
    );
  }

  _toSortView() {
    const items = this._review?.unmatched ?? [];
    return this._reviewCard(
      "to_sort",
      items.map((entry) => this._itemChip(entry)),
      "products",
    );
  }

  _closeCallsView() {
    const matches = (this._review?.matched ?? [])
      .filter(
        (match) => match.close_call && this._productByKey.get(match.product),
      )
      .sort((a, b) => a.score - b.score);
    return this._reviewCard(
      "close_calls",
      matches.map((match) =>
        h(
          "div",
          { class: "row" },
          h(
            "span",
            { class: "grow" },
            `${match.item} → ${match.product}`,
            h(
              "span",
              { class: "muted" },
              ` (${this._sectionById.get(match.section)?.name})`,
            ),
          ),
          this._iconButton(
            "mdi:check",
            () => this._addAlias(match.product, match.item),
            { label: this.t("correct_alias") },
          ),
          this._iconButton("mdi:pencil", () => this._assignDialog(match.item), {
            label: this.t("change"),
          }),
        ),
      ),
      "stack",
    );
  }

  async _addAlias(key, item) {
    const saved = await this._call("product/add_alias", { key, alias: item });
    if (saved) this._toast(this.t("alias_added", { item, product: key }));
  }

  _toast(message) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", {
        bubbles: true,
        composed: true,
        detail: { message },
      }),
    );
  }

  _sectionsView() {
    const cards = this._sections.map((section) =>
      this._sectionCard(section, this._productsBySection.get(section.id) ?? []),
    );
    const sortable = this._reorderable(
      ".section",
      (move) => this._moveSection(move),
      cards.map((card) => card.el),
    );
    return { sortable, cards };
  }

  _applyFilter() {
    const query = norm(this._query);
    this._sectionSortable.disabled = !!query;
    for (const card of this._cards) {
      let shown = 0;
      for (const chip of card.chips) {
        const hit = !query || chip.forms.some((form) => form.includes(query));
        chip.el.hidden = !hit;
        if (hit) shown++;
      }
      card.el.hidden = !!query && !shown;
      card.el.classList.toggle("searching", !!query);
      card.count.textContent = `(${shown})`;
    }
  }

  _moveSection(move) {
    const ids = reordered(
      this._sections.map((section) => section.id),
      move,
    );
    return this._call("section/reorder", {
      ids: [this._state.fallback, ...ids],
    });
  }

  _sectionMenu(section, rename) {
    const actions = {
      rename: { icon: "mdi:pencil", run: rename },
      split: { icon: "mdi:call-split", run: () => this._splitDialog(section) },
      delete: {
        icon: "mdi:delete",
        run: () => this._deleteSectionDialog(section),
        variant: "danger",
      },
    };
    return h(
      "ha-dropdown",
      { "onwa-select": (ev) => actions[ev.detail.item.value].run() },
      this._iconButton("mdi:dots-vertical", null, { slot: "trigger" }),
      Object.entries(actions).map(([value, { icon, run: _, ...props }]) =>
        h(
          "ha-dropdown-item",
          { value, ...props },
          h("ha-icon", { slot: "icon", icon }),
          this.t(value),
        ),
      ),
    );
  }

  _renameInput(section, done) {
    let closed = false;
    const close = () => {
      closed = true;
      done();
    };
    const finish = async (value) => {
      if (closed) return;
      close();
      if (value.trim() && value !== section.name) {
        await this._call("section/save", {
          section_id: section.id,
          name: value,
        });
      }
    };
    return this._input(this.t("section_name"), {
      value: section.name,
      focus: true,
      submit: finish,
      blur: finish,
      cancel: close,
    });
  }

  _productPill(product, onclick) {
    return h(
      "div",
      { class: "chip", title: product.aliases.join(", "), onclick },
      product.key,
      product.aliases.length > 0 &&
        h(
          "span",
          { class: "muted alias-count" },
          `(${product.aliases.length})`,
        ),
    );
  }

  _sectionCard(section, products) {
    const count = h("span", { class: "muted" }, `(${products.length})`);
    const el = h("ha-card", {
      class: this._open.has(section.id) ? "section open" : "section",
    });
    this._dropZone(el, (item) =>
      this._productDialog({ key: item, aliases: [], section: section.id }),
    );
    const toggle = () => {
      if (!this._open.delete(section.id)) this._open.add(section.id);
      el.classList.toggle("open", this._open.has(section.id));
    };
    const title = h(
      "button",
      { class: "toggle", onclick: toggle },
      h("ha-icon", { icon: "mdi:chevron-right", class: "chevron" }),
      h("span", {}, section.name),
      count,
    );
    const rename = () => {
      const input = this._renameInput(section, () => input.replaceWith(title));
      title.replaceWith(input);
    };
    const chips = products.map((product) => {
      const el = this._productPill(product, () =>
        this._productDialog({ ...product, previous_key: product.key }),
      );
      el.sortableData = { type: "product", key: product.key };
      this._dropZone(el, (item) => this._addAlias(product.key, item));
      return { forms: [product.key, ...product.aliases].map(norm), el };
    });
    el.append(
      h(
        "div",
        { class: "head" },
        h("ha-icon", { icon: "mdi:drag", class: "handle" }),
        title,
        this._iconButton("mdi:plus", () =>
          this._productDialog({ key: "", aliases: [], section: section.id }),
        ),
        this._sectionMenu(section, rename),
      ),
      this._sortable(
        {},
        { "item-added": (detail) => this._dropOnSection(section.id, detail) },
        chips.map((chip) => chip.el),
      ),
    );
    return { el, count, chips };
  }

  async _dropOnSection(sectionId, { data }) {
    if (data?.type === "product") {
      const product = this._productByKey.get(data.key);
      if (product && product.section !== sectionId) {
        await this._call("product/save", {
          key: product.key,
          aliases: product.aliases,
          section: sectionId,
          previous_key: product.key,
        });
      }
    }
  }

  _selector(selector, label, value, onchange) {
    return h("ha-selector", {
      ".hass": this._hass,
      ".selector": selector,
      ".label": label,
      ".value": value,
      "onvalue-changed": (ev) => {
        ev.stopPropagation();
        onchange(ev.detail.value);
      },
    });
  }

  _dialog(title, content, ...footer) {
    const box = inlineError();
    const close = () => dialog.remove();
    const dialog = h(
      "ha-dialog",
      {
        open: true,
        "header-title": title,
        "onafter-show": () => dialog.querySelector("ha-input")?.focus(),
        onclosed: close,
      },
      h("div", { class: "stack dlg" }, box, content),
      footer.length > 0 &&
        h("ha-dialog-footer", { slot: "footer" }, footer.flat()),
    );
    this._root.append(dialog);
    return { dialog, box, close };
  }

  _actionDialog({
    title,
    fields,
    label,
    icon,
    run,
    canRun = () => true,
    secondary,
  }) {
    const submit = async () => {
      if (canRun() && (!run || (await run(box)))) close();
    };
    const primary = this._primary(label, submit, icon);
    const refresh = () => {
      primary.disabled = !canRun();
    };
    const { dialog, box, close } = this._dialog(
      title,
      fields,
      secondary ?? this._secondary(this.t("cancel"), () => close()),
      primary,
    );
    refresh();
    return { dialog, box, close, primary, refresh, submit };
  }

  _entityDialog({ title, nameLabel, field, initial, create, ws, build }) {
    const draft = { ...initial };
    const apply = async (patch) => {
      const next = { ...draft, ...patch };
      const saved = create || (await ws.save(next, draft, action.box));
      if (saved) Object.assign(draft, next);
      return !!saved;
    };
    const commit = async (patch, control) => {
      if (await apply(patch)) return true;
      const [key] = Object.keys(patch);
      control.value = draft[key];
      return false;
    };
    const rename = async (value) => {
      const name = value.trim();
      if (
        name !== draft[field] &&
        !(await commit({ [field]: name }, nameInput))
      )
        return;
      if (!create) action.dialog.setAttribute("header-title", draft[field]);
    };
    const nameInput = this._input(nameLabel, {
      value: draft[field],
      blur: rename,
      submit: create ? () => action.submit() : rename,
    });
    const { fields, beforeAdd } = build({ draft, apply, commit });
    const add = async (box) => {
      await rename(nameInput.value);
      await beforeAdd?.();
      return ws.create(draft, box);
    };
    const action = this._actionDialog({
      title: create ? title : draft[field],
      fields: [nameInput, ...fields],
      label: this.t(create ? "add" : "close"),
      icon: create ? "mdi:plus" : "mdi:check",
      run: create ? add : undefined,
      secondary: create
        ? undefined
        : this._secondary(
            this.t("delete"),
            async () => {
              if (await ws.remove(draft, action.box)) action.close();
            },
            { variant: "danger", icon: "mdi:delete" },
          ),
    });
  }

  _entityCalls(prefix, identify, removal) {
    return {
      save: (next, draft, box) =>
        this._call(`${prefix}/save`, { ...next, ...identify(draft) }, box),
      create: (draft, box) => this._call(`${prefix}/save`, draft, box),
      remove: (draft, box) =>
        this._call(`${prefix}/delete`, removal(draft), box),
    };
  }

  _productDialog({ key, aliases, section, previous_key }) {
    this._entityDialog({
      title: this.t("new_product"),
      nameLabel: this.t("product_key"),
      field: "key",
      initial: { key, aliases: [...aliases], section },
      create: !previous_key,
      ws: this._entityCalls(
        "product",
        (draft) => ({ previous_key: draft.key }),
        (draft) => ({ key: draft.key }),
      ),
      build: ({ draft, commit, apply }) => {
        const chips = h("ha-chip-set");
        const drawChips = () =>
          chips.replaceChildren(
            ...draft.aliases.map((alias) =>
              h("ha-input-chip", {
                ".label": alias,
                removable: true,
                onremove: () =>
                  setAliases(draft.aliases.filter((a) => a !== alias)),
              }),
            ),
          );
        const setAliases = async (aliases) => {
          const saved = await apply({ aliases });
          if (saved) drawChips();
          return saved;
        };
        drawChips();
        const addAlias = async () => {
          const alias = aliasInput.value.trim();
          aliasInput.value = "";
          if (!alias) return;
          if (!(await setAliases([...draft.aliases, alias])))
            aliasInput.value = alias;
        };
        const aliasInput = this._input(this.t("add_alias"), {
          class: "grow",
          submit: addAlias,
          blur: addAlias,
        });
        const select = this._selector(
          { select: { mode: "dropdown", options: this._sectionOptions } },
          this.t("section"),
          section ?? this._sections[0]?.id,
          async (value) => {
            if (value !== draft.section)
              await commit({ section: value }, select);
          },
        );
        return {
          fields: [
            select,
            chips,
            h(
              "div",
              { class: "row" },
              aliasInput,
              this._iconButton("mdi:plus", addAlias),
            ),
          ],
          beforeAdd: addAlias,
        };
      },
    });
  }

  _sectionDialog() {
    const name = this._input(this.t("section_name"), {
      submit: () => action.submit(),
      focus: true,
    });
    const action = this._actionDialog({
      title: this.t("add_section"),
      fields: [name],
      label: this.t("add"),
      icon: "mdi:plus",
      run: (box) => this._call("section/save", { name: name.value }, box),
    });
  }

  _splitDialog(section) {
    const picked = new Set();
    const name = this._input(this.t("section_name"), {
      submit: () => action.submit(),
      oninput: () => action.refresh(),
    });
    const boxes = (this._productsBySection.get(section.id) ?? []).map(
      (product) =>
        h(
          "ha-checkbox",
          {
            onchange: (ev) => {
              ev.target.checked
                ? picked.add(product.key)
                : picked.delete(product.key);
              action.refresh();
            },
          },
          product.key,
        ),
    );
    const action = this._actionDialog({
      title: this.t("split_title", { section: section.name }),
      fields: [
        name,
        h("div", { class: "muted" }, this.t("split_products")),
        h("div", { class: "pick" }, boxes),
      ],
      label: this.t("split"),
      icon: "mdi:call-split",
      canRun: () => !!name.value.trim() && picked.size > 0,
      run: (box) =>
        this._call(
          "section/split",
          { section_id: section.id, name: name.value, products: [...picked] },
          box,
        ),
    });
  }

  _assignDialog(item, suggestions = []) {
    const results = h("div", { class: "stack" });
    const heading = h("div", { class: "muted" });
    const pick = async (key) => {
      close();
      await this._addAlias(key, item);
    };
    const showResults = (query) => {
      const q = norm(query);
      const keys = q
        ? this._state.products
            .filter((product) =>
              [product.key, ...product.aliases].some((form) =>
                norm(form).includes(q),
              ),
            )
            .map((product) => product.key)
        : suggestions.filter((key) => this._productByKey.get(key));
      heading.textContent = q
        ? this.t(keys.length ? "results" : "no_results")
        : keys.length
          ? this.t("suggestions")
          : "";
      results.replaceChildren(
        ...this._sections.flatMap((section) => {
          const pills = keys
            .map((key) => this._productByKey.get(key))
            .filter((product) => product.section === section.id)
            .map((product) =>
              this._productPill(product, () => pick(product.key)),
            );
          return pills.length
            ? [
                h(
                  "div",
                  { class: "group" },
                  h("div", { class: "muted" }, section.name),
                  h("div", { class: "products" }, pills),
                ),
              ]
            : [];
        }),
      );
    };
    const search = this._input(this.t("product_key"), {
      oninput: (ev) => showResults(ev.target.value),
    });
    showResults("");
    const addText = h("span", {}, this.t("add_product"));
    let choice = "";
    const existing = () =>
      this._sections.find(
        (s) => s.id === choice || norm(s.name) === norm(choice),
      );
    const add = this._button(
      addText,
      async () => {
        let sectionId = existing()?.id;
        if (!sectionId) {
          const created = await this._call(
            "section/save",
            { name: choice },
            box,
          );
          if (!created) return;
          sectionId = created.result.id;
        }
        close();
        this._productDialog({ key: item, aliases: [], section: sectionId });
      },
      { icon: "mdi:plus", disabled: true },
    );
    const section = this._selector(
      {
        select: {
          mode: "dropdown",
          custom_value: true,
          options: this._sectionOptions,
        },
      },
      this.t("section"),
      "",
      (value) => {
        choice = (value ?? "").trim();
        add.disabled = !choice;
        addText.textContent =
          choice && !existing()
            ? this.t("create_section_add", { section: choice })
            : this.t("add_product");
      },
    );
    const { dialog, box, close } = this._dialog(item, [
      h(
        "div",
        { class: "cols" },
        h(
          "div",
          { class: "stack" },
          h("b", {}, this.t("assign_alias")),
          search,
          heading,
          results,
        ),
        h("div", { class: "divider" }),
        h(
          "div",
          { class: "stack" },
          h("b", {}, this.t("assign_new")),
          section,
          add,
        ),
      ),
    ]);
    dialog.setAttribute("width", "large");
  }

  _deleteSectionDialog(section) {
    const options = [
      ...this._sections
        .filter((other) => other.id !== section.id)
        .map((other) => ({
          value: other.id,
          label: this.t("move_products_to", { section: other.name }),
        })),
      { value: "", label: this.t("delete_products") },
    ];
    let moveTo = options[0].value;
    const select = this._selector(
      { select: { mode: "dropdown", options } },
      "",
      moveTo,
      (value) => {
        moveTo = value;
      },
    );
    this._actionDialog({
      title: section.name,
      fields: [select],
      label: this.t("delete"),
      icon: "mdi:delete",
      run: (box) =>
        this._call(
          "section/delete",
          { section_id: section.id, move_to: moveTo || undefined },
          box,
        ),
    });
  }

  _cssColor(color) {
    if (!color) return null;
    const theme = getComputedStyle(document.body);
    const themed = `--${color}-color`;
    if (theme.getPropertyValue(themed).trim()) return `var(${themed})`;
    const variable = color.match(/^var\((--[\w-]+)\)$/)?.[1];
    if (variable) return theme.getPropertyValue(variable).trim() ? color : null;
    return CSS.supports("color", color) ? color : null;
  }

  _storesView() {
    return h(
      "div",
      { class: "stack pad" },
      this._admin &&
        h(
          "div",
          { class: "row end" },
          this._button(this.t("add_store"), () => this._storeDialog(), {
            icon: "mdi:plus",
          }),
        ),
      this._yamlStores.map((store) => this._storeCard(store)),
      this._admin
        ? this._reorderable(
            ".store",
            (move) => this._moveStore(move),
            this._uiStores.map((store) => this._storeCard(store)),
          )
        : this._uiStores.map((store) => this._storeCard(store)),
    );
  }

  _moveStore(move) {
    const ids = reordered(
      this._uiStores.map((store) => store.id),
      move,
    );
    return this._call("store/reorder", { ids });
  }

  _storeCard(store) {
    return h(
      "ha-card",
      {
        class: "store",
        style: `--store-color: ${this._cssColor(store.color) ?? "transparent"}`,
      },
      this._admin &&
        !store.yaml &&
        h("ha-icon", { icon: "mdi:drag", class: "handle" }),
      h("ha-icon", { icon: store.icon }),
      h(
        "div",
        { class: "grow summary" },
        h("b", {}, store.name),
        h(
          "div",
          { class: "muted ellipsis" },
          store.sections
            .map((id) => this._sectionById.get(id)?.name)
            .join(", "),
        ),
      ),
      this._button(this.t("print"), () => this._startPrint(store.name), {
        icon: "mdi:printer",
      }),
      this._admin &&
        h(
          "span",
          { title: store.yaml ? this.t("yaml_badge") : null },
          this._iconButton("mdi:pencil", () => this._storeDialog(store), {
            disabled: store.yaml,
            label: this.t("edit"),
          }),
        ),
    );
  }

  _storeDialog(store) {
    const storeId = () => ({ store_id: store.id });
    this._entityDialog({
      title: this.t("add_store"),
      nameLabel: this.t("store_name"),
      field: "name",
      initial: {
        name: store?.name ?? "",
        icon: store?.icon ?? this._state.default_icon,
        color: store?.color ?? null,
        sections: [...(store?.sections ?? [])],
      },
      create: !store,
      ws: this._entityCalls("store", storeId, storeId),
      build: ({ draft, commit, apply }) => {
        const icon = h("ha-icon-picker", {
          ".label": this.t("store_icon"),
          ".value": draft.icon,
          "onvalue-changed": async (ev) => {
            const value = ev.detail.value;
            if (value && value !== draft.icon)
              await commit({ icon: value }, icon);
          },
        });
        const color = this._selector(
          { ui_color: {} },
          this.t("store_color"),
          draft.color,
          async (value) => {
            if ((value || null) !== draft.color)
              await commit({ color: value || null }, color);
          },
        );
        const chip = (id) =>
          h(
            "div",
            { class: "chip small", ".sortableData": { section: id } },
            this._sectionById.get(id)?.name,
          );
        const lists = h("div", { class: "stack lists" });
        const setSections = async (sections) => {
          await apply({ sections });
          drawLists();
        };
        const drawLists = () => {
          const group = { name: "store-sections" };
          lists.replaceChildren(
            h(
              "div",
              {},
              h("div", { class: "muted" }, this.t("in_store")),
              this._sortable(
                { group },
                {
                  "item-moved": (move) =>
                    setSections(reordered(draft.sections, move)),
                  "item-added": ({ index, data }) => {
                    const sections = draft.sections.filter(
                      (id) => id !== data.section,
                    );
                    sections.splice(index, 0, data.section);
                    return setSections(sections);
                  },
                },
                draft.sections.map(chip),
              ),
            ),
            h(
              "div",
              {},
              h("div", { class: "muted" }, this.t("elsewhere")),
              this._sortable(
                { group, sort: false },
                {
                  "item-added": ({ data }) =>
                    setSections(
                      draft.sections.filter((id) => id !== data.section),
                    ),
                },
                this._state.sections
                  .filter((section) => !draft.sections.includes(section.id))
                  .map((section) => chip(section.id)),
              ),
            ),
          );
        };
        drawLists();
        return { fields: [icon, color, lists] };
      },
    });
  }

  _checkPrint() {
    if (!this._ready) return;
    const params = new URLSearchParams(location.search);
    if (!params.has("print")) return;
    history.replaceState(history.state, "", location.pathname);
    this._startPrint(params.get("print") || null);
  }

  async _listing(store) {
    if (!store) return this._state?.last ?? null;
    const sent = await this._callWS({
      type: "call_service",
      domain: DOMAIN,
      service: "render",
      service_data: { store },
      return_response: true,
    });
    return sent?.result.response ?? null;
  }

  async _startPrint(store) {
    this._errorBox.hidden = true;
    this._print = { store, listing: null };
    this._render();
    const listing = await this._listing(store);
    if (!listing) {
      if (this._errorBox.hidden) this._showError(this.t("nothing_rendered"));
      this._print = null;
      this._render();
      return;
    }
    this._print = { store, listing };
    this._render();
    await this._printFrame();
  }

  _printView() {
    const { listing } = this._print;
    if (!listing) return [h("div", { class: "muted" }, "…")];
    const markdown = defined("ha-markdown")
      ? h("ha-markdown", { ".content": listing.markdown })
      : h("pre", { class: "print" }, listing.markdown);
    return [
      h("ha-card", {}, markdown),
      h(
        "div",
        { class: "row" },
        this._button(this.t("print_again"), () => this._printFrame()),
        this._button(this.t("back_to_editor"), () => {
          this._print = null;
          this._render();
        }),
      ),
    ];
  }

  async _renderedHtml() {
    const markdown = this._body.querySelector("ha-markdown, pre.print");
    for (let attempt = 0; attempt < PRINT_POLLS; attempt++) {
      const root = markdown.shadowRoot ?? markdown;
      const source = root.querySelector("ha-markdown-element") ?? root;
      if (source.innerHTML.trim()) {
        const template = h("template");
        template.innerHTML = source.innerHTML;
        template.content
          .querySelectorAll("style, link")
          .forEach((node) => node.remove());
        return template.innerHTML;
      }
      await sleep(PRINT_POLL_MS);
    }
    return "";
  }

  async _printFrame() {
    const html = await this._renderedHtml();
    if (!html) {
      this._showError(this.t("print_empty"));
      return;
    }
    this._root.querySelector("iframe")?.remove();
    const frame = h("iframe", {
      style: "position:fixed;width:0;height:0;border:0",
      srcdoc: `<!doctype html><html><head><meta charset="utf-8"><style>${PRINT_CSS}</style></head><body>${html}</body></html>`,
    });
    frame.addEventListener("load", () => {
      frame.contentWindow.focus();
      frame.contentWindow.print();
    });
    this._root.append(frame);
  }
}

customElements.define("grocery-categorize-panel", GroceryCategorizePanel);

<!-- ha-marketplace:exclude-start -->

<div align="center">
  <img src="https://raw.githubusercontent.com/charludo/hass-grocery-categorize/refs/heads/main/custom_components/grocery_categorize/brand/logo@2x.png" alt="hass-grocery-categorize" height="512px"/>
  <h1>hass-grocery-categorize</h1>
</div>

<p align="center">
	Automatically group your shopping list by the aisles of the store you are going to.
</p>

<p align="center">
	<a href="https://github.com/charludo/hass-grocery-categorize/stargazers">
		<img alt="Stars" src="https://img.shields.io/github/stars/charludo/hass-grocery-categorize?style=for-the-badge&logo=starship&color=F3B562&logoColor=D9E0EE&labelColor=302D41"></a>
	<a href="https://github.com/charludo/hass-grocery-categorize/issues">
		<img alt="Issues" src="https://img.shields.io/github/issues/charludo/hass-grocery-categorize?style=for-the-badge&logo=bilibili&color=F06060&logoColor=D9E0EE&labelColor=302D41"></a>
	<a href="https://github.com/charludo/hass-grocery-categorize">
		<img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/charludo/hass-grocery-categorize/nix.yml?color=8CBEB2&label=TESTS&logo=githubactions&style=for-the-badge&logoColor=D9E0EE&labelColor=302D41"/></a>
</p>

&#160;

<!-- ha-marketplace:exclude-end -->

### 📜 Problem statement and solution

A shopping list is in the order you thought of things, but that order of course varies drastically compared to the order of aisles you encounter on your way through the store.
The order of aisles further varies between individual stores.

If you're like me, you have a "standard route" you follow through each store you commonly shop at.
This integration allows you to model that route by creating "stores", with the aisles or "sections" that store has in a per-store order.
You can then, with a single tap, create a shop-specific shopping list for your stores.
That list will only contain the items and sections the store actually has, and in the order in which you walk through it.

I use my voice assistants to add items to the shopping list, and STT is not always perfect...\*
So items on your shopping list are fuzzy-matched to known products.
Editing these products and their aliases, deciding which products go into which sections in which stores and more can be configured either through YAML or through a UI section shipped with this integration.

Here are some screenshots of the UI, and of how I'm using this integration to generate my shopping lists, for inspiration.

<p align="center">
  <img src="https://raw.githubusercontent.com/charludo/hass-grocery-categorize/refs/heads/main/assets/demo_products.png" alt="Editor: sections and products" width="100%"/>
  <img src="https://raw.githubusercontent.com/charludo/hass-grocery-categorize/refs/heads/main/assets/demo_stores.png" alt="Editor: stores" width="49%"/>
  <img src="https://raw.githubusercontent.com/charludo/hass-grocery-categorize/refs/heads/main/assets/demo_store_add.png" alt="Editor: adding a store" width="49%"/>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/charludo/hass-grocery-categorize/refs/heads/main/assets/demo_rewe.png" alt="Shopping list sorted for a supermarket" width="35%"/>
  <img src="https://raw.githubusercontent.com/charludo/hass-grocery-categorize/refs/heads/main/assets/demo_apotheke.png" alt="Shopping list sorted for a pharmacy" width="35%"/>
</p>

> [!WARNING]
> The most work-intensive thing about this integration is adding all of the products you typically put on your shopping list.
> My list ships as seed data, **but only for German language installs**.
> Adding English seed material is on my To-Do list, but if in the meantime you want to add *yours* as the seed material, that would be awesome, and potentially help a lot of other users as well!
>
> *(That goes for any language, not just English!)*

\* If you have trouble with your STT, please check out one of my other integrations, [`closest-intent`](https://github.com/charludo/hass-closest-intent)!

&#160;

<!-- ha-marketplace:exclude-start -->

### 📦 Installation

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=charludo&repository=hass-grocery-categorize&category=integration)

Requires Home Assistant 2026.11 or newer.

1. In Home Assistant, open **Settings** -> **Marketplace** and choose **Add from link**.
1. Enter `charludo/hass-grocery-categorize` (connect to GitHub if asked) and install it.
1. Restart Home Assistant.
1. Add the integration: [![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=grocery_categorize)

&#160;

<!-- ha-marketplace:exclude-end -->

### ⚙️ Configuration

**Settings** -> **Devices & services** -> **Add integration** -> **Grocery Categorize**.
Choose the list to sort from the **To-do list** dropdown (Local To-do and Shopping list lists) or pick **Create a new list** to create a new list.
Make sure that this is the list you actually add items to.

**Built-in products** is only offered when products are shipped for Home Assistant's language. Then open the [editor](#-the-editor) from the sidebar and add your stores.

Options (**Configure** on the integration):

| Option | Default | Meaning |
| --- | --- | --- |
| **To-do list** | | The list to organize and render. |
| **Match threshold** | 80 (50 to 100) | How similar an item must be to a product's name or its aliases to count as a match. Higher is stricter. The default should be fine in most cases. |
| **Built-in products** | on | Keep receiving updates to the shipped (seed) products. |

#### YAML

Everything above can also be set in `configuration.yaml`.
If you define stores in YAML, you can still define additional ones in the UI, but you cannot edit the YAML-defined ones there.

```yaml
grocery_categorize:
  todo_entity: todo.shopping_list
  threshold: 80
  shipped_data: true
  stores:
    - name: Superstore
      icon: mdi:cart
      color: "var(--orange)"
      sections: [Fruit, Vegetables, Milk Products, Other]
    - name: Drugstore
      sections: [Drugstore]
```

A store lists its sections by name, in aisle order, and may include the fallback section ("Other").
`todo_entity` must be a Local To-do or Shopping list entity.

&#160;

### 🖊️ The editor

The integration adds a **Grocery Categorize** panel to the sidebar, with the following main parts.

- **To sort**: All the items on your shopping list that could not be matched to any known product. Add them as an alias to an existing product, add them as a new product, or ignore them. You can drag'n'drop into sections and onto products.
- **Close calls**: Items from your shopping list that *were* matched to an existing product, but just barely. Allows you to accept the categorization (adds the shopping list item as an alias of the product), or to edit the assignment.
- **Sections**: Add, split, or delete sections and move products between them. Sections are defined once and then reused by all stores.
- **Stores**: Stores have a name, icon and color, and any number of sections. The order of the sections is fixed (duh, that's what this integration is for!).

&#160;

### 🖨️ Printing

The [sensor](#-entities) holds one sorted store list as markdown, so a dashboard can show it with a markdown card, for example:

```yaml
type: markdown
content: "{{ state_attr('sensor.grocery_categorize_shopping_list', 'markdown') }}"
```

The panel prints from the browser through its "print mode". You can instead also directly access these:

- `/grocery-categorize?print=Superstore` renders the list for that store, then prints it.
- `/grocery-categorize?print` prints the list rendered last.

Open it from a dashboard with a button:

```yaml
type: button
name: Print
icon: mdi:printer
tap_action:
  action: navigate
  navigation_path: /grocery-categorize?print=Superstore
```

For everything else (e.g. notifications, receipt printer,...), call the [`render`](#-actions) action and use its response:

```yaml
actions:
  - action: grocery_categorize.render
    data:
      store: Superstore
    response_variable: list
  - action: notify.mobile_app_phone
    data:
      title: "Shopping list ({{ list.count }})"
      message: "{{ list.markdown }}"
```

&#160;

### 🔍 Actions

| Action | Fields | |
| --- | --- | --- |
| `grocery_categorize.render` | `store` | Sorts the to-do list for the named store, updates the sensor and returns `store`, `count`, `generated_at` and `markdown`. Note: `count` is the number of lines shown, not of items. |

It fails with a clear message when the store is unknown (the message lists the known ones), the to-do list is unavailable, or the integration isn't set up.

&#160;

### 🛠️ Repairs

| Issue | Meaning |
| --- | --- |
| Unknown section in a YAML store | A YAML store names a section that doesn't exist. The store is shown without it. |
| Two stores with the same name | A YAML store and an editor store share a name. The YAML one is used. |

Both disappear by themselves once fixed.

&#160;

### 🌍 Languages

The integration and the editor are available in English and German.
Shipped products and sections exist for **German only**, see the warning up top.
In another language you start with an empty catalog, and have to build it in the editor from what [To sort](#-the-editor) shows you.

&#160;

### 🚧 Limitations

- Only **Local To-do** and **Shopping list** lists can be sorted, and only a single one.
- The matching is lexical, by similarity of text.
  Products it doesn't know need an alias, and very short or very different spellings may need a lower threshold.
- Products and sections ship in **German only** so far.

&#160;

<a href="https://www.buymeacoffee.com/charludo" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-violet.png" alt="Buy Me a Coffee" style="height: 60px !important;width: 217px !important;" ></a>

&#160;

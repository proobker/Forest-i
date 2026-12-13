# Earth Map UI Theme Specification

A visual and structural theme reference taken from the Earth Map geospatial dashboard UI. It covers layout, color, typography, components and interaction styling only. It contains no dataset values, statistics or map content.

> Hex values are close approximations sampled from a screenshot. Adjust them against the real product if you need exact brand colors.

---

## 1. Design Character

- **Style:** Clean, utilitarian GIS dashboard close to Material Design
- **Mood:** Scientific, calm, data-first. The UI stays neutral so the map imagery stands out
- **Density:** Medium to compact, with small type and tight rows in the side panels
- **Surfaces:** Flat white panels, thin dividers, very light shadows only on floating elements
- **Color strategy:** One brand blue for chrome and primary actions. Everything else is grayscale, leaving color to the map and charts

---

## 2. Layout Structure

```
┌───────────────────────────────────────────────────────────────────────────┐
│ HEADER BAR (logo · search · actions)                              ~32 px  │
├──────────────┬────────────────────────────────────────┬───────────────────┤
│              │                                [Legend]│                   │
│  LEFT        │                                        │  RIGHT            │
│  SIDEBAR     │◀            MAP CANVAS                ▶│  STATISTICS       │
│  (layers)    │            (full bleed)               ◎│  PANEL            │
│  ~300 px     │                                        │  ~310 px          │
│              │                                        │                   │
└──────────────┴────────────────────────────────────────┴───────────────────┘
```

| Region | Width | Behavior |
|---|---|---|
| Header | 100% × ~32–40 px | Fixed at the top |
| Left sidebar | ~290–300 px | Fixed, scrolls vertically with its own thin scrollbar |
| Map canvas | Fluid (fills the rest) | Full bleed, no padding |
| Legend overlay | ~170 px, floating | Anchored top-right inside the map, clipped by the right panel |
| Right panel | ~300–310 px | Collapsible, scrolls vertically |
| Collapse tabs | ~28 × 56 px | White tabs centered on the map's left and right edges |

**Spacing scale:** 4 · 8 · 12 · 16 · 24 px
- Panel inner padding: 12–16 px
- Accordion row height: ~36 px
- Gap between form fields: 12–16 px

---

## 3. Color Palette

### Brand / Chrome
| Token | Hex | Usage |
|---|---|---|
| `--color-primary` | `#4F86C6` | Header background, primary button |
| `--color-primary-dark` | `#3F72AE` | Button hover/pressed, header search field |
| `--color-primary-light` | `#E8F0FA` | Selected or hover tint (optional) |
| `--color-on-primary` | `#FFFFFF` | Text and icons on blue |

### Neutrals
| Token | Hex | Usage |
|---|---|---|
| `--color-surface` | `#FFFFFF` | Sidebars, legend, cards |
| `--color-surface-alt` | `#F5F6F7` | Disabled inputs, subtle fills |
| `--color-divider` | `#E0E0E0` | Row separators, input underlines |
| `--color-border` | `#D0D4D9` | Chip and outlined-control borders |
| `--color-text-primary` | `#2B2B2B` | Headings, values, menu labels |
| `--color-text-secondary` | `#616161` | Body labels, metric names |
| `--color-text-muted` | `#9E9E9E` | Field captions, placeholders, disabled text |
| `--color-icon` | `#424242` | Category icons, chevrons |
| `--color-icon-muted` | `#8A8A8A` | Info, download, expand and close icons |
| `--color-scrollbar` | `#C7C7C7` | Thin scrollbar thumb |

### Accent / State
| Token | Hex | Usage |
|---|---|---|
| `--color-toggle-on` | `#2E5E2E` | Active switch track and thumb (dark green) |
| `--color-toggle-off` | `#BDBDBD` | Inactive switch track |
| `--color-chart-fill` | `#8FAA8C` | Bar and area chart fill (muted sage) |
| `--color-chart-axis` | `#757575` | Chart axis labels and ticks |

> Map layer and legend colors depend on the data, so they belong to each layer's own symbology and not to the UI theme.

---

## 4. Typography

- **Font family:** `Roboto, "Helvetica Neue", Arial, sans-serif`
- **Rendering:** Regular weight for most text, Medium (500) for titles. No bold-heavy styling

| Role | Size | Weight | Color | Example use |
|---|---|---|---|---|
| Panel title | 16 px | 500 | text-primary | "Statistics" |
| Section subtitle | 11 px | 500, uppercase | text-primary | Area name under the title |
| Field caption | 10–11 px | 400 | text-muted | "Metrics", "Boundaries" |
| Input value | 12–13 px | 400 | text-primary | Dropdown selections |
| Accordion label | 12–13 px | 400 | text-primary | Category names |
| Sub-item label | 11 px | 400 | text-primary | Layer names under a category |
| Card title | 11 px | 500 | text-primary | Result card heading |
| Card meta | 10 px | 400 | text-secondary | Layer name and period under a card title |
| Table label | 11 px | 400 | text-secondary | Metric names |
| Table value | 11 px | 400 | text-primary, right-aligned | Numbers |
| Button | 11 px | 500, uppercase | on-primary | "PROCESS" |
| Chart labels | 9 px | 400 | chart-axis | Rotated −45° on the x-axis |

Line height: 1.3–1.4 for labels, 1.2 for compact table rows.

---

## 5. Components

### 5.1 Header Bar
- Background `--color-primary`, height ~32–40 px
- **Logo** at the far left: circular emblem plus a two-line wordmark in white
- **Search field:** ~210 px wide, background `--color-primary-dark` (or white at ~15% opacity), no border, 2 px radius, white magnifier icon, placeholder in white at ~70% opacity
- **Right actions:** a text-plus-icon link ("OPEN AOI WITH…", uppercase, 11 px), then icon buttons for user, help and language. All white, 20 px icons, 16 px gaps

### 5.2 Select / Dropdown (underline style)
- Small caption above in muted text
- Value text in primary text color
- 1 px bottom border `--color-divider`. No box border
- Chevron on the right in icon color, with an optional thin vertical separator before it
- Disabled: muted text and muted chevron

### 5.3 Inline Icon Actions
- Next to a dropdown: `+` (add) and `⋯` (more), 18 px, icon color, no background

### 5.4 Accordion Category List
- Full-width rows ~36 px tall with a 1 px divider between rows
- Left: 16 px category icon (solid glyph, dark gray). Then the label, with a 10 px gap
- Right: chevron-down when collapsed, chevron-up when expanded
- Expanded section: no background change, a slightly stronger divider under the header row
- Sub-items: indented ~16 px, each row has
  - a circular `ⓘ` info icon on the left (muted)
  - a two-line label allowed
  - a toggle switch on the right

### 5.5 Toggle Switch
- Track ~28 × 12 px, pill shaped. Thumb 16 px circle
- Off: light gray track, white thumb with a subtle shadow
- On: dark green track and thumb (`--color-toggle-on`)

### 5.6 Primary Button
- Background `--color-primary`, white uppercase label, 11 px, weight 500
- Padding 6 × 14 px, radius 2–3 px, no border, flat with an optional 1 px shadow
- Hover: `--color-primary-dark`

### 5.7 Chip / Pill (date or period selector)
- Outlined pill: 1 px `--color-border`, radius 4 px, white fill
- Leading clock/history icon and muted label (shown disabled in the reference)

### 5.8 Result Card (Statistics panel)
- White surface, separated from the next card by a 1 px divider or 2 px light-gray rule
- **Header row:** title and meta text on the left, then 4 icon actions on the right: info, download, expand, close (16 px, muted, 12 px gaps)
- **Key-value table:** two columns, label left, value right-aligned, 1 px row dividers, ~24 px rows, 12 px indent from the card edge
- **Embedded chart:**
  - Small legend chip above (a colored square plus a label), centered
  - Muted sage bars or area fill, no gridlines or only very faint ones
  - Rotated x-axis labels, vertical y-axis title, small gray axis text

### 5.9 Map Legend Overlay
- Floating white card, radius 2 px, light shadow `0 1px 4px rgba(0,0,0,0.15)`
- Title "Legend" in 12 px medium text
- Each layer group:
  - drag handle (⠿ six-dot grip) plus the group name, 12 px
  - swatch grid: 14 px **circular** swatches with an 11 px label, two columns
- Text may truncate with clipping at the panel edge

### 5.10 Map Edge Controls
- **Collapse tabs:** white rectangles with rounded outer corners, thin chevron (`‹` / `›`), centered vertically on the left and right edges of the map
- **Locate / recenter button:** white 28 px circle with a target icon (◎), just under the right tab
- **Attribution text:** tiny white text centered at the bottom of the map

### 5.11 Scrollbars
- Thin (~6 px), light gray thumb, transparent track, with small arrow caps at both ends (native style)

---

## 6. Iconography

- **Style:** Material-style solid glyphs for categories, outlined glyphs for actions
- **Sizes:** 16 px in lists, 18–20 px in the header, 14–16 px for card actions
- **Category icon set:** tractor (agriculture), bird/leaf (biodiversity), sun (climate), factory (emissions), flame (fire), tree (forestry), mountain (geophysical), people (social), droplet (hydrology), globe (land cover), globe-arrows (land degradation), image (imagery), dots-grain (soil), sprout (vegetation), waves (water)
- **Action icons:** info ⓘ, download ⤓, expand ⤢, close ✕, add +, more ⋯, chevron ⌄ ⌃ ‹ ›, target ◎, clock/history

---

## 7. Elevation and Shape

| Element | Radius | Shadow |
|---|---|---|
| Panels (sidebars) | 0 | none (a 1 px divider against the map) |
| Legend card | 2 px | `0 1px 4px rgba(0,0,0,.15)` |
| Edge collapse tabs | 4 px (outer side) | `0 1px 3px rgba(0,0,0,.2)` |
| Buttons | 2–3 px | none or `0 1px 2px rgba(0,0,0,.15)` |
| Chips | 4 px | none |
| Search field | 2 px | none |

---

## 8. Interaction States

| State | Treatment |
|---|---|
| Hover (row) | Background `#F5F7FA` |
| Hover (icon) | Icon darkens to `--color-icon` |
| Focus | 2 px outline in `--color-primary` at 40% opacity |
| Active toggle | Dark green track and thumb |
| Disabled | Text `--color-text-muted`, no hover |
| Expanded accordion | Chevron flips up, children appear below |
| Panel collapsed | Map grows to fill the space, edge tab chevron flips |

Motion: 150–200 ms ease-out for accordions, toggles and panel collapse.

---

## 9. Design Tokens (CSS)

```css
:root {
  /* Brand */
  --color-primary: #4F86C6;
  --color-primary-dark: #3F72AE;
  --color-primary-light: #E8F0FA;
  --color-on-primary: #FFFFFF;

  /* Neutrals */
  --color-surface: #FFFFFF;
  --color-surface-alt: #F5F6F7;
  --color-divider: #E0E0E0;
  --color-border: #D0D4D9;
  --color-text-primary: #2B2B2B;
  --color-text-secondary: #616161;
  --color-text-muted: #9E9E9E;
  --color-icon: #424242;
  --color-icon-muted: #8A8A8A;

  /* Accents */
  --color-toggle-on: #2E5E2E;
  --color-toggle-off: #BDBDBD;
  --color-chart-fill: #8FAA8C;
  --color-chart-axis: #757575;

  /* Typography */
  --font-family: Roboto, "Helvetica Neue", Arial, sans-serif;
  --fs-title: 16px;
  --fs-body: 12px;
  --fs-small: 11px;
  --fs-caption: 10px;
  --fs-chart: 9px;

  /* Layout */
  --header-height: 36px;
  --sidebar-left-width: 300px;
  --sidebar-right-width: 310px;
  --row-height: 36px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;

  /* Shape and elevation */
  --radius-sm: 2px;
  --radius-md: 4px;
  --shadow-float: 0 1px 4px rgba(0, 0, 0, 0.15);

  /* Motion */
  --transition: 180ms ease-out;
}
```

---

## 10. Theme Summary

| Aspect | Value |
|---|---|
| Theme type | Light |
| Primary color | Steel blue `#4F86C6` |
| Secondary accent | Forest green (toggles), sage (charts) |
| Font | Roboto |
| Component style | Material-inspired, flat, underline inputs |
| Layout | Three-column: layers, map, statistics |
| Corners | Minimal (0–4 px) |
| Shadows | Only on floating map overlays |

---
name: BGG Tools
description: Challenge progress and next-play planning from your BoardGameGeek plays and collection
colors:
  pen-blue: "#2f5d8a"
  pen-blue-dark: "#7fa8d6"
  pen-blue-hover: "#244a6f"
  pen-blue-hover-dark: "#a0c0e3"
  score-red: "#c2372f"
  score-red-dark: "#ef6b5e"
  friend-ochre: "#b7791f"
  friend-ochre-dark: "#e0b45c"
  tally-green: "#2e7d4f"
  tally-green-dark: "#5fbf86"
  caution-amber: "#a65f00"
  caution-amber-dark: "#e0a24c"
  pad-paper: "#ffffff"
  pad-paper-dark: "#16191f"
  ledger-tint: "#e9eef4"
  ledger-tint-dark: "#1f232b"
  header-cell-dark: "#262b35"
  ink: "#20242c"
  ink-dark: "#e9ecf1"
  pencil: "#4a5262"
  pencil-dark: "#aab3c2"
  score-rule: "#20242c"
  score-rule-dark: "#6b7587"
  hairline: "#c9d0da"
  hairline-dark: "#343a45"
  widget-edge: "#b8c2cf"
  widget-edge-dark: "#4a5363"
  empty-cell: "#d3d9e1"
  empty-cell-dark: "#3a414e"
  chart-pen: "#4a7ab0"
  chart-red: "#d9534a"
  chart-ochre: "#c08a2e"
  chart-empty: "rgba(128,138,155,0.40)"
  chart-grid: "rgba(128,138,155,0.22)"
  chart-axis: "rgba(128,138,155,0.70)"
typography:
  page:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "1.65rem"
    fontWeight: 700
  challenge:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "1.35rem"
    fontWeight: 700
  section:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "1.15rem"
    fontWeight: 700
  score:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "3.3rem"
    fontWeight: 700
    lineHeight: 1.1
    fontFeature: "tnum"
  body:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "17px"
    fontWeight: 400
  caption:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "1rem"
    fontWeight: 400
  card-rule:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "0.95rem"
    fontWeight: 400
  label:
    fontFamily: "'Fira Sans', sans-serif"
    fontSize: "0.85rem"
    fontWeight: 700
    letterSpacing: "0.05em"
    fontFeature: "tnum"
rounded:
  cell: "3px"
  box: "4px"
  note: "6px"
  pill: "999px"
spacing:
  cell-x: "0.9rem"
  cell-y: "0.4rem"
  strip-gap: "1.2rem"
  note-pad: "1rem 1.3rem"
components:
  button-primary:
    backgroundColor: "{colors.pen-blue}"
    textColor: "{colors.pad-paper}"
    typography: "{typography.body}"
    padding: "0.45rem 1.4rem"
    height: "2.75rem"
  button-primary-hover:
    backgroundColor: "{colors.pen-blue-hover}"
    textColor: "{colors.pad-paper}"
  button-primary-dark:
    backgroundColor: "{colors.pen-blue-dark}"
    textColor: "{colors.pad-paper-dark}"
  button-primary-hover-dark:
    backgroundColor: "{colors.pen-blue-hover-dark}"
    textColor: "{colors.pad-paper-dark}"
  button-disabled:
    backgroundColor: "{colors.empty-cell}"
    textColor: "{colors.pencil}"
  subtab-pill:
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0.3rem 0.95rem"
  subtab-pill-active:
    backgroundColor: "{colors.pen-blue}"
    textColor: "{colors.pad-paper}"
    rounded: "{rounded.pill}"
  score-strip-label:
    backgroundColor: "{colors.ledger-tint}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    padding: "0.4rem 0.6rem"
  score-strip-value:
    textColor: "{colors.ink}"
    typography: "{typography.score}"
    padding: "0.4rem 0.5rem 0.5rem"
  score-strip-value-need:
    textColor: "{colors.score-red}"
    typography: "{typography.score}"
  score-table-header:
    backgroundColor: "{colors.ledger-tint}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    padding: "0.45rem 0.9rem"
  score-table-cell:
    textColor: "{colors.ink}"
    padding: "0.4rem 0.9rem"
    height: "3.1rem"
  need-ring:
    textColor: "{colors.score-red}"
    rounded: "{rounded.pill}"
    size: "2.2rem"
  tag:
    textColor: "{colors.pen-blue}"
    rounded: "{rounded.pill}"
    padding: "0.15rem 0.7rem"
  note-box:
    backgroundColor: "{colors.ledger-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.note}"
    padding: "{spacing.note-pad}"
  tally-square:
    backgroundColor: "{colors.pen-blue}"
    rounded: "{rounded.cell}"
    size: "18px"
  tally-square-empty:
    backgroundColor: "{colors.empty-cell}"
    rounded: "{rounded.cell}"
    size: "18px"
---

# Design System: BGG Tools

## Overview

**Creative North Star: "The Score Pad"**

Progress is kept the way a game table keeps score. The numbers a visitor came for sit in boxed cells ruled in ink, column headers are small uppercase labels on a pale tinted header row, and the plays still needed are written and circled in red pen. Everything that counts (the primary action, filled squares, in-target bars, the active sub-tab) is in pen blue. The page itself is plain paper: white in light mode, deep slate in dark mode, with a pale ledger tint for the sidebar, header cells and note boxes.

The system is built for reading, not for impressing. One legible humanist face (Fira Sans) carries everything at a 17px base; l, I and 1 stay distinct, the zero is plain, and counts line up wherever numbers are compared. Density gives way to size and contrast: score numerals are 3.3rem, captions never drop below 1rem, and both modes hold WCAG AA contrast. It deliberately replaces a dark analytics dashboard with a gold accent and floating stat cards; there are no cards, no shadows and no glow.

Both light and dark modes ship. Streamlit follows the visitor's system setting and its own menu switch (⋮ → Settings → Theme), and it does not rerun the script on a switch, so every colour this app draws itself must be valid on both grounds at once (see The Both Grounds Rule).

**Key Characteristics:**
- Boxed score strip: one ruled row of totals with 2px ink rules and uppercase header cells.
- Ruled play-next table with needed plays circled in red pen.
- Pen blue for what counts, score red only for what is still needed.
- One typeface, 17px base, a five-step scale, large numerals.
- Flat: depth comes from rules and tint, never shadow.
- Light and dark from the same code path via CSS light-dark() pairs.

## Colors

A paper-and-pen palette: neutral paper and ink, one blue pen for entries that count, one red pen for shortfalls, and an ochre for the second player. Each role has a light value and a separate `-dark` value; Streamlit widgets take them from `.streamlit/config.toml` `[theme.light]` / `[theme.dark]`, and the app's own HTML takes them as `light-dark(light, dark)` pairs (the `INK` map in `app.py`).

### Primary
- **Pen Blue** (pen-blue / pen-blue-dark): primary buttons (every st.button and download button), the active pill sub-tab, the main tab underline (Streamlit primaryColor), links, game-name links in the score table, filled tally squares, tag text, focus outline and text caret, and emphasis inside note boxes. Means "this counts".
- **Pen Blue Hover** (pen-blue-hover / pen-blue-hover-dark): button hover fill only. Darker in light mode, lighter in dark mode.

### Secondary
- **Score Red** (score-red / score-red-dark): plays and games still needed. Score-strip values whose label says something is outstanding ("to go", "need", "missing", "left", "still to play", "not started", "first gap") turn red automatically; the ring around a needed play count; Streamlit redColor. In Compatibility the same red marks the lowest taste band ("Very different taste").
- **Friend Ochre** (friend-ochre / friend-ochre-dark): the second person in Compatibility charts and comparisons; the second categorical chart colour.

### Tertiary
- **Tally Green** (tally-green / tally-green-dark): positive taste bands in Compatibility; Streamlit greenColor.
- **Caution Amber** (caution-amber / caution-amber-dark): the middle-low taste band ("Little overlap").

### Neutral
- **Pad Paper** (pad-paper / pad-paper-dark): page background; text on pen-blue fills; the status note's background.
- **Ledger Tint** (ledger-tint / ledger-tint-dark): sidebar, Streamlit secondary background, note boxes. In light mode it is also the header-cell fill; in dark mode header cells use **Header Cell** (header-cell-dark) one step up from the panel.
- **Ink** (ink / ink-dark): all text and, in light mode, the score rules.
- **Pencil** (pencil / pencil-dark): captions, small text, disabled button text, status fine print.
- **Score Rule** (score-rule / score-rule-dark): the 2px lines of the score strip and score table. Light mode rules in full ink; dark mode uses a lighter slate so the box reads without glaring.
- **Hairline** (hairline / hairline-dark): 1px borders on pills, tags, note boxes, thumbnails; dataframe borders.
- **Widget Edge** (widget-edge / widget-edge-dark): Streamlit widget and sidebar borders (config borderColor).
- **Empty Cell** (empty-cell / empty-cell-dark): tally squares not yet filled, disabled buttons, scrollbar thumb.

### Chart colours (single value for both modes)
- **Chart Pen** (#4a7ab0), **Chart Red** (#d9534a), **Chart Ochre** (#c08a2e): mid-tones chosen to hold at least 3:1 against both #ffffff and #16191f. Chart Pen marks bars that count (in-h, played), Chart Red the target line, Chart Ochre the friend's series.
- **Chart Empty** (rgba(128,138,155,0.40)), **Chart Grid** (0.22 alpha), **Chart Axis** (0.70 alpha): a translucent grey-blue that sits correctly on either ground. Continuous scales run Chart Empty → Chart Pen.

### Named Rules
**The Both Grounds Rule.** Streamlit does not rerun when the visitor switches light/dark, so nothing drawn by the app may depend on the active mode. Injected HTML/CSS uses `light-dark(light, dark)` pairs resolved by the browser from the color-scheme Streamlit sets; Plotly charts use single mid-tone colours on transparent paper and plot backgrounds, leaving text and grid to Streamlit's own chart theme. Never branch colours in Python on the current theme.

**The Red Pen Rule.** Score red marks a shortfall: a play, game or band still needed. It is never decoration, never a link, never a button (one exception: the tier board's × that takes a game off the list, which always carries its "Don't rank" label), and never the only signal: a red value always sits under a label that says what is missing, and a ring always contains the number.

**The Pen Blue Counts Rule.** Pen blue means "this counts": the action you take, the cells you have filled, the bars inside the target. Things that do not count yet are Empty Cell, not a faded blue.

## Typography

**Font:** Fira Sans (with sans-serif), loaded at 400 / 600 / 700 from Google Fonts in `.streamlit/config.toml`. It is also the `headingFont` and the `codeFont`, so the 📋 BGG post box is not monospace.

**Character:** A humanist sans with open shapes and a plain zero; l, I and 1 are easy to tell apart, which matters to the users' "aging eyes". It replaced Atkinson Hyperlegible Next, whose zero is always slashed, which made prose, dates and counts read like a terminal.

### Hierarchy
Five steps on a 17px base, plus the score numerals and the column labels:
- **Page** (700, 1.65rem, h3): tab titles such as "BGG challenges".
- **Challenge** (700, 1.35rem, h4; also the sidebar's app name, h2): challenge titles.
- **Section** (700, 1.15rem, h5): section headings such as "Games to play next".
- **Body** (400, 1rem = 17px): markdown, captions, widget labels, inputs, tabs, buttons, expander headers, tags and chart text (Plotly ticks too, via `CHART_TEXT`). Note boxes cap at 75ch with 1.6 line-height.
- **Card rule** (400, 0.95rem, Pencil): the one-line rule on a challenge card, the only body text below 1rem.
- **Score** (700, 3.3rem, line-height 1.1; 2.4rem under 640px; 1.35rem for word values or values over 9 characters): score-strip numerals only.
- **Label** (700, 0.85rem, 0.05em, uppercase): score-strip and score-table column headers only.

**Figures.** Proportional lining figures in prose, captions and headings (Fira's default). Tabular lining figures (`tnum`) in the score strip, score table, status-note numbers, inputs, date fields, the post box and chart ticks, where numbers are compared or typed. The zero is never slashed. The dataframe grid is a canvas and can't take OpenType features, so its columns use the default figures.

Streamlit draws control text at 0.875 of the base; `theme_css.py` lifts it to 1rem. What it can't reach: the dataframe grid (0.875 of the base), the header chrome.

### Named Rules
**The One Face Rule.** Fira Sans everywhere, headings to captions and the post box. No display face, no second family, no monospace: columns line up through `tnum`, not a mono font.

**The Cards Only Rule.** Emoji appear only on the challenge cards in the picker, where they help people recognise a challenge at a glance. Tabs, headings, the heading above a challenge, score-strip labels, buttons, expanders, alerts, the status note and table cells use words ("Yes", "Done", "Open", a play count). The favicon keeps its die.

**The No Small Print Rule.** Nothing the user needs to read goes below 1rem except the 0.85rem bold uppercase column labels and the 0.95rem card rules.

## Layout

Streamlit's wide layout: a left sidebar (username, Load everything, Refresh, status note, Powered by BGG plate) and a main column of top-level tabs (Collection, Compare, Mechanics, Challenges, Tiers: one row down to 412px; on narrower phones, where the names step to 0.95rem, the row scrolls sideways rather than shrink them further). The BGG post box reads at 1rem like the rest of the app. Inside Challenges, one pill sub-tab per challenge. A challenge reads top to bottom: title, one-line rule, Settings expander, inputs, primary Load button, score strip, play-next list, chart, post builder. Settings is open until the first Load, then folds away with a summary label ("Settings · 2026 · Owned only · Normal") so the results come first; a reached goal is one tally-green line under the strip, not an alert box. The sidebar has no horizontal rules; spacing separates its parts. Mechanics' game stats use the score strip, not `st.metric`. Bold inside a note box is ink, not pen blue (pen blue reads as a link). A score-strip number never wraps: it steps down to fit its cell, and on a phone an odd last cell takes the whole row. Dates read YYYY/MM/DD everywhere in the app (pickers, tables, captions); BGG posts keep their own format.

The score strip is a CSS grid of equal columns (`--n` set to the number of cells), with 0.6rem above and 1.2rem below. The score table runs full width; numeric columns are centred at 9rem, the game column is left-aligned. Rows are a generous 3.1rem tall.

At 640px and below: the score strip folds to two columns with rules redrawn between rows, numerals drop to 2.4rem; score-table cell padding tightens to 0.5rem and numeric columns lose their fixed width; the pill sub-tabs stop wrapping and become one horizontally scrolling row.

## Elevation & Depth

Flat. There are no shadows anywhere in the system. Structure comes from ruled lines (2px Score Rule for scoring boxes, 1px Hairline for everything else) and from the tonal step between Pad Paper and Ledger Tint (and Header Cell in dark mode).

### Named Rules
**The Ruled Box Rule.** Numbers that matter sit inside ruled boxes, not on floating cards. If a value needs emphasis, give it a cell with a header, not a shadow or a glow.

## Shapes

Nearly square. Scoring boxes use a 4px outer corner with square inner cells; note boxes 6px; tally squares 3px; Streamlit widgets use its "small" radius. Pills (sub-tabs, tags) and the need ring are fully round (999px), which is how a hand-circled number and a tab label read against the ruled grid. The Powered by BGG logo sits on a 6px Ledger Tint plate in dark mode only, because the artwork is dark.

## Components

### Buttons
A filled pen-blue bar: plain, confident, one kind.
- **Shape:** Streamlit small radius.
- **Primary:** Pen Blue fill and 1px border, Pad Paper text (in dark mode, slate text on the lighter blue), weight 700, min-height 2.75rem, padding 0.45rem 1.4rem. Applies to every st.button and download button (Load everything, Load <challenge>, Copy).
- **Hover / Focus:** fill shifts to Pen Blue Hover over 150ms ease-out; focus-visible is a 2px Pen Blue outline offset 2px; active nudges down 1px.
- **Disabled:** Empty Cell fill, Pencil text.

### Sub-tabs (challenge pills)
- **Style:** 1px Hairline round pill, padding 0.3rem 0.95rem, 0.45rem gap, wrapping on desktop; no underline or selection indicator.
- **State:** hover turns the border Pen Blue; the active pill fills Pen Blue with bold Pad Paper text. Top-level tabs keep Streamlit's own underline in Pen Blue.

### Score Strip (signature)
The totals line of a score pad. A 2px Score Rule box with 4px corners; cells divided by 2px rules; each cell has an uppercase Label header on the header fill above a centred Score numeral in Ink. A value whose label names something still needed is written in Score Red automatically; a caller may pass its own colour (Compatibility does, for its taste bands). Word values switch to the 1.35rem size.

### Score Table (signature)
A short play-next list drawn as ruled score columns: 2px outer and header rules, 1.5px cell rules, uppercase Label headers on the header fill, 3.1rem rows. The game name is a bold Pen Blue link to its BGG page (underline on hover); the needed-plays column holds a **Need Ring**: the number in bold Score Red inside a 2.5px Score Red circle, 2.2rem tall. Meant for a handful of rows; long or sortable lists stay st.dataframe.

### Tally Squares
Rows of 18px squares with 3px corners and 1px gaps, Pen Blue when filled and Empty Cell when not, with a 0.85rem Ink label beside each row. Used by NxN and Staircase.

### Note Box
Ledger Tint fill, 1px Hairline, 6px corners, 1rem 1.3rem padding, 1.6 line-height, max 75ch; bold text inside turns Pen Blue. The sidebar **status note** is a note box on Pad Paper: 1.05rem lines with bold counts at 1.25rem, and Pencil fine print at 0.95rem.

### Tags
Mechanic names as 1px Hairline pills, 0.85rem weight 600 in Pen Blue.

### Inputs / Fields
Streamlit widgets themed from config: widget borders on (Widget Edge), small radius, Ledger Tint secondary background, Pen Blue caret and focus outline. Selection highlight is Pen Blue at 22% (light) / 30% (dark).

### Tier Board
The Tiers tab's drag-and-drop board, drawn by `tier_board.py`. Each tier is a ruled row: a square label cell on the left (the tier's colour, its name in bold Ink or Pad Paper, whichever holds 4.5:1 on that colour) and a Ledger Tint lane of cards. Cards are 88px covers (lazy-loaded; the game's name on Empty Cell when there is no cover), the name under them in 0.95rem, and a play-count pill in the corner ("12 plays" for screen readers). Default tier colours are the classic tier-list ones (S #ff7f7f, A #ffbf7f, B #ffdf7f, C #ffff7f, D #bfff7f, F #7fbfff): light fills, so labels are Ink on both grounds. A round × button (Score Red on Pad Paper, top right of the cover) takes a game off the list; the play-count pill sits bottom right of the cover. The unranked pool sits below in the same lane style with search and sort above it. The PNG export draws this same board (light or dark colours, at 2×). A picked-up or selected card gets a 3px Pen Blue outline; the drop target lane gets a 2px dashed Pen Blue edge. No shadows, even while dragging (the dragged card is a 0.85 opacity copy).

### Charts
Plotly on transparent backgrounds with Streamlit's chart theme supplying text and grid colour; axes and grid from Chart Axis / Chart Grid. Bars that count are Chart Pen, the rest Chart Empty; the friend's series is Chart Ochre; target lines are dashed Chart Red.

## Do's and Don'ts

### Do:
- **Do** pair every new colour as `light-dark(light, dark)` for HTML/CSS and add it to both `[theme.light]` and `[theme.dark]` when it themes a Streamlit widget.
- **Do** use a single mid-tone for chart marks that holds 3:1 on both #ffffff and #16191f, on a transparent background.
- **Do** put the numbers a user came for in the score strip, with uppercase column labels and 3.3rem numerals.
- **Do** show play-next lists of a handful of rows as a score table with the needed plays circled.
- **Do** keep red for what is still needed, and always say in words what is needed.
- **Do** use Fira Sans and the five-step scale for every new surface.

### Don't:
- **Don't** read the active theme in Python to choose colours; the page will not rerun when the visitor switches.
- **Don't** return to stat cards: no floating tiles, shadows, 12px-rounded panels or gold accents on a dark dashboard.
- **Don't** add shadows or glows anywhere; use rules and tint.
- **Don't** use score red on buttons, links, headings or decoration.
- **Don't** add a second typeface or a decorative display face.
- **Don't** imitate BoardGameGeek's logo, colours or layout; keep the Powered by BGG attribution.

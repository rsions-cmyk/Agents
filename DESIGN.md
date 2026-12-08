---
name: attaché
description: Minding the details. A calm, Mac-native mail and task app in which every mail says in one tinted tag what it asks of you.
colors:
  canvas: "#F4F4F6"
  surface: "#FFFFFF"
  surface-sunk: "#EEEFF2"
  hover: "#F6F6F8"
  hairline: "#E5E5EA"
  hairline-strong: "#C7C7CE"
  ink: "#1C1C1E"
  ink-secondary: "#5B5B63"
  ink-tertiary: "#6E6E76"
  accent: "#0A63D1"
  selection: "#E3EDFC"
  selection-ink: "#0B4FA8"
  fill: "#0A6CDB"
  on-fill: "#FFFFFF"
  warn: "#C4372B"
  warn-tint: "#FCECEA"
  brass: "#9C7030"
  label-reply: "#0A5BC4"
  label-reply-tint: "#E6F0FD"
  label-decide: "#6A3EC2"
  label-decide-tint: "#F1ECFC"
  label-do: "#1D7542"
  label-do-tint: "#E4F3E9"
  label-info: "#5B5B63"
  label-info-tint: "#EFEFF2"
  label-check: "#8A5200"
  label-check-tint: "#FBF0DD"
  label-handled: "#1D6970"
  label-handled-tint: "#E1F1F2"
typography:
  display:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "22px"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.022em"
  headline:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "17px"
    fontWeight: 650
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "15px"
    fontWeight: 650
    lineHeight: 1.33
    letterSpacing: "-0.01em"
  body-lead:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1
  caption:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Helvetica Neue\", sans-serif"
    fontSize: "11px"
    fontWeight: 500
    lineHeight: 1.1
rounded:
  tag: "5px"
  control: "7px"
  row: "8px"
  group: "9px"
  popover: "10px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  page: "36px 48px"
components:
  button-primary:
    backgroundColor: "{colors.fill}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.control}"
    typography: "{typography.body}"
    padding: "8px 14px"
  button-default:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    typography: "{typography.body}"
    padding: "8px 14px"
  button-default-hover:
    backgroundColor: "{colors.hover}"
  label-reply:
    backgroundColor: "{colors.label-reply-tint}"
    textColor: "{colors.label-reply}"
    rounded: "{rounded.tag}"
    typography: "{typography.label}"
    height: "20px"
    padding: "0 8px"
  label-decide:
    backgroundColor: "{colors.label-decide-tint}"
    textColor: "{colors.label-decide}"
    rounded: "{rounded.tag}"
    typography: "{typography.label}"
    height: "20px"
    padding: "0 8px"
  label-do:
    backgroundColor: "{colors.label-do-tint}"
    textColor: "{colors.label-do}"
    rounded: "{rounded.tag}"
    typography: "{typography.label}"
    height: "20px"
    padding: "0 8px"
  label-info:
    backgroundColor: "{colors.label-info-tint}"
    textColor: "{colors.label-info}"
    rounded: "{rounded.tag}"
    typography: "{typography.label}"
    height: "20px"
    padding: "0 8px"
  label-check:
    backgroundColor: "{colors.label-check-tint}"
    textColor: "{colors.label-check}"
    rounded: "{rounded.tag}"
    typography: "{typography.label}"
    height: "20px"
    padding: "0 8px"
  label-handled:
    backgroundColor: "{colors.label-handled-tint}"
    textColor: "{colors.label-handled}"
    rounded: "{rounded.tag}"
    typography: "{typography.label}"
    height: "20px"
    padding: "0 8px"
  chip:
    backgroundColor: "{colors.surface-sunk}"
    textColor: "{colors.ink-secondary}"
    rounded: "{rounded.tag}"
    padding: "1px 7px"
  chip-warn:
    backgroundColor: "{colors.warn-tint}"
    textColor: "{colors.warn}"
    rounded: "{rounded.tag}"
    padding: "1px 7px"
  list-row-selected:
    backgroundColor: "{colors.selection}"
    rounded: "{rounded.row}"
  search-field:
    backgroundColor: "{colors.surface-sunk}"
    textColor: "{colors.ink}"
    rounded: "{rounded.row}"
    height: "32px"
  decision-note:
    backgroundColor: "{colors.label-decide-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.row}"
    padding: "9px 12px"
---

# Design System: attaché

## Overview

**Creative North Star: "The Quiet Attaché"**

attaché looks like a well-made Mac app and nothing more. White working surfaces, a light grey rail and top bar, near-black text, one system blue for selection and for the single primary button. The craft bar is Things 3: exact alignment, hairline dividers, generous but not airy spacing, and no decoration that does not carry meaning. The app holds real mail, so the interface stays out of the way and lets the content and the next step be read at a glance.

Colour is spent on one idea only: **what a mail asks of you**. Each mail carries a small tinted tag (Reply, Decide, Do, For information, Check yourself, Probably handled), and the same tag, in the same colour, appears in the Today counts, the list group headers and the open mail. Red is kept apart from that set and means only a problem, a priority or "now". Brass appears in one place: the accent of the é in the logo.

The system ships in Light and Dark, and Automatic follows macOS. Stage 1 of the restyle covers Today, Mail and the open mail. **Planning, Filing (Just filing, Handled, Older email) and Settings still carry the older look** and will be restyled in Stages 2 and 3; they pick up the theme's colours and buttons through shared tokens but their layouts and type are not yet part of this system.

**Key Characteristics:**
- System font stack and a real five-step scale (12, 13, 15, 17, 22).
- Flat, white working surfaces separated by hairlines; shadows only on things that float.
- One blue primary per screen; every other button is white with a fine border.
- A tinted, colour-coded tag for what each mail asks of you, identical everywhere it appears.
- Red for problems and "now" only, never a label hue.

## Colors

A neutral Mac palette of whites and cool greys, one system blue, a reserved red, and six muted label hues each paired with its own pale tint.

### Primary
- **System Blue** (accent): selection markers, the active rail icon, links, checkbox fill, focus rings, the search field's focus border, the progress bar.
- **Primary Fill Blue** (fill, with on-fill text): the background of the one primary button per screen (Start with mail, Draft with Claude, Send when confirming). Hover darkens it by mixing 12% black.
- **Selection Wash** (selection, with selection-ink): the background of the selected list row and of highlighted search results.

### Secondary: the label hues
Each label is a darker hue on its own pale tint of the same hue. The pairs are fixed; never mix a hue with another label's tint.
- **Reply Blue** (label-reply on label-reply-tint): mail that needs an answer; a draft is or will be ready.
- **Decide Violet** (label-decide on label-decide-tint): mail that needs your choice first. The tint also grounds the "Your decision" note in the open mail.
- **Do Green** (label-do on label-do-tint): mail that becomes a task. The tint grounds the "Looks answered" line.
- **Information Grey** (label-info on label-info-tint): For information, and the Just filing link.
- **Check-yourself Amber** (label-check on label-check-tint): mail attaché will not prepare and you must read yourself.
- **Handled Teal** (label-handled on label-handled-tint): Probably handled.

### Tertiary
- **Warning Red** (warn, warn-tint): errors, High priority and overdue chips, the unread dot on a rail item, the "now" line and outline in the calendar, the error toast.
- **Brass** (brass): only the accent of the é in the logo mark. Dark mode lifts it to #D4A853.

### Neutral
- **Canvas Grey** (canvas): the rail and the top bar.
- **White Surface** (surface): the list, the open mail, Today, popovers, input fields.
- **Sunk Grey** (surface-sunk): the search field at rest, segmented controls, neutral chips, avatar circles.
- **Hover Grey** (hover): row and button hover.
- **Hairline** (hairline) and **Strong Hairline** (hairline-strong): dividers and borders; the strong one for input borders, popover borders and scrollbars.
- **Ink** (ink), **Secondary Ink** (ink-secondary), **Tertiary Ink** (ink-tertiary): text in three steps. Secondary for metadata and counts; tertiary for dates, addresses and explanatory text in group headers.

Dark mode inverts every role rather than every value: canvas #1E1E21, surface #262629, sunk #323236, ink #F2F2F5, accent #4C9BFF, fill #2F7BE5, warn #FF6B5E, and each label hue becomes a light tone on a deep tint of the same hue. The full dark set is in the sidecar.

### Named Rules
**The One Question Colour Rule.** Hue on a mail means one thing: what the mail asks of you. Project, priority and status never borrow a label hue; projects are shown as plain secondary text.

**The Red Is Not A Label Rule.** Warning red is never a label hue, and no label hue is a red. Red appears only for a problem, a priority or "now".

**The One Blue Button Rule.** Each screen has at most one filled blue button. When Send enters its confirm state it takes the fill and the previous primary drops back to a white button.

**The Brass Only In The é Rule.** Brass belongs to the logo's accent and nowhere else in the interface.

## Typography

**Display Font:** the macOS system font (-apple-system, SF Pro Text, with Helvetica Neue as fallback)
**Body Font:** the same system stack
**Label/Mono Font:** none distinct; counts and times use tabular figures

**Character:** a single family doing all the work through size, weight and tight negative tracking at the larger steps, as native Mac apps do. The Young Serif é appears only as the logo mark, never as text.

### Hierarchy
- **Display** (700, 22px, 1.15, -0.022em): the Today page title. One per screen.
- **Headline** (650, 17px, 1.25, -0.015em): the subject of the open mail.
- **Title** (650, 15px, -0.01em): section headings on Today ("Your day", "Deadlines and loose ends") with a hairline beneath; the top bar's place name uses 600 at the same size. Group counts on Today use this size at 650 with tabular figures.
- **Body lead** (400, 15px, 1.5, max 70ch): the one-line summary of what the sender wants, at the top of the open mail.
- **Body** (400, 13px, 1.45): list rows, Today rows, buttons, metadata lines, notes, the folded sections of the open mail.
- **Label** (600, 12px): label tags, group counts, recipient line, explanatory text in group headers (400, tertiary ink).
- **Caption** (500, 11px): the word under each rail icon; 600 and ink when the place is active.

### Named Rules
**The Five Steps Rule.** New Stage-1 type uses only 12, 13, 15, 17 and 22px. Weight carries hierarchy within a step (400, 600, 650, 700); never introduce an in-between size to fix emphasis.

**The Tabular Count Rule.** Every count and time (rail counts, group counts, Today times) uses tabular figures so columns of numbers do not wobble.

## Layout

**Desktop (1100px and wider): three columns.** A 64px rail on the left, a 52px top bar across the rest, then the Mail list column (360px by default, resizable by its grip) and the open mail filling the remaining width. An optional fourth column of 320px shows the day's calendar beside the open mail, or slides over it as a floating panel. The open mail sits in place, with no shadow and no slide.

**The rail holds three places:** Today, Mail and Planning, stacked as icon over caption in 58px-wide cells with the count beside the icon, and Settings pinned to the bottom. The logo sits in a 52px cell aligned with the top bar.

**The top bar** (canvas grey, hairline below) carries the place name and project filter on the left, the search field (up to 420px, 32px high) in the middle, and the next mail round and Get mail on the right.

**Between 761px and 1099px** the list fills the main area and the open mail arrives as a panel from the right, up to 620px wide.

**Phone (760px and narrower).** The rail becomes a 58px bottom tab bar with four evenly spaced items (Today, Mail, Planning, Settings). The top bar wraps, with search on its own full-width line. List rows sit in bordered, rounded groups beneath their label header. An open mail fills the screen as a sheet (full dynamic viewport height); the tab bar hides while it is open and × closes it. The footer respects the safe-area inset.

**Today** is a single reading column (max 780px, padding 36px top and 48px sides; 20px and 4px on the phone). Blocks are 34px apart, each headed by a 15px title with a hairline. Rows are a grid of time (112px), title and an optional trailing chip, separated by hairlines.

**The Mail list** is grouped by label. Each group header is the label tag, the count, and a short explanation of what happens next ("your answer goes into the draft", "becomes a task"), with an optional action on the right. Groups are 18px apart. The list ends with a "Just filing" row that leads to filing.

**The open mail** reads top to bottom: subject; sender line with the label tag, name, address and date; project and priority chips; the one-line summary; the decision note if one is needed; the draft header and draft area; folded sections (thread, background, Ask Claude) separated by hairlines; and a fixed footer with More on the left and Done, Reply in Mail and Send on the right. The recipients line appears above the footer when Send is confirming.

**Spacing rhythm:** 4, 8, 12, 16 and 20px, with 6px and 14px used inside compact components.

## Elevation & Depth

Flat by default. Depth comes from tone (canvas grey around white surfaces) and hairlines, not shadows. White buttons carry a near-invisible 1px drop (rgba 0,0,0,0.04) to sit on the page like native controls.

### Shadow Vocabulary
- **Popover** (`0 1px 2px rgba(0,0,0,.06), 0 10px 28px rgba(0,0,0,.12)`; dark: `0 1px 2px rgba(0,0,0,.3), 0 12px 32px rgba(0,0,0,.45)`): menus, the search results, pickers, sheets in an overlay, the floating day panel, a dragged calendar block, toasts.
- **Control** (`0 1px 1px rgba(0,0,0,.04)`): white buttons and the Get mail button.
- **Segment thumb** (`0 1px 2px rgba(0,0,0,.12)`): the selected half of a segmented control.

### Named Rules
**The Only Floaters Cast Shadows Rule.** A shadow means the element floats above the page and will go away. Lists, rows, the open mail, Today blocks and notes never carry one.

## Shapes

Gently rounded and small. Tags and chips use 5px corners, buttons 7px, list rows, notes, the search field and the start buttons 8px, Today's group buttons 9px, popovers, menus and rail cells 10px. Avatars and the unread dot are circles. Borders are 1px hairlines; the dashed border is reserved for two states: Send while it waits for a draft, and tentative or task blocks in the calendar. Checkboxes are 16px squares with 4px corners and a 1.5px border.

### Named Rules
**The No Side Stripe Rule.** Notes, toasts, rows and blocks are marked by a tint, never by a coloured stripe down one side.

## Components

### Buttons
Native and restrained: white with a fine border, one blue.
- **Shape:** gently rounded (7px); the Today start buttons 8px and 32 to 36px high.
- **Primary:** Primary Fill Blue with white text, 600 weight. Hover mixes in 12% black. Used for one action per screen.
- **Default:** white, 1px border at 15% black, ink text, the faint control shadow. Hover turns the ground to Hover Grey.
- **Small accent variant:** a small white button with blue text, used where a small confirming action would otherwise be a second filled button.
- **Send:** a default button with a dashed border and secondary ink while there is no draft. First click turns it blue, names the recipient ("Send to … · sender only"), shows the recipients line above the footer, and demotes the other primary. The second click starts a send with a six-second undo.
- **Disabled:** 50% opacity.
- **Focus:** a 2px System Blue outline, 2px offset, on every focusable element.

### Label tag (signature component)
The tinted word that says what a mail asks of you.
- **Style:** inline, 20px high, 8px side padding, 5px corners, 12px at 600, a 12px line icon before the word (reply arrow, pencil, check box, lock, eye, tick). Colour and tint are the fixed pair for that label.
- **In list rows:** 18px high with 6px padding.
- **Where:** on Today as a count button (tag plus a 15px count in a 9px-rounded bordered group), as each Mail group header, and on the sender line of the open mail. The word and colour are the same in all three.
- **Error state:** the icon becomes an alert symbol; the tag keeps its label colour.

### Chips
Small and quiet.
- **Default:** Sunk Grey ground, secondary ink, 5px corners, no border.
- **Warning:** Warning Red on its tint (High priority, overdue).
- **Positive:** Do Green on its tint, for a confirmed good state.
- **Project:** no ground at all, secondary ink, with a small disclosure arrow when it is a picker.

### Notes inside the open mail
- **Decision note:** Decide Violet tint, 8px corners, 9px 12px padding, 13px text with a violet pencil icon and a bold lead ("Your decision."). It clamps to two lines and expands when opened.
- **Looks answered:** Do Green tint, 8px corners, with its own small buttons.
- **General notices:** Sunk Grey; errors on the red tint. All without borders or stripes.

### Lists
- **Row:** avatar circle (36px, Sunk Grey with secondary-ink initials), sender in 600, date in tertiary on the right, subject, one-line summary in secondary ink, then any chips. 10px 12px padding on desktop.
- **Hover:** Hover Grey. **Selected:** Selection Wash with 8px corners on desktop. Unread is a small red dot after the sender.

### Inputs / Fields
- **Search:** Sunk Grey, 32px high, no border at rest; on focus it turns white with a blue border and a 3px blue ring at 20%.
- **Draft area:** a white writing field with a hairline border and 8px corners; placeholder in tertiary ink; focus shows a 2px blue outline at 55% inset by 1px.
- **Checkbox:** 16px, hairline-strong border; checked fills System Blue with a white tick.

### Navigation
- **Rail item:** icon over an 11px caption, count beside the icon in secondary ink. Hover lays 6% ink over the cell; active lays 9% ink, turns the icon System Blue and the caption ink at 600. A red dot marks a place with something new.
- **Phone:** the same items as a bottom tab bar.
- **Segmented control** (Open · Handled): Sunk Grey track, 2px inset, the selected half white with the segment-thumb shadow.

### Toast
A dark pill in ink with light text, 10px corners and the popover shadow, rising 8px into place over 200ms. It carries an Undo button with a translucent border. The sending toast states the delay and recipients. Errors use a red ground with white text.

### Motion
State changes only. Hover and background transitions run at 140ms; toasts and overlays enter in 200ms; the narrow-screen panel slides in over 220ms. With reduced motion every animation and transition is switched off and scrolling jumps instead of gliding.

## Do's and Don'ts

### Do:
- **Do** give every mail exactly one label tag, and show the same word and colour on Today, in the list group header and on the open mail.
- **Do** keep one filled blue button per screen; make every other button white with a 1px border at 15% black.
- **Do** use only the 12, 13, 15, 17 and 22px steps in new Stage-1 work, with tabular figures for every count and time.
- **Do** separate content with 1px hairlines and canvas-grey tone; reserve the popover shadow for things that float.
- **Do** mark notes and states with a pale tint of the relevant label hue (violet for a decision, green for looks answered), not a border.
- **Do** design every new surface in both Light and Dark, using the role tokens rather than literal values.
- **Do** switch off all animation under reduced motion.

### Don't:
- **Don't** use red, or anything close to it, as a label hue; red is for problems, priority and "now" only.
- **Don't** colour projects; show them as plain secondary text.
- **Don't** put brass anywhere except the é of the logo.
- **Don't** add coloured side stripes to rows, notes or toasts.
- **Don't** cast shadows on lists, rows, the open mail or Today blocks.
- **Don't** add a second filled button next to the primary; demote the old one when Send takes over.
- **Don't** treat Planning, Filing or Settings as references for this system until Stages 2 and 3 restyle them.

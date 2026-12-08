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
  project-teaching: "#C2507E"
  project-research: "#7D7A2C"
  project-istte: "#4F6F8F"
  project-other: "#7D7D85"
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
  button-quiet:
    textColor: "{colors.accent}"
    rounded: "{rounded.control}"
  button-quiet-hover:
    backgroundColor: "{colors.selection}"
  task-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.popover}"
    padding: "10px 12px"
  suggestion-block:
    textColor: "{colors.accent}"
    typography: "{typography.label}"
    padding: "3px 6px"
  week-event:
    backgroundColor: "{colors.surface-sunk}"
    textColor: "{colors.ink}"
    padding: "1px 5px"
  overflow-chip:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-secondary}"
    rounded: "{rounded.tag}"
    typography: "{typography.caption}"
    padding: "0 4px"
  segmented-control:
    backgroundColor: "{colors.surface-sunk}"
    textColor: "{colors.ink-secondary}"
    rounded: "{rounded.row}"
    padding: "2px"
  day-strip-day:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.row}"
    padding: "5px 8px"
  placement-bar:
    backgroundColor: "{colors.selection}"
    textColor: "{colors.ink}"
    rounded: "{rounded.popover}"
    padding: "8px 12px"
  button-text:
    textColor: "{colors.accent}"
    rounded: "{rounded.tag}"
    typography: "{typography.body}"
    padding: "2px 4px"
  button-text-hover:
    backgroundColor: "{colors.selection}"
  quiet-fold-row:
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    typography: "{typography.body}"
    padding: "10px 6px"
  quiet-fold-row-hover:
    backgroundColor: "{colors.hover}"
  switch:
    backgroundColor: "{colors.hairline-strong}"
    rounded: "8px"
    width: "28px"
    height: "16px"
  switch-on:
    backgroundColor: "{colors.fill}"
  select-field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "6px"
    typography: "{typography.body}"
    padding: "3px 24px 3px 8px"
  settings-popover:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.popover}"
    width: "320px"
    padding: "6px"
---

# Design System: attaché

## Overview

**Creative North Star: "The Quiet Attaché"**

attaché looks like a well-made Mac app and nothing more. White working surfaces, a light grey rail and top bar, near-black text, one system blue for selection and for the single primary button. The craft bar is Things 3: exact alignment, hairline dividers, generous but not airy spacing, and no decoration that does not carry meaning. The app holds real mail, so the interface stays out of the way and lets the content and the next step be read at a glance.

Colour is spent on one idea only: **what a mail asks of you**. Each mail carries a small tinted tag (Reply, Decide, Do, For information, Check yourself, Probably handled), and the same tag, in the same colour, appears in the Today counts, the list group headers and the open mail. Red is kept apart from that set and means only a problem, a priority or "now". Brass appears in one place: the accent of the é in the logo.

Planning carries the same restraint into time. attaché suggests one slot per task and draws it as a dashed blue block in the working week; it stays a suggestion until you click Schedule. Events from your calendar sit in the week as plain grey blocks, so the only colour in the grid is your own work.

Filing keeps the same quiet. Just filing is two sweeps (plus Older email once it is brought in), each with one action in its header; Handled is a record of what attaché did, grouped by day and then by action, with Back to To do always within reach. Anything secondary (a suggestion, Older email, the senders you skip) folds away as a quiet row at the end of the list.

The system ships in Light and Dark, and Automatic follows macOS. Stage 1 of the restyle covered Today, Mail and the open mail; Stage 2 covered Planning (week, Day view, task cards and placement); Stage 3 covered Filing (Just filing, Handled, Older email) and the Settings popover. Every place in the app is now part of this system and can serve as a reference.

**Key Characteristics:**
- System font stack and a real five-step scale (12, 13, 15, 17, 22).
- Flat, white working surfaces separated by hairlines; shadows only on things that float.
- One blue primary per screen; every other button is white with a fine border.
- A tinted, colour-coded tag for what each mail asks of you, identical everywhere it appears.
- Red for problems and "now" only, never a label hue.
- Suggested times are dashed System Blue outlines; nothing enters the calendar without a click.

## Colors

A neutral Mac palette of whites and cool greys, one system blue, a reserved red, and six muted label hues each paired with its own pale tint.

### Primary
- **System Blue** (accent): selection markers, the active rail icon, links, checkbox fill, focus rings, the search field's focus border, the progress bar, text buttons (Stop skipping, Put them in their folders), and search matches in task titles at 22% over the ground. In Planning: the dashed outline and text of suggestion blocks, the quiet buttons (Other time, Schedule all), the border of the first and the chosen task card, and the selected day in the day strip.
- **Primary Fill Blue** (fill, with on-fill text): the background of the one primary button per screen (Start with mail, Draft with Claude, Send when confirming, Schedule in the placement bar). Hover darkens it by mixing 12% black. It is the track of a settings switch when the switch is on. In Planning it also fills the rounded square behind today's date, and at 5 to 6% over the surface it tints the suggestion row on a card, the suggestion blocks and today's column in the week.
- **Selection Wash** (selection, with selection-ink): the background of the selected list row and of highlighted search results. In Planning: today's day header, the placement bar, the chosen task card, the 3px ring around the first card and the selected strip day, and the hover on suggestion blocks, quiet buttons and text buttons.

### Secondary: the label hues
Each label is a darker hue on its own pale tint of the same hue. The pairs are fixed; never mix a hue with another label's tint.
- **Reply Blue** (label-reply on label-reply-tint): mail that needs an answer; a draft is or will be ready.
- **Decide Violet** (label-decide on label-decide-tint): mail that needs your choice first. The tint also grounds the "Your decision" note in the open mail.
- **Do Green** (label-do on label-do-tint): mail that becomes a task. The tint grounds the "Looks answered" line.
- **Information Grey** (label-info on label-info-tint): For information, and the Just filing link.
- **Check-yourself Amber** (label-check on label-check-tint): mail attaché will not prepare and you must read yourself.
- **Handled Teal** (label-handled on label-handled-tint): Probably handled.

### Tertiary
- **Warning Red** (warn, warn-tint): errors, High priority and overdue chips, the unread dot on a rail item, the "now" line and outline in the calendar, the error toast. In Planning: the deadline count in a day header (600), the 6px deadline dot on a strip day, an overdue due date on a card, the reason line of a suggestion that lands after its deadline, an overlap warning in the placement bar, and the notice that a day's calendar could not be read.
- **Brass** (brass): only the accent of the é in the logo mark. Dark mode lifts it to #D4A853.

### Project colours
Used only for the 8px project dot on a Planning task card, and chosen to sit away from every label hue so a dot never reads as a label.
- **Teaching Rose** (project-teaching): #C2507E; dark #F08BB4.
- **Research Olive** (project-research): #7D7A2C; dark #C9C46A.
- **ISTTE Slate** (project-istte): #4F6F8F; dark #9AB6D4.
- **Other Grey** (project-other): #7D7D85; dark #9A9AA2.

### Neutral
- **Canvas Grey** (canvas): the rail and the top bar.
- **White Surface** (surface): the list, the open mail, Today, popovers, input fields.
- **Sunk Grey** (surface-sunk): the search field at rest, segmented controls, neutral chips, avatar circles. In Planning: every calendar event in the week grid and in the Day view, whatever its kind, the all-day item in a day header, and the end-of-day note.
- **Hover Grey** (hover): row and button hover.
- **Hairline** (hairline) and **Strong Hairline** (hairline-strong): dividers and borders; the strong one for input borders, popover borders, scrollbars and the track of a switch that is off.
- **Ink** (ink), **Secondary Ink** (ink-secondary), **Tertiary Ink** (ink-tertiary): text in three steps. Secondary for metadata and counts; tertiary for dates, addresses and explanatory text in group headers.

Dark mode inverts every role rather than every value: canvas #1E1E21, surface #262629, sunk #323236, ink #F2F2F5, accent #4C9BFF, fill #2F7BE5, warn #FF6B5E, and each label hue becomes a light tone on a deep tint of the same hue. The full dark set is in the sidecar. One dark value has no light counterpart: in Dark the white-button ground equals Sunk Grey (#323236), so the selected segment of every segmented control (Open · Handled, Week · Day, Theme) takes #4A4A51 to stay visible on its track.

### Named Rules
**The One Question Colour Rule.** Hue on a mail means one thing: what the mail asks of you. Project, priority and status never borrow a label hue; projects are shown as plain secondary text. The one exception is the Planning task card, where an 8px project dot in the project's own colour sits before the project name (which stays secondary text). The dot never grows into a tag, a block fill or a stripe.

**The Grey Calendar Rule.** In the week grid and the Day view, events from your calendar are Sunk Grey with ink text and no border, whatever their kind. Colour in the week belongs to your own work: blue dashed suggestions, dashed task blocks, red for now and deadlines.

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
- **Caption** (500, 11px): the word under each rail icon; 600 and ink when the place is active. At 600 it also sets the "+n" overflow chip in the week grid.

In Planning the same steps do the work: the week range and the Day view date at 15px; the date number in a day header at 17px 650 with tabular figures; weekday names, free time, deadline counts, the facts line on a card, the suggestion row, events and suggestion blocks at 12px; task titles at 13px 600.

In Filing the rows use the body step: sender in 600, subject in ink and the summary at 12px secondary, with the meta line (skip reason, habit, folder) at 12px tertiary. Handled's day heading is the group heading; its action summary and each action heading ("Replied", "Archived") are 12px, the heading at 600 in secondary ink with the count at 500 tertiary. In the Settings popover a setting's name is 13px and its hint 12px secondary; the Theme segments and the section headings are 12px. Fields in the placement bar and the model picker in Settings are 13px.

### Named Rules
**The Five Steps Rule.** New type uses only 12, 13, 15, 17 and 22px, with 11px kept for rail captions and the "+n" chip. Weight carries hierarchy within a step (400, 600, 650, 700); never introduce an in-between size to fix emphasis.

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

**Planning (desktop, wider than 760px)** is two columns 18px apart. On the left, To schedule: a header with the count, the total time and Schedule all, then the task cards 8px apart, then folded Scheduled and Later sections. On the right, a sticky panel with the week. In the week the list column is 300 to 380px; in the Day view up to 430px. The week panel has a header row (previous, the date range, next, This week when you are elsewhere, a hint on the right, the Week/Day control), then five day headers, then the grid. The grid has a 44px hour gutter on the left and one equal column per working day, divided by hairlines; hour labels show only in the gutter. It spans your working hours plus an hour either side (08:00 to 18:00 for a 09:00 to 17:00 day) and widens to include a block you are placing. The vertical scale fits the window height. The Day view swaps the grid for a single day's timeline under the five-day strip.

**Planning on the phone (760px and narrower)** has no week grid and no Week/Day control: one column, the list first, then the Day view with the five-day strip.

**Just filing** is the Mail list column with up to three sweeps, each a group with a select-all box, the title and count, and one action on the right: FYI (Archive all), Skipped (Bin all) and, once older mail has been brought in, Older email (File all). Ticking rows narrows that action to the ticked ones ("Archive 3", "Bin 2", "File 4"). A row is the checkbox, the avatar, then sender and date, subject, summary (left out when it repeats the subject) and a muted meta line: why a mail was skipped (the short form "Skip rule" or "Newsletter", otherwise Claude's own reason clipped to one line with the full text on hover), the sender habit, the folder it would go to. Below the sweeps, between hairlines, come the quiet rows: the learned-skip suggestion ("2 senders you always bin"), Older email, and the senders you skip.

**Handled** is grouped by day: the day as the group heading with a muted summary on the right ("3 replied · 2 archived"), then one foldable section per action, in a fixed order (Replied, Turned into tasks, Filed into folders, Archived, Binned, Still in your inbox, and Other as a fallback), each with its icon and count and open by default. Replied holds both mail sent from attaché and replies sent in Mail. A row is avatar, sender and date, subject, and a 12px tertiary line saying where the mail went; there is no status chip, so sender and subject get the full width. When handled mail still sits in the inbox, a slim line above the days says how many, with a text button to put them in their folders.

**The Settings popover** opens beside the rail on desktop, aligned to its bottom, and above the tab bar on the phone (right-aligned, at most the screen width less 16px, scrolling if needed). It is 320px wide.

**Phone (Filing).** The Open · Handled control drops to its own full-width row in the top bar, its two halves sharing the width. The selection bar keeps every action on one line by showing icons only.

**Spacing rhythm:** 4, 8, 12, 16 and 20px, with 6px and 14px used inside compact components.

## Elevation & Depth

Flat by default. Depth comes from tone (canvas grey around white surfaces) and hairlines, not shadows. White buttons carry a near-invisible 1px drop (rgba 0,0,0,0.04) to sit on the page like native controls.

### Shadow Vocabulary
- **Popover** (`0 1px 2px rgba(0,0,0,.06), 0 10px 28px rgba(0,0,0,.12)`; dark: `0 1px 2px rgba(0,0,0,.3), 0 12px 32px rgba(0,0,0,.45)`): menus and the Settings popover, the search results, pickers, sheets in an overlay, the floating day panel, a dragged calendar block, toasts.
- **Control** (`0 1px 1px rgba(0,0,0,.04)`): white buttons and the Get mail button.
- **Segment thumb** (`0 1px 2px rgba(0,0,0,.12)`): the selected segment of every segmented control (Open · Handled, Week · Day, Theme).
- **Switch knob** (`0 1px 2px rgba(0,0,0,.25)`): the white knob of a settings switch.
- **Selection ring** (`0 0 0 3px` in Selection Wash): not a shadow but a ring; marks the first task card in To schedule and the selected day in the day strip. The chosen card while placing uses a 1px System Blue ring instead.

Planning is flat like the rest: the week panel, task cards, events and suggestion blocks cast no shadow. Only a dragged block floats, with the popover shadow.

### Named Rules
**The Only Floaters Cast Shadows Rule.** A shadow means the element floats above the page and will go away. Lists, rows, the open mail, Today blocks, task cards, the week panel and notes never carry one.

## Shapes

Gently rounded and small. Tags and chips use 5px corners, buttons 7px, list rows, notes, the search field and the start buttons 8px, Today's group buttons 9px, popovers, menus and rail cells 10px. Avatars and the unread dot are circles. Borders are 1px hairlines; the dashed border is reserved for two states: Send while it waits for a draft, and tentative or task blocks in the calendar. In Planning that means a 1.5px System Blue dash for a suggestion, a 1px strong-hairline dash for a scheduled task and a 1px tertiary dash for a tentative event. Checkboxes are 16px squares with 4px corners and a 1.5px border.

In Planning: the suggestion row inside a card has 7px corners; day-strip buttons, the segmented track and the end-of-day note 8px; the selected segment 6px, as does the square behind today's date; the placement bar 10px; the "+n" chip 5px. The tick-off control is a 20px circle with a 2px border. Task cards, the To schedule list and the week panel use 10px, the popover step.

In Filing and Settings: quiet fold rows and action headings take 7px on hover; text buttons 5px; the Theme track 8px with 6px segments; the model select 6px; a switch is a 28 by 16px pill with a 12px round knob.

### Named Rules
**The No Side Stripe Rule.** Notes, toasts, rows and blocks are marked by a tint, never by a coloured stripe down one side.

## Components

### Buttons
Native and restrained: white with a fine border, one blue.
- **Shape:** gently rounded (7px); the Today start buttons 8px and 32 to 36px high.
- **Primary:** Primary Fill Blue with white text, 600 weight. Hover mixes in 12% black. Used for one action per screen.
- **Default:** white, 1px border at 15% black, ink text, the faint control shadow. Hover turns the ground to Hover Grey.
- **Small accent variant:** a small white button with blue text, used where a small confirming action would otherwise be a second filled button. Schedule on a task card is this variant; only the placement bar's Schedule is filled.
- **Quiet:** small, no ground and no border, System Blue text; hover lays Selection Wash. Used for the lesser of two actions in a tight row (Other time) and for Schedule all in the To schedule header.
- **Text:** inline System Blue text at 13px with no ground or border; hover lays Selection Wash with 5px corners. Used for a small action inside a line or a list (Stop skipping, Put them in their folders). Disabled turns it tertiary.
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
- **Settings button:** at the foot of the rail (a tab on the phone); while the popover is open it shows the active state, 9% ink and ink colour.
- **Segmented control** (Open · Handled; Week · Day in Planning; Theme in Settings): Sunk Grey track, 2px inset, the selected segment white (#4A4A51 in Dark) with the segment-thumb shadow. Week · Day sits at the right end of the Planning header, 12px text in secondary ink, ink when selected; it is hidden on the phone, where Planning is always the Day view.

### Task card (Planning)
One task, readable at a glance, with one suggested time.
- **Shape:** White Surface, 1px hairline border, 10px 12px padding, 5px between lines.
- **Title line:** the 20px tick-off circle, then the title in 13px 600, wrapping freely.
- **Facts line:** one line of 12px secondary ink, indented 28px to the title: the project dot (8px) and project name, the length, "due" and the date (Warning Red at 600 when overdue), then "From email ›" or "Details ›" as a link. Nothing else goes on this line.
- **Suggestion row:** indented 28px, a 7px-rounded tint of Primary Fill Blue at 5%, 6px 8px padding, 12px text. "Suggested" then the day and time in 600; below it the reason in tertiary ink (Warning Red when the slot falls after the deadline); Other time (quiet) and Schedule (small accent) on the right. When nothing fits, the row says so and offers Pick a time.
- **Details:** opens below the suggestion row: steps, the email the task came from, and the actions (Deadline in calendar, Reschedule and Remove from calendar for scheduled tasks, Move to Later for open ones).
- **First card:** the most urgent task carries a border at 40% System Blue and the 3px Selection ring.
- **Chosen card:** while you place it, a System Blue border, Selection Wash ground and a 1px blue ring.

### Suggestion block (Planning)
The suggested time, drawn in the week where it would go.
- **Style:** a 1.5px dashed System Blue border, a ground of Primary Fill Blue at 6% over the surface, System Blue text at 12px: the title in 600, then "suggested" at 85% opacity when the block is 45 minutes or longer. A block shorter than about 30px tall shows the title alone on one truncated line.
- **Behaviour:** clicking it opens the placement bar on that slot. It never books anything itself. Hover lays Selection Wash.

### Week grid (Planning)
- **Day headers:** a column of weekday (12px tertiary), date (17px 650, tabular), free time in working hours (12px secondary: "4 h free", "fully booked", "no time left today"), deadline count (12px 600 Warning Red) and the first all-day item as a Sunk Grey 5px-rounded pill with "+n" if there are more. Empty lines keep their height so the headers align. Each header is a button that opens that day in the Day view; hover lays 4% ink.
- **Today:** the header takes Selection Wash, the date sits white in a 6px-rounded square of Primary Fill Blue, and the column below takes Primary Fill Blue at 6%.
- **Elapsed time:** days and hours already past are shaded with 5% ink, and past day headers drop to tertiary ink.
- **Events:** Sunk Grey, no border, ink text at 12px on 15px lines with a small kind icon; resize handles appear only on hover or focus. Scheduled tasks are White Surface with a 1px dashed strong hairline.
- **Overlaps:** at most two overlapping events sit side by side in a column; the rest are hidden behind a "+n" chip at the top right of the group (11px 600 secondary ink, White Surface, hairline border, 5px corners) whose tooltip names them.
- **Now:** the red now line, as in the rest of the calendar.

### Five-day strip (Planning, Day view)
The working days as equal buttons, 6px apart, above the day's timeline: White Surface, 1px hairline, 8px corners, the weekday in 12px tertiary and the date in 15px 650 tabular figures. The selected day takes a System Blue border and the 3px Selection ring; today's date is System Blue; a day with a deadline carries a 6px red dot in its top right corner.

### Placement bar (Planning)
Appears above the grid while a block is being placed. Selection Wash ground, 10px corners, 8px 12px padding. A calendar icon, the task title in bold, the time and length, and in Warning Red the names of any events it overlaps. Then a date field, a start time in 15-minute steps and a length picker (7px corners, strong hairline borders), Cancel, and Schedule as the screen's one filled button. Arrow keys move the block by 15 minutes or a day, Shift with arrows changes its length, Return schedules and Esc cancels.

### End-of-day note (Planning)
From 15:00, while you are looking at the current week, a Sunk Grey note with 8px corners and a clock icon heads the list: a bold "End of the day." and how many tasks still have no time.

### Planning behaviour
These rules shape what the components show; any new scheduling surface follows them.

**The Working Hours Rule.** Suggestions only use your working days and hours (09:00 to 17:00 by default), from today to the end of next week, in 15-minute steps; today starts from a few minutes after now. All-day events and events marked free do not block time. A day whose calendar cannot be read is skipped, and the list says which.

**The Most Urgent First Rule.** Tasks are suggested in order of deadline, then High priority. Each suggestion claims its slot before the next task is placed, so suggestions never overlap each other. The first card is the most urgent.

**The Morning Before The Deadline Rule.** A task of 90 minutes or more is first offered a free morning (before 12:00), but only on days up to its deadline; if no morning fits in time, it takes the first free time that does. Every suggestion states its reason in a few words; a slot after the deadline says so in red.

**The One Click Rule.** Nothing goes into the calendar without a click on Schedule. Other time and a click on a suggestion block only open the placement bar.

**The Schedule What You See Rule.** Schedule all appears when more than one suggestion qualifies, and books only the suggestions in the visible week that land before their deadline. It reads the calendar again first; if any of those suggestions moved, it books nothing and asks you to look again. It books one at a time, stops at the first failure and says how far it got, and one Undo takes them all out again.

### Quiet fold row (Filing)
Secondary things at the end of a list, kept out of the way until wanted.
- **Style:** a full-width row between hairlines, 10px 6px padding: a 12px tertiary chevron that turns 90° when open, a 14px secondary-ink icon, the label in 13px ink, and a 12px tertiary hint on the right ("Review", "from now on", the Older email status). Hover lays Hover Grey with 7px corners. No ground, no border of its own, no shadow.
- **Inside:** indented 26px, 13px secondary text kept to 62ch, then names as a list (name, address, a right-hand note or a text button) and at most one small default button.
- **Memory:** whether a row is open is kept while you move around the app, as are Handled's action sections.

### Handled row and action section
- **Action section:** a fold heading of chevron, the action's icon, the action in 12px 600 secondary ink and the count in 500 tertiary; hover lays Hover Grey with 7px corners. The rows sit beneath it in an ordinary list.
- **Row:** as a Mail row without chips; the third line says where the mail went ("in Course", "Reply in Mail · archived").
- **Back to To do:** an icon button on the right, shown on hover and always on the selected row, where it takes the place of the date.

### Settings popover
- **Shell:** White Surface, strong-hairline border, 10px corners, the popover shadow, 6px padding, 320px wide.
- **Theme:** a 12px heading, then a three-way segmented control (Automatic, Light, Dark), with "Follows macOS." below it while Automatic is chosen. Choosing a theme applies it at once and keeps the popover open.
- **Switches:** each setting is one row, the name over a 12px hint, with a switch on the right: Strong Hairline track when off, Primary Fill Blue when on, the white knob sliding 12px.
- **Action row:** an action is a row like a setting with a chevron in place of the switch ("Play the introduction").
- **Select:** the app's own select, not the browser's: white ground, 1px border at 15% black, 6px corners, the control shadow, 13px text, a small drawn chevron on the right.

### Selection bar
Appears when rows are ticked. Each action is a small default button with an icon and a label that never wraps: File, Put in folders (with the sparkle icon, because attaché chooses the folder), Archive, Bin, Skip sender, then × to clear. On the phone the labels hide and the bar stays on one line of icons, each still named for assistive technology.

### Toast
A dark pill in ink with light text, 10px corners and the popover shadow, rising 8px into place over 200ms. It carries an Undo button with a translucent border. The sending toast states the delay and recipients. Errors use a red ground with white text.

### Motion
State changes only. Hover and background transitions run at 140ms, as do a fold chevron turning and a switch knob sliding; toasts and overlays enter in 200ms; the narrow-screen panel slides in over 220ms. With reduced motion every animation and transition is switched off and scrolling jumps instead of gliding.

## Do's and Don'ts

### Do:
- **Do** give every mail exactly one label tag, and show the same word and colour on Today, in the list group header and on the open mail.
- **Do** keep one filled blue button per screen; make every other button white with a 1px border at 15% black.
- **Do** use only the 12, 13, 15, 17 and 22px steps in new work, with tabular figures for every count and time.
- **Do** separate content with 1px hairlines and canvas-grey tone; reserve the popover shadow for things that float.
- **Do** mark notes and states with a pale tint of the relevant label hue (violet for a decision, green for looks answered), not a border.
- **Do** design every new surface in both Light and Dark, using the role tokens rather than literal values.
- **Do** switch off all animation under reduced motion.
- **Do** keep a task card to its title, one line of facts and one suggestion row; put steps, the email and the actions behind Details or From email.
- **Do** draw a suggested time as a dashed System Blue block with a reason in words, and book it only when the user clicks Schedule.
- **Do** show calendar events in the week grid as plain Sunk Grey blocks, at most two side by side, with the rest gathered in a "+n" chip.
- **Do** mark today in the week with Selection Wash in the header, the date on a blue square and a faint blue column, and shade time already past with 5% ink.
- **Do** make Schedule on a card the small accent variant, so that the placement bar's Schedule stays the only filled button while you place a block.
- **Do** let Schedule all book only what is visible in the week, check the calendar again first, and stop if anything moved.
- **Do** give each sweep in Just filing one action in its header, and let ticking rows narrow it to a count ("Archive 3").
- **Do** put secondary things at the end of a list as quiet fold rows, with a short hint on the right, and remember whether they were open.
- **Do** group Handled by day and then by action, and keep Back to To do on the selected row.
- **Do** use a switch for an on/off setting, with a one-line hint under its name, and the app's own select for a choice from a list.

### Don't:
- **Don't** use red, or anything close to it, as a label hue; red is for problems, priority and "now" only.
- **Don't** colour projects; show them as plain secondary text. The only exception is the 8px project dot on a Planning task card.
- **Don't** put brass anywhere except the é of the logo.
- **Don't** add coloured side stripes to rows, notes or toasts.
- **Don't** cast shadows on lists, rows, the open mail, Today blocks, task cards or the week panel.
- **Don't** add a second filled button next to the primary; demote the old one when Send takes over.
- **Don't** tint calendar events in the week grid by kind or calendar; the grid's colour belongs to your own work.
- **Don't** suggest times outside working hours, or offer a long task a morning after its deadline.
- **Don't** book anything from a suggestion, an Other time click or a dragged block without a Schedule click.
- **Don't** show the week grid on the phone; Planning there is the list followed by the Day view and its five-day strip.
- **Don't** put status chips on Handled rows; the action section already says what happened.
- **Don't** let a popover cover the rail, or close Settings when the theme changes.

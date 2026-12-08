---
version: 1
slug: "mailagent-static-app-html"
primary_target: "mailagent/static/app.html"
related_targets: []
---

# Surface: attaché app (mailagent/static/app.html)

Mode: Operate. One user, MacBook at a desk, trackpad, no keyboard shortcuts in practice.
Job: see what matters today, then clear the mail that needs you fast. Places: Today · Mail · Planning (+ Settings).
Stages: 1 = Today, Mail, open mail (this build). 2 = Planning. 3 = filing (Just filing, Handled, Older email) and Settings.
Labels: Reply · Decide · Do · For information · Check yourself, each with its own colour, in list and open mail.
Unresolved: final label hues vs warning colour (resolve in build, warning ≠ any label).

## Direction contract

THESIS: A calm Mac-native mail-and-task app at Things 3 craft, where every mail says in one coloured word what it asks of you and the draft is the centre of the open mail. It refuses the current 26-button panel and the guess-first banner.

OWN-WORLD: White content, light grey sidebar (#F2F2F4 family), near-black text, system blue accent for selection and the one primary button; system font stack, real type scale (12/13/15/17/22). Label hues as small rounded tags with tinted ground: Reply blue, Decide violet, Do green, For information grey, Check yourself amber-brown; warning is its own red. Brass only in the é of the logo. Hairline dividers, no side stripes, soft offset shadows only on popovers.

STORY: You open attaché and land on Today: what is on today, deadlines, what is waiting, and what attaché already did. You go to Mail, open the first item, read one sentence of what the sender wants, pick a choice if asked, check the draft, and Send (seeing exactly who gets it, with an undo window), Reply in Mail, or Done. The next one opens.

FIRST VIEWPORT: Left sidebar: logo, Today · Mail · Planning with counts, Settings at the bottom. Mail place: list column with group headers (Reply 4, Decide 2 …, then Probably handled, Just filing →), each row sender · subject · time · label. Right: the open mail: subject large, sender line with label tag, one-line summary, choice chips, the draft in a white writing area with [FILL IN] gaps highlighted, then a footer: More ▾ on the left, Done · Reply in Mail · Send on the right, Send's recipients visible on confirm.

FORM: The category standard (canon), chosen by the user over the dealt hand, plus the red box's labels and direct insights; seed:7c26cc55690dcff1. Signature interaction: the coloured "what it asks of you" label, consistent from list to open mail to Today counts.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Stage 2: Planning (chosen 2026-12-08)

Chosen composition: option A, task list + week grid (sketch: .impeccable/mocks/decision/planning/a-list-week-grid.html), picked by the user on the decision page.

THESIS: Planning is one place to give every open task a time this working week, with attaché proposing a slot per task and the user confirming each.

STORY: You open Planning, see To schedule on the left (most urgent first, the first card marked), each card with one suggested time and why. You click Schedule, or Other time to drag the block yourself. The week on the right shows Mon–Fri columns with free time and deadlines per day, events in grey, your scheduled tasks, and the suggestions as dashed blocks. After 15:00 the list says the day is ending.

FIRST VIEWPORT: Left: To schedule header with count, total time and "Schedule all n"; task cards (tick-off circle, title, project · length · due · From email ›, suggestion row with Other time and Schedule). Right: week header (‹ dates › · Week/Day), five day headers (weekday, date, free time, deadlines, all-day item), and the grid 08:00–18:00.

KEEP: the user confirms every placement; drag, keyboard placement, clash warnings, Reschedule and Remove from calendar, search; DESIGN.md (no side stripes, red only for warnings and overdue).

Card at a glance: length, deadline, project colour, link to its email. Steps, the email block, Reschedule/Remove and Move to Later sit behind Details / From email. Phone (≤760px): no week grid; the Day view with a five-day strip, list first.

Defaults taken: Schedule all stays (one deliberate click, every suggestion visible first); the grid shows 08:00–18:00, suggestions use working hours only.

## Stage 3: Just filing, Handled, Settings (confirmed 2026-12-08)

Jobs: Just filing is two quick sweeps (archive the FYI pile; check Skipped, then bin it). Handled is an audit of what attaché did, with undo, not a search tool. Settings stays a popover.

Just filing: FYI rows show sender, subject and summary, header "Archive all" (ticking narrows it); Skipped rows add a muted reason, header "Bin all". The learned-skip suggestion and Older email sit below the sweeps as quiet rows.

Handled: grouped by day, then by action (Replied, Turned into tasks, Filed into folders, Archived, Binned, Still in your inbox), each with a count and foldable. "Replied" holds both Sent from attaché and Reply in Mail: to the user they are one action. "Still in your inbox" holds handled mail not yet filed, the same mail the backlog line counts. No status chip on rows; full width for sender and subject; Back to To do on hover and on the selected row. The inbox backlog is a slim line, not a box.

Settings popover: segmented Theme, real switches with hints, Introduction as an action row, the app's own select. It does not cover the left rail.

Stage 2 leftovers folded in: radii on scale, 13px fields, Week/Day shadow, project dots away from label hues, grey day-view events, accent search highlights.

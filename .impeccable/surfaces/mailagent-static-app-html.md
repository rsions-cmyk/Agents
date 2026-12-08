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
